class_name StageMap
extends Control
## Draws the map of a stage: the land, the whole route, its start, checkpoints, named stretches
## and finish, and the truck, wherever it is right now.
##
## The land and the route lie on a sheet that is only moved and turned, so they cost next to
## nothing while driving. They are drawn again when the truck has got on a little, or when the
## scale changes. What has to stay upright and the same size, such as numbers, is on top.

## A place on the map was clicked: a distance on the route.
signal place_picked(distance: float)
## The player has moved the map by hand.
signal moved_by_hand

## FOLLOW keeps the truck in the picture and what lies ahead of it at the top. WHOLE shows all
## of the route, north at the top. FREE stays where the player has put it.
enum View { FOLLOW, WHOLE, FREE }

const AHEAD := UiColours.ACCENT
const DRIVEN := Color(0.80, 0.83, 0.86)
const CASING := Color(0.02, 0.025, 0.03, 0.78)
const STRETCH := Color(1.0, 0.74, 0.27, 0.34)
const NO_PICTURE := Color(0.13, 0.15, 0.14)
const TABLE := Color(0.035, 0.043, 0.050)
const FOLLOW_ZOOM := 1.25  ## Pixels per metre.
const FOLLOW_ANCHOR := Vector2(0.5, 0.64)  ## Where the truck is then, as a share of the picture.
const ROUTE_MARGIN := 55.0  ## Metres of land shown around the route.
const CLOSEST := 6.0  ## Pixels per metre.
const DRAG_FROM := 6.0  ## Pixels a finger or mouse has to move before it counts as dragging.
const THIN_ANGLE := 0.05  ## Radians the route may bend between two points of its line,
const THIN_GAP := 30.0  ## and metres between them.
const DASH := Vector2(9.0, 5.0)  ## Length and gap of the dashes on the trail, pixels.
const CHEVRON_GAP := 92.0  ## Pixels between the arrows that show which way the route goes.

const START_ICON := preload("res://assets/ui/icons/map_start.svg")
const FINISH_ICON := preload("res://assets/ui/icons/map_finish.svg")
const CHECK_ICON := preload("res://assets/ui/icons/check.svg")

## For the large map: bigger marks, a number on each, a scale.
@export var is_detailed := false
## Lets the player drag and zoom it.
@export var is_movable := false
@export var view := View.FOLLOW:
	set(new_view):
		view = new_view
		_is_stale = true

## The stretch or gate that the player looks at, as a distance on the route, or -1.
var chosen := -1.0

var _stage: RallyStage
var _rally: RallyDirector
var _route: StageRoute
var _stretches: Array[StageRoute.Stretch] = []
var _trail_parts := PackedVector2Array()
var _corner := Vector2.ZERO  ## From the middle of the stage to the map's corner, metres.
var _line := PackedVector2Array()  ## The route in as few points as its bends allow,
var _distances := PackedFloat32Array()  ## and how far along it each one is.
var _route_area := Rect2()

var _focus := Vector2.ZERO  ## The metres that lie at the anchor,
var _anchor := Vector2.ZERO  ## and where on this control that is, pixels.
var _zoom := 1.0  ## Pixels per metre.
var _turn := 0.0
var _heading := 0.0
var _is_stale := true  ## The view has to jump instead of glide.
var _drawn_zoom := 0.0
var _drawn_progress := -1.0
var _drawn_gate := -1
var _glide: Tween
var _press := Vector2.INF
var _is_dragging := false
var _time := 0.0

var _table := ColorRect.new()  ## What shows beyond the edge of the land.
var _sheet := Node2D.new()
var _picture := TextureRect.new()
var _course := Node2D.new()
var _marks := Control.new()


func _ready() -> void:
	clip_contents = true
	_table.color = TABLE
	_table.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_table.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_table)
	_picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_picture.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_marks.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_marks.set_anchors_preset(Control.PRESET_FULL_RECT)
	_sheet.add_child(_picture)
	_sheet.add_child(_course)
	add_child(_sheet)
	add_child(_marks)
	_course.draw.connect(_draw_course)
	_marks.draw.connect(_draw_marks)
	resized.connect(func() -> void: _is_stale = true)
	visibility_changed.connect(func() -> void: _is_stale = true)
	set_process(_stage != null)


## Shows a stage. `rally` knows the run and the truck on it.
func setup(stage: RallyStage, rally: RallyDirector) -> void:
	_stage = stage
	_rally = rally
	_route = stage.route()
	_corner = Vector2(stage.size) * 0.5
	_stretches = _route.stretches()
	_trail_parts = _route.trail_parts()
	_thin_out_route()
	_picture.texture = load(_route.info.map) if ResourceLoader.exists(_route.info.map) else null
	_picture.size = Vector2(stage.size)
	chosen = -1.0
	_is_stale = true
	_drawn_zoom = 0.0
	set_process(true)


## Forgets the stage, which is about to be removed.
func clear() -> void:
	_stage = null
	_rally = null
	_route = null
	_picture.texture = null
	_line.clear()
	set_process(false)


## Metres of the route behind the truck. Without a run, nothing is.
func progress() -> float:
	return _rally.run.progress if _rally.run else 0.0


# --------------------------------------------------------------------- view

func _process(delta: float) -> void:
	if not is_visible_in_tree() or size.x < 2.0:
		return
	_time += delta
	match view:
		View.FOLLOW: _follow(delta)
		View.WHOLE: _show_whole(delta)
	_sheet.transform = Transform2D(_turn, Vector2(_zoom, _zoom), 0.0, _anchor + (-_focus * _zoom).rotated(_turn))
	_is_stale = false
	var gate := _rally.run.next_gate if _rally.run else -1
	var got_on := absf(progress() - _drawn_progress) * _zoom > 2.0
	if got_on or gate != _drawn_gate or absf(_zoom - _drawn_zoom) > _drawn_zoom * 0.005:
		_drawn_progress = progress()
		_drawn_gate = gate
		_drawn_zoom = _zoom
		_course.queue_redraw()
	_marks.queue_redraw()


func _follow(delta: float) -> void:
	var truck := _rally.truck
	if not truck:
		return
	var place := truck.get_global_transform_interpolated()
	var ahead := Vector2(-place.basis.z.x, -place.basis.z.z)
	if ahead.length() > 0.2:  # Not while it stands on its nose.
		_heading = ahead.angle()
	var share := 1.0 if _is_stale else 1.0 - exp(-5.0 * delta)
	_turn = lerp_angle(_turn, -PI * 0.5 - _heading, share)
	_zoom = lerpf(_zoom, FOLLOW_ZOOM * (1.6 if is_detailed else 1.0), share)
	_anchor = size * FOLLOW_ANCHOR
	_focus = on_map(place.origin)


func _show_whole(delta: float) -> void:
	var share := 1.0 if _is_stale else 1.0 - exp(-9.0 * delta)
	_turn = lerp_angle(_turn, 0.0, share)
	_zoom = lerpf(_zoom, _fitting(_route_area), share)
	_focus = _focus.lerp(_route_area.get_center(), share)
	_anchor = size * 0.5


## Moves and zooms by hand from now on.
func take_over() -> void:
	if view == View.FREE:
		return
	# The anchor goes to the middle, without the picture moving.
	_focus = metres_at(size * 0.5)
	_anchor = size * 0.5
	view = View.FREE
	_is_stale = false
	if _turn != 0.0:
		_glide_to(_focus, _zoom)


## Glides to a place on the route.
func show_place(distance: float) -> void:
	take_over()
	chosen = distance
	_glide_to(on_map(_route.point(distance)), clampf(_zoom, 1.9, 3.0))


## Pixels. Positive numbers show more of the south and east.
func push(way: Vector2) -> void:
	take_over()
	_stop_glide()
	_focus = _on_land(_focus + way.rotated(-_turn) / _zoom)
	moved_by_hand.emit()


## `around` stays where it is on the screen.
func zoom_by(factor: float, around := Vector2.INF) -> void:
	take_over()
	_stop_glide()
	if around == Vector2.INF:
		around = size * 0.5
	var held := metres_at(around)
	_zoom = clampf(_zoom * factor, _fitting(Rect2(Vector2.ZERO, _corner * 2.0)), CLOSEST)
	_focus = _on_land(held - (around - _anchor).rotated(-_turn) / _zoom)
	moved_by_hand.emit()


func _glide_to(place: Vector2, zoom: float) -> void:
	_stop_glide()
	_glide = create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_glide.tween_property(self, "_focus", _on_land(place, zoom), 0.45)
	_glide.tween_property(self, "_zoom", zoom, 0.45)
	_glide.tween_property(self, "_turn", 0.0, 0.45).from(wrapf(_turn, -PI, PI))


func _stop_glide() -> void:
	if _glide:
		_glide.kill()
		_turn = 0.0


func _fitting(area: Rect2) -> float:
	return minf(size.x / area.size.x, size.y / area.size.y)


## The nearest place to look at without showing more of the empty table than needed.
func _on_land(place: Vector2, zoom := _zoom) -> Vector2:
	var land := _corner * 2.0
	var margin := (size * 0.5 / zoom).min(land * 0.5)
	return place.clamp(margin, land - margin)


## From the world to metres on the map.
func on_map(spot: Vector3) -> Vector2:
	return Vector2(spot.x, spot.z) + _corner


func metres_at(pixel: Vector2) -> Vector2:
	return _focus + (pixel - _anchor).rotated(-_turn) / _zoom


func pixel_of(place: Vector2) -> Vector2:
	return _anchor + (place - _focus).rotated(_turn) * _zoom


func _gui_input(event: InputEvent) -> void:
	if not is_movable or not _stage:
		return
	if event is InputEventMouseButton:
		match event.button_index:
			MOUSE_BUTTON_LEFT:
				if event.pressed:
					_press = event.position
				elif _press != Vector2.INF:
					if not _is_dragging:
						_pick(event.position)
					_press = Vector2.INF
					_is_dragging = false
			MOUSE_BUTTON_WHEEL_UP when event.pressed:
				zoom_by(1.2, event.position)
			MOUSE_BUTTON_WHEEL_DOWN when event.pressed:
				zoom_by(1.0 / 1.2, event.position)
		accept_event()
	elif event is InputEventMouseMotion and _press != Vector2.INF:
		_is_dragging = _is_dragging or _press.distance_to(event.position) > DRAG_FROM
		if _is_dragging:
			push(-event.relative)
		accept_event()
	elif event is InputEventMagnifyGesture:
		zoom_by(event.factor, event.position)
		accept_event()
	elif event is InputEventPanGesture:
		push(event.delta * 24.0)
		accept_event()


## The gate or stretch nearest to a click.
func _pick(pixel: Vector2) -> void:
	var places := PackedFloat32Array([0.0])
	for gate in _route.gates:
		places.append(gate.distance)
	for stretch in _stretches:
		places.append((stretch.from + stretch.to) * 0.5)
	var best := -1.0
	var nearest := 24.0
	for distance in places:
		var away := pixel_of(on_map(_route.point(distance))).distance_to(pixel)
		if away < nearest:
			nearest = away
			best = distance
	if best >= 0.0:
		place_picked.emit(best)


# -------------------------------------------------------------------- route

func _thin_out_route() -> void:
	_line.clear()
	_distances.clear()
	var points := _route.line(0.0, _route.length())
	var last_way := Vector2.ZERO
	for i in points.size():
		var here := on_map(points[i])
		var at := minf(i * StageRoute.STEP, _route.length())
		var next := on_map(points[mini(i + 1, points.size() - 1)])
		var way := (next - here).normalized()
		if i == 0 or i == points.size() - 1 or at - _distances[-1] > THIN_GAP or absf(last_way.angle_to(way)) > THIN_ANGLE:
			_line.append(here)
			_distances.append(at)
			last_way = way
	_route_area = Rect2(_line[0], Vector2.ZERO)
	for place in _line:
		_route_area = _route_area.expand(place)
	_route_area = _route_area.grow(ROUTE_MARGIN).intersection(Rect2(Vector2.ZERO, _corner * 2.0))


func _part(from: float, to: float) -> PackedVector2Array:
	var part := PackedVector2Array([on_map(_route.point(from))])
	for i in range(_distances.bsearch(from, false), _distances.size()):
		if _distances[i] >= to:
			break
		part.append(_line[i])
	part.append(on_map(_route.point(to)))
	return part


## On the sheet, in metres: widths are given in pixels and turned into metres.
func _draw_course() -> void:
	if not _stage:
		return
	if not _picture.texture:
		_draw_plain_land()
	var pixel := 1.0 / _zoom
	var bold := 1.25 if is_detailed else 1.0
	var end := _route.length()
	var done := clampf(progress(), 0.0, end)
	for stretch in _stretches:
		if stretch.to > done:
			_course.draw_polyline(_part(maxf(stretch.from, done), stretch.to), STRETCH, 14.0 * bold * pixel)
	_course.draw_polyline(_line, CASING, 7.6 * bold * pixel)
	# What is still ahead comes last: the route may lead over the same road twice.
	if done > 1.0:
		_course.draw_polyline(_part(0.0, done), DRIVEN, 2.6 * bold * pixel)
	if done > end - 1.0:
		return
	var from := done
	for trail in _trail_parts:
		if trail.x > from:
			_course.draw_polyline(_part(from, trail.x), AHEAD, 4.6 * bold * pixel)
		if trail.y > from:
			_draw_dashes(maxf(trail.x, from), trail.y, 4.6 * bold * pixel)
			from = trail.y
	if from < end:
		_course.draw_polyline(_part(from, end), AHEAD, 4.6 * bold * pixel)
	_draw_chevrons(done, end, pixel * bold)


func _draw_dashes(from: float, to: float, width: float) -> void:
	var step := (DASH.x + DASH.y) / _zoom
	var at := from
	while at < to:
		_course.draw_polyline(_part(at, minf(at + DASH.x / _zoom, to)), AHEAD, width)
		at += step


## Small arrows on the line, in the direction of the route.
func _draw_chevrons(from: float, to: float, pixel: float) -> void:
	var step := CHEVRON_GAP / _zoom
	var at := ceilf(from / step + 0.5) * step
	while at < to - step * 0.3:
		var way := _route.direction(at)
		var ahead := Vector2(way.x, way.z)
		var side := ahead.orthogonal()
		var tip := on_map(_route.point(at)) + ahead * 6.0 * pixel
		var arrow := PackedVector2Array([tip, tip - ahead * 12.0 * pixel + side * 7.5 * pixel, tip - ahead * 8.0 * pixel, tip - ahead * 12.0 * pixel - side * 7.5 * pixel])
		_course.draw_colored_polygon(arrow, Color(1.0, 0.86, 0.68))
		at += step


## For a stage whose map has not been baked yet.
func _draw_plain_land() -> void:
	_course.draw_rect(Rect2(Vector2.ZERO, _corner * 2.0), NO_PICTURE)
	for road in _stage.roads():
		var line := PackedVector2Array()
		for i in ceili(road.length() / 6.0) + 1:
			line.append(on_map(road.point(minf(i * 6.0, road.length() - 0.01))))
		_course.draw_polyline(line, Color(0.36, 0.37, 0.36), 7.0)


# -------------------------------------------------------------------- marks

func _draw_marks() -> void:
	if not _stage:
		return
	var font := get_theme_font(&"font", &"Caption")
	if is_detailed:
		for stretch in _stretches:
			_draw_diamond(stretch)
	var next := _rally.run.next_gate if _rally.run else 0
	var taken := PackedVector2Array()
	_draw_icon(START_ICON, pixel_of(on_map(_route.point(0.0))), taken)
	# The next one is drawn last, on top of the others.
	for i in range(_route.gates.size() - 1, -1, -1):
		if i != next or not _rally.run:
			_draw_gate(i, next, font, taken)
	if _rally.run and next < _route.gates.size():
		_draw_gate(next, next, font, taken)
	if is_detailed:
		_draw_names(font, taken)
	if chosen >= 0.0:
		_marks.draw_arc(pixel_of(on_map(_route.point(chosen))), 19.0 + sin(_time * 5.0) * 2.0, 0.0, TAU, 40, Color.WHITE, 2.0, true)
	if _rally.truck:
		_draw_truck()
	_draw_north(font)
	if is_detailed:
		_draw_scale(font)


func _draw_diamond(stretch: StageRoute.Stretch) -> void:
	var pixel := pixel_of(on_map(_route.point((stretch.from + stretch.to) * 0.5)))
	if not _is_in_picture(pixel, 12.0):
		return
	for look: Array in [[10.0, CASING], [7.0, _stretch_colour(stretch)]]:
		var reach: float = look[0]
		_marks.draw_colored_polygon(PackedVector2Array([pixel + Vector2(0, -reach), pixel + Vector2(reach, 0), pixel + Vector2(0, reach), pixel + Vector2(-reach, 0)]), look[1])


func _stretch_colour(stretch: StageRoute.Stretch) -> Color:
	return UiColours.MUTED if progress() > stretch.to else UiColours.WARN


## The names of the stretches, each where it covers neither a checkpoint nor another name. From
## far away only the chosen one has room.
func _draw_names(font: Font, gates: PackedVector2Array) -> void:
	const LETTERS := 15
	var used: Array[Rect2] = []
	for pixel in gates:
		used.append(Rect2(pixel, Vector2.ZERO).grow(12.0))
	for stretch in _stretches:
		var middle := (stretch.from + stretch.to) * 0.5
		var is_chosen := absf(chosen - middle) < 1.0
		var pixel := pixel_of(on_map(_route.point(middle)))
		if _zoom < 1.5 and not is_chosen or not _is_in_picture(pixel, 60.0):
			continue
		var width := font.get_string_size(stretch.title, HORIZONTAL_ALIGNMENT_LEFT, -1, LETTERS).x
		var room := Vector2(width, 18.0)
		for corner: Vector2 in [Vector2(20.0, -9.0), Vector2(-20.0 - width, -9.0), Vector2(-width * 0.5, 15.0), Vector2(-width * 0.5, -33.0), Vector2(16.0, 12.0), Vector2(-16.0 - width, 12.0), Vector2(12.0, -30.0)]:  # The chosen one takes the last in any case.
			var place := Rect2(pixel + corner, room)
			var is_free := Rect2(Vector2.ZERO, size).encloses(place) and not used.any(place.intersects)
			if is_free or is_chosen and corner.x == 12.0:
				used.append(place)
				var foot := place.position + Vector2(0.0, 14.0)
				_marks.draw_string_outline(font, foot, stretch.title, HORIZONTAL_ALIGNMENT_LEFT, -1, LETTERS, 7, CASING)
				_marks.draw_string(font, foot, stretch.title, HORIZONTAL_ALIGNMENT_LEFT, -1, LETTERS, _stretch_colour(stretch).lightened(0.35))
				break


func _draw_icon(icon: Texture2D, pixel: Vector2, taken: PackedVector2Array) -> void:
	var reach := 13.0 if is_detailed else 9.0
	if _is_in_picture(pixel, reach):
		_marks.draw_texture_rect(icon, Rect2(pixel - Vector2(reach, reach), Vector2(reach, reach) * 2.0), false)
	taken.append(pixel)


func _draw_gate(index: int, next: int, font: Font, taken: PackedVector2Array) -> void:
	var gate := _route.gates[index]
	var pixel := pixel_of(on_map(gate.place.origin))
	var is_next := index == next and _rally.run != null
	var reach := 11.0 if is_detailed else 8.0
	if is_next:
		reach += 2.0
		if not _is_in_picture(pixel, -reach - 4.0):
			_draw_pointer(pixel, reach, gate, font)
			return
	elif not _is_in_picture(pixel, reach):
		return
	if gate.is_finish:
		if is_next:
			_draw_pulse(pixel, reach)
		_draw_icon(FINISH_ICON, pixel, taken)
		return
	if view == View.WHOLE and not is_detailed and not is_next:  # The small map has no room for numbers.
		_marks.draw_circle(pixel, 3.6, CASING, true, -1.0, true)
		_marks.draw_circle(pixel, 2.4, _gate_colour(index, next), true, -1.0, true)
		return
	# Where the route comes by twice, the numbers stand side by side.
	var way := gate.place.basis.x
	var side := Vector2(way.x, way.z).rotated(_turn).normalized()
	for attempt in 3:
		var is_free := true
		for other in taken:
			is_free = is_free and other.distance_to(pixel) > reach * 1.9
		if is_free:
			break
		pixel += side * reach * 2.1
	taken.append(pixel)
	if is_next:
		_draw_pulse(pixel, reach)
	var colour := _gate_colour(index, next)
	var is_past := _rally.run != null and index < next
	_marks.draw_circle(pixel, reach + 1.6, CASING, true, -1.0, true)
	_marks.draw_circle(pixel, reach, colour if is_past or is_next else UiColours.INK, true, -1.0, true)
	if not is_past and not is_next:
		_marks.draw_arc(pixel, reach - 0.8, 0.0, TAU, 28, colour, 1.6, true)
	if is_past and not index in _rally.run.missed_gates:
		_marks.draw_texture_rect(CHECK_ICON, Rect2(pixel - Vector2(reach, reach) * 0.8, Vector2(reach, reach) * 1.6), false, UiColours.INK)
		return
	var letters := roundi(reach * 1.32)
	var ink := UiColours.INK if is_next or is_past else UiColours.TEXT
	_marks.draw_string(font, pixel + Vector2(-reach * 2.0 + 1.0, letters * 0.36), str(index + 1), HORIZONTAL_ALIGNMENT_CENTER, reach * 4.0, letters, ink)


func _gate_colour(index: int, next: int) -> Color:
	if not _rally.run or index > next:
		return UiColours.TEXT
	if index == next:
		return Color.WHITE
	return UiColours.BAD if index in _rally.run.missed_gates else UiColours.GOOD


func _draw_pulse(pixel: Vector2, reach: float) -> void:
	var beat := fposmod(_time * 0.9, 1.0)
	_marks.draw_arc(pixel, reach + 2.0 + beat * 13.0, 0.0, TAU, 36, Color(UiColours.ACCENT_LETTERS, 1.0 - beat), 2.4, true)


## The next checkpoint is outside the picture: an arrow at the edge points to it.
func _draw_pointer(pixel: Vector2, reach: float, gate: StageRoute.Gate, font: Font) -> void:
	var middle := size * 0.5
	var way := pixel - middle
	var room := middle - Vector2(reach, reach) - Vector2(5.0, 5.0)
	var edge := middle + way * minf(room.x / maxf(absf(way.x), 0.01), room.y / maxf(absf(way.y), 0.01))
	var ahead := way.normalized()
	var side := ahead.orthogonal()
	_marks.draw_colored_polygon(PackedVector2Array([edge + ahead * (reach + 5.0), edge + side * reach * 0.8, edge - side * reach * 0.8]), Color.WHITE)
	_marks.draw_circle(edge, reach, CASING, true, -1.0, true)
	_marks.draw_circle(edge, reach - 1.6, Color.WHITE, true, -1.0, true)
	var letters := roundi(reach * 1.25)
	var number := "F" if gate.is_finish else str(_route.gates.find(gate) + 1)
	_marks.draw_string(font, edge + Vector2(-reach * 2.0 + 1.0, letters * 0.36), number, HORIZONTAL_ALIGNMENT_CENTER, reach * 4.0, letters, UiColours.INK)


func _draw_truck() -> void:
	var place := _rally.truck.get_global_transform_interpolated()
	var pixel := pixel_of(on_map(place.origin))
	if not _is_in_picture(pixel, 20.0):
		return
	var ahead := Vector2(-place.basis.z.x, -place.basis.z.z).rotated(_turn).normalized()
	var side := ahead.orthogonal()
	var reach := 1.2 if is_detailed else 1.0
	_marks.draw_circle(pixel, 17.0 * reach, Color(1.0, 1.0, 1.0, 0.16), true, -1.0, true)
	for look: Array in [[1.34, UiColours.INK], [1.0, Color.WHITE]]:
		var grown: float = reach * look[0]
		_marks.draw_colored_polygon(PackedVector2Array([pixel + ahead * 11.0 * grown, pixel - ahead * 8.0 * grown + side * 7.6 * grown, pixel - ahead * 4.0 * grown, pixel - ahead * 8.0 * grown - side * 7.6 * grown]), look[1])


## A needle and an N, which walk round the picture when it turns.
func _draw_north(font: Font) -> void:
	var up := Vector2.UP.rotated(_turn)
	var middle := Vector2(size.x - 20.0, 21.0) if not is_detailed else Vector2(size.x - 34.0, 36.0)
	var reach := 13.0 if not is_detailed else 20.0
	_marks.draw_circle(middle, reach, Color(UiColours.INK, 0.62), true, -1.0, true)
	var side := up.orthogonal()
	_marks.draw_colored_polygon(PackedVector2Array([middle + up * reach * 0.92, middle + up * reach * 0.38 + side * reach * 0.3, middle + up * reach * 0.38 - side * reach * 0.3]), UiColours.ACCENT)
	var letters := roundi(reach * 0.95)
	_marks.draw_string(font, middle - up * reach * 0.22 + Vector2(-reach + 1.0, letters * 0.36), "N", HORIZONTAL_ALIGNMENT_CENTER, reach * 2.0, letters, UiColours.TEXT)


func _draw_scale(font: Font) -> void:
	var metres := 500.0
	for step: float in [200.0, 100.0, 50.0, 20.0]:
		if metres * _zoom > 190.0:
			metres = step
	var left := Vector2(20.0, size.y - 18.0)
	var right := left + Vector2(metres * _zoom, 0.0)
	_marks.draw_polyline(PackedVector2Array([left + Vector2(0, -7), left, right, right + Vector2(0, -7)]), CASING, 5.0)
	_marks.draw_polyline(PackedVector2Array([left + Vector2(0, -7), left, right, right + Vector2(0, -7)]), UiColours.TEXT, 2.0)
	var text := "%d m" % roundi(metres)
	_marks.draw_string_outline(font, left + Vector2(8, -8), text, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, 6, CASING)
	_marks.draw_string(font, left + Vector2(8, -8), text, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, UiColours.TEXT)


func _is_in_picture(pixel: Vector2, margin: float) -> bool:
	return Rect2(Vector2.ZERO, size).grow(margin).has_point(pixel)
