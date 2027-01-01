class_name RegionChallenge
extends Resource
## The special challenge of a region: to drive its stage before the time runs out. Every truck
## has a time limit of its own. Winning the challenge opens the next region.
##
## What wins is the time of a finished run. It makes no difference whether the run was started as
## the special challenge, where the clock stops the truck at the limit, or as a plain stage.

@export var stage: StageInfo
## One entry per truck. A truck without one cannot take the challenge on.
@export var limits: Array[TruckLimit]


## The time a truck gets, in seconds, or 0 if it has no limit here.
func limit_for(truck: VehicleSpecs) -> float:
	for limit in limits:
		if limit.truck == truck:
			return limit.seconds
	return 0.0


## The same for a result, which only knows the name of its truck.
func limit_of(result: StageResult) -> float:
	for limit in limits:
		if limit.truck.display_name == result.truck:
			return limit.seconds
	return 0.0


## Whether a finished run on the stage of this challenge, penalties included, was fast enough.
func is_won_by(result: StageResult) -> bool:
	return not result.is_time_up and result.total() < limit_of(result)
