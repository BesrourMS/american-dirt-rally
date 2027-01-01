@tool
class_name Stream
extends TrackPath
## Running water. Its curve is the surface of the water; the stream cuts its own bed. Where a
## trail crosses it, the trail's height decides how deep the ford is. A road that crosses it
## covers it like a culvert.

const BANK := 7.0  ## Metres beside the water over which the land comes down to it.
const POINTS_ACROSS := 9
const ALONG_STEP := 1.0
const OVERLAP := 1.3  ## The surface reaches this far under its banks, metres.

@export var deepest := 0.7
@export var material: Material


## The height of the land beside or under the stream, given what it would be without one. `reach` is
## from the middle of the water to its edge.
func bed(level: float, edge: float, reach: float, land: float) -> float:
	if edge < 0.0:
		var out := 1.0 + edge / reach  # 0 in the middle, 1 at the edge.
		return level - deepest * (1.0 - out * out)
	return lerpf(level + edge * 0.35, land, smoothstep(0.5, BANK, edge))


## The water surface, with its depth stored in the vertex colour. UV.y runs along the stream,
## in metres, and COLOR.g tells how steep it is there.
func build_surface(terrain: StageTerrain) -> MeshInstance3D:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rows := int(length() / ALONG_STEP)
	var points := PackedVector3Array()
	var colours := PackedColorArray()
	for r in rows:
		var offset := r * ALONG_STEP
		var here := to_global(curve.sample_baked(offset))
		var way := curve.sample_baked(offset + 0.5) - curve.sample_baked(offset - 0.5)
		var side := (way * Vector3(1.0, 0.0, 1.0)).normalized().cross(Vector3.UP)
		var fall := clampf(-way.y * 4.0, 0.0, 1.0)
		for k in POINTS_ACROSS:
			var share := k / (POINTS_ACROSS - 1.0) * 2.0 - 1.0
			var point_ := here + side * share * (half_width(offset) + OVERLAP)
			points.append(point_)
			# At its outer edge the water thins out, also where a trail has cut the bank away.
			var depth := clampf(point_.y - terrain.height_at(point_), 0.0, 1.0) if absf(share) < 1.0 else 0.0
			colours.append(Color(depth, fall, 0.0))
	for r in rows - 1:
		for k in POINTS_ACROSS - 1:
			var i := r * POINTS_ACROSS + k
			if maxf(maxf(colours[i].r, colours[i + 1].r), maxf(colours[i + POINTS_ACROSS].r, colours[i + POINTS_ACROSS + 1].r)) <= 0.0:
				continue
			for n: int in [i, i + POINTS_ACROSS, i + 1, i + 1, i + POINTS_ACROSS, i + POINTS_ACROSS + 1]:
				tool.set_normal(Vector3.UP)
				tool.set_color(colours[n])
				@warning_ignore("integer_division")  # The row of the point: all across the water have the same.
				tool.set_uv(Vector2((n % POINTS_ACROSS) / (POINTS_ACROSS - 1.0), (n / POINTS_ACROSS) * ALONG_STEP))
				tool.add_vertex(points[n])
	tool.index()
	var surface := MeshInstance3D.new()
	surface.name = "Stream"
	surface.mesh = tool.commit()
	surface.material_override = material
	surface.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return surface
