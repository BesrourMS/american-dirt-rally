@tool
class_name Playa
extends LandFeature
## The bed of a dry lake: dead level, at the height of the node.

## How soon beyond its shore the rest of the land takes over, as a share of the radii.
@export_range(0.05, 1.0, 0.05) var shore := 0.25


func shape(x: float, z: float, land: float) -> float:
	return lerpf(global_position.y, land, smoothstep(1.0, 1.0 + shore, spread(x, z)))
