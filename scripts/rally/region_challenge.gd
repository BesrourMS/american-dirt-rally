class_name RegionChallenge
extends Resource
## The special challenge of a region: to drive its stage before the time runs out. Every truck
## has a time limit of its own. Winning the challenge opens the next region.

@export var stage: StageInfo
## One entry per truck. A truck without one cannot take the challenge on.
@export var limits: Array[TruckLimit]


## The time a truck gets, in seconds, or 0 if it has no limit here.
func limit_for(truck: VehicleSpecs) -> float:
	for limit in limits:
		if limit.truck == truck:
			return limit.seconds
	return 0.0
