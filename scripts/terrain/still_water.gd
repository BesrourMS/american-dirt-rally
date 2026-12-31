@tool
class_name StillWater
extends Node3D
## Water that stands at the height of the node: a Pond in its hollow, or Floodwater over low land.

## What tyres find at the bottom, away from roads and trails.
@export var bed: Ground
@export var material: Material


## Remembers where the water is. Call it before asking anything.
func settle() -> void:
	pass


## The height of the land there, given what it would be without the water.
func shore(_x: float, _z: float, land: float) -> float:
	return land


## Depth of the water over a point of the ground, in metres. 0 where it is dry.
func depth_at(_point: Vector3) -> float:
	return 0.0


## Metres past the waterline, roughly: negative in the water. The shore is bare earth up to 0.
func shore_distance(_x: float, _z: float) -> float:
	return StageTerrain.CORRIDOR


func build_surface(_terrain: StageTerrain) -> MeshInstance3D:
	return null
