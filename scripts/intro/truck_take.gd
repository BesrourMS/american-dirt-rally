class_name TruckTake
extends Resource
## A drive on film: everything one truck did, 60 times a second, recorded from the physics of the
## game by tools/make_film_sets.gd. Played back it moves like the real thing, needs no physics and
## no ground to collide with, and is at the same place at the same moment every time, so that a
## wheel can hit a stone on the beat.

const RATE := 60  ## Frames per second.

## What is kept of the truck in every frame ...
enum {X, Y, Z, TURN_X, TURN_Y, TURN_Z, TURN_W, SPEED_X, SPEED_Y, SPEED_Z, STEERING, THROTTLE, BRAKE, HANDBRAKE, GEAR, RPM, EFFORT, TRUCK_SIZE}
## ... and of each of its wheels.
enum {DROP, SPIN, TREAD, ROLL, SCRUB, WHEELSPIN, SINK, WATER, ON_GROUND, GROUND, SPOT_X, SPOT_Y, SPOT_Z, UP_X, UP_Y, UP_Z, DUST, CLODS, SPLASH, MARK, WHEEL_SIZE}

const WHEELS := 4
const FRAME := TRUCK_SIZE + WHEELS * WHEEL_SIZE

@export var truck: PackedScene
## Every kind of ground it drives over, in the order in which the frames count them.
@export var grounds: Array[Ground]
## Mud on the bodywork, from 0 to 1.
@export_range(0.0, 1.0) var mud := 0.0
## More or less dust than the ground gives.
@export_range(0.0, 4.0, 0.1) var dust := 1.0
@export var frames := PackedFloat32Array()


func seconds() -> float:
	return maxf(count() - 1.0, 0.0) / RATE


func count() -> int:
	@warning_ignore("integer_division")  # It holds whole frames.
	return frames.size() / FRAME


# ------------------------------------------------------------------ recording

func record(actor: PickupTruck) -> void:
	var turn := actor.global_basis.orthonormalized().get_rotation_quaternion()
	var spot := actor.global_position
	var speed := actor.linear_velocity
	frames.append_array([spot.x, spot.y, spot.z, turn.x, turn.y, turn.z, turn.w, speed.x, speed.y, speed.z,
			actor.steer_angle, actor.throttle, actor.brake, float(actor.handbrake), actor.gear, actor.engine.rpm, actor.engine.effort])
	for wheel in actor.wheels():
		if wheel.ground and not wheel.ground in grounds:
			grounds.append(wheel.ground)
		var effort := actor.tyre_effort(wheel)
		frames.append_array([wheel.hub_drop, wheel.spin, wheel.tread_speed, wheel.ground_speed, wheel.scrub, wheel.wheelspin,
				wheel.sink, wheel.water, float(wheel.on_ground), maxi(grounds.find(wheel.ground), 0),
				wheel.contact.x, wheel.contact.y, wheel.contact.z, wheel.normal.x, wheel.normal.y, wheel.normal.z,
				effort.x, effort.y, effort.z, effort.w])


# ------------------------------------------------------------------- playing

## Puts a truck where it was at a moment, with everything about it that can be seen or heard.
func perform(actor: PickupTruck, time: float) -> void:
	var at := clampf(time, 0.0, seconds()) * RATE
	var here := mini(int(at), count() - 1) * FRAME
	var next := mini(int(at) + 1, count() - 1) * FRAME
	var share := at - int(at)
	actor.global_transform = place(time)
	actor.linear_velocity = _vector(here + SPEED_X).lerp(_vector(next + SPEED_X), share)
	actor.steer_angle = lerpf(frames[here + STEERING], frames[next + STEERING], share)
	actor.throttle = frames[here + THROTTLE]
	actor.brake = frames[here + BRAKE]
	actor.handbrake = frames[here + HANDBRAKE] > 0.5
	actor.gear = int(frames[here + GEAR])
	actor.engine.rpm = lerpf(frames[here + RPM], frames[next + RPM], share)
	actor.engine.effort = lerpf(frames[here + EFFORT], frames[next + EFFORT], share)
	for i in WHEELS:
		var wheel := actor.wheels()[i]
		var a := here + TRUCK_SIZE + i * WHEEL_SIZE
		var b := next + TRUCK_SIZE + i * WHEEL_SIZE
		wheel.hub_drop = lerpf(frames[a + DROP], frames[b + DROP], share)
		wheel.spin = lerp_angle(frames[a + SPIN], frames[b + SPIN], share)
		wheel.tread_speed = frames[a + TREAD]
		wheel.ground_speed = frames[a + ROLL]
		wheel.scrub = frames[a + SCRUB]
		wheel.wheelspin = frames[a + WHEELSPIN]
		wheel.sink = frames[a + SINK]
		wheel.water = frames[a + WATER]
		wheel.on_ground = frames[a + ON_GROUND] > 0.5
		wheel.ground = grounds[int(frames[a + GROUND])] if grounds else null
		wheel.contact = _vector(a + SPOT_X).lerp(_vector(b + SPOT_X), share)
		wheel.normal = _vector(a + UP_X)
	actor.show_state()


func place(time: float) -> Transform3D:
	var at := clampf(time, 0.0, seconds()) * RATE
	var here := mini(int(at), count() - 1) * FRAME
	var next := mini(int(at) + 1, count() - 1) * FRAME
	var turn := _turn(here).slerp(_turn(next), at - int(at))
	return Transform3D(Basis(turn), _vector(here).lerp(_vector(next), at - int(at)))


## Where a camera that rides along finds the truck: level, looking the way it travels, and without
## the bumps. `calm` = over how many seconds they are evened out, half of them before and half after.
func path_place(time: float, calm: float) -> Transform3D:
	const SAMPLES := 9
	var middle := Vector3.ZERO
	var way := Vector3.ZERO
	for i in SAMPLES:
		var at := time + calm * (float(i) / (SAMPLES - 1) - 0.5)
		middle += place_beyond(at) / SAMPLES
		way += _vector(clampi(roundi(at * RATE), 0, count() - 1) * FRAME + SPEED_X)
	way.y = 0.0
	if way.length() < 0.5 * SAMPLES:  # It hardly moves: the way its nose points.
		way = -place(time).basis.z * Vector3(1.0, 0.0, 1.0)
	return Transform3D(Basis.looking_at(way), middle)


## Its place, or where it would be if it had gone on like that before the first and after the last frame.
func place_beyond(time: float) -> Vector3:
	var over := time - clampf(time, 0.0, seconds())
	return place(time).origin + _vector((0 if over < 0.0 else count() - 1) * FRAME + SPEED_X) * over


## One value of a wheel in a frame, for the dust and the marks.
func of_wheel(frame: int, wheel: int, what: int) -> float:
	return frames[frame * FRAME + TRUCK_SIZE + wheel * WHEEL_SIZE + what]


func spot_of_wheel(frame: int, wheel: int, what := SPOT_X) -> Vector3:
	return _vector(frame * FRAME + TRUCK_SIZE + wheel * WHEEL_SIZE + what)


func speed_at(frame: int) -> Vector3:
	return _vector(frame * FRAME + SPEED_X)


func _vector(i: int) -> Vector3:
	return Vector3(frames[i], frames[i + 1], frames[i + 2])


func _turn(frame_start: int) -> Quaternion:
	var i := frame_start + TURN_X
	return Quaternion(frames[i], frames[i + 1], frames[i + 2], frames[i + 3]).normalized()
