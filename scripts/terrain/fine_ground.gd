@tool
class_name FineGround
extends Node3D
## The ground along a trail, on a grid fine enough for ruts, humps and wheel tracks.
##
## It replaces the terrain cells around the trail. Soft ground remembers where wheels have
## pressed it down: `rut_at` tells the next wheel, and the mesh sinks in so it can be seen.

const PER_CELL := 8  ## Fine squares along one terrain cell.
const STEP := StageTerrain.CELL / PER_CELL  ## 0.25 m.
const REACH := 3.4  ## Metres past the trail's edge where the fine ground meets the terrain.
const TRACK := Vector2(0.20, 0.42)  ## Half-width of a wheel track at its floor and at the top.
const STONE_REACH := 1.5  ## How far past the road's edge its stone lies on the trail, metres.
const RIM := 0.68  ## Where the earth pushed out beside a track ends.


## Where one terrain cell's points are kept, to move them later.
class Tile:
	var mesh: RID
	var first := 0  ## Index of its first point in the mesh.
	var normals_from := 0  ## Where the normals start in the vertex buffer, in bytes.


var _terrain: StageTerrain
var _tiles := {}  ## Terrain cell -> Tile. Until the meshes exist, every value is null.
var _first := Vector2i.ZERO  ## Terrain cell where the fine grid starts.
var _origin := Vector2.ZERO
var _width := 0  ## Points per row of the fine grid.
var _heights := PackedFloat32Array()
var _sunk := PackedFloat32Array()  ## How far the drawn ground is pressed down; negative = pushed up.
var _packed := PackedFloat32Array()  ## Depth of the wheel tracks, for the next wheel.
var _marked := {}  ## Points that no longer look as they were built.
var _rough := FastNoiseLite.new()
var _wetness := FastNoiseLite.new()


func build(terrain: StageTerrain, material: Material, rest: Callable) -> void:
	_terrain = terrain
	_rough.seed = 11
	_rough.frequency = 0.5
	_wetness.seed = 12
	_wetness.frequency = 0.16
	_wetness.fractal_octaves = 2
	_find_cells()
	for cell: int in _tiles:
		_shape_cell(cell)
		await rest.call()
	var blocks := {}
	for cell: int in _tiles:
		@warning_ignore("integer_division")  # Whole columns, rows and blocks.
		var block := Vector2i(cell % terrain.columns, cell / terrain.columns) / StageTerrain.CHUNK
		if not blocks.has(block):
			blocks[block] = []
		blocks[block].append(cell)
	var faces := PackedVector3Array()
	for block: Vector2i in blocks:
		await rest.call()
		var mesh := _build_block(blocks[block])
		terrain.add_land(mesh, material)
		faces.append_array(mesh.get_faces())
	terrain.add_ground(faces)


func covers(cell: int) -> bool:
	return _tiles.has(cell)


## Which terrain cells the trail runs through, and the size of the grid that holds them.
func _find_cells() -> void:
	var trail := _terrain.trail.edge
	var road := _terrain.road.edge
	var columns := _terrain.columns
	var low := Vector2i(columns, _terrain.rows)
	var high := Vector2i.ZERO
	for r in _terrain.rows - 1:
		for c in columns - 1:
			var i := r * columns + c
			if minf(minf(trail[i], trail[i + 1]), minf(trail[i + columns], trail[i + columns + 1])) >= REACH:
				continue
			if maxf(maxf(road[i], road[i + 1]), maxf(road[i + columns], road[i + columns + 1])) <= 0.5:
				continue
			_tiles[i] = null
			low = low.min(Vector2i(c, r))
			high = high.max(Vector2i(c, r))
	_first = low
	_origin = _terrain.origin + Vector2(low) * StageTerrain.CELL
	_width = (high.x - low.x + 1) * PER_CELL + 1
	var count := _width * ((high.y - low.y + 1) * PER_CELL + 1)
	_heights.resize(count)
	_heights.fill(NAN)
	_sunk.resize(count)
	_packed.resize(count)


func _shape_cell(cell: int) -> void:
	var corner := _corner(cell)
	for r in PER_CELL + 1:
		for c in PER_CELL + 1:
			var i := (corner.y + r) * _width + corner.x + c
			if is_nan(_heights[i]):
				var x := _origin.x + (corner.x + c) * STEP
				var z := _origin.y + (corner.y + r) * STEP
				_heights[i] = refine(x, z, _terrain.sample(_terrain.heights, x, z))


## The trail's own shape, blended into the `coarse` height of the terrain around it.
func refine(x: float, z: float, coarse: float) -> float:
	var trail := _terrain.trail
	var edge := _terrain.sample(trail.edge, x, z)
	if edge >= REACH:
		return coarse
	var weight := (1.0 - smoothstep(1.4, REACH, edge)) * smoothstep(0.5, 6.0, _terrain.sample(_terrain.road.edge, x, z))
	if weight <= 0.0:
		return coarse
	var along := _terrain.sample(trail.along, x, z)
	var path := trail.paths[0]
	var height := path.curve.sample_baked(along).y + path.relief(along, _terrain.sample(trail.lateral, x, z))
	height += path.bank_at(along) * smoothstep(-0.3, 2.0, edge) + _rough.get_noise_2d(x, z) * 0.05
	return lerpf(coarse, height, weight)


## 0 where soft ground is at its firmest, 1 in the soupiest spots: the puddles in the mud.
func soup_at(x: float, z: float) -> float:
	return smoothstep(-0.22, 0.30, _wetness.get_noise_2d(x, z))


## First point of a terrain cell in the fine grid.
func _corner(cell: int) -> Vector2i:
	@warning_ignore("integer_division")  # The whole row that the cell is in.
	return (Vector2i(cell % _terrain.columns, cell / _terrain.columns) - _first) * PER_CELL


func _build_block(cells: Array) -> ArrayMesh:
	const POINTS := PER_CELL + 1
	var trail := _terrain.trail
	var data := LandMesh.new(cells.size() * POINTS * POINTS)
	for n: int in cells.size():
		var corner := _corner(cells[n])
		for r in POINTS:
			for c in POINTS:
				var at := corner + Vector2i(c, r)
				var x := _origin.x + at.x * STEP
				var z := _origin.y + at.y * STEP
				data.add(Vector3(x, _heights[at.y * _width + at.x], z), _normal(at.x, at.y))
				var edge := _terrain.sample(trail.edge, x, z)
				var road_edge := _terrain.sample(_terrain.road.edge, x, z)
				if edge < road_edge:
					# The bank of a river is bare too, but what covers the trail ends at its edge.
					var paint := trail.paths[0].paint_at(_terrain.sample(trail.along, x, z)) * (1.0 - smoothstep(0.1, 1.3, edge))
					edge = minf(edge, _terrain.shore_distance(x, z))
					# Near the road, stone from the road lies on the trail: drawn from negative soup.
					var soup := soup_at(x, z) if road_edge > STONE_REACH else -smoothstep(STONE_REACH, -0.5, road_edge)
					data.paint(edge, _terrain.sample(trail.lateral, x, z), paint, soup)
				else:
					data.paint(road_edge, _terrain.sample(_terrain.road.lateral, x, z), _terrain.road.paths[0].ground.paint, -1.0)
		for r in PER_CELL:
			for c in PER_CELL:
				data.add_square((n * POINTS + r) * POINTS + c, POINTS)
	var mesh := data.commit()
	var normals_from := RenderingServer.mesh_surface_get_format_offset(mesh.surface_get_format(0), mesh.surface_get_array_len(0), Mesh.ARRAY_NORMAL)
	for n: int in cells.size():
		var tile := Tile.new()
		tile.mesh = mesh.get_rid()
		tile.first = n * POINTS * POINTS
		tile.normals_from = normals_from
		_tiles[cells[n]] = tile
	return mesh


## Slope of the drawn ground at a point of the fine grid.
func _normal(c: int, r: int) -> Vector3:
	return Vector3(_drawn(c - 1, r) - _drawn(c + 1, r), 2.0 * STEP, _drawn(c, r - 1) - _drawn(c, r + 1)).normalized()


func _drawn(c: int, r: int) -> float:
	var i := r * _width + c
	if c >= 0 and c < _width and i >= 0 and i < _heights.size() and not is_nan(_heights[i]):
		return _heights[i] - _sunk[i]
	return _terrain.sample(_terrain.heights, _origin.x + c * STEP, _origin.y + r * STEP)


# ------------------------------------------------------------- wheel tracks

## Depth of the wheel track at a point, 0 where nobody has driven yet.
func rut_at(point: Vector3) -> float:
	var i := _index(point)
	return _packed[i] if i >= 0 else 0.0


## Presses a wheel track into the ground, `depth` metres deep.
func press(point: Vector3, depth: float) -> void:
	var i := _index(point)
	if i < 0 or is_nan(_heights[i]) or depth <= _packed[i]:
		return
	_packed[i] = depth
	if depth < _sunk[i] + 0.01:
		return  # Not enough to see.
	@warning_ignore("integer_division")  # The whole row that the point is in.
	var middle := Vector2i(i % _width, i / _width)
	var has_moved := false
	for r in range(middle.y - 3, middle.y + 4):
		for c in range(middle.x - 3, middle.x + 4):
			var k := r * _width + c
			if c < 0 or c >= _width or k < 0 or k >= _heights.size() or is_nan(_heights[k]):
				continue
			var away := Vector2(_origin.x + c * STEP - point.x, _origin.y + r * STEP - point.z).length()
			var down := depth * (1.0 - smoothstep(TRACK.x, TRACK.y, away))
			if down > 0.0:
				has_moved = has_moved or down > _sunk[k]
				_sunk[k] = maxf(_sunk[k], down)
			elif away < RIM and _sunk[k] <= 0.0:
				# The earth has to go somewhere: it piles up beside the track.
				_sunk[k] = minf(_sunk[k], -0.3 * depth * sin((away - TRACK.y) / (RIM - TRACK.y) * PI))
	if has_moved:
		for r in range(middle.y - 3, middle.y + 4):
			for c in range(middle.x - 3, middle.x + 4):
				_redraw(c, r)
				if c >= 0 and c < _width and r >= 0 and r * _width + c < _sunk.size():
					_marked[r * _width + c] = true


## Smooths out all wheel tracks.
func level_tracks() -> void:
	_packed.fill(0.0)
	for i: int in _marked:
		_sunk[i] = 0.0
	for i: int in _marked:
		@warning_ignore("integer_division")  # Again the row.
		_redraw(i % _width, i / _width)
	_marked.clear()


## Index of the nearest point of the fine grid, or -1 outside it.
func _index(point: Vector3) -> int:
	var c := roundi((point.x - _origin.x) / STEP)
	var r := roundi((point.z - _origin.y) / STEP)
	var i := r * _width + c
	return i if c >= 0 and c < _width and i >= 0 and i < _heights.size() else -1


## Sends the new height and slope of one point to the graphics card. Points on the border
## of a terrain cell exist once in each cell that touches them.
func _redraw(c: int, r: int) -> void:
	const POINTS := PER_CELL + 1
	const POINT_BYTES := 12  # x, y, z
	if c < 0 or r < 0 or c >= _width or is_nan(_drawn(c, r)):
		return
	var height := PackedByteArray()
	height.resize(4)
	height.encode_float(0, _drawn(c, r))
	var slope := PackedByteArray()
	slope.resize(4)
	var packed := _normal(c, r).octahedron_encode()
	slope.encode_u16(0, clampi(roundi(packed.x * 65535.0), 0, 65535))
	slope.encode_u16(2, clampi(roundi(packed.y * 65535.0), 0, 65535))
	@warning_ignore("integer_division")  # Whole terrain cells, here and below.
	for cell_r in range((r - 1) / PER_CELL if r > 0 else 0, r / PER_CELL + 1):
		@warning_ignore("integer_division")
		for cell_c in range((c - 1) / PER_CELL if c > 0 else 0, c / PER_CELL + 1):
			var tile: Tile = _tiles.get((_first.y + cell_r) * _terrain.columns + _first.x + cell_c)
			if tile:
				var point := tile.first + (r - cell_r * PER_CELL) * POINTS + c - cell_c * PER_CELL
				RenderingServer.mesh_surface_update_vertex_region(tile.mesh, 0, point * POINT_BYTES + 4, height)
				RenderingServer.mesh_surface_update_vertex_region(tile.mesh, 0, tile.normals_from + point * 4, slope)
