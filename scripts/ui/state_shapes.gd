class_name StateShapes
extends Resource
## Outlines of the states on a map 975 units wide and 610 high. Made by tools/build_us_map.py.

const SIZE := Vector2(975.0, 610.0)
const UNITS_PER_RADIAN := 1300.0
const MILES_PER_RADIAN := 3958.8

@export var names: PackedStringArray
@export var ring_states: PackedInt32Array  ## For every ring, the state it belongs to.
@export var rings: Array[PackedVector2Array]  ## A state with islands has several.


func rings_of(state: String) -> Array[PackedVector2Array]:
	var found: Array[PackedVector2Array] = []
	var index := names.find(state)
	for i in rings.size():
		if ring_states[i] == index:
			found.append(rings[i])
	return found


## Longitude and latitude, in degrees, to a place on the map. Albers' equal-area projection
## with the usual settings for the 48 states: 29.5 and 45.5 degrees north, 96 west.
static func project(longitude: float, latitude: float) -> Vector2:
	var place := _on_cone(deg_to_rad(longitude + 96.0), deg_to_rad(latitude))
	var centre := _on_cone(deg_to_rad(-0.6), deg_to_rad(38.7))
	return Vector2(487.5, 305.0) + (place - centre) * UNITS_PER_RADIAN


static func _on_cone(east: float, north: float) -> Vector2:
	var south_line := sin(deg_to_rad(29.5))
	var n := (south_line + sin(deg_to_rad(45.5))) * 0.5
	var c := 1.0 + south_line * (2.0 * n - south_line)
	var radius := sqrt(c - 2.0 * n * sin(north)) / n
	return Vector2(radius * sin(east * n), radius * cos(east * n) - sqrt(c) / n)
