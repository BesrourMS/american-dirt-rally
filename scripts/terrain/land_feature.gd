@tool
class_name LandFeature
extends Node3D
## Something that changes the land within an ellipse around the node: see Playa and Badlands. It
## works on the open land; roads, trails and bluffs are laid over it afterwards.

## Half the length along the node's own X axis, and along its Z axis.
@export var radii := Vector2(150.0, 120.0)

var _to_local: Transform3D


## Prepares the questions below. Call it before `shape`.
func settle() -> void:
	_to_local = global_transform.affine_inverse()


## The height of the land there, given what it would be without this.
func shape(_x: float, _z: float, land: float) -> float:
	return land


## 0 in the middle, 1 on the ellipse, more outside.
func spread(x: float, z: float) -> float:
	var local := _to_local * Vector3(x, global_position.y, z)
	return Vector2(local.x / radii.x, local.z / radii.y).length()
