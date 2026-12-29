class_name PickupTruck
extends RigidBody3D
## Arcade pickup truck: a rigid body standing on four raycast wheels.
##
## Each physics tick every wheel pushes the body up (suspension) and along the
## ground (engine, brakes, cornering). Cornering force peaks at a small slip angle
## and then fades, which is what lets the truck slide on dirt. Two assists keep the
## slides friendly: the front wheels steer into them, and the truck straightens
## up when the player lets go of the steering. All tuning lives in a VehicleSpecs resource.

## Emitted when the truck has been lying on its side or roof for a while.
signal overturned

const OVERTURNED_SECONDS := 2.0
const STUCK_SECONDS := 2.5

@export var specs: VehicleSpecs
@export var brake_lamp: StandardMaterial3D
@export var reverse_lamp: StandardMaterial3D

## Set by the main scene: takes a world position, returns a Surface.Type.
var surface_lookup: Callable

var throttle := 0.0
var brake := 0.0
var handbrake := false
var steer_input := 0.0  ## -1 = right, +1 = left, smoothed for keyboards.
var steer_angle := 0.0
var grounded_wheels := 0
var is_stuck := false
var gear := 1  ## 1 and up are forward gears, -1 is reverse.
var engine_speed := 0.0  ## 0 = idle, 1 = redline in the current gear.

var _wheels: Array[Wheel] = []
var _wheelbase := 0.0
var _spring := 0.0
var _compression_damper := 0.0
var _rebound_damper := 0.0
var _engine_load := 0.0  ## The throttle as the engine delivers it, after its lag.
var _shift_left := 0.0
var _rear_loose := 0.0  ## 1 while the handbrake holds the rear loose, fading to 0.

@onready var _rear_axle: Node3D = $RearAxle
@onready var _skid_marks: SkidMarks = $SkidMarks
var _overturned_time := 0.0
var _stuck_time := 0.0


class Wheel:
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
	var surface := Surface.Type.DIRT
	var scrub := 0.0  ## How fast the tyre is slipping over the ground, m/s.


func _ready() -> void:
	for ray: RayCast3D in $Wheels.get_children():
		var wheel := Wheel.new()
		wheel.ray = ray
		wheel.mesh = ray.get_node("Mesh")
		wheel.dust = ray.get_node("Dust")
		wheel.is_front = ray.position.z < 0.0
		wheel.is_left = ray.position.x < 0.0
		wheel.hub_drop = specs.suspension_length
		ray.target_position = Vector3.DOWN * (specs.suspension_length + specs.wheel_radius)
		ray.add_exception(self)
		_wheels.append(wheel)
		_wheelbase += absf(ray.position.z) * 0.5  # Two axles, two wheels each.
	var wheel_mass := mass / _wheels.size()
	var angular_frequency := TAU * specs.suspension_frequency
	_spring = wheel_mass * angular_frequency * angular_frequency
	_compression_damper = 2.0 * specs.suspension_damping * wheel_mass * angular_frequency
	_rebound_damper = 2.0 * specs.rebound_damping * wheel_mass * angular_frequency


func _physics_process(delta: float) -> void:
	_read_controls(delta)
	_update_gearbox(delta)
	_update_steering()
	grounded_wheels = 0
	var front_grounded := 0
	for wheel in _wheels:
		_simulate_wheel(wheel, delta)
		if wheel.on_ground:
			grounded_wheels += 1
			front_grounded += 1 if wheel.is_front else 0
	if grounded_wheels >= 2:
		_limit_slide()
		if front_grounded == 0:
			_steady_take_off()
	elif grounded_wheels == 0:
		_level_in_air()
	_pose_rear_axle()
	_show_effort()
	_watch_for_trouble(delta)


## Dust, flying dirt, skid marks and lamps.
func _show_effort() -> void:
	var speed := linear_velocity.length()
	for wheel in _wheels:
		var dust := 0.0
		var clods := 0.0
		var skid := 0.0
		if wheel.on_ground:
			# The rear tyres trail dust at speed; any tyre that slips throws up more.
			var rolling := 0.0 if wheel.is_front else clampf((speed - 4.0) / 22.0, 0.0, 1.0) * 0.8
			dust = clampf(rolling + (wheel.scrub - 1.5) / 8.0, rolling, 1.0) * Surface.dust(wheel.surface)
			# When slow, the cloud would pile up and hide the truck from the player.
			dust *= lerpf(0.25, 1.0, clampf((speed - 3.0) / 15.0, 0.0, 1.0)) * (0.5 if wheel.is_front else 1.0)
			clods = clampf((wheel.scrub - 2.5) / 7.0, 0.0, 1.0)
			skid = clampf((wheel.scrub - 2.0) / 6.0, 0.0, 1.0)
		wheel.dust.show_effort(wheel.contact, dust, clods)
		_skid_marks.mark(wheel, wheel.contact, wheel.normal, skid)
	brake_lamp.emission_energy_multiplier = 3.0 if brake > 0.0 or handbrake else 0.2
	reverse_lamp.emission_energy_multiplier = 1.8 if gear < 0 else 0.0


## Speed along the truck's nose in m/s. Negative when reversing.
func forward_speed() -> float:
	return linear_velocity.dot(-global_basis.z)


func speed_kmh() -> float:
	return linear_velocity.length() * 3.6


## Drops the truck at a new place, at a standstill.
func place_at(target: Transform3D) -> void:
	global_transform = target
	linear_velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	steer_input = 0.0
	gear = 1
	_engine_load = 0.0
	_shift_left = 0.0
	_rear_loose = 0.0
	_overturned_time = 0.0
	_stuck_time = 0.0
	is_stuck = false
	reset_physics_interpolation()


func _read_controls(delta: float) -> void:
	var forward := Input.get_action_strength("accelerate")
	var backward := Input.get_action_strength("brake")
	# The brake key brakes while rolling forward, then reverses; and vice versa.
	var speed := forward_speed()
	if speed > 1.0:
		throttle = forward
		brake = move_toward(brake, backward, delta / maxf(specs.brake_lag, delta))
	elif speed < -1.0:
		throttle = -backward
		brake = move_toward(brake, forward, delta / maxf(specs.brake_lag, delta))
	else:
		throttle = forward - backward
		brake = 0.0
	handbrake = Input.is_action_pressed("handbrake")
	_rear_loose = 1.0 if handbrake else move_toward(_rear_loose, 0.0, delta / specs.handbrake_release)

	var target := Input.get_axis("steer_right", "steer_left")
	var is_returning := absf(target) < absf(steer_input) or target * steer_input < 0.0
	var rate := lerpf(specs.steer_rate_slow, specs.steer_rate_fast, clampf(absf(speed) * 3.6 / specs.top_speed_kmh, 0.0, 1.0))
	steer_input = move_toward(steer_input, target, rate * (1.7 if is_returning else 1.0) * delta)


## Automatic gearbox. Each change up briefly cuts the drive, and the engine takes a
## moment to follow the pedal: together they give the truck its weight.
func _update_gearbox(delta: float) -> void:
	var speed_kmh_ahead := forward_speed() * 3.6
	_shift_left = maxf(_shift_left - delta, 0.0)
	if throttle < 0.0:
		gear = -1
	elif gear < 1:
		gear = 1
	elif _shift_left == 0.0:
		if gear < specs.gear_speeds_kmh.size() and speed_kmh_ahead > specs.gear_speeds_kmh[gear - 1] * 0.96:
			gear += 1
			_shift_left = specs.shift_time
		elif gear > 1 and speed_kmh_ahead < specs.gear_speeds_kmh[gear - 2] * 0.78:
			gear -= 1
	var gear_top := specs.gear_speeds_kmh[gear - 1] if gear > 0 else specs.reverse_speed_kmh
	engine_speed = clampf(absf(speed_kmh_ahead) / gear_top, 0.0, 1.0)
	var wanted := throttle if _shift_left == 0.0 else throttle * 0.2
	_engine_load = move_toward(_engine_load, wanted, delta / maxf(specs.throttle_lag, delta))
	if wanted * _engine_load < 0.0:
		_engine_load = 0.0


func _update_steering() -> void:
	var speed := absf(forward_speed())
	var peak_slip := deg_to_rad(specs.peak_slip_degrees)
	# Steer just enough to reach the tyres' best grip: full lock when slow, a few
	# degrees when fast.
	var tightest_turn := atan(_wheelbase * _gravity() * specs.front_grip / maxf(speed * speed, 1.0))
	var limit := minf(deg_to_rad(specs.max_steer_degrees), tightest_turn + peak_slip * 1.5)
	steer_angle = steer_input * limit
	if forward_speed() > 4.0:
		steer_angle -= slide_angle() * specs.counter_steer_assist
	var lock := deg_to_rad(specs.max_steer_degrees + 6.0)
	steer_angle = clampf(steer_angle, -lock, lock)


## Angle between where the truck points and where it is going.
## Positive when it is sliding towards its right-hand side.
func slide_angle() -> float:
	var local := linear_velocity * global_basis
	return atan2(local.x, maxf(-local.z, 0.1))


func _simulate_wheel(wheel: Wheel, delta: float) -> void:
	var ray := wheel.ray
	ray.force_raycast_update()
	wheel.on_ground = ray.is_colliding()
	if not wheel.on_ground:
		wheel.scrub = 0.0
		wheel.hub_drop = move_toward(wheel.hub_drop, specs.suspension_length, 1.5 * delta)
		_update_wheel_mesh(wheel, forward_speed(), delta)
		return

	var up := global_basis.y
	var normal := ray.get_collision_normal()
	var contact := ray.get_collision_point()
	var centre := to_global(center_of_mass)
	var velocity := linear_velocity + angular_velocity.cross(contact - centre)

	# Suspension. Its speed is measured against the ground, not along the body: otherwise a
	# nose dipping under braking would look like the truck rising, and pull it down.
	wheel.hub_drop = ray.global_position.distance_to(contact) - specs.wheel_radius
	var compression := specs.suspension_length - wheel.hub_drop
	var rising := velocity.dot(normal) / maxf(up.dot(normal), 0.5)
	var load_force := _spring * compression - (_rebound_damper if rising > 0.0 else _compression_damper) * rising
	var bump := compression - specs.suspension_length * 0.7
	if bump > 0.0:
		# The rubber stop soaks up a hard landing and gives little of it back.
		load_force += _spring * bump * (6.0 if rising < 0.0 else 1.5)
	load_force = clampf(load_force, 0.0, mass * 30.0)
	apply_force(normal * load_force, contact - global_position)

	# Directions along the ground.
	var heading := -global_basis.z
	if wheel.is_front:
		heading = heading.rotated(up, steer_angle)
	var ahead := heading.slide(normal).normalized()
	var side := ahead.cross(normal)
	var speed_ahead := velocity.dot(ahead)
	var speed_side := velocity.dot(side)

	var surface := Surface.Type.DIRT
	if surface_lookup.is_valid():
		surface = surface_lookup.call(contact)
	wheel.contact = contact
	wheel.normal = normal
	wheel.surface = surface
	var axle_grip := specs.front_grip if wheel.is_front else specs.rear_grip
	var max_force := load_force * axle_grip * Surface.grip(surface)
	# The force that would stop the slide within this tick; never push past it.
	var full_stop := mass / _wheels.size() / delta * 0.5

	# Engine, brakes and rolling drag.
	var is_locked := handbrake and not wheel.is_front
	var force_ahead := 0.0
	if is_locked:
		force_ahead = -signf(speed_ahead) * minf(max_force * 0.55, absf(speed_ahead) * full_stop)
	else:
		force_ahead = _engine_force(speed_ahead, wheel.is_front)
		var braking := brake * specs.braking * mass * (0.3 if wheel.is_front else 0.2)
		if throttle == 0.0 and brake == 0.0:
			braking = mass * 0.25  # Engine braking.
		force_ahead -= signf(speed_ahead) * minf(braking, absf(speed_ahead) * full_stop)
		force_ahead = clampf(force_ahead, -max_force, max_force)
	var drag := speed_ahead * Surface.drag(surface) * mass / _wheels.size()

	# Cornering: rises to full grip at the peak slip angle, then fades to a slide.
	var slip := absf(atan2(speed_side, maxf(absf(speed_ahead), 2.0)))
	var peak_slip := deg_to_rad(specs.peak_slip_degrees)
	var grip_curve := slip / peak_slip
	if slip > peak_slip:
		grip_curve = lerpf(1.0, specs.slide_grip, clampf((slip - peak_slip) / 0.5, 0.0, 1.0))
	var used := clampf(absf(force_ahead) / maxf(max_force, 1.0) * specs.power_slide, 0.0, 0.95)
	var max_side := max_force * grip_curve * sqrt(1.0 - used * used)
	if not wheel.is_front:
		max_side *= lerpf(1.0, specs.handbrake_grip, _rear_loose)
	var force_side := -signf(speed_side) * minf(max_side, absf(speed_side) * full_stop)

	# Push closer to the centre of mass than the real contact patch, so hard
	# cornering leans the body without tipping it over.
	var lift := (centre - contact).dot(up) * (1.0 - specs.body_roll)
	apply_force(ahead * (force_ahead - drag) + side * force_side, contact + up * lift - global_position)
	if _is_parked():
		# Static friction: the tyres carry the slope's pull, so the truck stays put.
		var uphill := Vector3.UP.slide(normal) / maxf(normal.y, 0.1)
		apply_force(uphill.limit_length(axle_grip * Surface.grip(surface)) * load_force, contact - global_position)
	# Sideways slip, a locked or hard-braked wheel, and wheelspin all scrub the ground.
	var is_driven := specs.front_drive_share > 0.0 if wheel.is_front else specs.front_drive_share < 1.0
	var spinning := maxf(absf(_engine_load) * 8.0 - absf(speed_ahead) * 0.6, 0.0) if is_driven else 0.0
	var dragging := absf(speed_ahead) * (0.6 if is_locked else brake * 0.3)
	wheel.scrub = absf(speed_side) + maxf(spinning, dragging)
	_update_wheel_mesh(wheel, 0.0 if is_locked else speed_ahead + signf(_engine_load) * spinning, delta)


## Nearly stopped with no pedal pressed.
func _is_parked() -> bool:
	return throttle == 0.0 and linear_velocity.length() < 1.0


func _engine_force(speed_ahead: float, is_front: bool) -> float:
	var share := specs.front_drive_share if is_front else 1.0 - specs.front_drive_share
	var top_speed := (specs.top_speed_kmh if _engine_load > 0.0 else specs.reverse_speed_kmh) / 3.6
	var progress := clampf(speed_ahead * signf(_engine_load) / top_speed, 0.0, 1.0)
	var pull := 1.0 - pow(progress, 4.0)  # Strong mid-range, then a clear top speed.
	if gear > 0:
		# Each gear pulls best in the middle of its range.
		pull *= specs.gear_pull[gear - 1] * lerpf(0.86, 1.06, sin(engine_speed * PI))
	return _engine_load * specs.acceleration * mass * pull * share * 0.5


## Steering into a slide holds it, up to the specs' limit. Letting go of the
## steering, or counter-steering, pulls the truck straight again.
func _limit_slide() -> void:
	if forward_speed() < 4.0 and linear_velocity.length() < 8.0:
		return
	var up := global_basis.y
	var slide := slide_angle()
	var holding := clampf(steer_input * signf(slide), 0.0, 1.0)
	# Loose in slow corners, steadier the faster it goes.
	var pace := smoothstep(0.45, 0.9, linear_velocity.length() * 3.6 / specs.top_speed_kmh)
	var limit := deg_to_rad(specs.max_slide_degrees) * lerpf(0.1, 1.0, holding) * lerpf(1.0, specs.fast_slide_share, pace)
	if handbrake:
		limit = maxf(limit, deg_to_rad(specs.max_slide_degrees * 1.5))
	var excess := signf(slide) * maxf(absf(slide) - limit, 0.0)
	var turn_rate := angular_velocity.dot(up)
	var correction := -excess * specs.slide_recovery - turn_rate * (lerpf(0.5, 1.4, pace) if excess == 0.0 else lerpf(2.0, 3.0, pace))
	if handbrake:
		# Swing the tail round, easing off as the turn builds up.
		correction += steer_input * specs.handbrake_turn * clampf(1.0 - turn_rate * signf(steer_input) / 2.2, 0.0, 1.0)
	apply_torque(up * correction * mass * 2.4)


## Rolling off a crest, the front drops while the rear is still held up. Resist that,
## so the truck leaves the jump level instead of nose-first.
func _steady_take_off() -> void:
	var side := global_basis.x
	apply_torque(-side * angular_velocity.dot(side) * mass * 5.0)


## In the air, turn the wheels towards the landing: mostly level, with the nose
## following the arc of the jump a little.
func _level_in_air() -> void:
	var flight := linear_velocity.normalized()
	var landing_up := (Vector3.UP - flight * flight.y * 0.6).normalized()
	var tilt := global_basis.y.cross(landing_up)
	apply_torque((tilt * 6.0 - angular_velocity * 2.6) * mass * 1.5)


func _watch_for_trouble(delta: float) -> void:
	var is_slow := linear_velocity.length() < 2.0
	var is_tipped := global_basis.y.y < 0.35
	_overturned_time = _overturned_time + delta if is_tipped and is_slow else 0.0
	if _overturned_time > OVERTURNED_SECONDS:
		_overturned_time = 0.0
		overturned.emit()
	var is_trying := absf(throttle) > 0.5 and not handbrake
	_stuck_time = _stuck_time + delta if is_trying and is_slow else 0.0
	is_stuck = _stuck_time > STUCK_SECONDS or is_tipped and is_slow


func _update_wheel_mesh(wheel: Wheel, speed: float, delta: float) -> void:
	wheel.spin = fmod(wheel.spin + speed / specs.wheel_radius * delta, TAU)
	wheel.mesh.position = Vector3.DOWN * maxf(wheel.hub_drop, 0.02)
	var turn := steer_angle if wheel.is_front else 0.0
	# The wheel model faces +X, so the left-hand ones are turned around.
	var roll := Basis(Vector3.RIGHT, -wheel.spin)
	var facing := Basis(Vector3.UP, PI) if wheel.is_left else Basis.IDENTITY
	wheel.mesh.basis = Basis(Vector3.UP, turn) * roll * facing


## The rear wheels share a solid axle, so when one side rises both of them tilt.
func _pose_rear_axle() -> void:
	var hubs: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
	for wheel in _wheels:
		if not wheel.is_front:
			hubs[0 if wheel.is_left else 1] = wheel.ray.position + wheel.mesh.position
	var tilt := Basis(Vector3.BACK, atan2(hubs[1].y - hubs[0].y, hubs[1].x - hubs[0].x))
	_rear_axle.transform = Transform3D(tilt, (hubs[0] + hubs[1]) * 0.5)
	for wheel in _wheels:
		if not wheel.is_front:
			wheel.mesh.basis = tilt * wheel.mesh.basis


func _gravity() -> float:
	return get_gravity().length()
