extends SceneTree
## Makes what the intro is filmed with, out of the real stages and the real physics:
##
##     godot --path . --fixed-fps 60 -s tools/make_film_sets.gd [-- <set> ... [--keep-takes] [--drive=<drive>]]
##
##   assets/intro/takes/<drive>_<n>.res   what every truck does, driven by RoadPilots as film_drives.gd says
##   assets/intro/sets/<set>_land.scn     the piece of the stage that the cameras of Intro.tscn see
##
## Run it again after moving a camera in Intro.tscn to a place from which more can be seen, after
## changing a drive, or after changing a stage. With --keep-takes the drives are not recorded
## again, and with --drive only that one is, and nothing is cut out. It needs a window, because the graphics card hands back the plants it is given.

const INTRO := "res://scenes/intro/Intro.tscn"
const TAKES := "res://assets/intro/takes/"
const LANDS := "res://assets/intro/sets/"
const TRUCKS := {
	"rancher": "res://scenes/vehicles/Rancher.tscn", "classic": "res://scenes/vehicles/PickupTruck.tscn",
	"homesteader": "res://scenes/vehicles/Homesteader.tscn", "roustabout": "res://scenes/vehicles/Roustabout.tscn",
	"jackrabbit": "res://scenes/vehicles/Jackrabbit.tscn",
}
const SETTLE := 60  ## Physics steps in which a truck comes to rest on its springs.
const SAMPLES := 28  ## Places of the camera in every shot from which the set is looked at.
const WIDEST := 2.45  ## The widest screen, as width by height.
const MARGIN := 1.12  ## The cameras see that much more than they should, so that they can be moved a little.
const NEAR_LAND := 110.0  ## Land this near to a camera is kept even behind it, metres.
const SHADOW_FROM := 150.0  ## Shadows that fall this near to a camera are kept, metres.
const SQUARE := 190.0  ## The plants are drawn in squares of this size, metres.
const DETAIL := 0.6  ## Plants give way to pictures of themselves at this share of the usual distance.
const HINTS: Array[StringName] = [&"near_until", &"far_from"]  ## What StageScenery tells the plants.


func _init() -> void:
	_run()


func _run() -> void:
	# Nothing here has to be seen. Needs --fixed-fps, or the waiting would take as long as in the game.
	RenderingServer.render_loop_enabled = false
	await process_frame
	var wanted := Array(OS.get_cmdline_user_args())
	var keeps_takes := wanted.has("--keep-takes")
	wanted.erase("--keep-takes")
	var only := ""
	for word: String in wanted.duplicate():
		if word.begins_with("--drive="):
			only = word.trim_prefix("--drive=")
			wanted.erase(word)
	DirAccess.make_dir_recursive_absolute(TAKES)
	DirAccess.make_dir_recursive_absolute(LANDS)
	var sets: Dictionary = preload("res://tools/film_drives.gd").SETS
	for film_set: String in wanted if wanted else sets.keys():
		var stage: RallyStage = (load(sets[film_set].stage) as PackedScene).instantiate()
		root.add_child(stage)
		if not stage.is_built:
			await stage.built
		await physics_frame
		if not keeps_takes:
			for drive: String in sets[film_set].drives:
				if only and drive != only:
					continue
				await _record(stage, drive, sets[film_set].drives[drive])
		if not only:
			_cut_out(stage, film_set, sets[film_set])
		stage.free()
		await process_frame
	quit()


# ------------------------------------------------------------------- driving

func _record(stage: RallyStage, title: String, drive: Dictionary) -> void:
	var trucks: Array[PickupTruck] = []
	var pilots: Array[RoadPilot] = []
	var takes: Array[TruckTake] = []
	for role: Dictionary in drive.cast:
		var road := _road(stage, role)
		var scene := load(TRUCKS[role.truck]) as PackedScene
		var truck: PickupTruck = scene.instantiate()
		truck.get_node("Audio").free()
		if role.has("grip"):
			truck.specs = truck.specs.duplicate()
			truck.specs.rear_grip *= role.grip
		root.add_child(truck)
		var pilot := RoadPilot.new(road)
		pilot.side = role.get("side", 0.0)
		truck.driver = pilot
		truck.terrain = stage.terrain
		truck.pedals = PickupTruck.Pedals.HELD
		if role.has("spot"):
			var spot := Vector3(role.spot[0], 0.0, role.spot[1])
			truck.place_at(stage.stand_at(spot, spot + Vector3.FORWARD.rotated(Vector3.UP, deg_to_rad(role.spot[2])) * 3.0))
			truck.pedals = PickupTruck.Pedals.STOPPING
		else:
			truck.place_at(stage.stand_at(_beside(road, role.at, pilot.side), _beside(road, role.at + 3.0, pilot.side)))
		trucks.append(truck)
		pilots.append(pilot)
		var take := TruckTake.new()
		take.truck = scene
		take.mud = role.get("mud", 0.0)
		take.dust = role.get("dust", 1.0)
		takes.append(take)
	for i in SETTLE:
		await physics_frame
	for i in trucks.size():
		_set_rolling(trucks[i], drive.cast[i].get("speed", 0.0))
	var steps := Engine.physics_ticks_per_second
	var every := steps / float(TruckTake.RATE)
	for step in int((drive.run_up + drive.seconds) * steps) + 1:
		var time := float(step) / steps
		for i in trucks.size():
			for order: Array in drive.cast[i].get("script", []):
				if order[0] <= time and order[0] > time - 1.0 / steps:
					for what: String in order[1]:
						if what == "pedals":
							trucks[i].pedals = order[1][what]
						else:
							pilots[i].set(what, order[1][what])
		await physics_frame
		if time >= drive.run_up and fmod(step, every) < 0.5:
			for i in trucks.size():
				takes[i].record(trucks[i])
	for i in trucks.size():
		var path := TAKES + "%s_%d.res" % [title, i + 1]
		ResourceSaver.save(takes[i], path, ResourceSaver.FLAG_COMPRESS)
		var end := pilots[i].offset
		print("%s: %s, %.1f s, from %.0f m to %.0f m, %s" % [path.get_file(), drive.cast[i].truck, takes[i].seconds(), _offset_of(takes[i], pilots[i]), end, _summary(takes[i])])
		trucks[i].free()


func _offset_of(take: TruckTake, pilot: RoadPilot) -> float:
	return pilot._road.curve.get_closest_offset(pilot._road.to_local(take.place(0.0).origin))


## Speed, angle of slide and height above the ground twice a second, to see what a drive came to.
func _summary(take: TruckTake) -> String:
	var text := ""
	for i in int(take.seconds() * 2.0) + 1:
		var place := take.place(i * 0.5)
		var speed := take.speed_at(mini(i * 30, take.count() - 1))
		var angle := rad_to_deg((-place.basis.z * Vector3(1, 0, 1)).signed_angle_to(speed * Vector3(1, 0, 1), Vector3.UP)) if speed.length() > 1.0 else 0.0
		var wheels := 0
		for wheel in TruckTake.WHEELS:
			wheels += int(take.of_wheel(mini(i * 30, take.count() - 1), wheel, TruckTake.ON_GROUND))
		text += " %.0f/%.0f°/%d" % [speed.length(), angle, wheels]
	return text


func _road(stage: RallyStage, role: Dictionary) -> TrackPath:
	var road := stage.get_node(role.get("road", "Road")) as TrackPath
	if not role.get("back", false):
		return road
	var turned := road.duplicate() as TrackPath  # Without what hangs on it: only its line is needed.
	for child in turned.get_children():
		turned.remove_child(child)
		child.free()
	var curve := Curve3D.new()
	curve.bake_interval = road.curve.bake_interval
	for i in range(road.curve.point_count - 1, -1, -1):
		curve.add_point(road.curve.get_point_position(i), road.curve.get_point_out(i), road.curve.get_point_in(i))
	turned.curve = curve
	root.add_child(turned)
	turned.global_transform = road.global_transform
	return turned


func _beside(road: TrackPath, offset: float, side: float) -> Vector3:
	var middle := road.point(offset)
	return middle + (road.point(offset + 1.0) - road.point(offset - 1.0)).normalized().cross(Vector3.UP) * side


func _set_rolling(truck: PickupTruck, speed: float) -> void:
	if speed == 0.0:
		return
	truck.pedals = PickupTruck.Pedals.DRIVER
	truck.linear_velocity = -truck.global_basis.z * speed
	truck.gear = truck.specs.gear_speeds_kmh.size()
	for i in range(truck.gear - 1, 0, -1):
		if speed * 3.6 < truck.specs.gear_speeds_kmh[i - 1] * 0.96:
			truck.gear = i


# ------------------------------------------------------------- cutting it out

## A moment of a camera: what it sees and from where.
class Eye:
	var place: Vector3
	var _to_eye: Transform3D
	var _wide: Vector2

	func _init(pose: Transform3D, lens: float) -> void:
		place = pose.origin
		_to_eye = pose.affine_inverse()
		var high := tan(deg_to_rad(lens) * 0.5) * MARGIN
		_wide = Vector2(high * WIDEST, high)

	func sees(point: Vector3, radius: float) -> bool:
		var q := _to_eye * point
		var reach := radius * 1.4
		return -q.z > -radius and absf(q.x) < -q.z * _wide.x + reach and absf(q.y) < -q.z * _wide.y + reach


func _cut_out(stage: RallyStage, title: String, plan: Dictionary) -> void:
	var intro := load(INTRO) as PackedScene
	if not intro:
		push_error("The intro cannot be opened, so nothing is cut out. If takes were missing, run this again now that they are there.")
		return
	var eyes := _eyes(stage, title, intro)
	var land := Node3D.new()
	land.name = "Land"
	var sun: Vector3 = plan.get("sun", stage.get_node("Sun").global_basis.z)
	var groups := {}
	var kept := 0
	var seen := 0
	for drawn: GeometryInstance3D in stage.find_children("*", "GeometryInstance3D", true, false):
		if not drawn.is_visible_in_tree() or drawn is GPUParticles3D:
			continue
		var is_left_out := false
		for part: String in plan.get("without", []):
			is_left_out = is_left_out or drawn.name.begins_with(part) or str(stage.get_path_to(drawn)).contains(part)
		if is_left_out:
			continue
		if drawn is MultiMeshInstance3D:
			seen += drawn.multimesh.instance_count
			kept += _keep_plants(drawn, eyes, sun, groups)
			continue
		var box := drawn.global_transform * drawn.get_aabb()
		var is_land := str(drawn.name).begins_with("Land")
		if not _is_seen(eyes, box, NEAR_LAND if is_land else 25.0, 0.0 if is_land else drawn.visibility_range_end):
			continue
		var copy := drawn.duplicate(0) as GeometryInstance3D  # Without scripts, groups and signals.
		for child in copy.get_children():
			copy.remove_child(child)
			child.free()
		land.add_child(copy, true)
		copy.owner = land
		copy.transform = drawn.global_transform
		if copy.material_override and plan.get("relit", {}).has(copy.material_override.resource_path):
			copy.material_override = load(plan.relit[copy.material_override.resource_path])
		if is_land and plan.get("land_shadows", false):
			copy.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		for hint in HINTS:
			if drawn.get_instance_shader_parameter(hint) != null:
				copy.set_instance_shader_parameter(hint, drawn.get_instance_shader_parameter(hint))
	for key: Array in groups:
		_plant(land, key, groups[key])
	var scene := PackedScene.new()
	scene.pack(land)
	var path := LANDS + title.to_lower() + "_land.scn"
	ResourceSaver.save(scene, path, ResourceSaver.FLAG_COMPRESS)
	print("%s: %d nodes, %d of %d plants and props, %d KB" % [path.get_file(), land.get_child_count(), kept, seen, FileAccess.get_file_as_bytes(path).size() / 1024.0])
	land.free()


## All the places of the cameras that film here, and a warning for those that are under the ground.
func _eyes(stage: RallyStage, title: String, scene: PackedScene) -> Array[Eye]:
	var eyes: Array[Eye] = []
	var intro: Node = scene.instantiate()
	for i in intro.shots.size():
		var shot: IntroShot = intro.shots[i]
		if shot.film_set != title:
			continue
		var lowest := INF
		for k in SAMPLES:
			var share := k / (SAMPLES - 1.0)
			var pose := shot.pose(share)
			eyes.append(Eye.new(pose, maxf(shot.lens.x, shot.lens.y)))
			lowest = minf(lowest, pose.origin.y - stage.height_at(pose.origin))
		print("shot %d: the camera is at least %.2f m above the ground%s" % [i, lowest, "   <--- TOO LOW" if lowest < 0.2 else ""])
	intro.free()
	return eyes


func _is_seen(eyes: Array[Eye], box: AABB, near: float, reach: float) -> bool:
	var middle := box.get_center()
	var radius := box.size.length() * 0.5
	for eye in eyes:
		if box.grow(near).has_point(eye.place):
			return true
		if (reach == 0.0 or eye.place.distance_to(middle) < reach + radius) and eye.sees(middle, radius):
			return true
	return false


## Sorts the plants of one of the stage's squares that can be seen, or whose shadows can, into the
## bigger squares of the set.
func _keep_plants(field: MultiMeshInstance3D, eyes: Array[Eye], sun: Vector3, groups: Dictionary) -> int:
	var mesh := field.multimesh.mesh
	var box := mesh.get_aabb()
	var tall := box.size.length() * 0.5
	var reach := field.visibility_range_end
	var near_until: float = _hint(field, &"near_until", INF) * DETAIL
	var far_from: float = _hint(field, &"far_from", 0.0) * DETAIL
	if near_until < INF:
		reach = near_until + 8.0  # The square of the stage reaches as far as the plants did there.
	var casts := field.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var whole := field.global_transform * field.get_aabb()
	var close: Array[Eye] = []
	for eye in eyes:
		var away := eye.place.distance_to(whole.get_center()) - whole.size.length() * 0.5
		if (reach == 0.0 or away < reach) and away < near_until + 6.0:
			close.append(eye)
	if close.is_empty():
		return 0
	var kept := 0
	for i in field.multimesh.instance_count:
		var place := field.global_transform * field.multimesh.get_instance_transform(i)
		var size := place.basis.get_scale().y
		var middle := place.origin + Vector3.UP * box.get_center().y * size
		var is_kept := false
		for eye in close:
			var away := eye.place.distance_to(place.origin)
			if away > near_until + 6.0 or away < far_from - 6.0 or reach > 0.0 and away > reach + 8.0:
				continue
			if eye.sees(middle, tall * size):
				is_kept = true
				break
			if casts and away < SHADOW_FROM + box.end.y * size / maxf(sun.y, 0.1):
				# Its shadow falls away from the sun.
				for share: float in [0.35, 0.7, 1.0]:
					var shadow := place.origin - sun * Vector3(1.0, 0.0, 1.0) * box.end.y * size * share / maxf(sun.y, 0.1)
					if eye.place.distance_to(shadow) < SHADOW_FROM and eye.sees(shadow, tall * size * 0.5):
						is_kept = true
						break
				if is_kept:
					break
		if not is_kept:
			continue
		kept += 1
		var key := [mesh, field.material_override, field.cast_shadow, reach, near_until, far_from, Vector2i(floori(place.origin.x / SQUARE), floori(place.origin.z / SQUARE))]
		if not groups.has(key):
			groups[key] = [[], []]
		groups[key][0].append(place)
		groups[key][1].append(field.multimesh.get_instance_color(i) if field.multimesh.use_colors else Color.WHITE)
	return kept


func _hint(field: GeometryInstance3D, hint: StringName, otherwise: float) -> float:
	var value: Variant = field.get_instance_shader_parameter(hint)
	return value if value != null else otherwise


func _plant(land: Node3D, key: Array, group: Array) -> void:
	var field := MultiMesh.new()
	field.transform_format = MultiMesh.TRANSFORM_3D
	field.use_colors = true
	field.mesh = key[0]
	field.instance_count = group[0].size()
	for i in field.instance_count:
		field.set_instance_transform(i, group[0][i])
		field.set_instance_color(i, group[1][i])
	var drawn := MultiMeshInstance3D.new()
	drawn.name = (key[0] as Mesh).resource_path.get_file().get_basename().to_pascal_case()
	drawn.multimesh = field
	drawn.material_override = key[1]
	drawn.cast_shadow = key[2]
	if key[4] != INF:
		drawn.set_instance_shader_parameter(&"near_until", key[4])
	if key[5] > 0.0:
		drawn.set_instance_shader_parameter(&"far_from", key[5])
	land.add_child(drawn, true)
	drawn.owner = land
