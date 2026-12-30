class_name Drivetrain
extends RefCounted
## Takes the engine's pull to the wheels, and knows how fast each wheel really turns.
##
## A differential lets the two wheels of an axle turn at different speeds, but it can only
## send both the same pull. So when one wheel loses its grip, the other gets hardly more
## than that wheel can hold. Locking the differential makes both turn together, and each
## then pulls as hard as its own ground allows. 4WD ties the front axle to the rear in the
## same way.
##
## Nothing here is a bonus: the grip, the wheelspin and the way a locked truck pushes wide in
## corners all follow from wheel speeds. Speeds are measured at the tread, in m/s.

signal changed

const WHEEL_MASS := 18.0  ## How hard a wheel is to spin up, as kg at its tread.
const ENGINE_MASS := 110.0  ## The same for the engine and gearbox.
const PEAK_SLIP := 0.12  ## Slip, as a share of the speed, where a tyre pulls hardest.
const PASSES := 8

var four_wheel := false
var is_locked := false
var speed := 0.0  ## Average speed of the driven wheels.

var _rear_split := 0.0  ## Half the speed difference between the wheels of an axle, right minus left.
var _front_split := 0.0


func toggle_four_wheel(specs: VehicleSpecs) -> void:
	if specs.has_four_wheel_drive:
		four_wheel = not four_wheel
		changed.emit()


func toggle_lock(specs: VehicleSpecs) -> void:
	if specs.has_rear_lock:
		is_locked = not is_locked
		changed.emit()


## Back to 2WD without the lock.
func release() -> void:
	if four_wheel or is_locked:
		four_wheel = false
		is_locked = false
		changed.emit()


## Short name for displays: "2WD", "4WD" or "4WD + DIFF LOCK".
func mode_name() -> String:
	return ("4WD" if four_wheel else "2WD") + (" + DIFF LOCK" if is_locked else "")


func drives(wheel: TruckWheel) -> bool:
	return four_wheel or not wheel.is_front


## With the clutch pressed or the brakes on, the wheels simply follow the ground.
func roll(wheels: Array[TruckWheel]) -> void:
	_split_from_ground(wheels)
	for wheel in wheels:
		wheel.drive_force = 0.0
		wheel.tread_speed = wheel.ground_speed if wheel.on_ground else wheel.tread_speed


## Shares out `pull` (newtons) and sets `drive_force` and `tread_speed` of every wheel.
## `holding` is the most the engine can brake with, for when the pedal is up.
func drive(wheels: Array[TruckWheel], pull: float, holding: float, truck_mass: float, specs: VehicleSpecs, delta: float) -> void:
	var driven: Array[TruckWheel] = []
	for wheel in wheels:
		if drives(wheel):
			driven.append(wheel)
		else:
			wheel.drive_force = 0.0
			wheel.tread_speed = wheel.ground_speed if wheel.on_ground else move_toward(wheel.tread_speed, 0.0, 3.0 * delta)

	var spinning_mass := ENGINE_MASS + WHEEL_MASS * driven.size()
	# Part of the pull goes into spinning up the engine itself. The specs give what is left.
	speed += pull * (truck_mass + spinning_mass) / truck_mass / spinning_mass * delta
	var gained := 0.0  # Speed the truck picks up within this tick.
	var push := PackedFloat32Array()  # What each tyre has pushed so far, newton-seconds.
	push.resize(driven.size())
	var braked := 0.0
	var held := [0.0, 0.0]  # What each differential has held back: rear, front.

	for i in PASSES:
		# Each tyre pulls its wheel towards the speed of the ground, as far as its grip goes.
		for n in driven.size():
			var wheel := driven[n]
			var most := wheel.grip_force * delta
			if most <= 0.0:
				push[n] = 0.0
				continue
			var side := -1.0 if wheel.is_left else 1.0
			var split := _front_split if wheel.is_front else _rear_split
			var slip := speed + side * split - wheel.ground_speed - gained
			var softness := PEAK_SLIP * maxf(absf(wheel.ground_speed), 2.5) / most
			var axle_locked := _is_axle_locked(wheel.is_front, specs)
			var give := 1.0 / spinning_mass + 1.0 / truck_mass + (0.0 if axle_locked else 0.5 / WHEEL_MASS)
			var before := push[n]
			push[n] = clampf(before + (slip - softness * before) / (give + softness), -most, most)
			var step := push[n] - before
			speed -= step / spinning_mass
			gained += step / truck_mass
			if not axle_locked:
				if wheel.is_front:
					_front_split -= side * step * 0.5 / WHEEL_MASS
				else:
					_rear_split -= side * step * 0.5 / WHEEL_MASS
		# Engine braking works against the turning of the wheels, and never reverses it.
		var brake_step := clampf(braked + speed * spinning_mass, -holding * delta, holding * delta) - braked
		braked += brake_step
		speed -= brake_step / spinning_mass
		_hold_differential(0, driven, push, held, specs, delta)
		_hold_differential(1, driven, push, held, specs, delta)

	for n in driven.size():
		var wheel := driven[n]
		wheel.drive_force = push[n] / delta
		wheel.tread_speed = speed + (-1.0 if wheel.is_left else 1.0) * (_front_split if wheel.is_front else _rear_split)


func _is_axle_locked(is_front: bool, specs: VehicleSpecs) -> bool:
	return is_locked and (specs.has_front_lock if is_front else specs.has_rear_lock)


## A locked differential keeps both wheels at one speed. An ordinary one resists a little:
## the wheel with more grip can get `diff_bias` times the pull of the other.
func _hold_differential(axle: int, driven: Array[TruckWheel], push: PackedFloat32Array, held: Array, specs: VehicleSpecs, delta: float) -> void:
	var is_front := axle == 1
	if is_front and not four_wheel:
		_front_split = 0.0
		return
	if _is_axle_locked(is_front, specs):
		if is_front:
			_front_split = 0.0
		else:
			_rear_split = 0.0
		return
	var carried := 0.0
	for n in driven.size():
		if driven[n].is_front == is_front:
			carried += push[n]
	var bias := specs.front_diff_bias if is_front else specs.rear_diff_bias
	var most := absf(carried) * 0.5 * (bias - 1.0) / (bias + 1.0) + 25.0 * delta
	var split := _front_split if is_front else _rear_split
	var before: float = held[axle]
	held[axle] = clampf(before + split * WHEEL_MASS, -most, most)
	split -= (held[axle] - before) / WHEEL_MASS
	if is_front:
		_front_split = split
	else:
		_rear_split = split


func _split_from_ground(wheels: Array[TruckWheel]) -> void:
	var sums := [0.0, 0.0]
	var splits := [0.0, 0.0]
	for wheel in wheels:
		var axle := 1 if wheel.is_front else 0
		sums[axle] += wheel.ground_speed * 0.5
		splits[axle] += wheel.ground_speed * (-0.5 if wheel.is_left else 0.5)
	speed = (sums[0] + sums[1]) * 0.5 if four_wheel else sums[0]
	_rear_split = splits[0]
	_front_split = splits[1] if four_wheel else 0.0
