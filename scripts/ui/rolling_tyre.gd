class_name RollingTyre
extends Control
## A small tyre that rolls while something is being loaded.

const LUGS := 12
const SPEED := 5.0  ## Radians per second.

@export var colour := Color(0.93, 0.62, 0.13)

var _angle := 0.0


func _process(delta: float) -> void:
	if is_visible_in_tree():
		_angle = fposmod(_angle + SPEED * delta, TAU)
		queue_redraw()


func _draw() -> void:
	var middle := size * 0.5
	var radius := minf(size.x, size.y) * 0.5
	draw_arc(middle, radius * 0.72, 0.0, TAU, 40, colour, radius * 0.26, true)
	for i in LUGS:
		var way := Vector2.from_angle(_angle + i * TAU / LUGS)
		draw_line(middle + way * radius * 0.82, middle + way * radius, colour, radius * 0.24, true)
	for i in 5:
		draw_circle(middle + Vector2.from_angle(_angle + i * TAU / 5.0) * radius * 0.30, radius * 0.09, colour)
