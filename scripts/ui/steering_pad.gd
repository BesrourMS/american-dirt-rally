@tool
class_name SteeringPad
extends Control
## Steering with the left thumb: the farther the finger is from the middle, the more the wheels
## turn. It may slide from one side to the other without letting go.

const FULL_AT := 78.0  ## Pixels from the middle at which the wheel is turned all the way.
const DEAD := 7.0  ## Pixels around the middle that still mean straight on.

@export var left_icon: Texture2D
@export var right_icon: Texture2D

## -1 = all the way to the left, +1 = to the right.
var value := 0.0:
	set(new_value):
		if value != new_value:
			value = new_value
			queue_redraw()
var is_held := false:
	set(now_held):
		if is_held != now_held:
			is_held = now_held
			queue_redraw()

var _half := StyleBoxFlat.new()


## How far a finger at this place turns the wheel.
func value_at(spot: Vector2) -> float:
	var away := spot.x - get_global_rect().get_center().x
	return signf(away) * clampf((absf(away) - DEAD) / (FULL_AT - DEAD), 0.0, 1.0)


func _draw() -> void:
	var half := Vector2(size.x * 0.5 - 4.0, size.y)
	_draw_half(Rect2(Vector2.ZERO, half), left_icon, maxf(-value, 0.0))
	_draw_half(Rect2(Vector2(size.x - half.x, 0.0), half), right_icon, maxf(value, 0.0))
	if is_held:
		var x := size.x * 0.5 + value * FULL_AT
		draw_line(Vector2(x, 10.0), Vector2(x, size.y - 10.0), UiColours.TEXT, 3.0, true)


func _draw_half(area: Rect2, icon: Texture2D, share: float) -> void:
	_half.set_corner_radius_all(14)
	_half.set_border_width_all(2)
	_half.bg_color = Color(UiColours.INK, 0.50).lerp(Color(UiColours.ACCENT, 0.85), share)
	_half.border_color = Color(1.0, 1.0, 1.0, 0.28)
	draw_style_box(_half, area)
	if icon:
		draw_texture_rect(icon, Rect2(area.get_center() - Vector2.ONE * 30.0, Vector2.ONE * 60.0), false, UiColours.TEXT)
