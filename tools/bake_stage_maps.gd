extends SceneTree
## Draws the base picture of every stage's map: relief, contour lines, water, woods, roads and
## buildings, seen from above, two pixels per metre. The game draws the route over it.
##
##     godot --path . -s tools/bake_stage_maps.gd [-- <stage id> ...]
##
## Run it again after the land, the roads or the buildings of a stage have changed. It needs a
## window, because the graphics card does the drawing.

const PIXELS := 2.0  ## Per metre.
const FOLDER := "res://assets/maps/stages/"
const STAGES := "res://assets/stages/"
const QUALITY := 0.90
const CONTOURS: Array[float] = [1.0, 2.0, 5.0, 10.0]  ## Metres between two lines; the stage's relief decides.
const LINES := 16.0  ## About how many of them fit between the lowest and the highest place.
const USUAL_SLOPE := 0.9  ## Flat land is drawn steeper and steep land flatter, to show as much on every map.

const ROAD := Color(0.47, 0.475, 0.465)
const ROAD_EDGE := Color(0.03, 0.036, 0.04, 0.85)
const TRAIL := Color(0.50, 0.41, 0.31)
const BUILDING := Color(0.70, 0.67, 0.60)

## The land from low to high, and its trees. Dark enough for a bright route on top.
const PALETTES := {
	"pine_hollow": [Color(0.150, 0.185, 0.140), Color(0.270, 0.290, 0.215), Color(0.075, 0.125, 0.080)],
	"lost_lode_pass": [Color(0.115, 0.165, 0.150), Color(0.345, 0.355, 0.355), Color(0.055, 0.105, 0.085)],
	"sagehen_rim": [Color(0.190, 0.195, 0.150), Color(0.330, 0.320, 0.260), Color(0.085, 0.125, 0.090)],
	"quitasol_breaks": [Color(0.250, 0.150, 0.110), Color(0.330, 0.270, 0.190), Color(0.115, 0.125, 0.070)],
	"borrasca_wash": [Color(0.235, 0.205, 0.160), Color(0.350, 0.290, 0.225), Color(0.120, 0.130, 0.080)],
	"limpkin_strand": [Color(0.120, 0.170, 0.145), Color(0.240, 0.265, 0.175), Color(0.060, 0.110, 0.080)],
}

const LAND := "shader_type canvas_item;
uniform sampler2D heights : filter_nearest, repeat_disable;
uniform sampler2D water : filter_linear, repeat_disable;
uniform vec2 metres;
uniform float cell;
uniform float lowest;
uniform float highest;
uniform float contour;
uniform float pixel;
uniform float exaggeration;
uniform vec3 low : source_color;
uniform vec3 high : source_color;

// Cubic, so that the lines run smoothly between the points of the grid.
vec4 weights(float t) {
	float t2 = t * t, t3 = t2 * t;
	return vec4(1.0 - 3.0 * t + 3.0 * t2 - t3, 4.0 - 6.0 * t2 + 3.0 * t3, 1.0 + 3.0 * t + 3.0 * t2 - 3.0 * t3, t3) / 6.0;
}
float height(vec2 spot) {
	vec2 at = spot / cell;
	ivec2 first = ivec2(floor(at)) - 1;
	ivec2 last = textureSize(heights, 0) - 1;
	vec4 x = weights(fract(at.x)), y = weights(fract(at.y));
	float sum = 0.0;
	for (int r = 0; r < 4; r++)
		for (int c = 0; c < 4; c++)
			sum += x[c] * y[r] * texelFetch(heights, clamp(first + ivec2(c, r), ivec2(0), last), 0).r;
	return sum;
}
float line(float h, float every, float steep, float width) {
	float away = abs(fract(h / every + 0.5) - 0.5) * every / max(steep * pixel, 0.0001);
	return clamp(width - away + 0.5, 0.0, 1.0);
}
void fragment() {
	vec2 spot = UV * metres;
	float h = height(spot);
	vec2 rise = vec2(height(spot + vec2(0.7, 0.0)) - height(spot - vec2(0.7, 0.0)), height(spot + vec2(0.0, 0.7)) - height(spot - vec2(0.0, 0.7))) / 1.4;
	vec2 broad = vec2(height(spot + vec2(9.0, 0.0)) - height(spot - vec2(9.0, 0.0)), height(spot + vec2(0.0, 9.0)) - height(spot - vec2(0.0, 9.0))) / 18.0;
	vec2 sun = normalize(vec2(-1.0, -1.0));  // From the north-west, as on every map.
	vec2 fine_ = rise * exaggeration, wide = broad * exaggeration;
	float light = -dot(fine_, sun) / sqrt(1.0 + dot(fine_, fine_)) * 0.45 - dot(wide, sun) / sqrt(1.0 + dot(wide, wide)) * 0.55;
	float share = clamp((h - lowest) / max(highest - lowest, 1.0), 0.0, 1.0);
	vec3 colour = mix(low, high, share);
	colour *= light > 0.0 ? 1.0 + light * 0.75 : 1.0 + light * 0.62;
	float steep = length(rise);
	float thin = line(h, contour, steep, 0.55), thick = line(h, contour * 5.0, steep, 0.95);
	float flat_ = smoothstep(0.012, 0.05, steep);  // On level land a line would be a blot.
	colour = mix(colour, vec3(0.93, 0.88, 0.76), max(thin * 0.13, thick * 0.26) * flat_);
	float depth = 0.0;
	for (int i = 0; i < 9; i++)
		depth += texture(water, UV + vec2(float(i % 3 - 1), float(i / 3 - 1)) * 0.75 / metres).r / 9.0;
	float wet = smoothstep(0.015, 0.16, depth);
	vec3 blue = mix(vec3(0.105, 0.195, 0.225), vec3(0.050, 0.120, 0.175), smoothstep(0.15, 0.9, depth));
	colour = mix(colour, blue, wet * 0.93);
	colour = mix(colour, vec3(0.36, 0.55, 0.62), (1.0 - smoothstep(0.0, 0.075, abs(depth - 0.075))) * 0.35 * wet);
	vec2 rim = min(spot, metres - spot);
	colour *= mix(0.45, 1.0, smoothstep(0.0, 14.0, min(rim.x, rim.y)));
	COLOR = vec4(colour, 1.0);
}"


## What stands and runs on the land, in metres from the map's corner.
class Drawing:
	extends Node2D
	var trees := PackedVector2Array()
	var tree_colour := Color.BLACK
	var roads: Array[Array] = []  ## Line and width.
	var trail := PackedVector2Array()
	var bridges: Array[Array] = []
	var houses: Array[PackedVector2Array] = []

	func _draw() -> void:
		for foot in trees:
			draw_circle(foot + Vector2(0.8, 0.8), 2.1, Color(0.0, 0.0, 0.0, 0.20))
		for foot in trees:
			draw_circle(foot, 1.9, tree_colour)
			draw_circle(foot - Vector2(0.5, 0.5), 0.9, tree_colour.lightened(0.10))
		if trail.size() > 1:
			draw_polyline(trail, ROAD_EDGE, 5.4)
			draw_polyline(trail, TRAIL, 3.0)
		for road in roads:
			draw_polyline(road[0], ROAD_EDGE, road[1] + 2.6)
		for road in roads:
			draw_polyline(road[0], ROAD, road[1])
		for house in houses:
			var shadow := house.duplicate()
			for i in shadow.size():
				shadow[i] += Vector2(1.2, 1.2)
			draw_colored_polygon(shadow, Color(0.0, 0.0, 0.0, 0.45))
		for house in houses:
			draw_colored_polygon(house, BUILDING)
			house.append(house[0])
			draw_polyline(house, Color(0.05, 0.05, 0.05, 0.9), 0.7)


func _initialize() -> void:
	_bake_all()


func _bake_all() -> void:
	await process_frame
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(FOLDER))
	var wanted := OS.get_cmdline_user_args()
	for file in DirAccess.get_files_at(STAGES):
		var info := load(STAGES + file) as StageInfo
		if info and (wanted.is_empty() or info.id in wanted):
			await _bake(info)
	quit()


func _bake(info: StageInfo) -> void:
	var stage: RallyStage = (load(info.scene) as PackedScene).instantiate()
	stage.visible = false
	root.add_child(stage)
	if not stage.is_built:
		await stage.built
	var size := Vector2(stage.size)
	var terrain := stage.terrain
	var sheet := SubViewport.new()
	sheet.size = Vector2i(size * PIXELS)
	sheet.disable_3d = true
	sheet.msaa_2d = Viewport.MSAA_8X
	sheet.render_target_update_mode = SubViewport.UPDATE_ONCE

	var land := ColorRect.new()
	land.size = size
	var look := ShaderMaterial.new()
	look.shader = Shader.new()
	look.shader.code = LAND
	var ordered := terrain.heights.duplicate()
	ordered.sort()
	var lowest := ordered[int(ordered.size() * 0.01)]
	var highest := ordered[int(ordered.size() * 0.99)]
	var contour := CONTOURS[-1]
	for i in range(CONTOURS.size() - 1, -1, -1):
		if (highest - lowest) / CONTOURS[i] <= LINES * 1.6:
			contour = CONTOURS[i]
	var slopes := PackedFloat32Array()
	for i in range(0, terrain.heights.size() - terrain.columns - 1, 7):
		slopes.append(Vector2(terrain.heights[i + 1] - terrain.heights[i], terrain.heights[i + terrain.columns] - terrain.heights[i]).length() / StageTerrain.CELL)
	slopes.sort()
	var exaggeration := USUAL_SLOPE / maxf(slopes[int(slopes.size() * 0.8)], 0.02)
	var palette: Array = PALETTES.get(info.id, PALETTES["pine_hollow"])
	look.set_shader_parameter("heights", ImageTexture.create_from_image(Image.create_from_data(terrain.columns, terrain.rows, false, Image.FORMAT_RF, terrain.heights.to_byte_array())))
	look.set_shader_parameter("water", ImageTexture.create_from_image(_water(terrain, stage.size)))
	for part: Array in [["metres", size], ["cell", StageTerrain.CELL], ["lowest", lowest], ["highest", highest], ["contour", contour], ["pixel", 1.0 / PIXELS], ["exaggeration", exaggeration], ["low", palette[0]], ["high", palette[1]]]:
		look.set_shader_parameter(part[0], part[1])
	land.material = look
	sheet.add_child(land)

	var drawing := Drawing.new()
	var corner := size * 0.5
	drawing.tree_colour = palette[2]
	for foot in stage.trees():
		drawing.trees.append(Vector2(foot.x, foot.z) + corner)
	for road in stage.roads():
		drawing.roads.append([_line(road, corner), road.half_width(road.length() * 0.5) * 2.0])
	if stage.trail():
		drawing.trail = _line(stage.trail(), corner)
	drawing.houses = _houses(stage, corner)
	sheet.add_child(drawing)
	root.add_child(sheet)
	sheet.canvas_transform = Transform2D.IDENTITY.scaled(Vector2(PIXELS, PIXELS))
	for i in 3:
		await process_frame
	await RenderingServer.frame_post_draw
	var picture := sheet.get_texture().get_image()
	picture.convert(Image.FORMAT_RGB8)
	picture.save_webp(ProjectSettings.globalize_path(FOLDER + info.id + ".webp"), true, QUALITY)
	print("%s: %d x %d pixels, a contour line every %d m, %d trees, %d buildings" % [info.id, picture.get_width(), picture.get_height(), contour, drawing.trees.size(), drawing.houses.size()])
	sheet.queue_free()
	stage.queue_free()
	await process_frame


## How deep the water is, one pixel per metre.
func _water(terrain: StageTerrain, size: Vector2i) -> Image:
	var depths := PackedFloat32Array()
	depths.resize(size.x * size.y)
	for z in size.y:
		for x in size.x:
			var spot := Vector3(x + 0.5 - size.x * 0.5, 0.0, z + 0.5 - size.y * 0.5)
			spot.y = terrain.height_at(spot)
			depths[z * size.x + x] = terrain.water_depth(spot)
	return Image.create_from_data(size.x, size.y, false, Image.FORMAT_RF, depths.to_byte_array())


func _line(path: TrackPath, corner: Vector2) -> PackedVector2Array:
	var line := PackedVector2Array()
	var count := ceili(path.length() / 2.0)
	for i in count + 1:
		var here := path.point(minf(path.length() * i / count, path.length() - 0.01))
		line.append(Vector2(here.x, here.z) + corner)
	return line


## The outlines of what was built by hand and of the farms: every part that is large enough to
## be seen from above.
func _houses(stage: RallyStage, corner: Vector2) -> Array[PackedVector2Array]:
	var outlines: Array[PackedVector2Array] = []
	var farm := stage.get_node("Scenery").get("farm") as PackedScene
	for part: MeshInstance3D in stage.find_children("*", "MeshInstance3D", true, false):
		var owner_scene := part.owner if part.owner and part.owner != stage else part
		var is_farm := farm != null and owner_scene.scene_file_path == farm.resource_path
		var has_house := stage.has_node("Buildings") and stage.get_node("Buildings").is_ancestor_of(part)
		if not part.mesh or not (is_farm or has_house):
			continue
		var box := part.mesh.get_aabb()
		var place := part.global_transform
		var across := place.basis.get_scale() * box.size
		if across.x * across.z < 9.0 or minf(across.x, across.z) < 1.6 or across.y < 1.4:
			continue
		var outline := PackedVector2Array()
		for share: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)]:
			var point := place * (box.position + Vector3(box.size.x * share.x, 0.0, box.size.z * share.y))
			outline.append(Vector2(point.x, point.z) + corner)
		outlines.append(outline)
	return outlines
