class_name PickupTruck
extends RigidBody3D
## Arcade pickup truck: a rigid body standing on four raycast wheels.
##
## Each physics tick every wheel pushes the body up (suspension) and along the
## ground (engine, brakes, cornering). TruckWheel finds the ground, and the Drivetrain shares
## the engine's pull between them. Cornering force peaks at a small slip angle and then fades, which is what lets the truck slide on dirt. Two assists keep the
## slides friendly: the front wheels steer into them, and the truck straightens
## up when the player lets go of the steering. All tuning lives in a VehicleSpecs resource.

## Emitted when the truck has been lying on its side or roof for a while.
signal overturned
## Emitted when the truck has been put somewhere else, so nothing takes it for a crash.
signal placed

## Who works the pedals: the player; nobody before the start, when the pedal only revs the
## engine; or the marshals after the finish, who bring the truck to a stop.
enum Pedals { DRIVER, HELD, STOPPING }

const DEFAULT_GROUND: Ground = preload("res://assets/ground/gravel.tres")
const OVERTURNED_SECONDS := 2.0
const STUCK_SECONDS := 2.5
const STOPPING_BRAKE := 0.9
const FREE_REVS := 0.68  ## Share of the redline the engine reaches without a load.
const STUCK_SPEED := 0.8  ## m/s. Crawling over rocks is a little faster.
const AXLE_MASS := 90.0  ## One wheel with its half of the axle, kg.

@export var specs: VehicleSpecs
@export var brake_lamp: StandardMaterial3D
@export var reverse_lamp: StandardMaterial3D

## Set by the main scene. Without one, the truck finds dry gravel everywhere.
var terrain: StageTerrain

## Who sits at the wheel: the player, until somebody else gets in.
var driver := TruckDriver.new()
var pedals := Pedals.DRIVER
var throttle := 0.0
var brake := 0.0
var handbrake := false
var steer_input := 0.0  ## -1 = right, +1 = left, smoothed for keyboards.
var steer_angle := 0.0
var grounded_wheels := 0
var is_stuck := false
var gear := 1  ## 1 and up are forward gears, -1 is reverse.
var engine_speed := 0.0  ## 0 = idle, 1 = redline in the current gear.
var engine := TruckEngine.new()
var drivetrain := Drivetrain.new()

var _wheels: Array[TruckWheel] = []
var _wheelbase := 0.0
var _spring := 0.0
var _compression_damper := 0.0
var _rebound_damper := 0.0
var _engine_load := 0.0  ## The throttle as the engine delivers it, after its lag.
var _shift_left := 0.0
var _free_revs := 0.0  ## The pedal while the clutch is held down.
var _rear_loose := 0.0  ## 1 while the handbrake holds the rear loose, fading to 0.

@onready var _rear_axle: Node3D = $RearAxle
@onready var _skid_marks: SkidMarks = $SkidMarks
@onready var _chassis_shape: CollisionShape3D = $ChassisShape
var _overturned_time := 0.0
var _stuck_time := 0.0


func _ready() -> void:
	for ray: RayCast3D in $Wheels.get_children():
		_wheels.append(TruckWheel.new(ray, self))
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
		_press_spring(wheel, delta)
	_drive_wheels(delta)
	for wheel in _wheels:
		_grip_ground(wheel, delta)
		if wheel.on_ground:
			grounded_wheels += 1
			front_grounded += 1 if wheel.is_front else 0
	if grounded_wheels >= 2:
		_limit_slide()
		if front_grounded == 0:
			_steady_take_off()
	elif grounded_wheels == 0:
		_level_in_air()
	_update_engine(delta)
	_pose_rear_axle()
	_show_effort()
	_watch_for_trouble(delta)


## Dust, flying dirt, spray, tyre marks and lamps.
func _show_effort() -> void:
	for wheel in _wheels:
		var effort := tyre_effort(wheel)
		wheel.dust.show_effort(wheel.contact, wheel.ground, effort.x, effort.y, effort.z, wheel.water)
		_skid_marks.mark(wheel, wheel.contact - wheel.normal * wheel.sink, wheel.normal, effort.w)
	_show_lamps()


func _show_lamps() -> void:
	brake_lamp.emission_energy_multiplier = 3.0 if brake > 0.0 or handbrake else 0.2
	reverse_lamp.emission_energy_multiplier = 1.8 if gear < 0 else 0.0


## What a tyre does to the ground, from 0 to 1 each: x = dust, y = flying lumps, z = spray, w = the
## mark it leaves.
func tyre_effort(wheel: TruckWheel) -> Vector4:
	if not wheel.on_ground:
		return Vector4.ZERO
	if wheel.water > 0.03:
		var churning := maxf(absf(wheel.ground_speed), absf(wheel.tread_speed))
		return Vector4(0.0, 0.0, clampf(churning / 9.0, 0.0, 1.0) * clampf(wheel.water / 0.2, 0.2, 1.0), 0.0)
	var speed := linear_velocity.length()
	# The rear tyres trail dust at speed; any tyre that slips throws up more.
	var rolling := 0.0 if wheel.is_front else clampf((speed - 4.0) / 22.0, 0.0, 1.0) * 0.8
	var dust := clampf(rolling + (wheel.scrub - 1.5) / 8.0, rolling, 1.0) * wheel.ground.dust
	# When slow, the cloud would pile up and hide the truck from the player.
	dust *= lerpf(0.25, 1.0, clampf((speed - 3.0) / 15.0, 0.0, 1.0)) * (0.5 if wheel.is_front else 1.0)
	var clods := clampf((wheel.scrub - 2.5) / 7.0, 0.0, 1.0)
	clods = maxf(clods, wheel.ground.splatter * clampf((speed - 2.0) / 9.0, 0.0, 0.8))
	var mark := clampf((wheel.scrub - 2.0) / 6.0, 0.0, 1.0)
	return Vector4(dust, clods, 0.0, maxf(mark, clampf(wheel.sink * 5.0, 0.0, 0.6)))


## For a truck that only plays back a TruckTake: shows its wheels, its axle and its lamps as its
## values say now.
func show_state() -> void:
	for wheel in _wheels:
		_update_wheel_mesh(wheel, 0.0)
	_pose_rear_axle()
	_show_lamps()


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
	for wheel in _wheels:
		wheel.lift_out()
	reset_physics_interpolation()
	placed.emit()


## For a truck that is only looked at, with its processing off: puts the wheels where they are
## when it stands on level ground at the height of its origin. `raised` lifts the body off them.
func pose_at_rest(steering := 0.0, raised := 0.0) -> void:
	steer_angle = steering
	for wheel in _wheels:
		wheel.hub_drop = clampf(wheel.ray.position.y + raised - specs.wheel_radius, 0.0, specs.suspension_length)
		_update_wheel_mesh(wheel, 0.0)
	_pose_rear_axle()


## The middle of the front bumper, on which crossing a line is judged.
func nose() -> Vector3:
	var box := _chassis_shape.shape as BoxShape3D
	return to_global(_chassis_shape.position + Vector3.FORWARD * box.size.z * 0.5)


## The four wheels, for sounds and effects.
func wheels() -> Array[TruckWheel]:
	return _wheels


func _read_controls(delta: float) -> void:
	driver.drive(self)
	var forward := driver.accelerator
	var backward := driver.brake
	# The brake key brakes while rolling forward, then reverses; and vice versa.
	var speed := forward_speed()
	_free_revs = 0.0
	if pedals == Pedals.HELD:
		_free_revs = forward
		forward = 0.0
		backward = 0.0
	elif pedals == Pedals.STOPPING:
		forward = STOPPING_BRAKE if speed < -1.0 else 0.0
		backward = STOPPING_BRAKE if speed > 1.0 else 0.0
	if speed > 1.0:
		throttle = forward
		brake = move_toward(brake, backward, delta / maxf(specs.brake_lag, delta))
	elif speed < -1.0:
		throttle = -backward
		brake = move_toward(brake, forward, delta / maxf(specs.brake_lag, delta))
	else:
		throttle = forward - backward
		brake = 0.0
	if not engine.is_running():
		if forward > 0.0 or _free_revs > 0.0:
			engine.start()  # Pressing the pedal is enough to get going again.
		throttle = 0.0
	handbrake = driver.handbrake and pedals == Pedals.DRIVER
	_rear_loose = 1.0 if handbrake else move_toward(_rear_loose, 0.0, delta / specs.handbrake_release)

	var target := driver.wheel
	var is_returning := absf(target) < absf(steer_input) or target * steer_input < 0.0
	var rate := lerpf(specs.steer_rate_slow, specs.steer_rate_fast, clampf(absf(speed) * 3.6 / specs.top_speed_kmh, 0.0, 1.0))
	steer_input = move_toward(steer_input, target, rate * (1.7 if is_returning else 1.0) * delta)


## Automatic gearbox. Each change up briefly cuts the drive, and the engine takes a
## moment to follow the pedal: together they give the truck its weight.
func _update_gearbox(delta: float) -> void:
	var speed_kmh_ahead := forward_speed() * 3.6
	var wheels_kmh := absf(drivetrain.speed) * 3.6
	_shift_left = maxf(_shift_left - delta, 0.0)
	if throttle < 0.0:
		gear = -1
	elif gear < 1:
		gear = 1
	elif _shift_left == 0.0:
		# The engine asks for the next gear, but not while the wheels just spin on the spot.
		var gear_end := specs.gear_speeds_kmh[gear - 1]
		if gear < specs.gear_speeds_kmh.size() and wheels_kmh > gear_end * 0.96 and speed_kmh_ahead > gear_end * 0.84:
			gear += 1
			_shift_left = specs.shift_time
		elif gear > 1 and speed_kmh_ahead < specs.gear_speeds_kmh[gear - 2] * 0.78:
			gear -= 1
	engine_speed = clampf(wheels_kmh / _gear_top_kmh(), 0.0, 1.0)
	var wanted := throttle if _shift_left == 0.0 else throttle * 0.2
	_engine_load = move_toward(_engine_load, wanted, delta / maxf(specs.throttle_lag, delta))
	if wanted * _engine_load < 0.0:
		_engine_load = 0.0


## Tells the engine how fast the wheels turn it and how much of its pull they can use.
func _update_engine(delta: float) -> void:
	var used := 0.0
	for wheel in _wheels:
		used += absf(wheel.drive_force)
	var wanted := maxf(absf(_engine_pull()), 1.0)
	var wheel_share := maxf(absf(drivetrain.speed) * 3.6 / _gear_top_kmh(), _free_revs * FREE_REVS)
	engine.update(delta, specs, maxf(absf(_engine_load), _free_revs), wheel_share, minf(used / wanted, 1.0))


func _gear_top_kmh() -> float:
	return specs.gear_speeds_kmh[gear - 1] if gear > 0 else specs.reverse_speed_kmh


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


## Suspension, and what the tyre finds underneath it.
func _press_spring(wheel: TruckWheel, delta: float) -> void:
	var up := global_basis.y
	var heading := -global_basis.z
	if wheel.is_front:
		heading = heading.rotated(up, steer_angle)
	var last_drop := wheel.hub_drop
	wheel.touch_ground(up, heading, specs.suspension_length)
	if not wheel.on_ground:
		wheel.lift_out()
		wheel.load_force = 0.0
		wheel.grip_force = 0.0
		wheel.squash_speed = 0.0
		wheel.is_bottomed = false
		wheel.hub_drop = move_toward(last_drop, specs.suspension_length, 1.5 * delta)
		return
	var normal := wheel.normal
	var velocity := _velocity_at(wheel.contact)
	wheel.ahead = heading.slide(normal).normalized()
	wheel.ground_speed = velocity.dot(wheel.ahead)
	wheel.ground = terrain.ground_at(wheel.contact) if terrain else DEFAULT_GROUND
	wheel.sink_in(terrain, mass * _gravity() / _wheels.size(), delta)

	# Suspension. Its speed is measured against the ground, not along the body: otherwise a
	# nose dipping under braking would look like the truck rising, and pull it down.
	var compression := specs.suspension_length - wheel.hub_drop
	var rising := velocity.dot(normal) / maxf(up.dot(normal), 0.5)
	var load_force := _spring * compression - (_rebound_damper if rising > 0.0 else _compression_damper) * rising
	var bump := compression - specs.suspension_length * 0.7
	_strike_edge(wheel, up, heading, -rising - wheel.squash_speed)
	wheel.squash_speed = -rising
	wheel.is_bottomed = bump > 0.0
	if bump > 0.0:
		# The rubber stop soaks up a hard landing and gives little of it back.
		load_force += _spring * bump * (6.0 if rising < 0.0 else 1.5)
	# The spring only works along the truck's up. Against a steep edge the ground has to push
	# harder to lift the wheel, and that is what stops a truck in front of a log.
	wheel.load_force = clampf(load_force / maxf(up.dot(normal), 0.3), 0.0, mass * 30.0)
	apply_force(normal * wheel.load_force, wheel.contact - global_position)
	var axle_grip := specs.front_grip if wheel.is_front else specs.rear_grip
	wheel.grip_force = wheel.load_force * axle_grip * wheel.grip()


## An edge throws the wheel upwards. The wheel and axle are heavy too, and the speed they gain
## comes out of the truck's: harmless at walking pace, a hard knock when fast.
func _strike_edge(wheel: TruckWheel, up: Vector3, heading: Vector3, kick: float) -> void:
	var way := heading * signf(wheel.ground_speed)
	var steepness := -wheel.normal.dot(way) / maxf(wheel.normal.dot(up), 0.3)
	if steepness < 0.3 or kick < 0.5:
		return
	var knock := minf(AXLE_MASS * kick * steepness, mass * minf(absf(wheel.ground_speed) * 0.5, 1.5))
	apply_impulse(-way * knock, wheel.contact + up * specs.wheel_radius - global_position)


func _drive_wheels(delta: float) -> void:
	if handbrake or brake > 0.0 and throttle == 0.0:
		drivetrain.roll(_wheels)
	else:
		var holding := mass if throttle == 0.0 else 0.0  # Engine braking: 1 m/s².
		drivetrain.drive(_wheels, _engine_pull(), holding, mass, specs, delta)


## Brakes, cornering and drag. Pushes the truck with whatever the tyre can hold.
func _grip_ground(wheel: TruckWheel, delta: float) -> void:
	var is_locked := handbrake and not wheel.is_front
	if is_locked:
		wheel.tread_speed = 0.0
	if not wheel.on_ground:
		wheel.scrub = 0.0
		wheel.wheelspin = 0.0
		_update_wheel_mesh(wheel, delta)
		return
	var up := global_basis.y
	var contact := wheel.contact
	var centre := to_global(center_of_mass)
	var ahead := wheel.ahead
	var side := ahead.cross(wheel.normal)
	var speed_ahead := wheel.ground_speed
	var speed_side := _velocity_at(contact).dot(side)
	var max_force := wheel.grip_force
	# The force that would stop the slide within this tick; never push past it.
	var full_stop := mass / _wheels.size() / delta * 0.5

	var force_ahead := 0.0
	if is_locked:
		force_ahead = -signf(speed_ahead) * minf(max_force * 0.55, absf(speed_ahead) * full_stop)
	else:
		var braking := brake * specs.braking * mass * (0.3 if wheel.is_front else 0.2)
		force_ahead = wheel.drive_force - signf(speed_ahead) * minf(braking, absf(speed_ahead) * full_stop)
		force_ahead = clampf(force_ahead, -max_force, max_force)
	var truck_share := mass / _wheels.size()
	var drag := speed_ahead * wheel.ground.drag * truck_share
	drag += signf(speed_ahead) * minf(wheel.resistance(truck_share), absf(speed_ahead) * full_stop)
	if drivetrain.four_wheel:
		drag += clampf(speed_ahead, -1.0, 1.0) * specs.four_wheel_drag * truck_share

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
	max_side += wheel.load_force * wheel.sink * 1.5  # A sunken wheel cannot slip sideways easily.
	var force_side := -signf(speed_side) * minf(max_side, absf(speed_side) * full_stop)

	# Push closer to the centre of mass than the real contact patch, so hard
	# cornering leans the body without tipping it over.
	var lift := (centre - contact).dot(up) * (1.0 - specs.body_roll)
	apply_force(ahead * (force_ahead - drag) + side * force_side, contact + up * lift - global_position)
	if _is_parked():
		# Static friction: the tyres carry the slope's pull, so the truck stays put.
		var uphill := Vector3.UP.slide(wheel.normal) / maxf(wheel.normal.y, 0.1)
		apply_force(uphill.limit_length(max_force / maxf(wheel.load_force, 1.0)) * wheel.load_force, contact - global_position)
	# Sideways slip, a locked or hard-braked wheel, and wheelspin all scrub the ground.
	wheel.wheelspin = maxf(absf(wheel.tread_speed - speed_ahead) - 0.6, 0.0) if wheel.drive_force != 0.0 else 0.0
	var dragging := absf(speed_ahead) * (0.6 if is_locked else brake * 0.3)
	wheel.scrub = absf(speed_side) + maxf(wheel.wheelspin, dragging)
	_update_wheel_mesh(wheel, delta)


func _velocity_at(point: Vector3) -> Vector3:
	return linear_velocity + angular_velocity.cross(point - to_global(center_of_mass))


## Nearly stopped with no pedal pressed.
func _is_parked() -> bool:
	return throttle == 0.0 and linear_velocity.length() < 1.0


## What the engine sends to the wheels through the current gear, in newtons.
func _engine_pull() -> float:
	var top_speed := (specs.top_speed_kmh if _engine_load > 0.0 else specs.reverse_speed_kmh) / 3.6
	var turning := maxf(drivetrain.speed * signf(_engine_load), 0.0)
	var pull := 1.0 - pow(minf(turning / top_speed, 1.0), 4.0)  # Strong mid-range, then a clear top speed.
	if gear > 0:
		# Each gear pulls best in the middle of its range.
		pull *= specs.gear_pull[gear - 1] * lerpf(0.86, 1.06, sin(engine_speed * PI))
	pull *= 1.0 - smoothstep(1.0, 1.06, turning * 3.6 / _gear_top_kmh())  # The rev limiter.
	return _engine_load * specs.acceleration * mass * pull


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
	_stuck_time = _stuck_time + delta if is_trying and linear_velocity.length() < STUCK_SPEED else 0.0
	is_stuck = _stuck_time > STUCK_SECONDS or is_tipped and is_slow


func _update_wheel_mesh(wheel: TruckWheel, delta: float) -> void:
	wheel.spin = fmod(wheel.spin + wheel.tread_speed / specs.wheel_radius * delta, TAU)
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
