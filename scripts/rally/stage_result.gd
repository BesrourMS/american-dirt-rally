class_name StageResult
extends RefCounted
## The outcome of one timed run. Times are in seconds.

const MISSED_PENALTY := 10.0
const RESET_PENALTY := 5.0

var truck := ""
var driving_time := 0.0
var missed := 0  ## Checkpoints driven past.
var resets := 0
var splits := PackedFloat32Array()  ## Total time, penalties included, at each checkpoint.

var time_limit := 0.0  ## Of a special challenge, or 0 for a run without one.
var is_time_up := false  ## The limit was reached before the finish: the challenge is lost.
var metres_left := 0  ## How far the finish still was then.


func penalty() -> float:
	return missed * MISSED_PENALTY + resets * RESET_PENALTY


func total() -> float:
	return driving_time + penalty()


## What is left of the time limit, penalties taken off.
func time_left() -> float:
	return maxf(time_limit - total(), 0.0)


## "3:07.45".
static func clock(seconds: float) -> String:
	var shown := _hundredths(seconds)
	@warning_ignore("integer_division")  # Full minutes, and the full seconds that are left.
	return "%d:%02d.%02d" % [shown / 6000, shown / 100 % 60, shown % 100]


## How much longer `time` is than `other`: "+0.45" or "-1:02.30". It is the difference of the
## times as `clock` shows them, so the sums on the results screen add up.
static func difference(time: float, other: float) -> String:
	var between := _hundredths(time) - _hundredths(other)
	var sign_ := "-" if between < 0 else "+"
	between = absi(between)
	if between >= 6000:
		@warning_ignore("integer_division")  # As in `clock`.
		return "%s%d:%02d.%02d" % [sign_, between / 6000, between / 100 % 60, between % 100]
	@warning_ignore("integer_division")
	return "%s%d.%02d" % [sign_, between / 100, between % 100]


## A stopwatch never rounds up.
static func _hundredths(seconds: float) -> int:
	return int(seconds * 100.0 + 0.0001)
