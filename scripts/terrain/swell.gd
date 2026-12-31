@tool
class_name Swell
extends LandFeature
## A shallow hollow or a low island in flat country: the land bends to the height of the node in its
## middle. Its outline is uneven, as nothing in a swamp is round.

## The share of the way from the middle to the edge that is level.
@export_range(0.0, 0.95, 0.05) var level_share := 0.4
## How far the outline strays from the ellipse, as a share of the radii.
@export_range(0.0, 0.6, 0.02) var unevenness := 0.24

var _outline := FastNoiseLite.new()


func settle() -> void:
	super()
	_outline.seed = int(position.x * 3.0 + position.z * 7.0)
	_outline.frequency = 0.021


func shape(x: float, z: float, land: float) -> float:
	var out := spread(x, z)
	if out > 1.0 + unevenness:
		return land
	out += _outline.get_noise_2d(x, z) * unevenness
	return lerpf(global_position.y, land, smoothstep(level_share, 1.0, out))
