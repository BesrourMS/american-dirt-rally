class_name TakeDust
extends Node3D
## The dust, stones and water behind a truck that plays back a TruckTake.
##
## The particles of the game are simulated as the truck drives, so after a cut there would be none
## yet. Here everything that will ever be thrown up is laid out once, from the take, and the shader
## works out where it is at any moment.

const DUST := preload("res://assets/materials/film_dust.tres")
const SPRAY := preload("res://assets/materials/film_spray.tres")
const CLOD := preload("res://assets/materials/film_clod.tres")
const LUMP := preload("res://assets/models/clod.obj")

## Of each kind that one wheel throws up per second when it works as hard as it can.
const DUST_PER_SECOND := 46.0
const SPRAY_PER_SECOND := 230.0
const CLODS_PER_SECOND := 70.0
const DUST_COLOUR := Color(0.66, 0.57, 0.47)
const SPRAY_COLOUR := Color(0.84, 0.86, 0.84)
const WHEEL_WIDE := 0.13  ## Half a tyre, metres.


## What one of the three kinds is made of, until it is put into a MultiMesh.
class Cloud:
	var places := PackedVector3Array()
	var colours := PackedColorArray()
	var throws := PackedColorArray()  ## Speed and moment.

	func add(place: Vector3, colour: Color, throw: Vector3, moment: float) -> void:
		places.append(place)
		colours.append(colour)
		throws.append(Color(throw.x, throw.y, throw.z, moment))


var _materials: Array[ShaderMaterial] = []


## `share` < 1 leaves some of it out, for weak graphics cards.
func _init(take: TruckTake, share := 1.0) -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	var luck := RandomNumberGenerator.new()
	luck.seed = 5
	var dust := Cloud.new()
	var spray := Cloud.new()
	var clods := Cloud.new()
	var due := PackedFloat32Array()  # What each wheel owes of each kind.
	due.resize(TruckTake.WHEELS * 3)
	for frame in take.count():
		var moment := float(frame) / TruckTake.RATE
		var speed := take.speed_at(frame)
		for i in TruckTake.WHEELS:
			var ground: Ground = take.grounds[int(take.of_wheel(frame, i, TruckTake.GROUND))] if take.grounds else null
			if not ground:
				continue
			var spot := take.spot_of_wheel(frame, i)
			var side := Vector3(luck.randf_range(-WHEEL_WIDE, WHEEL_WIDE), 0.0, luck.randf_range(-WHEEL_WIDE, WHEEL_WIDE))
			var back := -speed.normalized() * clampf(take.of_wheel(frame, i, TruckTake.WHEELSPIN), 0.0, 9.0)
			if speed.length() < 1.0:
				back = take.place(moment).basis.z * clampf(take.of_wheel(frame, i, TruckTake.WHEELSPIN), 0.0, 9.0)
			var thick := take.of_wheel(frame, i, TruckTake.DUST)
			due[i * 3] += thick * take.dust * DUST_PER_SECOND * share / TruckTake.RATE
			while due[i * 3] >= luck.randf():
				due[i * 3] -= 1.0
				var throw := speed * 0.30 + back * 0.55 + Vector3(luck.randf_range(-1.6, 1.6), luck.randf_range(0.5, 2.4), luck.randf_range(-1.6, 1.6))
				dust.add(spot + side, Color(DUST_COLOUR * ground.dust_tint, 0.30 + 0.38 * minf(thick, 1.0)), throw, moment)
			due[i * 3 + 1] += take.of_wheel(frame, i, TruckTake.SPLASH) * SPRAY_PER_SECOND * share / TruckTake.RATE
			while due[i * 3 + 1] >= luck.randf():
				due[i * 3 + 1] -= 1.0
				# Water is pushed aside by the front wheels and thrown back by all of them.
				var out := speed.normalized().cross(Vector3.UP) * luck.randf_range(-4.6, 4.6)
				var throw := speed * luck.randf_range(0.2, 0.9) + out + Vector3.UP * luck.randf_range(1.4, 6.4) + back * 0.3
				spray.add(spot + side * 2.0 + Vector3.UP * take.of_wheel(frame, i, TruckTake.WATER), Color(SPRAY_COLOUR * ground.water_tint, 1.0), throw, moment)
			due[i * 3 + 2] += take.of_wheel(frame, i, TruckTake.CLODS) * CLODS_PER_SECOND * share / TruckTake.RATE
			while due[i * 3 + 2] >= luck.randf():
				due[i * 3 + 2] -= 1.0
				var throw := speed * luck.randf_range(0.2, 0.6) + back * luck.randf_range(0.5, 1.3)
				throw += Vector3(luck.randf_range(-1.5, 1.5), luck.randf_range(1.4, 4.8), luck.randf_range(-1.5, 1.5))
				clods.add(spot + side, ground.clod_colour, throw, moment)
	var puff := QuadMesh.new()
	_put(dust, puff, DUST)
	_put(spray, puff, SPRAY)
	_put(clods, LUMP, CLOD)


## Everything as it was this many seconds after the take began.
func show_at(time: float) -> void:
	for material in _materials:
		material.set_shader_parameter(&"clock", time)


func _put(cloud: Cloud, mesh: Mesh, look: ShaderMaterial) -> void:
	if cloud.places.is_empty():
		return
	var field := MultiMesh.new()
	field.transform_format = MultiMesh.TRANSFORM_3D
	field.use_colors = true
	field.use_custom_data = true
	field.mesh = mesh
	field.instance_count = cloud.places.size()
	for i in cloud.places.size():
		field.set_instance_transform(i, Transform3D(Basis.IDENTITY, cloud.places[i]))
		field.set_instance_color(i, cloud.colours[i])
		field.set_instance_custom_data(i, cloud.throws[i])
	var material := look.duplicate() as ShaderMaterial
	_materials.append(material)
	var drawn := MultiMeshInstance3D.new()
	drawn.multimesh = field
	drawn.material_override = material
	drawn.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	drawn.extra_cull_margin = 60.0  # The shader moves them.
	add_child(drawn)
