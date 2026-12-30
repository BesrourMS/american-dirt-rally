@tool
class_name RouteClosure
extends Resource
## Barriers across a road or trail that does not belong to the route, for as long as a driver
## could take it by mistake.

## Name of the road or trail in the stage scene.
@export var path := "Road"
## Where the barriers stand, in metres along that road or trail.
@export var offset := 0.0
## Part of the stage during which they stand, in metres driven since the start.
@export var closed_from := 0.0
@export var closed_until := 1000.0
