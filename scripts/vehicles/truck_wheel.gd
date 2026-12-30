class_name TruckWheel
extends RefCounted
## One wheel of a PickupTruck: feels for the ground with its whole tyre, sinks into soft
## ground, and digs itself in when it spins.

## Besides straight down, the tyre feels for the ground this far to its front and back, as a
## share of its radius. That is what rolls it over rocks and logs instead of jumping them.
const FEELERS: Array[float] = [0.3, 0.55, 0.78, 0.92]
const FOOTPRINT := 0.45  ## Metres a wheel has to roll to climb out of its own hole.
const CRUMBLING := 2.4  ## How fast a spinning wheel wears down the step in front of it, next to digging.
const SETTLING := 2.0  ## How quickly a standing wheel sinks in, per second.
const WATER_DRAG := 0.33  ## Slowing down in 1 m of water at 1 m/s, in m/s².

var ray: RayCast3D
var mesh: Node3D
var dust: WheelDust
var is_front := false
var is_left := false
var spin := 0.0
var hub_drop := 0.0  ## Distance from the mount down to the hub.
var on_ground := false
var contact := Vector3.ZERO
var normal := Vector3.UP
var ground: Ground
var scrub := 0.0  ## How fast the tyre is slipping over the ground, m/s.
var wheelspin := 0.0  ## The part of that caused by the engine.
var load_force := 0.0  ## How hard the wheel is pressed to the ground, newtons.
var grip_force := 0.0  ## The most its tyre can push with, newtons.
var drive_force := 0.0  ## What the engine makes it push with, newtons.
var ahead := Vector3.FORWARD  ## Where it points, along the ground.
var ground_speed := 0.0  ## Speed of the ground under it, along `ahead`, m/s.
var tread_speed := 0.0  ## Speed of its tread. More than the ground's means it spins.
var squash_speed := 0.0  ## How fast the spring is being compressed, m/s.
var is_bottomed := false  ## Resting on the rubber stop.
var sink := 0.0  ## How deep it has sunk into soft ground, metres.
var water := 0.0  ## Depth of the water it stands in, metres.
var soup := 0.5  ## 0 = the firmest spots of soft ground, 1 = the soupiest.

var _radius := 0.4
var _feeler := PhysicsRayQueryParameters3D.new()
var _rut_ahead := 0.0
var _climb := 0.0  ## Height of the step in front of a wheel that has dug itself in.


func _init(wheel_ray: RayCast3D, truck: PickupTruck) -> void:
	ray = wheel_ray
	mesh = ray.get_node("Mesh")
	dust = ray.get_node("Dust")
	is_front = ray.position.z < 0.0
	is_left = ray.position.x < 0.0
	_radius = truck.specs.wheel_radius
	hub_drop = truck.specs.suspension_length
	ray.target_position = Vector3.DOWN * (hub_drop + _radius)
	ray.add_exception(truck)
	_feeler.exclude = [truck.get_rid()]
	_feeler.collision_mask = ray.collision_mask


## Finds where the tyre rests. `up` and `heading` are the truck's up and the wheel's forward.
func touch_ground(up: Vector3, heading: Vector3, longest_drop: float) -> void:
	var space := ray.get_world_3d().direct_space_state
	var mount := ray.global_position
	var drop := longest_drop
	ray.force_raycast_update()
	on_ground = ray.is_colliding()
	if on_ground:
		contact = ray.get_collision_point()
		normal = ray.get_collision_normal()
		drop = mount.distance_to(contact) - _radius
	for share in FEELERS:
		var below := _radius * sqrt(1.0 - share * share)  # From the hub's height to the tread.
		for reach: float in [share * _radius, -share * _radius]:
			_feeler.from = mount + heading * reach
			_feeler.to = _feeler.from - up * (longest_drop + below)
			var hit := space.intersect_ray(_feeler)
			if hit and _feeler.from.distance_to(hit.position) - below < drop - 0.002:
				on_ground = true
				drop = _feeler.from.distance_to(hit.position) - below
				contact = hit.position
				# On a slope the ground decides which way it pushes; on an edge, the round tyre does.
				var from_tyre := (up * below - heading * reach) / _radius
				var difference: float = from_tyre.angle_to(hit.normal)
				normal = (hit.normal as Vector3).lerp(from_tyre, smoothstep(0.2, 0.5, difference)).normalized()
	hub_drop = drop


## Lets the wheel settle into soft ground. A rolling wheel sinks a little and presses a track;
## a spinning one digs a hole, and then has to climb out of it.
func sink_in(terrain: StageTerrain, usual_load: float, delta: float) -> void:
	water = terrain.water_depth(contact) if terrain else 0.0
	soup = 0.5
	if not ground.is_soft() or not terrain:
		sink = 0.0
		_climb = 0.0
		return
	soup = terrain.soup_at(contact)
	var pressure := clampf(load_force / usual_load, 0.0, 1.6)
	var direction := signf(ground_speed) if absf(ground_speed) > 0.3 else signf(tread_speed)
	var in_front := contact + ahead * direction * 0.3
	_rut_ahead = minf(terrain.rut_at(in_front), ground.depth)
	var resting := maxf(ground.give * pressure * (0.65 + 0.7 * soup), _rut_ahead)
	_climb = maxf(sink - resting, 0.0)
	var rolled := absf(ground_speed) * delta / FOOTPRINT
	if sink < resting:
		rolled += SETTLING * delta
	sink = lerpf(sink, resting, 1.0 - exp(-rolled))
	sink = minf(sink + ground.digging * wheelspin * pressure * delta, maxf(ground.depth, sink))
	terrain.press(contact, sink)
	if _climb > 0.03 and wheelspin > 0.0:
		# The step crumbles under the tread. Rocking back and forth uses this to make a run-up.
		terrain.press(in_front, minf(maxf(_rut_ahead, resting) + ground.digging * CRUMBLING * wheelspin * pressure * delta, sink))
	hub_drop += sink


## Force that holds a sunken or wading wheel back, in newtons.
func resistance(truck_share: float) -> float:
	var held := WATER_DRAG * water * water * ground_speed * ground_speed * truck_share
	if sink > 0.001:
		# Fresh ground has to be pressed down first; an old track rolls more easily.
		var fresh := 1.0 - 0.65 * clampf(_rut_ahead / sink, 0.0, 1.0)
		held += load_force * (ground.stickiness * sqrt(sink / (2.0 * _radius)) * fresh + _climb / FOOTPRINT)
	return held


## Grip of the ground right here, next to dry road. Soft ground is patchy, so the wheels of
## one axle seldom have the same, and that is where a locked differential helps. In deep
## water the truck starts to float.
func grip() -> float:
	return ground.grip * (1.3 - 0.6 * soup) * (1.0 - 0.35 * smoothstep(0.45, 1.0, water))


## Forgets the last place, after the truck has been moved.
func lift_out() -> void:
	sink = 0.0
	water = 0.0
	_climb = 0.0
