@tool
class_name Bluff
extends Path3D
## A long cliff, such as the edge of a mesa. The curve is its upper edge; the land falls away on
## its right: first a steep cap of hard rock, then a slope of rubble. Roads and trails cut
## their own way through it. Let its ends run off the map, or close it anticlockwise for a butte.

## From the upper edge to the foot, in metres.
@export var drop := 34.0
## How much of that is steep rock at the top.
@export_range(0.0, 1.0, 0.05) var cap_share := 0.45
## Slope of the rock and of the rubble below it, in metres down per metre.
@export var cap_slope := 3.0
@export var rubble_slope := 0.66
## Metres behind the edge, and beyond the foot, over which the rest of the land takes over.
@export var back := 34.0
@export var apron := 46.0
## Buttresses and gullies: how far they reach out of the face, in metres.
@export var ribs := 7.0
## A canyon wall goes down like stairs: how many cliffs share the drop, and how wide the ledges
## between them are, in metres.
@export_range(1, 5) var tiers := 1
@export var bench := 10.0
## The wall ends where it meets the land below, however high that is, instead of at its own foot.
@export var ends_on_floor := false

const STEP := 2.0  ## Distance between two known points of the edge, metres.
const PIECE := 300  ## A very long edge is searched in pieces of this many steps.
const SQUARE := 128.0  ## For squares of this size it is remembered which pieces are near.

var _pieces: Array[Curve3D] = []  ## The edge seen from above.
var _starts := PackedFloat32Array()  ## How far along the edge each piece begins, and where the last one ends.
var _boxes: Array[Rect2] = []  ## Around each piece.
var _heights := PackedFloat32Array()
var _noise: FastNoiseLite
var _reach := Rect2()  ## Where the bluff matters, seen from above.
var _near := {}  ## Per square, the pieces of a very long edge that matter there.
var _all := PackedInt32Array()


## Prepares the questions below. Call it before `shape`.
func settle() -> void:
	_pieces.clear()
	_boxes.clear()
	_starts = PackedFloat32Array([0.0])
	_heights.clear()
	var steps := int(curve.get_baked_length() / STEP)
	var piece := PIECE if steps > PIECE * 2 else steps
	for i in steps + 1:
		var spot := to_global(curve.sample_baked(i * curve.get_baked_length() / steps))
		var flat := Vector3(spot.x, 0.0, spot.z)
		_heights.append(spot.y)
		if _pieces:
			_pieces[-1].add_point(flat)
			_boxes[-1] = _boxes[-1].expand(Vector2(spot.x, spot.z))
		if i % piece == 0 and i < steps:
			if _pieces:
				_starts.append(_starts[-1] + _pieces[-1].get_baked_length())
			var next := Curve3D.new()
			next.bake_interval = STEP
			next.add_point(flat)
			_pieces.append(next)
			_boxes.append(Rect2(spot.x, spot.z, 0.0, 0.0))
	_starts.append(_starts[-1] + _pieces[-1].get_baked_length())
	_reach = _boxes[0]
	_near.clear()
	_all.clear()
	for i in _boxes.size():
		_reach = _reach.merge(_boxes[i])
		_all.append(i)
	_reach = _reach.grow(_influence())
	_noise = FastNoiseLite.new()
	_noise.seed = int(curve.get_baked_length())
	_noise.frequency = 0.028
	_noise.fractal_octaves = 3


## The height of the land there, given what it would be without the bluff.
func shape(x: float, z: float, land: float) -> float:
	if not _reach.has_point(Vector2(x, z)):
		return land
	var pieces := _pieces_near(x, z)
	if pieces.is_empty():
		return land
	var offset := _nearest(x, z, pieces)
	var beyond := _beyond(x, z, offset) + _noise.get_noise_2d(x, z) * ribs * 2.0
	var share := clampf(offset / _starts[-1], 0.0, 1.0) * (_heights.size() - 1)
	var i := mini(int(share), _heights.size() - 2)
	var top := lerpf(_heights[i], _heights[i + 1], share - i)
	if beyond <= 0.0:
		return lerpf(land, top, 1.0 - smoothstep(0.0, back, -beyond))
	var fall := 0.0
	var high := drop / tiers
	var cap := high * cap_share
	for tier in tiers:
		var into := beyond - tier * (_tier_width() + bench)
		if tier > 0:
			into += _noise.get_noise_2d(z + tier * 300.0, x) * bench * 1.5  # No two ledges are equally wide.
		if into <= 0.0:
			break
		var step := into * cap_slope
		if step > cap:
			step = minf(cap + (into - cap / cap_slope) * rubble_slope, high)
		fall += step
	if ends_on_floor:
		return maxf(top - fall, land)
	return lerpf(top - fall, land, smoothstep(_foot(), _foot() + apron, beyond))


## Whether a place lies on the low side of the edge.
func is_below(x: float, z: float) -> bool:
	return _beyond(x, z, _nearest(x, z, _all)) > 0.0


## Metres in front of the edge, or behind it if negative. `offset` is the nearest point of the edge.
func _beyond(x: float, z: float, offset: float) -> float:
	var nearest := _at(offset)
	var way := _at(offset + 1.0) - _at(offset - 1.0)
	var away := Vector2(x - nearest.x, z - nearest.z)
	return away.length() * signf(way.x * away.y - way.z * away.x)


## How far from the edge the bluff still changes the land, in metres.
func _influence() -> float:
	var front := _foot() if ends_on_floor else _foot() + apron
	var is_butte := curve.get_point_position(0).distance_to(curve.get_point_position(curve.point_count - 1)) < 1.0
	return (front if is_butte else maxf(back, front)) + ribs


func _pieces_near(x: float, z: float) -> PackedInt32Array:
	if _pieces.size() == 1:
		return _all
	var square := Vector2i(floori(x / SQUARE), floori(z / SQUARE))
	if not _near.has(square):
		var around := Rect2(Vector2(square) * SQUARE, Vector2(SQUARE, SQUARE)).grow(_influence())
		var found := PackedInt32Array()
		for i in _all:
			if _boxes[i].grow(0.1).intersects(around):
				found.append(i)
		_near[square] = found
	return _near[square]


## How far along the edge its nearest point lies, looking only at some of its pieces.
func _nearest(x: float, z: float, pieces: PackedInt32Array) -> float:
	var here := Vector3(x, 0.0, z)
	if _pieces.size() == 1:
		return _pieces[0].get_closest_offset(here)
	var best := INF
	var offset := 0.0
	for i in pieces:
		var box := _boxes[i]
		var aside := Vector2(maxf(maxf(box.position.x - x, x - box.end.x), 0.0), maxf(maxf(box.position.y - z, z - box.end.y), 0.0))
		if aside.length_squared() >= best:
			continue
		var along := _pieces[i].get_closest_offset(here)
		var distance := _pieces[i].sample_baked(along).distance_squared_to(here)
		if distance < best:
			best = distance
			offset = _starts[i] + along
	return offset


func _at(offset: float) -> Vector3:
	var i := 0
	while i < _pieces.size() - 1 and offset >= _starts[i + 1]:
		i += 1
	return _pieces[i].sample_baked(offset - _starts[i])


## How far in front of the edge the foot lies.
func _foot() -> float:
	return tiers * _tier_width() + (tiers - 1) * bench


func _tier_width() -> float:
	return (drop * cap_share / cap_slope + drop * (1.0 - cap_share) / rubble_slope) / tiers
