@tool
class_name RevDial
extends Control
## The rev counter around the speed: a ring that fills up, with a mark every thousand revs and a
## red end.

const START := deg_to_rad(135.0)  ## The ring is open at the bottom.
const SWEEP := deg_to_rad(270.0)
const SMOOTH := 72  ## Points on the full ring.

## Share of the redline that the engine turns at.
@export_range(0.0, 1.0) var value := 0.4:
	set(new_value):
		if not is_equal_approx(value, new_value):
			value = new_value
			queue_redraw()
@export var redline_rpm := 5000.0:
	set(new_redline):
		if not is_equal_approx(redline_rpm, new_redline):
			redline_rpm = new_redline
			queue_redraw()
## From this share on the ring is red.
@export_range(0.0, 1.0) var hot_from := 0.85
@export var thickness := 9.0
@export var colour := UiColours.ACCENT
@export var hot_colour := UiColours.BAD
@export var off_colour := Color(1.0, 1.0, 1.0, 0.14)
@export var mark_colour := Color(1.0, 1.0, 1.0, 0.72)


func _draw() -> void:
	var middle := size * 0.5
	var radius := minf(size.x, size.y) * 0.5 - 26.0
	_draw_part(middle, radius, 0.0, hot_from - 0.006, off_colour)
	_draw_part(middle, radius, hot_from + 0.006, 1.0, Color(hot_colour, 0.42))
	var shown := clampf(value, 0.0, 1.0)
	_draw_part(middle, radius, 0.0, minf(shown, hot_from - 0.006), colour)
	if shown > hot_from:
		_draw_part(middle, radius, hot_from + 0.006, shown, hot_colour)
	_draw_marks(middle, radius)
	# The tip of the ring stands out like a needle.
	var tip := Vector2.from_angle(START + SWEEP * shown)
	draw_line(middle + tip * (radius - thickness * 1.5), middle + tip * (radius + thickness * 0.5), Color.WHITE, 3.0, true)


func _draw_part(middle: Vector2, radius: float, from: float, to: float, part_colour: Color) -> void:
	if to > from:
		draw_arc(middle, radius, START + SWEEP * from, START + SWEEP * to, maxi(roundi(SMOOTH * (to - from)), 2), part_colour, thickness, true)


func _draw_marks(middle: Vector2, radius: float) -> void:
	var font := get_theme_font(&"font", &"Caption")
	var halves := floori(redline_rpm / 500.0)
	for i in halves + 1:
		var share := i * 500.0 / redline_rpm
		var way := Vector2.from_angle(START + SWEEP * share)
		var is_whole := i % 2 == 0
		var inner := radius + thickness * 0.5 + 3.0
		draw_line(middle + way * inner, middle + way * (inner + (6.0 if is_whole else 3.0)), mark_colour if is_whole else Color(mark_colour, 0.35), 2.0 if is_whole else 1.5, true)
		if is_whole:
			var place := middle + way * (radius - thickness - 9.0)
			@warning_ignore("integer_division")  # An even number of half thousands.
			draw_string(font, place + Vector2(-10.0, 5.0), str(i / 2), HORIZONTAL_ALIGNMENT_CENTER, 20.0, 14, hot_colour if share > hot_from else mark_colour)
