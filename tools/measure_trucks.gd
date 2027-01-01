extends SceneTree
## Drives every truck of the game over a test ground and writes what comes out into its specs:
## power, 0 to 60 mph, cornering, turning circle and the steepest climb. The garage shows these.
##
##     godot --headless --fixed-fps 120 --path . -s tools/measure_trucks.gd [-- --check]
##
## Run it after changing the weight or the specs of a truck. With --check it changes nothing and
## only says which numbers are no longer true.

const MAIN := "res://scenes/main/Main.tscn"
const SIXTY := 96.56  ## km/h.
const HORSEPOWER := 745.7  ## Watts.


## Presses the pedals and turns the wheel as this script says.
class TestDriver:
	extends TruckDriver
	var pedal := 0.0
	var turn := 0.0

	func drive(_truck: PickupTruck) -> void:
		accelerator = pedal
		brake = 0.0
		wheel = turn
		handbrake = false


var _truck: PickupTruck
var _driver: TestDriver
var _ground: StaticBody3D
var _step := 1.0 / 120.0


func _initialize() -> void:
	_run()


func _run() -> void:
	await process_frame
	_step = 1.0 / Engine.physics_ticks_per_second
	_ground = StaticBody3D.new()
	var plane := CollisionShape3D.new()
	plane.shape = WorldBoundaryShape3D.new()
	_ground.add_child(plane)
	root.add_child(_ground)
	var is_check := "--check" in OS.get_cmdline_user_args()
	var wrong := 0
	for scene in _trucks():
		var found := await _measure(scene)
		var specs := _truck.specs
		print(specs.display_name)
		for name: String in found:
			var is_unchanged := is_equal_approx(float(specs.get(name)), float(found[name]))
			wrong += 0 if is_unchanged else 1
			print("    %-16s %8s%s" % [name, found[name], "" if is_unchanged else "   was %s" % specs.get(name)])
		if not is_check:
			_write(specs.resource_path, found)
		_truck.free()
	print("%d numbers %s" % [wrong, "are out of date" if is_check else "changed"])
	quit(1 if is_check and wrong else 0)


## The trucks of the game, read from the main scene without starting it.
func _trucks() -> Array:
	var state := (load(MAIN) as PackedScene).get_state()
	for i in state.get_node_property_count(0):
		if state.get_node_property_name(0, i) == &"trucks":
			return state.get_node_property_value(0, i)
	return []


func _measure(scene: PackedScene) -> Dictionary:
	_truck = scene.instantiate()
	_driver = TestDriver.new()
	_truck.driver = _driver
	root.add_child(_truck)
	_truck.engine.start()
	var found := {}
	found.merge(await _sprint())
	found.merge(await _corner())
	found["steepest_climb"] = await _climb()
	return found


func _settle(tilt := 0.0) -> void:
	_driver.pedal = 0.0
	_driver.turn = 0.0
	_ground.transform = Transform3D(Basis(Vector3.RIGHT, deg_to_rad(tilt)), Vector3.ZERO)
	_truck.place_at(Transform3D(_ground.basis, _ground.basis.y * 0.1))
	await _wait(1.0)


func _wait(seconds: float) -> void:
	for i in roundi(seconds / _step):
		await physics_frame


## Pedal down from a standstill. Power is force times speed, taken at the wheels.
func _sprint() -> Dictionary:
	await _settle()
	_driver.pedal = 1.0
	var time := 0.0
	var power := 0.0
	var smooth := 0.0
	while _truck.speed_kmh() < SIXTY and time < 30.0:
		await physics_frame
		time += _step
		var force := 0.0
		for wheel in _truck.wheels():
			force += wheel.drive_force
		smooth = lerpf(smooth, force * _truck.forward_speed(), 0.05)
		power = maxf(power, smooth)
	return { "engine_power": roundi(power / HORSEPOWER), "zero_to_sixty": snappedf(time, 0.1) }


func _corner() -> Dictionary:
	var grip := 0.0
	for pace: float in [45.0, 55.0]:  # km/h.
		await _settle()
		_truck.linear_velocity = Vector3.FORWARD * pace / 3.6
		_driver.turn = 1.0
		var sum := 0.0
		for i in 360:
			_driver.pedal = clampf((pace - _truck.speed_kmh()) * 0.3, 0.0, 1.0)
			await physics_frame
			if i >= 180:
				sum += _truck.angular_velocity.y * _truck.linear_velocity.length() / 9.8 / 180.0
		grip = maxf(grip, sum)
	await _settle()
	_driver.turn = 1.0
	var circle := 0.0
	for i in 480:
		_driver.pedal = clampf((7.0 - _truck.speed_kmh()) * 0.2, 0.0, 0.4)
		await physics_frame
		if i >= 360:
			circle += _truck.linear_velocity.length() / maxf(_truck.angular_velocity.y, 0.01) * 2.0 / 120.0
	return { "cornering": snappedf(grip, 0.01), "turning_circle": snappedf(circle, 0.1) }


## The steepest slope on which it still gets going.
func _climb() -> int:
	if _truck.specs.has_four_wheel_drive:
		_truck.drivetrain.toggle_four_wheel(_truck.specs)
	if _truck.specs.has_rear_lock:
		_truck.drivetrain.toggle_lock(_truck.specs)
	var low := 5
	var high := 60
	while high - low > 1:
		@warning_ignore("integer_division")  # Whole degrees.
		var tilt := (low + high) / 2
		await _settle(tilt)
		_driver.pedal = 1.0
		var from := _truck.global_position
		await _wait(4.0)
		var climbed := (_truck.global_position - from).dot(-_ground.basis.z)
		if climbed > 3.0:
			low = tilt
		else:
			high = tilt
	_truck.drivetrain.release()
	return low


## Changes only these lines of the file, and puts new ones behind the name.
func _write(path: String, found: Dictionary) -> void:
	var text := FileAccess.get_file_as_string(path)
	for name: String in found:
		var line := "%s = %s" % [name, found[name]]
		var old := RegEx.create_from_string("(?m)^%s = .*$" % name)
		if old.search(text):
			text = old.sub(text, line)
		else:
			text = RegEx.create_from_string("(?m)^display_name = .*$").sub(text, "$0\n" + line)
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(text)
