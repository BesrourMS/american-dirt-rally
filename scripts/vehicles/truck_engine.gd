class_name TruckEngine
extends RefCounted
## The engine's revs, how hard it works, and whether it is running.
##
## PickupTruck updates it every physics tick. It does not push the truck itself: it follows
## the wheels, the pedal and the gearbox, so sounds and displays can follow the engine.

signal started
signal stopped

const START_SECONDS := 1.05  ## Length of the starter motor sound.
const CRANKING_RPM := 230.0

var rpm := 0.0
var effort := 0.0  ## How hard it pulls: 0 = coasting, 1 = flat out under load.
var is_on := true  ## The ignition. The engine fires after the starter has turned it over.

var _cranking := 0.0


func is_running() -> bool:
	return is_on and _cranking <= 0.0


func start() -> void:
	if not is_on or rpm == 0.0:
		is_on = true
		_cranking = START_SECONDS
		started.emit()


func stop() -> void:
	if is_on:
		is_on = false
		_cranking = 0.0
		stopped.emit()


## `wheel_share` is the driven wheels' speed as a share of what the current gear can reach.
## `loading` is how much of the engine's pull the tyres can use: 0 in the air, less than 1 while
## the wheels spin.
func update(delta: float, specs: VehicleSpecs, throttle: float, wheel_share: float, loading: float) -> void:
	if not is_running():
		_cranking = maxf(_cranking - delta, 0.0)
		effort = 0.0
		if is_running():
			rpm = specs.idle_rpm * 2.1  # It catches with a flare, then settles.
		else:
			rpm = move_toward(rpm, CRANKING_RPM if is_on else 0.0, 1400.0 * delta)
		return
	# Up to walking pace the clutch slips, and the revs follow the pedal.
	var slipping := lerpf(specs.idle_rpm, specs.launch_rpm, throttle)
	var goal := minf(maxf(wheel_share * specs.redline_rpm, slipping), specs.redline_rpm)
	var seconds := 0.05 if goal > slipping else 0.16  # Time to cover most of the way there.
	rpm = lerpf(rpm, goal, 1.0 - exp(-delta / seconds))
	effort = lerpf(effort, throttle * lerpf(0.35, 1.0, loading), 1.0 - exp(-delta / 0.05))
