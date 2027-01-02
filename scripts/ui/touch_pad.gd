@tool
class_name TouchPad
extends Control
## One of the places for a finger on the screen while driving: a pedal, a lever or a switch.
## TouchControls tells it when it is touched.

enum Kind { HOLD, TAP }

## The input action that it stands for, as in the project's Input Map.
@export var action: StringName
@export var kind := Kind.HOLD  ## Held down like a pedal, or pressed once like a switch.
@export var icon: Texture2D:
	set(new_icon):
		icon = new_icon
		queue_redraw()
@export var caption := "":
	set(new_caption):
		caption = new_caption
		queue_redraw()
@export var letters: Font
@export var is_round := false
@export_range(8.0, 80.0) var icon_size := 44.0

## Something is switched on, such as 4WD.
var is_lit := false:
	set(now_lit):
		if is_lit != now_lit:
			is_lit = now_lit
			queue_redraw()
var is_pressed := false:
	set(now_pressed):
		if is_pressed != now_pressed:
			is_pressed = now_pressed
			queue_redraw()

static var _plates := {}  ## Colour and shape -> StyleBoxFlat.


## Whether a finger at this place means this pad. A little beside it counts as well.
func is_at(spot: Vector2, tolerance := 10.0) -> bool:
	return is_visible_in_tree() and get_global_rect().grow(tolerance).has_point(spot)


func _draw() -> void:
	var fill := Color(UiColours.ACCENT, 0.85) if is_pressed else Color(UiColours.INK, 0.50)
	var edge := UiColours.ACCENT_LETTERS if is_lit else Color(1.0, 1.0, 1.0, 0.28)
	draw_style_box(_plate(fill, edge), Rect2(Vector2.ZERO, size))
	var colour := UiColours.INK if is_pressed else (UiColours.ACCENT_LETTERS if is_lit else UiColours.TEXT)
	var has_caption := caption != "" and letters
	if icon:
		var middle := size * 0.5 - (Vector2(0.0, 9.0) if has_caption else Vector2.ZERO)
		draw_texture_rect(icon, Rect2(middle - Vector2.ONE * icon_size * 0.5, Vector2.ONE * icon_size), false, colour)
	if has_caption:
		draw_string(letters, Vector2(0.0, size.y - 9.0), caption, HORIZONTAL_ALIGNMENT_CENTER, size.x, 14, colour)


func _plate(fill: Color, edge: Color) -> StyleBoxFlat:
	var key := [fill, edge, is_round]
	if not _plates.has(key):
		var plate := StyleBoxFlat.new()
		plate.bg_color = fill
		plate.border_color = edge
		plate.set_border_width_all(2)
		plate.set_corner_radius_all(64 if is_round else 14)
		_plates[key] = plate
	return _plates[key]
