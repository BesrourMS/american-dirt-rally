@tool
class_name Pond
extends Node3D
## Still water in a hollow. Put the node at the height of the water: it digs its own bed
## there. Where a trail crosses it, the trail's height decides how deep the ford is.

const SHORE := 1.3  ## How far out water can stand, as a multiple of the radii.

## Half the length along the node's own X axis, and along its Z axis.
@export var radii := Vector2(20.0, 9.0)
@export var deepest := 1.3
## Size of the squares of the water surface, metres. A lake can do with larger ones.
@export var grid := 0.5
## How far out the land is kept above the water, as a multiple of the radii. A mountain lake
## needs a small one, or the valley below it would be filled up too.
@export var reach := 100.0
## What tyres find at the bottom, away from the trail.
@export var bed: Ground
@export var material: Material

var _to_pond: Transform3D


## Remembers where the pond is. Call it before asking anything.
func settle() -> void:
	_to_pond = transform.affine_inverse()


## 0 in the middle, 1 at the waterline, more on land.
func _spread(x: float, z: float) -> float:
	var local := _to_pond * Vector3(x, position.y, z)
	return Vector2(local.x / radii.x, local.z / radii.y).length()


## The height of the land around the pond, given what it would be without one.
func shore(x: float, z: float, land: float) -> float:
	var spread := _spread(x, z)
	if spread > reach:
		return land
	if spread < 1.0:
		return position.y - deepest * (1.0 - spread * spread)
	var beach := position.y + (spread - 1.0) * 2.0
	return maxf(lerpf(beach, land, smoothstep(1.0, 1.9, spread)), position.y + minf(spread - 1.0, 0.25))


func depth_at(point: Vector3) -> float:
	var depth := position.y - point.y
	return depth if depth > 0.0 and _spread(point.x, point.z) < SHORE else 0.0


## Metres past the waterline, roughly: negative in the pond. The shore is bare earth up to 0.
func shore_distance(x: float, z: float) -> float:
	return (_spread(x, z) - 1.06) * minf(radii.x, radii.y)


## The water surface, with its depth stored in the vertex colour.
func build_surface(terrain: StageTerrain) -> MeshInstance3D:
	var half := Vector2(radii.x, radii.y).length() * SHORE
	var count := int(half * 2.0 / grid) + 1
	var depths := PackedFloat32Array()
	depths.resize(count * count)
	for r in count:
		for c in count:
			var spot := position + Vector3(c * grid - half, 0.0, r * grid - half)
			depths[r * count + c] = position.y - terrain.height_at(spot) if _spread(spot.x, spot.z) < SHORE else -1.0
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_normal(Vector3.UP)
	for r in count - 1:
		for c in count - 1:
			var i := r * count + c
			if maxf(maxf(depths[i], depths[i + 1]), maxf(depths[i + count], depths[i + count + 1])) <= 0.0:
				continue
			for k: int in [i, i + 1, i + count, i + 1, i + count + 1, i + count]:
				tool.set_color(Color(clampf(depths[k], 0.0, 1.0), 0.0, 0.0))
				tool.add_vertex(Vector3((k % count) * grid - half, 0.0, (k / count) * grid - half))
	tool.index()
	var surface := MeshInstance3D.new()
	surface.name = "Water"
	surface.mesh = tool.commit()
	surface.material_override = material
	surface.position = position
	surface.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return surface
