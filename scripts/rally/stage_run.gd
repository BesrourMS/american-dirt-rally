class_name StageRun
extends RefCounted
## The rules of a timed run: the clock, the checkpoints, the penalties and the finish.
##
## RallyDirector tells it every physics tick where the truck is. It knows nothing about
## displays or sounds, only the route.

signal checkpoint_passed(index: int)
signal checkpoint_missed(index: int)
signal finished
## The time limit of a special challenge was reached first.
signal time_ran_out

const MISSED_AFTER := 12.0  ## Metres past a checkpoint where it counts as missed.
const POST_MARGIN := 1.0  ## A wheel outside the posts is still through, metres.
const FINISH_MARGIN := 6.0
const LOST_AT := 25.0  ## Metres beside the route where the truck has left it.
const WRONG_WAY_TIME := 1.2

var result := StageResult.new()
var next_gate := 0  ## Index in StageRoute.gates.
var missed_gates: Array[int] = []
var progress := 0.0  ## Metres of the route behind the truck.
var is_finished := false
var is_lost := false  ## Too far from the route: only a reset leads back.
var is_wrong_way := false

var _route: StageRoute
var _last_nose := Vector3.ZERO
var _wrong_time := 0.0


## `time_limit` is for a special challenge: 0 = as long as it takes.
func _init(route: StageRoute, truck_name: String, nose: Vector3, time_limit := 0.0) -> void:
	_route = route
	result.truck = truck_name
	result.time_limit = time_limit
	_last_nose = nose


func metres_to_checkpoint() -> float:
	return maxf(_route.gates[next_gate].distance - progress, 0.0)


## `nose` is the front of the truck: what crosses a line first.
func advance(nose: Vector3, velocity: Vector3, delta: float) -> void:
	if is_finished:
		return
	result.driving_time += delta
	var gate := _route.gates[next_gate]
	var from := _last_nose * gate.place
	var to := nose * gate.place
	_last_nose = nose
	var spot := _route.locate(nose, progress)
	is_lost = spot.y > LOST_AT
	if not is_lost:
		progress = spot.x
	_watch_direction(velocity, delta)

	# The nose crossed the line if it was before it (behind = +Z) and is now past it.
	var margin := FINISH_MARGIN if gate.is_finish else POST_MARGIN
	if from.z > 0.0 and to.z <= 0.0 and absf(progress - gate.distance) < LOST_AT:
		var share := from.z / (from.z - to.z)
		if absf(lerpf(from.x, to.x, share)) <= gate.half_width + margin:
			result.driving_time -= delta * (1.0 - share)  # The moment it touched the line.
			_pass_gate(false)
			if not is_finished:
				result.driving_time += delta * (1.0 - share)
				_watch_limit()
			return
	if progress > gate.distance + MISSED_AFTER:
		_pass_gate(true)
	if not is_finished:
		_watch_limit()


## Adds the penalty for a reset. Call it before the truck is moved.
func add_reset() -> void:
	result.resets += 1


## Tells the run that the truck was put down somewhere else, so it did not drive there.
func relocate(nose: Vector3) -> void:
	_last_nose = nose
	progress = minf(_route.locate(nose, progress).x, progress)
	is_lost = false
	is_wrong_way = false
	_wrong_time = 0.0


func _pass_gate(is_missed: bool) -> void:
	var index := next_gate
	if is_missed:
		result.missed += 1
		missed_gates.append(index)
	if _route.gates[index].is_finish:
		if _watch_limit():
			return  # Too late, or driven past beside the arch, and the penalty was too much.
		is_finished = true
		is_wrong_way = false
	else:
		next_gate += 1
		result.splits.append(result.total())
	if is_missed:
		checkpoint_missed.emit(index)
	else:
		checkpoint_passed.emit(index)
	if is_finished:
		finished.emit()


## Ends a challenge whose time is used up. The time has to be more than zero at the finish line.
func _watch_limit() -> bool:
	if result.time_limit <= 0.0 or result.total() < result.time_limit:
		return false
	is_finished = true
	is_lost = false
	is_wrong_way = false
	result.is_time_up = true
	result.metres_left = maxi(ceili(_route.length() - progress), 0)
	time_ran_out.emit()
	return true


func _watch_direction(velocity: Vector3, delta: float) -> void:
	var speed := velocity.length()
	var is_against := speed > 4.0 and velocity.dot(_route.direction(progress)) < -0.5 * speed
	_wrong_time = _wrong_time + delta if is_against else 0.0
	is_wrong_way = _wrong_time > WRONG_WAY_TIME
