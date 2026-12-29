@tool
class_name StageScenery
extends Node3D
## Dresses a RallyStage: farms, fences, plants, rocks and corner signs.
##
## Everything repeated is a MultiMesh split into squares, so what is off-screen or far
## away costs nothing. Shapes are shared, and each group of props is one static body.

const LAYER_PROPS := 4
const TAKEN_CELL := 2.0  ## Size of the squares used to keep props from overlapping.

@export var plants: Array[PlantKind] = []
@export var prop_material: Material

@export_group("Rocks")
@export var rock_mesh: Mesh
@export var rock_count := 170

@export_group("Farms and fences")
@export var farm: PackedScene
@export var farm_count := 3
@export var hay_bale_mesh: Mesh
@export var fence_mesh: Mesh
## Share of the suitable roadside that gets a fence.
@export_range(0.0, 1.0) var fence_share := 0.4

@export_group("Corner signs")
@export var corner_sign: PackedScene
## Corners tighter than this radius get chevron boards.
@export var sign_radius := 34.0

var _stage: RallyStage
var _parent: Node3D
var _taken := {}


## Builds everything as children of `parent`. Called by RallyStage once the land exists.
func populate(stage: RallyStage, parent: Node3D) -> void:
	_stage = stage
	_parent = parent
	_taken.clear()
	_place_corner_signs()
	_build_farms()
	_build_fences()
	_scatter_rocks()
	for i in plants.size():
		_scatter_plants(plants[i], _stage.random_seed + i * 101)


# ------------------------------------------------------------------- plants

func _scatter_plants(kind: PlantKind, seed_value: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	var groves := FastNoiseLite.new()
	groves.seed = _stage.random_seed + 2 + kind.grove_seed
	groves.frequency = 0.014
	var half := Vector2(_stage.size) * 0.5 - Vector2(6.0, 6.0)
	# Small squares cut off neatly at the view distance; big ones save draw calls.
	var square := 76.0 if kind.view_distance == 0.0 else clampf(kind.view_distance * 0.6, 40.0, 76.0)
	var squares := {}
	var trunks: Array[Transform3D] = []
	for r in int(_stage.size.y / kind.spacing):
		for c in int(_stage.size.x / kind.spacing):
			var x := (c + rng.randf()) * kind.spacing - _stage.size.x * 0.5
			var z := (r + rng.randf()) * kind.spacing - _stage.size.y * 0.5
			var luck := rng.randf()
			if luck > maxf(kind.density_in_groves, kind.density_outside) or absf(x) > half.x or absf(z) > half.y:
				continue
			var spot := Vector3(x, 0.0, z)
			var edge := _stage.road_distance(spot)
			if edge < kind.road_gap or edge > kind.road_reach or _is_taken(spot):
				continue
			var grove := smoothstep(-0.15, 0.35, groves.get_noise_2d(x, z))
			if luck > lerpf(kind.density_outside, kind.density_in_groves, grove):
				continue
			spot.y = _stage.height_at(spot) - 0.05
			var turn := Basis(Vector3.UP, rng.randf() * TAU)
			var plant_size := rng.randf_range(kind.smallest, kind.largest)
			var place := Transform3D(turn.scaled(Vector3.ONE * plant_size), spot)
			var key := Vector2i(floori(x / square), floori(z / square))
			if not squares.has(key):
				squares[key] = [[], []]
			squares[key][0].append(place)
			squares[key][1].append(kind.tint_a.lerp(kind.tint_b, rng.randf()))
			if kind.trunk_radius > 0.0:
				trunks.append(Transform3D(Basis.IDENTITY, spot + Vector3.UP * 2.0))

	for key: Vector2i in squares:
		var places: Array = squares[key][0]
		var tints: Array = squares[key][1]
		var near := _add_instances(kind.mesh, places, kind.material, tints)
		near.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if kind.casts_shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		near.visibility_range_end = kind.view_distance
		if kind.far_mesh:
			near.visibility_range_end = kind.detail_distance
			var far := _add_instances(kind.far_mesh, places, kind.material, tints)
			far.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			far.visibility_range_begin = kind.detail_distance
	if not trunks.is_empty():
		var trunk := CylinderShape3D.new()
		trunk.radius = kind.trunk_radius
		trunk.height = 4.5
		_add_solid("Trunks", trunk, trunks, 0.2)


func _scatter_rocks() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = _stage.random_seed + 3
	var placements: Array[Transform3D] = []
	var solid: Array[Transform3D] = []
	var attempts := rock_count * 30
	while placements.size() < rock_count and attempts > 0:
		attempts -= 1
		var spot := Vector3(rng.randf_range(-0.47, 0.47) * _stage.size.x, 0.0, rng.randf_range(-0.46, 0.46) * _stage.size.y)
		var edge := _stage.road_distance(spot)
		if edge < 2.5 or edge > 20.0 or _is_taken(spot):
			continue
		var rock_scale := rng.randf_range(0.35, 0.9)
		if edge > 5.0 and rng.randf() < 0.3:
			rock_scale = rng.randf_range(1.0, 2.0)
		spot.y = _stage.height_at(spot) + rock_scale * 0.15
		var turn := Basis(Vector3.UP, rng.randf() * TAU) * Basis(Vector3.RIGHT, rng.randf_range(-0.3, 0.3))
		placements.append(Transform3D(turn.scaled(Vector3.ONE * rock_scale), spot))
		if rock_scale > 0.5:
			solid.append(Transform3D(Basis.from_scale(Vector3.ONE * rock_scale), spot - Vector3.UP * rock_scale * 0.1))
	_add_instances(rock_mesh, placements, prop_material).visibility_range_end = 0.0
	var ball := SphereShape3D.new()
	ball.radius = 0.78
	_add_solid("Rocks", ball, solid, 0.3)


# ----------------------------------------------------------- farms and fences

## Puts each farm on the flattest roadside spot of a handful of random ones.
func _build_farms() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = _stage.random_seed + 4
	var farms: Array[Vector3] = []
	var bales: Array[Transform3D] = []
	for n in farm_count:
		var best := Vector3.INF
		var best_rise := 2.6
		for attempt in 500:
			var spot := Vector3(rng.randf_range(-0.4, 0.4) * _stage.size.x, 0.0, rng.randf_range(-0.37, 0.37) * _stage.size.y)
			var edge := _stage.road_distance(spot)
			if edge < 14.0 or edge > 21.0 or farms.any(func(other: Vector3) -> bool: return other.distance_to(spot) < 130.0):
				continue
			var low := INF
			var high := -INF
			for k in 8:
				var ground := _stage.height_at(spot + Vector3(8.0, 0.0, 0.0).rotated(Vector3.UP, k * TAU / 8.0))
				low = minf(low, ground)
				high = maxf(high, ground)
			if high - low < best_rise:
				best_rise = high - low
				best = Vector3(spot.x, low + best_rise * 0.35, spot.z)
		if best == Vector3.INF:
			continue
		farms.append(Vector3(best.x, 0.0, best.z))
		var road := _stage.nearest_road_transform(best).origin
		var towards := (road - best) * Vector3(1.0, 0.0, 1.0)
		var facing := Basis.looking_at(towards).rotated(Vector3.UP, rng.randf_range(-0.5, 0.5))
		var building: Node3D = farm.instantiate()
		_parent.add_child(building)
		building.transform = Transform3D(facing, best)
		_take(best, 13.0)
		_take(best + towards * 0.5, 9.0)  # Keep the barn in sight of the road.
		for k in 7:
			var bale := best + facing * Vector3(rng.randf_range(-15.0, -7.5), 0.0, rng.randf_range(-11.0, 6.0))
			if _stage.road_distance(bale) < 4.0:
				continue
			bale.y = _stage.height_at(bale) - 0.05
			bales.append(Transform3D(Basis(Vector3.UP, rng.randf() * TAU), bale))
			_take(bale, 1.5)
	_add_instances(hay_bale_mesh, bales, prop_material)
	var bale_shape := SphereShape3D.new()
	bale_shape.radius = 0.75
	var centres: Array[Transform3D] = []
	for bale in bales:
		centres.append(bale.translated(Vector3.UP * 0.75))
	_add_solid("HayBales", bale_shape, centres, 0.3)


## Runs of split-rail fence along the straighter parts of the road.
func _build_fences() -> void:
	const BAY := 3.0
	const GAP := 3.8
	var rng := RandomNumberGenerator.new()
	rng.seed = _stage.random_seed + 5
	var length := _stage.road_length()
	var bays: Array[Transform3D] = []
	var solid: Array[Transform3D] = []
	for side: float in [-1.0, 1.0]:
		var offset := 0.0
		while offset < length:
			var run := rng.randf_range(40.0, 110.0)
			if rng.randf() < fence_share:
				var here := _fence_post(offset, side * GAP)
				for i in int(run / BAY):
					var next := _fence_post(offset + (i + 1) * BAY, side * GAP)
					var along := next - here
					# Skip the inside of tight corners, other bits of road, farms and signs.
					var fits := along.length() > BAY * 0.86 and along.length() < BAY * 1.14
					if fits and _stage.road_distance(next) > GAP - 0.7 and not _is_taken(here) and not _is_taken(next):
						var facing := Basis.looking_at(along).rotated(Vector3.UP, PI / 2.0)
						facing.x = along / BAY
						bays.append(Transform3D(facing, here))
						solid.append(Transform3D(Basis.looking_at(along), here + along * 0.5 + Vector3.UP * 0.6))
					here = next
			offset += run
	for bay in bays:
		_take(bay.origin, 1.0)
	_add_grouped(fence_mesh, bays)
	var rail := BoxShape3D.new()
	rail.size = Vector3(0.2, 1.3, BAY)
	_add_solid("Fences", rail, solid, 0.05)


func _fence_post(offset: float, gap: float) -> Vector3:
	var road := _stage.road_point(offset)
	var ahead := (_stage.road_point(offset + 1.0) - road) * Vector3(1.0, 0.0, 1.0)
	var right := ahead.normalized().cross(Vector3.UP)
	var post := road + right * signf(gap) * (_stage.road_half_width(offset) + absf(gap))
	post.y = _stage.height_at(post)
	return post


# ------------------------------------------------------------- corner signs

## Chevron boards on the outside of tight corners, facing the approaching driver.
func _place_corner_signs() -> void:
	const STEP := 9.0
	var offset := 0.0
	var signs_in_corner := 0
	while offset < _stage.road_length():
		var here := _stage.road_point(offset)
		var into := here - _stage.road_point(offset - 6.0)
		var out := _stage.road_point(offset + 6.0) - here
		var turn := Vector2(into.x, into.z).angle_to(Vector2(out.x, out.z))  # Positive = right-hander.
		var is_tight := absf(turn) > 0.02 and 6.0 / absf(turn) < sign_radius
		if is_tight and signs_in_corner < 4:
			signs_in_corner += 1
			var ahead := ((into + out) * Vector3(1.0, 0.0, 1.0)).normalized()
			var outside := Vector3.UP.cross(ahead) * signf(turn)
			var spot := here + outside * (_stage.road_half_width(offset) + 2.6)
			if _stage.road_distance(spot) > 1.8:
				spot.y = _stage.height_at(spot)
				var board: Node3D = corner_sign.instantiate()
				_parent.add_child(board)
				# Look back down the road the driver is arriving on.
				var facing := (into * Vector3(1.0, 0.0, 1.0)).normalized().lerp(outside, 0.35)
				board.transform = Transform3D(Basis.looking_at(facing), spot)
				board.get_node("Arrows").rotation.z = 0.0 if turn < 0.0 else PI
				_take(spot, 2.5)
		elif not is_tight:
			signs_in_corner = 0
		offset += STEP


# ------------------------------------------------------------------ helpers

func _take(centre: Vector3, radius: float) -> void:
	var reach := ceili(radius / TAKEN_CELL)
	var middle := _cell(centre)
	for x in range(-reach, reach + 1):
		for z in range(-reach, reach + 1):
			if Vector2(x, z).length() * TAKEN_CELL <= radius + TAKEN_CELL * 0.5:
				_taken[middle + Vector2i(x, z)] = true


func _is_taken(spot: Vector3) -> bool:
	return _taken.has(_cell(spot))


func _cell(spot: Vector3) -> Vector2i:
	return Vector2i(roundi(spot.x / TAKEN_CELL), roundi(spot.z / TAKEN_CELL))


## Splits long rows of props into squares so the hidden ones are skipped.
func _add_grouped(mesh: Mesh, places: Array[Transform3D]) -> void:
	var squares := {}
	for place in places:
		var key := Vector2i(floori(place.origin.x / 80.0), floori(place.origin.z / 80.0))
		if not squares.has(key):
			squares[key] = []
		squares[key].append(place)
	for key: Vector2i in squares:
		_add_instances(mesh, squares[key], prop_material)


func _add_instances(mesh: Mesh, places: Array, material: Material, tints: Array = []) -> MultiMeshInstance3D:
	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = not tints.is_empty()
	multimesh.mesh = mesh
	multimesh.instance_count = places.size()
	for i in places.size():
		multimesh.set_instance_transform(i, places[i])
		if multimesh.use_colors:
			multimesh.set_instance_color(i, tints[i])
	var instance := MultiMeshInstance3D.new()
	instance.name = mesh.resource_path.get_file().get_basename()
	instance.multimesh = multimesh
	instance.material_override = material
	_parent.add_child(instance, true)
	return instance


## One static body holding the same shape at many places.
func _add_solid(label: String, shape: Shape3D, places: Array[Transform3D], friction: float) -> void:
	var body := StaticBody3D.new()
	body.name = label
	body.collision_layer = LAYER_PROPS
	body.collision_mask = 0
	body.physics_material_override = PhysicsMaterial.new()
	body.physics_material_override.friction = friction
	for place in places:
		var id := body.create_shape_owner(body)
		body.shape_owner_set_transform(id, place)
		body.shape_owner_add_shape(id, shape)
	_parent.add_child(body, true)
