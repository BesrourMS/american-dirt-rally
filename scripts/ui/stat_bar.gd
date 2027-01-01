class_name StatBar
extends Control
## A bar for one property of a truck, with a mark where the player's own truck is.

const FILL := UiColours.ACCENT
const EMPTY := Color(1.0, 1.0, 1.0, 0.13)
const GLIDE := 0.45  ## Seconds.

var value := 0.0:  ## From 0 to 1.
	set(new_value):
		value = new_value
		queue_redraw()
## Where the truck is that this one is compared with, or -1.
var other := -1.0:
	set(new_other):
		other = new_other
		queue_redraw()

var _motion: Tween


func show_value(new_value: float, new_other: float) -> void:
	other = new_other
	if _motion:
		_motion.kill()
	_motion = create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_motion.tween_property(self, "value", clampf(new_value, 0.0, 1.0), GLIDE)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), EMPTY)
	draw_rect(Rect2(0.0, 0.0, size.x * value, size.y), FILL)
	if other >= 0.0:
		var x := roundf(size.x * clampf(other, 0.0, 1.0))
		draw_rect(Rect2(x - 3.0, -4.0, 6.0, size.y + 8.0), UiColours.INK)
		draw_rect(Rect2(x - 1.0, -3.0, 2.0, size.y + 6.0), UiColours.TEXT)
