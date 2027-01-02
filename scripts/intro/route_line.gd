class_name RouteLine
extends Control
## The way across the country as a line with a stop for every state, and how far the film has come.

const WIDE := 3.0  ## Of the line, pixels.
const DOT := 5.0
const MARKER := 9.0

@export var colour := UiColours.ACCENT
@export var ahead := Color(1.0, 1.0, 1.0, 0.38)

var stops := PackedStringArray():
	set(new_stops):
		stops = new_stops
		queue_redraw()
## In stops: 1.5 is halfway between the second and the third.
var reached := 0.0:
	set(new_reached):
		reached = new_reached
		queue_redraw()


func _draw() -> void:
	if stops.size() < 2:
		return
	var step := size.x / (stops.size() - 1)
	var middle := size.y * 0.5
	var here := Vector2(reached * step, middle)
	draw_line(here, Vector2(size.x, middle), ahead, WIDE, true)
	draw_line(Vector2(0.0, middle), here, colour, WIDE + 1.0, true)
	for i in stops.size():
		draw_circle(Vector2(i * step, middle), DOT, colour if i <= reached + 0.01 else Color(ahead, 0.8), true, -1.0, true)
	# The marker leans forward like the letters of the title.
	var slope := Vector2(MARKER * 0.45, 0.0)
	var up := Vector2(0.0, MARKER)
	var side := Vector2(MARKER * 0.55, 0.0)
	draw_colored_polygon(PackedVector2Array([here - up - side + slope, here - up + side + slope, here + up + side - slope, here + up - side - slope]), colour)
