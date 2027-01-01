@tool
class_name StageTerrain
extends Node3D
## The land of a stage: hills, roads, and maybe a trail, ponds and streams.
##
## It is a height grid pulled level with the road wherever the road runs, and the dirt is
## painted on it from the distance to the road edge. Because the picture and the grip both
## come from that one distance, they always agree. The trail needs shapes smaller than the
## grid, so FineGround takes over there.

const CELL := 2.0  ## Grid spacing, metres.
const COARSE := 8  ## Grid cells per cell of the broad height map.
const CORRIDOR := 24.0  ## Half-width of the band searched around each piece of road.
const CHUNK := 38  ## The land is drawn in blocks of this many cells, so hidden ones are skipped.
const SITE := 38.0  ## Radius around a building over which crags fade out.
const ON_ROAD := 0.4  ## How far past the painted edge a tyre still finds the road.

var columns := 0
var rows := 0
var origin := Vector2.ZERO  ## World x/z of grid point (0, 0).
var heights := PackedFloat32Array()
var road: TrackField  ## All roads together.
var trail: TrackField  ## Null on a stage without a trail.
var fine: FineGround  ## Null on a stage without a trail.
var ponds: Array[StillWater]
var bridges: Array[Bridge]
var bluffs: Array[Bluff]
var features: Array[LandFeature]
var washes: Array[DryWash]
var stream: TrackField  ## All streams together, or null.
var style: LandStyle
var grass: Ground

var _size := Vector2.ZERO
var _bed := PackedFloat32Array()  ## Metres past the edge of the nearest dry wash. Empty without one.


## Shapes the land. `landmarks` are places whose height it follows besides roads and streams;
## around `sites`, where buildings stand, it has no crags.
func shape(size: Vector2i, roads: Array[TrackPath], trail_path: TrackPath, streams: Array[TrackPath], landmarks: PackedVector3Array, sites: PackedVector3Array, land_style: LandStyle, seed_value: int, rest: Callable) -> void:
	_size = size
	style = land_style
	columns = int(size.x / CELL)
	rows = int(size.y / CELL)
	origin = -_size * 0.5 + Vector2(CELL, CELL) * 0.5
	var count := columns * rows
	heights.resize(count)
	if washes:
		_bed.resize(count)
	var path_height := PackedFloat32Array()
	path_height.resize(count)
	var path_weight := PackedFloat32Array()
	path_weight.resize(count)
	road = TrackField.new(roads, self, path_height, path_weight)
	await rest.call()
	trail = TrackField.new([trail_path] as Array[TrackPath], self, path_height, path_weight) if trail_path else null
	stream = TrackField.new(streams, self) if streams else null
	await rest.call()

	var guides := landmarks.duplicate()
	for path: TrackPath in roads + streams:
		for s in int(path.length() / 14.0):
			guides.append(path.curve.sample_baked(s * 14.0))
	var broad: Image = null if style.is_flat else _broad_heights(guides)
	await rest.call()
	var hills := FastNoiseLite.new()
	hills.seed = seed_value
	hills.frequency = style.hill_frequency
	hills.fractal_octaves = 3
	var bumps := FastNoiseLite.new()
	bumps.seed = seed_value + 1
	bumps.frequency = 0.11
	bumps.fractal_octaves = 2
	var crags := FastNoiseLite.new()
	crags.seed = seed_value + 9
	crags.frequency = style.crag_frequency
	crags.fractal_type = FastNoiseLite.FRACTAL_RIDGED
	crags.fractal_octaves = 4
	for r in rows:
		await rest.call()
		for c in columns:
			var i := r * columns + c
			var x := origin.x + c * CELL
			var z := origin.y + r * CELL
			var trail_edge := trail.edge[i] if trail else CORRIDOR
			var edge := minf(road.edge[i], trail_edge)
			# Free land: broad shape + hills, rising into a rim that hides the border.
			var to_border := minf(_size.x * 0.5 - absf(x), _size.y * 0.5 - absf(z))
			var rim := 1.0 - smoothstep(4.0, style.rim_width, to_border)
			var land := broad.get_pixel(c, r).r if broad else style.flat_height
			var hilly := smoothstep(0.0, 26.0, edge) * (1.0 - smoothstep(style.table_from - 8.0, style.table_from, land))
			land += (hills.get_noise_2d(x, z) + 0.12) * style.hill_height * hilly
			land += rim * rim * (style.rim_height + hills.get_noise_2d(z * 1.7, x * 1.7) * style.rim_variation)
			if style.crag_height > 0.0:
				var crag := crags.get_noise_2d(x, z) * style.crag_height * smoothstep(4.0, 24.0, edge) * smoothstep(style.crags_from, style.crags_full, land)
				for site in sites:
					if absf(site.x - x) < SITE and absf(site.z - z) < SITE:
						crag *= smoothstep(SITE * 0.4, SITE, Vector2(site.x - x, site.z - z).length())
				land += crag
			for feature in features:
				land = feature.shape(x, z, land)
			for bluff in bluffs:
				land = bluff.shape(x, z, land)
			if washes:
				_bed[i] = CORRIDOR
				for wash in washes:
					var out := wash.distance(x, z)
					land = wash.shape(x, z, land, out)
					_bed[i] = minf(_bed[i], out)
			var free_land := land
			if path_weight[i] > 0.0:
				var near := path_height[i] / path_weight[i]
				# Roads sit slightly sunken, trails lie between banks.
				var bank := trail_path.bank_at(trail.along[i]) if trail_edge < road.edge[i] else road.path_at(i).bank
				near += bank * smoothstep(0.2, 3.5, edge)
				land = lerpf(near, land, smoothstep(1.5, style.verge, edge))
			for bridge in bridges:
				land = lerpf(land, free_land, bridge.gap_at(x, z))
			for pond in ponds:
				land = lerpf(land, pond.shore(x, z, land), smoothstep(-0.5, 3.5, trail_edge))
			if stream and stream.edge[i] < Stream.BANK:
				var water := stream.path_at(i) as Stream
				var level := water.curve.sample_baked(stream.along[i]).y
				var cut := water.bed(level, stream.edge[i], water.half_width(stream.along[i]), land)
				land = lerpf(land, cut, smoothstep(-0.5, 3.5, trail_edge) * smoothstep(-0.5, 4.0, road.edge[i]))
			var roughness := lerpf(0.07, 0.30, smoothstep(0.0, 6.0, edge))
			heights[i] = land + bumps.get_noise_2d(x, z) * roughness


## Smooth large-scale height of the whole map, estimated from places with a known height.
func _broad_heights(points: PackedVector3Array) -> Image:
	@warning_ignore("integer_division")  # Pixels of an image.
	var broad_columns := columns / COARSE
	@warning_ignore("integer_division")
	var broad_rows := rows / COARSE
	var image := Image.create_empty(broad_columns, broad_rows, false, Image.FORMAT_RF)
	for r in broad_rows:
		for c in broad_columns:
			var x := (c + 0.5) * COARSE * CELL - _size.x * 0.5
			var z := (r + 0.5) * COARSE * CELL - _size.y * 0.5
			var total := 0.0
			var weights := 0.0
			for p in points:
				var squared := (p.x - x) * (p.x - x) + (p.z - z) * (p.z - z) + style.softness
				var weight := 1.0 / (squared * squared)
				total += p.y * weight
				weights += weight
			image.set_pixel(c, r, Color(total / weights, 0.0, 0.0))
	image.resize(columns, rows, Image.INTERPOLATE_CUBIC)
	if style.rim_height == 0.0:
		_repair_border(image)
	return image


## Godot's cubic enlargement comes out too high along the first half cell of the left and upper
## borders. A rise at the border hides that; flat land needs it put right.
func _repair_border(image: Image) -> void:
	@warning_ignore("integer_division")  # Whole points of the grid.
	const WRONG := COARSE / 2
	for r in rows:
		for c in WRONG:
			image.set_pixel(c, r, image.get_pixel(WRONG, r))
	for c in columns:
		for r in WRONG:
			image.set_pixel(c, r, image.get_pixel(c, WRONG))


# ---------------------------------------------------------------- questions

## Reads a grid at a world position, blending the four nearest points.
func sample(grid: PackedFloat32Array, x: float, z: float) -> float:
	var gx := clampf((x - origin.x) / CELL, 0.0, columns - 1.001)
	var gz := clampf((z - origin.y) / CELL, 0.0, rows - 1.001)
	var i := int(gz) * columns + int(gx)
	var fx := gx - int(gx)
	var top := lerpf(grid[i], grid[i + 1], fx)
	var bottom := lerpf(grid[i + columns], grid[i + columns + 1], fx)
	return lerpf(top, bottom, gz - int(gz))


## The grid point nearest to a world position. For values that must not be blended.
func _nearest_index(x: float, z: float) -> int:
	var c := clampi(roundi((x - origin.x) / CELL), 0, columns - 1)
	var r := clampi(roundi((z - origin.y) / CELL), 0, rows - 1)
	return r * columns + c


func height_at(point: Vector3) -> float:
	for bridge in bridges:
		if bridge.is_over(point):
			return bridge.deck_height(point)
	var height := sample(heights, point.x, point.z)
	return fine.refine(point.x, point.z, height) if fine else height


## Metres past the edge of the nearest road or trail: negative on it, at most CORRIDOR.
func path_distance(point: Vector3) -> float:
	var distance := sample(road.edge, point.x, point.z)
	return minf(distance, sample(trail.edge, point.x, point.z)) if trail else distance


## True where the trail is nearer than the road.
func is_by_trail(point: Vector3) -> bool:
	return trail != null and sample(trail.edge, point.x, point.z) < sample(road.edge, point.x, point.z)


## Metres past the trail's edge: negative on it, at most CORRIDOR.
func trail_distance(point: Vector3) -> float:
	return sample(trail.edge, point.x, point.z) if trail else CORRIDOR


func trail_offset(point: Vector3) -> float:
	return sample(trail.along, point.x, point.z)


## Slope of the land there: metres up per metre, whatever the direction.
func steepness_at(point: Vector3) -> float:
	var c := clampi(roundi((point.x - origin.x) / CELL), 1, columns - 2)
	var r := clampi(roundi((point.z - origin.y) / CELL), 1, rows - 2)
	var i := r * columns + c
	return Vector2(heights[i + 1] - heights[i - 1], heights[i + columns] - heights[i - columns]).length() / (2.0 * CELL)


## The ground a tyre finds there.
func ground_at(point: Vector3) -> Ground:
	var road_edge := sample(road.edge, point.x, point.z)
	var trail_edge := sample(trail.edge, point.x, point.z) if trail else CORRIDOR
	if trail_edge < road_edge and trail_edge < ON_ROAD:
		return trail.paths[0].ground_at(trail_offset(point))
	if road_edge < ON_ROAD:
		var i := _nearest_index(point.x, point.z)
		return road.path_at(i).ground_at(road.along[i])
	for pond in ponds:
		if pond.depth_at(point) > 0.0:
			return pond.bed
	if stream and stream_depth(point) > 0.0:
		return stream.path_at(_nearest_index(point.x, point.z)).ground
	if washes and sample(_bed, point.x, point.z) < 0.0:
		return washes[0].ground
	if style.steep_ground and steepness_at(point) > style.steep_from:
		return style.steep_ground
	return grass


## Depth of a stream over a point of the ground, in metres.
func stream_depth(point: Vector3) -> float:
	if not stream or sample(stream.edge, point.x, point.z) > Stream.OVERLAP:
		return 0.0
	var water := stream.path_at(_nearest_index(point.x, point.z))
	return maxf(water.curve.sample_baked(sample(stream.along, point.x, point.z)).y - point.y, 0.0)


## Depth of the water over a point of the ground, in metres. 0 where it is dry.
func water_depth(point: Vector3) -> float:
	var depth := stream_depth(point)
	for pond in ponds:
		depth = maxf(depth, pond.depth_at(point))
	return depth


## Metres past the nearest waterline, or the edge of a dry river bed: negative in it.
func shore_distance(x: float, z: float) -> float:
	var distance := CORRIDOR
	for pond in ponds:
		distance = minf(distance, pond.shore_distance(x, z))
	if stream:
		distance = minf(distance, sample(stream.edge, x, z) - 0.6)
	if washes:
		distance = minf(distance, sample(_bed, x, z))
	return distance


## How deep the ground has already been pressed down there.
func rut_at(point: Vector3) -> float:
	return fine.rut_at(point) if fine else 0.0


## How soupy soft ground is there, from 0 to 1. Drawn as puddles, so drivers can avoid it.
func soup_at(point: Vector3) -> float:
	return fine.soup_at(point.x, point.z) if fine else 0.5


## Leaves a wheel's track in soft ground.
func press(point: Vector3, depth: float) -> void:
	if fine:
		fine.press(point, depth)


# ----------------------------------------------------------------- building

## Draws the land in blocks, and gives them one shared collision shape.
func build(material: Material, trail_material: Material, rest: Callable) -> void:
	if trail:
		fine = FineGround.new()
		fine.name = "FineGround"
		add_child(fine)
		await fine.build(self, trail_material, rest)
	var faces := PackedVector3Array()
	for first_row in range(0, rows - 1, CHUNK):
		for first_column in range(0, columns - 1, CHUNK):
			await rest.call()
			var mesh := _chunk(first_column, first_row)
			add_land(mesh, material)
			faces.append_array(mesh.get_faces())
	add_ground(faces)


func add_land(mesh: ArrayMesh, material: Material) -> void:
	var chunk := MeshInstance3D.new()
	chunk.name = "Land"
	chunk.mesh = mesh
	chunk.material_override = material
	# The slopes are shaded by their own angle to the sun; trees and props still cast.
	chunk.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(chunk, true)


func add_ground(faces: PackedVector3Array) -> void:
	var shape_ := ConcavePolygonShape3D.new()
	shape_.set_faces(faces)
	var places: Array[Transform3D] = [Transform3D.IDENTITY]
	add_child(SolidBody.create("Ground", shape_, places, 0.9, SolidBody.LAYER_WORLD), true)


func _chunk(first_column: int, first_row: int) -> ArrayMesh:
	var chunk_columns := mini(CHUNK, columns - 1 - first_column) + 1
	var chunk_rows := mini(CHUNK, rows - 1 - first_row) + 1
	var data := LandMesh.new(chunk_columns * chunk_rows)
	for r in range(first_row, first_row + chunk_rows):
		for c in range(first_column, first_column + chunk_columns):
			var i := r * columns + c
			var west := heights[i - 1 if c > 0 else i]
			var east := heights[i + 1 if c < columns - 1 else i]
			var north := heights[i - columns if r > 0 else i]
			var south := heights[i + columns if r < rows - 1 else i]
			var normal := Vector3(west - east, 2.0 * CELL, north - south).normalized()
			data.add(Vector3(origin.x + c * CELL, heights[i], origin.y + r * CELL), normal)
			var is_trail := trail and trail.edge[i] < road.edge[i]
			var field := trail if is_trail else road
			var bare := minf(field.edge[i], shore_distance(origin.x + c * CELL, origin.y + r * CELL))
			data.paint(bare, field.lateral[i], field.path_at(i).paint_at(field.along[i]))
	for r in chunk_rows - 1:
		for c in chunk_columns - 1:
			if fine and fine.covers((first_row + r) * columns + first_column + c):
				continue
			data.add_square(r * chunk_columns + c, chunk_columns)
	return data.commit()
