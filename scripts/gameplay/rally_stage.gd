@tool
class_name RallyStage
extends Node3D
## Builds a rally stage around the curve of its "Road" child.
##
## The terrain is a height grid pulled level with the road wherever the road runs,
## and the dirt is painted on it from the distance to the road edge. Because the
## picture and the grip both come from that one distance, they always agree.
## The "Scenery" child then adds plants, farms, fences, rocks and signs.
##
## To reshape the track: open the scene, move the points of the Road curve, then
## press "Rebuild Stage" in the inspector. It is also rebuilt every time it loads.

const CELL := 2.0  ## Terrain grid spacing, metres.
const COARSE := 8  ## Terrain cells per cell of the broad height map.
const VERGE := 18.0  ## Distance from the road where the land is free to roll.
const CORRIDOR := 24.0  ## Half-width of the band searched around each road segment.
const CHUNK := 38  ## The terrain is drawn in blocks of this many cells, so hidden ones are skipped.
const LAYER_WORLD := 1

@export_tool_button("Rebuild Stage", "Reload") var rebuild_action: Callable = build

@export var size := Vector2i(608, 480)  ## Terrain size in metres; multiples of 16.
## Road width in metres along the lap (0 = start, 1 = back at the start).
@export var road_width: Curve
@export var random_seed := 7
@export var hill_height := 11.0
## Distance along the road where the truck starts.
@export var start_offset := 12.0

@export var terrain_material: Material

var _columns := 0
var _rows := 0
var _origin := Vector2.ZERO  ## World x/z of grid vertex (0, 0).
var _heights := PackedFloat32Array()
var _edge := PackedFloat32Array()  ## Distance past the road edge; negative on the road.
var _lateral := PackedFloat32Array()  ## Signed distance from the centre line.
var _generated: Node3D

@onready var _road: Path3D = $Road
@onready var _scenery: StageScenery = $Scenery


func _ready() -> void:
	build()
	if not Engine.is_editor_hint():
		($WorldEnvironment as WorldEnvironment).environment.ssao_enabled = _has_ambient_occlusion()


## The Compatibility renderer draws SSAO from Godot 4.6 on, and logs a warning before that.
func _has_ambient_occlusion() -> bool:
	match RenderingServer.get_current_rendering_method():
		"forward_plus": return true
		"gl_compatibility": return Engine.get_version_info().hex >= 0x040600
	return false


func build() -> void:
	if has_node("Generated"):
		get_node("Generated").free()
	_generated = Node3D.new()
	_generated.name = "Generated"
	add_child(_generated)
	_shape_land()
	_build_terrain()
	_build_borders()
	_scenery.populate(self, _generated)


# ---------------------------------------------------------------- questions

func surface_at(point: Vector3) -> Surface.Type:
	return Surface.Type.GRASS if road_distance(point) > 0.4 else Surface.Type.DIRT


func height_at(point: Vector3) -> float:
	return _sample(_heights, point)


## Metres past the road edge: negative on the road, never more than CORRIDOR.
func road_distance(point: Vector3) -> float:
	return _sample(_edge, point)


func road_length() -> float:
	return _road.curve.get_baked_length()


## Centre of the road, measured along the lap. Wraps around at the start.
func road_point(offset: float) -> Vector3:
	return _road.to_global(_road.curve.sample_baked(fposmod(offset, road_length())))


func road_half_width(offset: float) -> float:
	return road_width.sample_baked(fposmod(offset, road_length()) / road_length()) * 0.5


func start_transform() -> Transform3D:
	return _road_transform(start_offset)


func nearest_road_transform(point: Vector3) -> Transform3D:
	return _road_transform(_road.curve.get_closest_offset(_road.to_local(point)))


func _road_transform(offset: float) -> Transform3D:
	var here := road_point(offset)
	var next := road_point(offset + 3.0)
	here.y = height_at(here)
	next.y = height_at(next)
	return Transform3D(Basis.looking_at(next - here), here + Vector3.UP * 0.25)


## Reads a grid at a world position, blending the four nearest vertices.
func _sample(grid: PackedFloat32Array, point: Vector3) -> float:
	var x := clampf((point.x - _origin.x) / CELL, 0.0, _columns - 1.001)
	var z := clampf((point.z - _origin.y) / CELL, 0.0, _rows - 1.001)
	var i := int(z) * _columns + int(x)
	var fx := x - int(x)
	var top := lerpf(grid[i], grid[i + 1], fx)
	var bottom := lerpf(grid[i + _columns], grid[i + _columns + 1], fx)
	return lerpf(top, bottom, z - int(z))


# --------------------------------------------------------------------- land

func _shape_land() -> void:
	_columns = int(size.x / CELL)
	_rows = int(size.y / CELL)
	_origin = -Vector2(size) * 0.5 + Vector2(CELL, CELL) * 0.5
	var count := _columns * _rows
	_heights.resize(count)
	_edge.resize(count)
	_edge.fill(CORRIDOR)
	_lateral.resize(count)
	_lateral.fill(CORRIDOR)
	var road_height := PackedFloat32Array()
	road_height.resize(count)
	var road_weight := PackedFloat32Array()
	road_weight.resize(count)

	# Walk the road in short segments and record, for the vertices around each one,
	# how far away the road is and how high.
	var curve := _road.curve
	var length := curve.get_baked_length()
	var segments := int(length / 2.0)
	var reach := int(CORRIDOR / CELL)
	for s in segments:
		var a := curve.sample_baked(length * s / segments)
		var b := curve.sample_baked(length * ((s + 1) % segments) / segments)
		var ab := Vector2(b.x - a.x, b.z - a.z)
		var ab_squared := ab.length_squared()
		var ab_length := sqrt(ab_squared)
		var half_width := road_width.sample_baked(float(s) / segments) * 0.5
		var column := int((a.x - _origin.x) / CELL)
		var row := int((a.z - _origin.y) / CELL)
		for r in range(maxi(row - reach, 0), mini(row + reach + 2, _rows)):
			var pz := _origin.y + r * CELL - a.z
			for c in range(maxi(column - reach, 0), mini(column + reach + 2, _columns)):
				var px := _origin.x + c * CELL - a.x
				var t := clampf((px * ab.x + pz * ab.y) / ab_squared, 0.0, 1.0)
				var dx := px - ab.x * t
				var dz := pz - ab.y * t
				var squared := dx * dx + dz * dz
				var i := r * _columns + c
				var weight := 1.0 / ((squared + 0.6) * (squared + 0.6))
				road_height[i] += (a.y + (b.y - a.y) * t) * weight
				road_weight[i] += weight
				var edge := sqrt(squared) - half_width
				if edge < _edge[i]:
					_edge[i] = edge
					_lateral[i] = (ab.x * pz - ab.y * px) / ab_length

	var broad := _broad_heights(curve, length)
	var hills := FastNoiseLite.new()
	hills.seed = random_seed
	hills.frequency = 0.011
	hills.fractal_octaves = 3
	var bumps := FastNoiseLite.new()
	bumps.seed = random_seed + 1
	bumps.frequency = 0.11
	bumps.fractal_octaves = 2
	for r in _rows:
		for c in _columns:
			var i := r * _columns + c
			var x := _origin.x + c * CELL
			var z := _origin.y + r * CELL
			var edge := _edge[i]
			# Free land: broad shape + hills, rising into a rim that hides the border.
			var to_border := minf(size.x * 0.5 - absf(x), size.y * 0.5 - absf(z))
			var rim := 1.0 - smoothstep(4.0, 62.0, to_border)
			var land := broad.get_pixel(c, r).r
			land += (hills.get_noise_2d(x, z) + 0.12) * hill_height * smoothstep(0.0, 26.0, edge)
			land += rim * rim * (17.0 + hills.get_noise_2d(z * 1.7, x * 1.7) * 14.0)
			if road_weight[i] > 0.0:
				var near := road_height[i] / road_weight[i]
				near += 0.3 * smoothstep(0.2, 3.5, edge)  # The road sits slightly sunken.
				land = lerpf(near, land, smoothstep(1.5, VERGE, edge))
			var roughness := lerpf(0.07, 0.30, smoothstep(0.0, 6.0, edge))
			_heights[i] = land + bumps.get_noise_2d(x, z) * roughness


## Smooth large-scale height of the whole map, estimated from the road's height.
func _broad_heights(curve: Curve3D, length: float) -> Image:
	var points := PackedVector3Array()
	for s in int(length / 14.0):
		points.append(curve.sample_baked(s * 14.0))
	var columns := _columns / COARSE
	var rows := _rows / COARSE
	var image := Image.create_empty(columns, rows, false, Image.FORMAT_RF)
	for r in rows:
		for c in columns:
			var x := (c + 0.5) * COARSE * CELL - size.x * 0.5
			var z := (r + 0.5) * COARSE * CELL - size.y * 0.5
			var total := 0.0
			var weights := 0.0
			for p in points:
				var squared := (p.x - x) * (p.x - x) + (p.z - z) * (p.z - z) + 250.0
				var weight := 1.0 / (squared * squared)
				total += p.y * weight
				weights += weight
			image.set_pixel(c, r, Color(total / weights, 0.0, 0.0))
	image.resize(_columns, _rows, Image.INTERPOLATE_CUBIC)
	return image


## Draws the land in blocks, and gives them one shared collision shape.
func _build_terrain() -> void:
	var faces := PackedVector3Array()
	for first_row in range(0, _rows - 1, CHUNK):
		for first_column in range(0, _columns - 1, CHUNK):
			var mesh := _terrain_chunk(first_column, first_row)
			var chunk := MeshInstance3D.new()
			chunk.name = "Terrain"
			chunk.mesh = mesh
			# The slopes are shaded by their own angle to the sun; trees and props still cast.
			chunk.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_generated.add_child(chunk, true)
			faces.append_array(mesh.get_faces())
	var shape := ConcavePolygonShape3D.new()
	shape.set_faces(faces)
	_add_solid("Ground", shape, [Transform3D.IDENTITY], 0.9)


func _terrain_chunk(first_column: int, first_row: int) -> ArrayMesh:
	var columns := mini(CHUNK, _columns - 1 - first_column) + 1
	var rows := mini(CHUNK, _rows - 1 - first_row) + 1
	var vertices := PackedVector3Array()
	var normals := PackedVector3Array()
	var road_data := PackedVector2Array()
	var road_size := PackedVector2Array()
	vertices.resize(columns * rows)
	normals.resize(columns * rows)
	road_data.resize(columns * rows)
	road_size.resize(columns * rows)
	var n := 0
	for r in range(first_row, first_row + rows):
		for c in range(first_column, first_column + columns):
			var i := r * _columns + c
			vertices[n] = Vector3(_origin.x + c * CELL, _heights[i], _origin.y + r * CELL)
			var west := _heights[i - 1 if c > 0 else i]
			var east := _heights[i + 1 if c < _columns - 1 else i]
			var north := _heights[i - _columns if r > 0 else i]
			var south := _heights[i + _columns if r < _rows - 1 else i]
			normals[n] = Vector3(west - east, 2.0 * CELL, north - south).normalized()
			road_data[n] = Vector2(_edge[i], _lateral[i])
			road_size[n] = Vector2(clampf(absf(_lateral[i]) - _edge[i], 0.0, 9.0), 0.0)
			n += 1
	var indices := PackedInt32Array()
	indices.resize((columns - 1) * (rows - 1) * 6)
	n = 0
	for r in rows - 1:
		for c in columns - 1:
			var i := r * columns + c
			indices[n] = i
			indices[n + 1] = i + 1
			indices[n + 2] = i + columns
			indices[n + 3] = i + 1
			indices[n + 4] = i + columns + 1
			indices[n + 5] = i + columns
			n += 6
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = road_size
	arrays[Mesh.ARRAY_TEX_UV2] = road_data
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, terrain_material)
	return mesh


## Invisible walls just inside the terrain border.
func _build_borders() -> void:
	var half := Vector2(size) * 0.5 - Vector2(8.0, 8.0)
	var walls: Array[Transform3D] = [
		Transform3D(Basis.IDENTITY, Vector3(half.x, 0.0, 0.0)),
		Transform3D(Basis(Vector3.UP, PI), Vector3(-half.x, 0.0, 0.0)),
		Transform3D(Basis(Vector3.UP, -PI / 2.0), Vector3(0.0, 0.0, half.y)),
		Transform3D(Basis(Vector3.UP, PI / 2.0), Vector3(0.0, 0.0, -half.y)),
	]
	var box := BoxShape3D.new()
	box.size = Vector3(4.0, 160.0, maxf(size.x, size.y))
	_add_solid("Borders", box, walls, 0.1)


func _add_solid(label: String, shape: Shape3D, places: Array[Transform3D], friction: float) -> void:
	var body := StaticBody3D.new()
	body.name = label
	body.collision_layer = LAYER_WORLD
	body.collision_mask = 0
	body.physics_material_override = PhysicsMaterial.new()
	body.physics_material_override.friction = friction
	for place in places:
		var id := body.create_shape_owner(body)
		body.shape_owner_set_transform(id, place)
		body.shape_owner_add_shape(id, shape)
	_generated.add_child(body)
