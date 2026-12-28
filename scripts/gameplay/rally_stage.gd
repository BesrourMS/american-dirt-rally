@tool
class_name RallyStage
extends Node3D
## Builds a rally stage around the curve of its "Road" child.
##
## The terrain is a height grid pulled level with the road wherever the road runs,
## and the dirt is painted on it from the distance to the road edge. Because the
## picture and the grip both come from that one distance, they always agree.
##
## To reshape the track: open the scene, move the points of the Road curve, then
## press "Rebuild Stage" in the inspector. It is also rebuilt every time it loads.

const CELL := 2.0  ## Terrain grid spacing, metres.
const COARSE := 8  ## Terrain cells per cell of the broad height map.
const VERGE := 18.0  ## Distance from the road where the land is free to roll.
const CORRIDOR := 24.0  ## Half-width of the band searched around each road segment.
const SECTOR := 80.0  ## Pines are drawn in squares this size, so hidden ones are skipped.
const LAYER_WORLD := 1
const LAYER_PROPS := 4

@export_tool_button("Rebuild Stage", "Reload") var rebuild_action: Callable = build

@export var size := Vector2i(608, 480)  ## Terrain size in metres; multiples of 16.
## Road width in metres along the lap (0 = start, 1 = back at the start).
@export var road_width: Curve
@export var random_seed := 7
@export var hill_height := 11.0
## Distance along the road where the truck starts.
@export var start_offset := 12.0

@export_group("Scenery")
@export var terrain_material: Material
@export var foliage_material: Material
@export var pine_meshes: Array[Mesh] = []
@export var rock_mesh: Mesh
@export var corner_sign: PackedScene
@export var pine_spacing := 6.5
@export var rock_count := 170
## Corners tighter than this radius get chevron boards.
@export var sign_radius := 34.0

var _columns := 0
var _rows := 0
var _origin := Vector2.ZERO  ## World x/z of grid vertex (0, 0).
var _heights := PackedFloat32Array()
var _edge := PackedFloat32Array()  ## Distance past the road edge; negative on the road.
var _lateral := PackedFloat32Array()  ## Signed distance from the centre line.
var _generated: Node3D

@onready var _road: Path3D = $Road


func _ready() -> void:
	build()


func build() -> void:
	if has_node("Generated"):
		get_node("Generated").free()
	_generated = Node3D.new()
	_generated.name = "Generated"
	add_child(_generated)
	_shape_land()
	_build_terrain()
	_build_borders()
	_plant_pines()
	_scatter_rocks()
	_place_corner_signs()


# ---------------------------------------------------------------- questions

func surface_at(point: Vector3) -> Surface.Type:
	return Surface.Type.GRASS if _sample(_edge, point) > 0.4 else Surface.Type.DIRT


func start_transform() -> Transform3D:
	return _road_transform(start_offset)


func nearest_road_transform(point: Vector3) -> Transform3D:
	return _road_transform(_road.curve.get_closest_offset(_road.to_local(point)))


func _road_transform(offset: float) -> Transform3D:
	var length := _road.curve.get_baked_length()
	var here := _road.to_global(_road.curve.sample_baked(fposmod(offset, length)))
	var next := _road.to_global(_road.curve.sample_baked(fposmod(offset + 3.0, length)))
	here.y = _sample(_heights, here)
	next.y = _sample(_heights, next)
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


func _build_terrain() -> void:
	var count := _columns * _rows
	var vertices := PackedVector3Array()
	var normals := PackedVector3Array()
	var road_data := PackedVector2Array()
	vertices.resize(count)
	normals.resize(count)
	road_data.resize(count)
	for r in _rows:
		for c in _columns:
			var i := r * _columns + c
			vertices[i] = Vector3(_origin.x + c * CELL, _heights[i], _origin.y + r * CELL)
			var west := _heights[i - 1 if c > 0 else i]
			var east := _heights[i + 1 if c < _columns - 1 else i]
			var north := _heights[i - _columns if r > 0 else i]
			var south := _heights[i + _columns if r < _rows - 1 else i]
			normals[i] = Vector3(west - east, 2.0 * CELL, north - south).normalized()
			road_data[i] = Vector2(_edge[i], _lateral[i])
	var indices := PackedInt32Array()
	indices.resize((_columns - 1) * (_rows - 1) * 6)
	var n := 0
	for r in _rows - 1:
		for c in _columns - 1:
			var i := r * _columns + c
			indices[n] = i
			indices[n + 1] = i + 1
			indices[n + 2] = i + _columns
			indices[n + 3] = i + 1
			indices[n + 4] = i + _columns + 1
			indices[n + 5] = i + _columns
			n += 6

	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV2] = road_data
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, terrain_material)

	var terrain := MeshInstance3D.new()
	terrain.name = "Terrain"
	terrain.mesh = mesh
	_generated.add_child(terrain)
	var shape := ConcavePolygonShape3D.new()
	shape.set_faces(mesh.get_faces())
	_add_solid("Ground", [shape], [Transform3D.IDENTITY], 0.9, LAYER_WORLD)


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
	_add_solid("Borders", [box, box, box, box], walls, 0.1, LAYER_WORLD)


# ------------------------------------------------------------------ scenery

func _plant_pines() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = random_seed
	var forest := FastNoiseLite.new()
	forest.seed = random_seed + 2
	forest.frequency = 0.014
	var sectors := {}  # (mesh, column, row) -> transforms
	var trunks: Array[Transform3D] = []
	for r in int(size.y / pine_spacing):
		for c in int(size.x / pine_spacing):
			var x := (c + rng.randf()) * pine_spacing - size.x * 0.5
			var z := (r + rng.randf()) * pine_spacing - size.y * 0.5
			var density := smoothstep(-0.15, 0.35, forest.get_noise_2d(x, z)) * 0.75 + 0.06
			var spot := Vector3(x, 0.0, z)
			var edge := _sample(_edge, spot)
			if rng.randf() > density or edge < 4.0 or absf(x) > size.x * 0.5 - 6.0 or absf(z) > size.y * 0.5 - 6.0:
				continue
			spot.y = _sample(_heights, spot) - 0.1
			var tree_scale := rng.randf_range(0.8, 1.45)
			var turn := Basis(Vector3.UP, rng.randf() * TAU)
			var sector := Vector3i(rng.randi() % pine_meshes.size(), floori(x / SECTOR), floori(z / SECTOR))
			if not sectors.has(sector):
				sectors[sector] = []
			sectors[sector].append(Transform3D(turn.scaled(Vector3.ONE * tree_scale), spot))
			trunks.append(Transform3D(Basis.IDENTITY, spot + Vector3.UP * 2.0))
	for sector: Vector3i in sectors:
		_add_instances("Pines", pine_meshes[sector.x], sectors[sector])
	var trunk := CylinderShape3D.new()
	trunk.radius = 0.28
	trunk.height = 4.5
	var shapes: Array[Shape3D] = []
	shapes.resize(trunks.size())
	shapes.fill(trunk)
	_add_solid("PineTrunks", shapes, trunks, 0.2, LAYER_PROPS)


func _scatter_rocks() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = random_seed + 3
	var placements: Array[Transform3D] = []
	var solid_spots: Array[Transform3D] = []
	var shapes: Array[Shape3D] = []
	var attempts := rock_count * 30
	while placements.size() < rock_count and attempts > 0:
		attempts -= 1
		var spot := Vector3(rng.randf_range(-0.47, 0.47) * size.x, 0.0, rng.randf_range(-0.46, 0.46) * size.y)
		var edge := _sample(_edge, spot)
		if edge < 2.5 or edge > 20.0:
			continue
		var rock_scale := rng.randf_range(0.35, 0.9)
		if edge > 5.0 and rng.randf() < 0.3:
			rock_scale = rng.randf_range(1.0, 2.0)
		spot.y = _sample(_heights, spot) + rock_scale * 0.15
		var turn := Basis(Vector3.UP, rng.randf() * TAU) * Basis(Vector3.RIGHT, rng.randf_range(-0.3, 0.3))
		placements.append(Transform3D(turn.scaled(Vector3.ONE * rock_scale), spot))
		if rock_scale > 0.5:
			var ball := SphereShape3D.new()
			ball.radius = rock_scale * 0.78
			shapes.append(ball)
			solid_spots.append(Transform3D(Basis.IDENTITY, spot - Vector3.UP * rock_scale * 0.1))
	_add_instances("Rocks", rock_mesh, placements)
	_add_solid("RockShapes", shapes, solid_spots, 0.3, LAYER_PROPS)


## Chevron boards on the outside of tight corners, facing the approaching driver.
func _place_corner_signs() -> void:
	var curve := _road.curve
	var length := curve.get_baked_length()
	var step := 9.0
	var offset := 0.0
	var signs_in_corner := 0
	while offset < length:
		var before := curve.sample_baked(fposmod(offset - 6.0, length))
		var here := curve.sample_baked(offset)
		var after := curve.sample_baked(fposmod(offset + 6.0, length))
		var into := Vector2(here.x - before.x, here.z - before.z)
		var out := Vector2(after.x - here.x, after.z - here.z)
		var turn := into.angle_to(out)  # Positive = right-hand corner.
		var is_tight := absf(turn) > 0.02 and 6.0 / absf(turn) < sign_radius
		if is_tight and signs_in_corner < 4:
			signs_in_corner += 1
			var ahead := (into + out).normalized()
			var outside := Vector2(ahead.y, -ahead.x) * signf(turn)
			var gap := road_width.sample_baked(offset / length) * 0.5 + 2.6
			var spot := here + Vector3(outside.x, 0.0, outside.y) * gap
			if _sample(_edge, spot) > 1.8:
				spot.y = _sample(_heights, spot)
				var board: Node3D = corner_sign.instantiate()
				_generated.add_child(board)
				# Look back down the road the driver is arriving on.
				var facing := Vector3(into.x, 0.0, into.y).normalized()
				facing = facing.lerp(Vector3(outside.x, 0.0, outside.y), 0.35)
				board.transform = Transform3D(Basis.looking_at(facing), spot)
				board.get_node("Arrows").rotation.z = 0.0 if turn < 0.0 else PI
		elif not is_tight:
			signs_in_corner = 0
		offset += step


func _add_instances(label: String, mesh: Mesh, placements: Array) -> void:
	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.mesh = mesh
	multimesh.instance_count = placements.size()
	for i in placements.size():
		multimesh.set_instance_transform(i, placements[i])
	var instance := MultiMeshInstance3D.new()
	instance.name = label
	instance.multimesh = multimesh
	instance.material_override = foliage_material
	_generated.add_child(instance, true)


func _add_solid(label: String, shapes: Array, places: Array, friction: float, layer: int) -> void:
	var body := StaticBody3D.new()
	body.name = label
	body.collision_layer = layer
	body.collision_mask = 0
	body.physics_material_override = PhysicsMaterial.new()
	body.physics_material_override.friction = friction
	for i in shapes.size():
		var id := body.create_shape_owner(body)
		body.shape_owner_set_transform(id, places[i])
		body.shape_owner_add_shape(id, shapes[i])
	_generated.add_child(body)
