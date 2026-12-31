@tool
class_name Bridge
extends Node3D
## A bridge of planks that carries a road over water. Under it the land keeps the shape it would
## have without the road, so what runs there runs on. It is made of equal bays, one mesh each.

## The road it carries, and where on it the bridge begins and ends, in metres along the road.
@export var road: NodePath
@export var from := 0.0
@export var to := 16.0
## One bay: 4 m of deck along -Z, its top at height 0, with its share of the piles and the rails.
@export var bay: Mesh
## The rail at each corner, which guides trucks onto the bridge: 4 m along -Z, away from the bridge.
@export var wing: Mesh
@export var material: Material
## Width between the rails, and the height of the rails, in metres.
@export var width := 7.2
@export var rail := 0.92

const BAY := 4.0
const ABUTMENT := 1.0  ## The deck reaches this far onto the land at both ends, metres.
const THICKNESS := 0.4
const RAIL_WIDTH := 0.3
const FLARE := 0.36  ## How far the wings turn away from the road, radians.

var _path: TrackPath
var _start := Vector3.ZERO
var _way := Vector3.FORWARD  ## Along the bridge, level.
var _span := 0.0


## Finds its place on the road. Call it before asking anything. Bridges are straight, so the road
## should be straight there too.
func settle() -> void:
	_path = get_node(road) as TrackPath
	_start = _path.point(from)
	var end := _path.point(to)
	_way = ((end - _start) * Vector3(1.0, 0.0, 1.0)).normalized()
	_span = Vector2(end.x - _start.x, end.z - _start.z).length()


## Metres along the bridge (x) and to the right of its middle (y).
func _on_bridge(x: float, z: float) -> Vector2:
	var out := Vector3(x - _start.x, 0.0, z - _start.z)
	return Vector2(out.dot(_way), out.dot(_way.cross(Vector3.UP)))


## 1 where the land lies free under the bridge, 0 where the road rests on it.
func gap_at(x: float, z: float) -> float:
	var spot := _on_bridge(x, z)
	if absf(spot.y) > StageTerrain.CORRIDOR:
		return 0.0
	return smoothstep(ABUTMENT, ABUTMENT + 1.5, spot.x) * smoothstep(ABUTMENT, ABUTMENT + 1.5, _span - spot.x)


func is_over(point: Vector3) -> bool:
	var spot := _on_bridge(point.x, point.z)
	return spot.x >= 0.0 and spot.x <= _span and absf(spot.y) <= width * 0.5 + RAIL_WIDTH


## Height of the deck there.
func deck_height(point: Vector3) -> float:
	return _path.point(from + clampf(_on_bridge(point.x, point.z).x, 0.0, _span)).y


func build() -> Node3D:
	var parts := Node3D.new()
	parts.name = "Bridge"
	var count := roundi(_span / BAY)
	var step := _span / count
	var deck: Array[Transform3D] = []
	var rails: Array[Transform3D] = []
	for i in count:
		var near := _start + _way * step * i
		var far := near + _way * step
		near.y = deck_height(near)
		far.y = deck_height(far)
		var place := Transform3D(Basis.looking_at(far - near), near)
		_add_mesh(parts, "Bay", bay, place.scaled_local(Vector3(1.0, 1.0, step / BAY)))
		deck.append(place.translated_local(Vector3(0.0, -THICKNESS * 0.5, -step * 0.5)))
		for side: float in [-1.0, 1.0]:
			rails.append(place.translated_local(Vector3(side * (width + RAIL_WIDTH) * 0.5, rail * 0.5, -step * 0.5)))
	for at_end: bool in [false, true]:
		var away := _way if at_end else -_way
		var corner := _start + _way * (_span if at_end else 0.0)
		corner.y = deck_height(corner)
		for side: float in [-1.0, 1.0]:
			var place := Transform3D(Basis.looking_at(away), corner)
			place = place.translated_local(Vector3(side * (width + RAIL_WIDTH) * 0.5, 0.0, 0.0)).rotated_local(Vector3.UP, -side * FLARE)
			rails.append(place.translated_local(Vector3(0.0, rail * 0.5, -step * 0.5)))
			_add_mesh(parts, "Wing", wing, place.scaled_local(Vector3(side, 1.0, 1.0)))
	var planks := BoxShape3D.new()
	planks.size = Vector3(width + RAIL_WIDTH * 2.0, THICKNESS, step + 0.02)
	parts.add_child(SolidBody.create("Deck", planks, deck, 0.8, SolidBody.LAYER_WORLD))
	var beam := BoxShape3D.new()
	beam.size = Vector3(RAIL_WIDTH, rail, step + 0.02)
	parts.add_child(SolidBody.create("Rails", beam, rails, 0.05, SolidBody.LAYER_PROPS))
	return parts


func _add_mesh(parts: Node3D, label: String, mesh: Mesh, place: Transform3D) -> void:
	var piece := MeshInstance3D.new()
	piece.name = label
	piece.mesh = mesh
	piece.material_override = material
	piece.transform = place
	parts.add_child(piece, true)
