@tool
class_name SegmentBar
extends Control
## Slanted block meter, in the style of early-2000s racing games.

@export_range(0.0, 1.0) var value := 0.6:
	set(new_value):
		if not is_equal_approx(value, new_value):
			value = new_value
			queue_redraw()
@export var segments := 24
@export var gap := 3.0
@export var slant := 7.0
@export var colour := Color(0.95, 0.65, 0.16)
@export var hot_colour := Color(0.93, 0.25, 0.12)
## Segments from here on use the hot colour.
@export_range(0.0, 1.0) var hot_from := 0.85
@export var off_colour := Color(1.0, 1.0, 1.0, 0.13)


func _draw() -> void:
	var width := (size.x - slant + gap) / segments
	for i in segments:
		var share := (i + 0.5) / segments
		var x := i * width
		# Blocks grow taller towards the right.
		var top := size.y * (1.0 - lerpf(0.45, 1.0, share))
		var lean := slant * (size.y - top) / size.y
		var block := PackedVector2Array([
			Vector2(x, size.y), Vector2(x + lean, top),
			Vector2(x + lean + width - gap, top), Vector2(x + width - gap, size.y)])
		var lit := hot_colour if share > hot_from else colour
		draw_colored_polygon(block, lit if share <= value else off_colour)
