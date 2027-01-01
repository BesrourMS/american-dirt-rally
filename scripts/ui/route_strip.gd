class_name RouteStrip
extends Control
## The whole route pulled straight: how much is done, where the checkpoints are, which parts
## lead over the trail, and how far the truck has come.

const AHEAD := Color(1.0, 1.0, 1.0, 0.20)
const TRAIL := Color(1.0, 0.74, 0.27, 0.50)
const DONE := UiColours.ACCENT
const BAR := 5.0  ## Height of the bar, pixels.
const TICK := 11.0

var _route: StageRoute
var _rally: RallyDirector
var _trail_parts := PackedVector2Array()
var _shown_progress := -1.0
var _shown_gate := -2


func _ready() -> void:
	resized.connect(queue_redraw)
	set_process(_route != null)


func setup(route: StageRoute, rally: RallyDirector) -> void:
	_route = route
	_rally = rally
	_trail_parts = route.trail_parts()
	set_process(true)
	queue_redraw()


func clear() -> void:
	_route = null
	_rally = null
	set_process(false)


func _process(_delta: float) -> void:
	var progress := _rally.run.progress if _rally.run else 0.0
	var gate := _rally.run.next_gate if _rally.run else -1
	if gate != _shown_gate or absf(progress - _shown_progress) * size.x / _route.length() > 0.4:
		_shown_progress = progress
		_shown_gate = gate
		queue_redraw()


func _draw() -> void:
	if not _route:
		return
	var middle := roundf(size.y * 0.5)
	var scale_x := (size.x - 12.0) / _route.length()
	var done := clampf(_shown_progress, 0.0, _route.length())
	draw_rect(Rect2(6.0, middle - BAR * 0.5, size.x - 12.0, BAR), AHEAD)
	for part in _trail_parts:
		draw_rect(Rect2(6.0 + part.x * scale_x, middle - BAR * 0.5, (part.y - part.x) * scale_x, BAR), TRAIL)
	draw_rect(Rect2(6.0, middle - BAR * 0.5, done * scale_x, BAR), DONE)
	for i in _route.gates.size():
		var gate := _route.gates[i]
		var x := roundf(6.0 + gate.distance * scale_x)
		if gate.is_finish:
			for row in 4:
				for column in 2:
					var square := UiColours.TEXT if (row + column) % 2 == 0 else UiColours.INK
					draw_rect(Rect2(x - 2.0 + column * 4.0, middle - 8.0 + row * 4.0, 4.0, 4.0), square)
			continue
		var colour := UiColours.TEXT
		if _rally.run and i < _shown_gate:
			colour = UiColours.BAD if i in _rally.run.missed_gates else UiColours.GOOD
		draw_rect(Rect2(x - 1.0, middle - TICK * 0.5, 2.0, TICK), colour)
	var here := 6.0 + done * scale_x
	draw_colored_polygon(PackedVector2Array([Vector2(here, middle + 2.0), Vector2(here - 6.5, middle - 10.0), Vector2(here + 6.5, middle - 10.0)]), UiColours.INK)
	draw_colored_polygon(PackedVector2Array([Vector2(here, middle), Vector2(here - 5.0, middle - 9.0), Vector2(here + 5.0, middle - 9.0)]), Color.WHITE)
