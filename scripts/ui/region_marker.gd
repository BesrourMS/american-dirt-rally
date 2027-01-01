class_name RegionMarker
extends BaseButton
## A pin on the map with the name of its region. Its middle is the tip of the pin. It shows a tick
## when the region is won, and a padlock while it is closed.

const READY := UiColours.ACCENT
const LATER := Color(0.55, 0.585, 0.62)
const DONE := UiColours.GOOD
const INK := UiColours.INK
const HEAD := 11.0  ## Radius of the pin's head, pixels.
const HEIGHT := 27.0  ## From its tip to the middle of the head.
const LETTERS := 16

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
	draw_set_transform(tip, 0.0, Vector2(1.0, 0.45))  # The spot on the ground that the pin stands on.
	draw_circle(Vector2.ZERO, 8.0, Color(colour, 0.30), true, -1.0, true)
	draw_arc(Vector2.ZERO, 8.0, 0.0, TAU, 32, Color(colour, 0.9), 1.6, true)
	draw_set_transform(Vector2.ZERO)
	var reach := HEAD + (2.5 if is_lit else 0.0)
	_draw_pin(tip, head, reach + 2.0, Color(INK, 0.95))
	_draw_pin(tip, head, reach, colour)
	draw_circle(head, reach - 2.6, colour if is_lit else INK, true, -1.0, true)
	var symbol := INK if is_lit else colour
	if is_done:
		draw_polyline(PackedVector2Array([head + Vector2(-4.4, 0.3), head + Vector2(-1.4, 3.4), head + Vector2(4.6, -3.6)]), symbol, 2.4, true)
	elif is_locked:
		_draw_padlock(head, symbol)
	else:
		draw_circle(head, 3.4, symbol, true, -1.0, true)
	if _ring >= 0.0:
		draw_arc(head, HEAD + _ring * 46.0, 0.0, TAU, 48, Color(READY.lightened(0.3), 1.0 - _ring), 3.0, true)
	_draw_name(tip.y + 10.0, colour, is_lit)


## The name of the region on a small plate below the pin.
func _draw_name(top: float, colour: Color, is_lit: bool) -> void:
	var font := get_theme_font(&"font", &"Caption")
	var width := font.get_string_size(region.title, HORIZONTAL_ALIGNMENT_LEFT, -1.0, LETTERS).x + 18.0
	var plate := Rect2((size.x - width) * 0.5, top, width, LETTERS + 8.0)
	draw_rect(plate, colour if is_lit else Color(INK, 0.80))
	var line := Vector2(plate.position.x + 9.0, plate.position.y + LETTERS + 1.0)
	draw_string(font, line, region.title, HORIZONTAL_ALIGNMENT_LEFT, -1.0, LETTERS, INK if is_lit else (LATER.lightened(0.15) if is_locked else UiColours.TEXT))


func _draw_padlock(middle: Vector2, colour: Color) -> void:
	draw_rect(Rect2(middle + Vector2(-4.5, -1.0), Vector2(9.0, 6.5)), colour)
	draw_arc(middle + Vector2(0.0, -1.0), 3.0, PI, TAU, 12, colour, 1.8, true)


func _draw_pin(tip: Vector2, head: Vector2, reach: float, colour: Color) -> void:
	draw_colored_polygon(PackedVector2Array([head + Vector2(-reach * 0.88, reach * 0.42), head + Vector2(reach * 0.88, reach * 0.42), tip + Vector2(0.0, (reach - HEAD) * 0.8)]), colour)
	draw_circle(head, reach, colour, true, -1.0, true)
