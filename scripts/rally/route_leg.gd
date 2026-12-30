@tool
class_name RouteLeg
extends Resource
## One piece of a stage's route: a stretch of a road or of the trail. All distances are in
## metres along that road or trail.

## Name of the road or trail in the stage scene.
@export var path := "Road"
@export var from := 0.0
## On a closed road this can be more than its length: the leg then runs past the road's start
## and over the first part again. The same goes for checkpoints.
@export var to := 100.0
@export var checkpoints: PackedFloat32Array
