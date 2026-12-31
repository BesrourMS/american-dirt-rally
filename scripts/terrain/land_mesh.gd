@tool
class_name LandMesh
extends RefCounted
## Collects the points of a piece of land and turns them into a mesh for terrain.gdshader.

var vertices := PackedVector3Array()
var normals := PackedVector3Array()
var path_data := PackedVector2Array()  ## x = metres past the path's edge, y = from its middle.
var path_size := PackedVector2Array()  ## x = half the path's width, y = how soupy the ground is, or -1 on a road.
var colours := PackedColorArray()  ## Ground.paint.
var indices := PackedInt32Array()

var _count := 0


func _init(point_count: int) -> void:
	vertices.resize(point_count)
	normals.resize(point_count)
	path_data.resize(point_count)
	path_size.resize(point_count)
	colours.resize(point_count)


func add(vertex: Vector3, normal: Vector3) -> void:
	vertices[_count] = vertex
	normals[_count] = normal
	_count += 1


## Sets what is painted on the point added last.
func paint(edge: float, lateral: float, colour: Color, soup := 0.0) -> void:
	path_data[_count - 1] = Vector2(edge, lateral)
	path_size[_count - 1] = Vector2(clampf(absf(lateral) - edge, 0.0, 9.0), soup)
	colours[_count - 1] = colour


## Two triangles between point `i`, the next one, and the two below them.
func add_square(i: int, points_per_row: int) -> void:
	indices.append_array([i, i + 1, i + points_per_row, i + 1, i + points_per_row + 1, i + points_per_row])


func commit() -> ArrayMesh:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = path_size
	arrays[Mesh.ARRAY_TEX_UV2] = path_data
	arrays[Mesh.ARRAY_COLOR] = colours
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh
