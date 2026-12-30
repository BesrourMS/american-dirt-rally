@tool
class_name Surroundings
extends Node3D
## The land beyond the stage's border, for flat country where no hills hide it: a tableland as
## far as the haze, and the canyons that run on through it. It is only looked at, never driven on.
##
## Its squares are small near the border and grow with the distance. RallyStage builds it.

## The edges of the canyon, as paths to Bluffs. Where a place lies below all of them, it is in it.
@export var rims: Array[NodePath] = []
## Height of the tableland, and of the canyon floor.
@export var table_height := 62.0
@export var floor_height := 14.0
## How much the canyon floor rises and falls.
@export var floor_hills := 7.0
## Metres from the border to the end of this land.
@export var reach := 2400.0
## Size of the squares at the border.
@export var finest := 9.0
## The part of the land, from north to south, in which a canyon needs small squares all along.
@export var canyon := Vector2(-260.0, 260.0)
## Roads that arrive over the border at their start, and roads that leave over it at their end. They
## run straight on as far as one can see them.
@export var arriving: Array[NodePath] = []
@export var leaving: Array[NodePath] = []

const BLEND := 90.0  ## Metres over which the stage's own land gives way to this one.
const ROAD_STEP := 12.0  ## Length of a piece of such a road, metres.
const ROAD_LENGTH := 900.0
const TUCK := 5.0  ## How far it reaches under the stage, so that no gap shows.

var _terrain: StageTerrain
var _rims: Array[Bluff] = []
var _hills := FastNoiseLite.new()


func build(terrain: StageTerrain, size: Vector2, material: Material) -> MeshInstance3D:
	_terrain = terrain
	_hills.frequency = 0.012
	_rims.clear()
	for path in rims:
		_rims.append(get_node(path) as Bluff)
	var half := size * 0.5
	var xs := _lines(half.x, Vector2.ZERO)
	var zs := _lines(half.y, canyon)
	var heights := PackedFloat32Array()
	for z in zs:
		for x in xs:
			heights.append(_height(x, z, half))
	var data := LandMesh.new(heights.size())
	for r in zs.size():
		for c in xs.size():
			var i := r * xs.size() + c
			var west := maxi(c - 1, 0)
			var east := mini(c + 1, xs.size() - 1)
			var north := maxi(r - 1, 0)
			var south := mini(r + 1, zs.size() - 1)
			var slope_x := (heights[i - c + east] - heights[i - c + west]) / (xs[east] - xs[west])
			var slope_z := (heights[south * xs.size() + c] - heights[north * xs.size() + c]) / (zs[south] - zs[north])
			var hidden := 1.2 if absf(xs[c]) < half.x and absf(zs[r]) < half.y else 0.0  # Under the stage.
			data.add(Vector3(xs[c], heights[i] - hidden, zs[r]), Vector3(-slope_x, 1.0, -slope_z).normalized())
			data.paint(StageTerrain.CORRIDOR, StageTerrain.CORRIDOR, Color(0.0, 0.0, 0.0, 0.0))
	for r in zs.size() - 1:
		for c in xs.size() - 1:
			var middle := Vector2(xs[c] + xs[c + 1], zs[r] + zs[r + 1]) * 0.5
			if absf(middle.x) > half.x - TUCK or absf(middle.y) > half.y - TUCK:
				data.add_square(r * xs.size() + c, xs.size())
	var land := MeshInstance3D.new()
	land.name = "Surroundings"
	land.mesh = data.commit()
	land.material_override = material
	land.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for path in arriving:
		var road := get_node(path) as TrackPath
		land.add_child(_road_on(road, 0.0, road.point(0.0) - road.point(3.0), half, material))
	for path in leaving:
		var road := get_node(path) as TrackPath
		land.add_child(_road_on(road, road.length(), road.point(road.length()) - road.point(road.length() - 3.0), half, material))
	return land


## A road drawn on from its end, in the direction it had there.
func _road_on(road: TrackPath, offset: float, way: Vector3, half: Vector2, material: Material) -> MeshInstance3D:
	const VERGE := 1.5  # The grassy edge on both sides.
	way = (way * Vector3(1.0, 0.0, 1.0)).normalized()
	var side := way.cross(Vector3.UP)
	var here := road.point(offset)
	var wide := road.half_width(offset)
	var steps := int(ROAD_LENGTH / ROAD_STEP)
	var data := LandMesh.new((steps + 1) * 3)
	for i in steps + 1:
		var middle := here + way * i * ROAD_STEP
		for k: int in [1, 0, -1]:
			var spot := middle + side * k * (wide + VERGE)
			data.add(Vector3(spot.x, _height(spot.x, spot.z, half) + 0.10, spot.z), Vector3.UP)
			data.paint(VERGE if k != 0 else -wide, k * (wide + VERGE), road.paint_at(offset))
	for i in steps:
		for k in 2:
			data.add_square(i * 3 + k, 3)
	var strip := MeshInstance3D.new()
	strip.name = "RoadOn"
	strip.mesh = data.commit()
	strip.material_override = material
	strip.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return strip


## Where the squares begin along one axis: even across the stage, then wider and wider, except
## inside `fine`.
func _lines(half: float, fine: Vector2) -> PackedFloat32Array:
	var inner := half - TUCK
	var steps := ceili(inner * 2.0 / (finest * 2.0))
	var lines := PackedFloat32Array()
	for i in steps + 1:
		lines.append(lerpf(-inner, inner, float(i) / steps))
	if fine != Vector2.ZERO:
		for i in int((fine.y - fine.x) / finest):
			lines.append(fine.x + (i + 0.5) * finest)
	var out := inner
	var wide := finest
	while out < half + reach:
		out += wide
		wide *= 1.0 if out < half + 260.0 else 1.16
		lines.append(out)
		lines.append(-out)
	lines.sort()
	var kept := PackedFloat32Array()
	for line in lines:
		if kept.is_empty() or line - kept[-1] > 0.5 or absf(absf(line) - inner) < 0.01:
			kept.append(line)
	return kept


func _height(x: float, z: float, half: Vector2) -> float:
	var at_border := Vector2(clampf(x, 1.5 - half.x, half.x - 1.5), clampf(z, 1.5 - half.y, half.y - 1.5))
	var beside := _terrain.sample(_terrain.heights, at_border.x, at_border.y)
	var away := Vector2(x, z).distance_to(at_border)
	if away == 0.0:
		return beside
	var land := table_height
	if _rims and _rims.all(func(rim: Bluff) -> bool: return rim.is_below(x, z)):
		land = floor_height + _hills.get_noise_2d(x, z) * floor_hills
	for rim in _rims:
		land = rim.shape(x, z, land)
	return lerpf(beside - 0.15, land, smoothstep(0.0, BLEND, away))
