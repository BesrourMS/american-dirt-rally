@tool
class_name DryWash
extends Path3D
## A river that only runs after a cloudburst: a wide, level bed of sand between steep banks. The
## curve is the middle of its bed. Trails run along it or across it.

## Half the width of the bed, in metres, from its start to its end.
@export var half_width := Vector2(9.0, 11.0)
## The banks rise this high almost at once; behind them the rest of the land takes over.
@export var bank := 1.6
@export var ground: Ground

const REACH := 26.0  ## Metres beyond the bed in which the land comes down to it.

var _plan: Curve3D
var _heights := PackedFloat32Array()
var _box := Rect2()
var _bars := FastNoiseLite.new()


## Prepares the questions below. Call it before `distance`.
func settle() -> void:
	_plan = Curve3D.new()
	_plan.bake_interval = 2.0
	_heights.clear()
	var steps := int(curve.get_baked_length() / 2.0)
	for i in steps + 1:
		var spot := to_global(curve.sample_baked(i * curve.get_baked_length() / steps))
		_plan.add_point(Vector3(spot.x, 0.0, spot.z))
		_heights.append(spot.y)
		_box = _box.expand(Vector2(spot.x, spot.z)) if i > 0 else Rect2(spot.x, spot.z, 0.0, 0.0)
	_box = _box.grow(maxf(half_width.x, half_width.y) + REACH)
	_bars.frequency = 0.09


## Metres past the edge of the bed: negative in it. INF far away.
func distance(x: float, z: float) -> float:
	if not _box.has_point(Vector2(x, z)):
		return INF
	var offset := _plan.get_closest_offset(Vector3(x, 0.0, z))
	var wide := lerpf(half_width.x, half_width.y, offset / _plan.get_baked_length())
	return _plan.sample_baked(offset).distance_to(Vector3(x, 0.0, z)) - wide * (1.0 + 0.22 * _bars.get_noise_2d(x * 0.4, z * 0.4))


## The height of the land there, given what it would be without the wash and `distance`.
func shape(x: float, z: float, land: float, edge: float) -> float:
	if edge > REACH:
		return land
	var share := _plan.get_closest_offset(Vector3(x, 0.0, z)) / _plan.get_baked_length() * (_heights.size() - 1)
	var i := mini(int(share), _heights.size() - 2)
	var level := lerpf(_heights[i], _heights[i + 1], share - i) + _bars.get_noise_2d(x, z) * 0.35
	if edge < 0.0:
		return level
	var foot := level + bank * smoothstep(0.0, 2.2, edge)
	return lerpf(foot, land, smoothstep(1.5, REACH, edge))
