class_name RegionMarker
extends BaseButton
## A pin on the map with the name of its region. Its middle is the tip of the pin. It shows a tick
## when the region is won, and a padlock while it is closed.

const READY := Color(1.0, 0.68, 0.14)
const LATER := Color(0.66, 0.62, 0.55)
const DONE := Color(0.42, 0.90, 0.40)
const INK := Color(0.10, 0.08, 0.06)
const HEAD := 11.0  ## Radius of the pin's head, pixels.
const HEIGHT := 27.0  ## From its tip to the middle of the head.
const LETTERS := 19

var region: RallyRegion
var is_locked := false:
	set(locked):
		is_locked = locked
		queue_redraw()
var is_done := false:
	set(done):
		is_done = done
		queue_redraw()

var _ring := -1.0  ## How far the ring has run, or -1 without one.
var _shake := 0.0  ## Pixels to the side.


func _ready() -> void:
	size = Vector2(130.0, 78.0)
	focus_mode = Control.FOCUS_ALL
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	for change: Signal in [focus_entered, focus_exited, mouse_entered, mouse_exited]:
		change.connect(queue_redraw)


## The region has just been unlocked: the pin jumps, and a ring runs out from it.
func celebrate() -> void:
	PanelMotion.pop(self, 0.45)
	var ring := create_tween()
	ring.tween_method(_spread_ring, 0.0, 1.0, 0.9).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)


## Someone tries to enter a closed region: the padlock rattles.
func refuse() -> void:
	var rattle := create_tween()
	rattle.tween_method(_rattle, 0.0, 1.0, 0.36)


func _rattle(share: float) -> void:
	_shake = sin(share * TAU * 3.0) * 5.0 * (1.0 - share)
	queue_redraw()


func _spread_ring(share: float) -> void:
	_ring = share if share < 1.0 else -1.0
	queue_redraw()


func put_at(tip: Vector2) -> void:
	position = (tip - Vector2(size.x * 0.5, HEIGHT + HEAD + 6.0)).round()


func _draw() -> void:
	var tip := Vector2(size.x * 0.5, HEIGHT + HEAD + 6.0)
	var head := tip - Vector2(_shake, HEIGHT)
	var is_lit := has_focus() or is_hovered()
	var colour := DONE if is_done else (LATER if is_locked or region.stages.is_empty() else READY)
	var reach := HEAD + (3.0 if is_lit else 0.0)
	_draw_pin(tip, head, reach + 2.5, INK)
	_draw_pin(tip, head, reach, colour.lightened(0.25) if is_lit else colour)
	if is_done:
		draw_polyline(PackedVector2Array([head + Vector2(-5.0, 0.0), head + Vector2(-1.5, 4.0), head + Vector2(5.5, -4.5)]), INK, 3.0, true)
	elif is_locked:
		_draw_padlock(head)
	else:
		draw_circle(head, reach * 0.42, INK)
	if _ring >= 0.0:
		draw_arc(head, HEAD + _ring * 46.0, 0.0, TAU, 48, Color(READY.lightened(0.3), 1.0 - _ring), 4.0, true)
	var font := get_theme_default_font()
	var line := Vector2(0.0, tip.y + LETTERS + 2.0)
	draw_string_outline(font, line, region.title, HORIZONTAL_ALIGNMENT_CENTER, size.x, LETTERS, 8, INK)
	draw_string(font, line, region.title, HORIZONTAL_ALIGNMENT_CENTER, size.x, LETTERS, Color.WHITE if is_lit else (LATER.lightened(0.25) if is_locked else Color(0.96, 0.91, 0.82)))


func _draw_padlock(middle: Vector2) -> void:
	draw_rect(Rect2(middle + Vector2(-5.5, -1.0), Vector2(11.0, 8.0)), INK)
	draw_arc(middle + Vector2(0.0, -1.0), 3.8, PI, TAU, 12, INK, 2.4, true)


func _draw_pin(tip: Vector2, head: Vector2, reach: float, colour: Color) -> void:
	draw_colored_polygon(PackedVector2Array([head + Vector2(-reach * 0.88, reach * 0.42), head + Vector2(reach * 0.88, reach * 0.42), tip + Vector2(0.0, (reach - HEAD) * 0.8)]), colour)
	draw_circle(head, reach, colour, true, -1.0, true)
