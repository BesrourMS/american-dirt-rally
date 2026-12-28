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

## Set by the main scene: takes a world position, returns a Surface.Type.
var surface_lookup: Callable

var throttle := 0.0
var brake := 0.0
var handbrake := false
var steer_input := 0.0  ## -1 = right, +1 = left, smoothed for keyboards.
var steer_angle := 0.0
var grounded_wheels := 0
var is_stuck := false

var _wheels: Array[Wheel] = []
var _spring := 0.0
var _damper := 0.0
var _overturned_time := 0.0
var _stuck_time := 0.0


class Wheel:
	var ray: RayCast3D
	var mesh: Node3D
	var is_front := false
	var is_left := false
	var spin := 0.0
	var hub_drop := 0.0


func _ready() -> void:
	for ray: RayCast3D in $Wheels.get_children():
		var wheel := Wheel.new()
		wheel.ray = ray
		wheel.mesh = ray.get_child(0)
		wheel.is_front = ray.position.z < 0.0
		wheel.is_left = ray.position.x < 0.0
		wheel.hub_drop = specs.suspension_length
		ray.target_position = Vector3.DOWN * (specs.suspension_length + specs.wheel_radius)
		ray.add_exception(self)
		_wheels.append(wheel)
	var wheel_mass := mass / _wheels.size()
	var angular_frequency := TAU * specs.suspension_frequency
	_spring = wheel_mass * angular_frequency * angular_frequency
	_damper = 2.0 * specs.suspension_damping * wheel_mass * angular_frequency


func _physics_process(delta: float) -> void:
	_read_controls(delta)
	_update_steering()
	grounded_wheels = 0
	for wheel in _wheels:
		_simulate_wheel(wheel, delta)
	if grounded_wheels >= 2:
		_limit_slide()
	elif grounded_wheels == 0:
		_level_in_air()
	_watch_for_trouble(delta)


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
		brake = backward
	elif speed < -1.0:
		throttle = -backward
		brake = forward
	else:
		throttle = forward - backward
		brake = 0.0
	handbrake = Input.is_action_pressed("handbrake")

	var target := Input.get_axis("steer_right", "steer_left")
	var is_returning := absf(target) < absf(steer_input) or target * steer_input < 0.0
	steer_input = move_toward(steer_input, target, (7.0 if is_returning else 4.0) * delta)


func _update_steering() -> void:
	var speed := absf(forward_speed())
	var peak_slip := deg_to_rad(specs.peak_slip_degrees)
	# Steer just enough to reach the tyres' best grip: full lock when slow, a few
	# degrees when fast.
	var tightest_turn := atan(3.3 * _gravity() * specs.front_grip / maxf(speed * speed, 1.0))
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
	if not ray.is_colliding():
		wheel.hub_drop = move_toward(wheel.hub_drop, specs.suspension_length, 1.5 * delta)
		_update_wheel_mesh(wheel, forward_speed(), delta)
		return

	grounded_wheels += 1
	var up := global_basis.y
	var normal := ray.get_collision_normal()
	var contact := ray.get_collision_point()
	var centre := to_global(center_of_mass)
	var velocity := linear_velocity + angular_velocity.cross(contact - centre)

	# Suspension.
	wheel.hub_drop = ray.global_position.distance_to(contact) - specs.wheel_radius
	var compression := specs.suspension_length - wheel.hub_drop
	var load_force := _spring * compression - _damper * velocity.dot(up)
	var bump := compression - specs.suspension_length * 0.7
	if bump > 0.0:
		load_force += _spring * 5.0 * bump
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
			braking = mass * 0.25  # Engine braking; also holds the truck on slopes.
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
	if is_locked:
		max_side *= specs.handbrake_grip
	var force_side := -signf(speed_side) * minf(max_side, absf(speed_side) * full_stop)

	# Push closer to the centre of mass than the real contact patch, so hard
	# cornering leans the body without tipping it over.
	var lift := (centre - contact).dot(up) * (1.0 - specs.body_roll)
	apply_force(ahead * (force_ahead - drag) + side * force_side, contact + up * lift - global_position)
	_update_wheel_mesh(wheel, 0.0 if is_locked else speed_ahead, delta)


func _engine_force(speed_ahead: float, is_front: bool) -> float:
	var share := specs.front_drive_share if is_front else 1.0 - specs.front_drive_share
	var top_speed := (specs.top_speed_kmh if throttle > 0.0 else specs.reverse_speed_kmh) / 3.6
	var progress := clampf(speed_ahead * signf(throttle) / top_speed, 0.0, 1.0)
	var pull := 1.0 - pow(progress, 4.0)  # Strong mid-range, then a clear top speed.
	return throttle * specs.acceleration * mass * pull * share * 0.5


## Steering into a slide holds it, up to the specs' limit. Letting go of the
## steering, or counter-steering, pulls the truck straight again.
func _limit_slide() -> void:
	if forward_speed() < 4.0 and linear_velocity.length() < 8.0:
		return
	var up := global_basis.y
	var slide := slide_angle()
	var holding := clampf(steer_input * signf(slide), 0.0, 1.0)
	var limit := deg_to_rad(specs.max_slide_degrees) * lerpf(0.1, 1.0, holding)
	if handbrake:
		limit = maxf(limit, deg_to_rad(specs.max_slide_degrees * 1.5))
	var excess := signf(slide) * maxf(absf(slide) - limit, 0.0)
	var turn_rate := angular_velocity.dot(up)
	var correction := -excess * specs.slide_recovery - turn_rate * (0.5 if excess == 0.0 else 2.0)
	apply_torque(up * correction * mass * 2.4)


## In the air, gently bring the wheels back under the truck for the landing.
func _level_in_air() -> void:
	var tilt := global_basis.y.cross(Vector3.UP)
	apply_torque((tilt * 5.0 - angular_velocity * 1.6) * mass * 1.5)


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


func _gravity() -> float:
	return get_gravity().length()
