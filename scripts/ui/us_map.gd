class_name UsMap
extends Control
## Draws the United States: relief, state borders, the rally regions' states, a scale and a
## compass rose. It keeps its proportions and fills the space it gets.

const BORDER := Color(1.0, 1.0, 1.0, 0.13)
const REGION_BORDER := Color(0.96, 0.52, 0.16, 0.75)
const REGION_TINT := Color(0.96, 0.49, 0.12, 0.13)
const LOCKED_TINT := Color(0.0, 0.0, 0.0, 0.30)
const LOCKED_BORDER := Color(1.0, 1.0, 1.0, 0.34)
const CHOSEN_LOCKED_TINT := Color(1.0, 1.0, 1.0, 0.10)
const CHOSEN_TINT := Color(0.96, 0.49, 0.12, 0.40)
const CHOSEN_BORDER := Color(1.0, 0.72, 0.42)
const INK := Color(0.62, 0.655, 0.69, 0.9)
const SCALE_MILES := 500.0

@export var relief: Texture2D
@export var shapes: StateShapes

var regions: Array[RallyRegion]:
	set(new_regions):
		regions = new_regions
		queue_redraw()

## Regions that are not open yet.
var locked := []:
	set(new_regions):
		locked = new_regions
		queue_redraw()

var chosen: RallyRegion:
	set(new_region):
		if chosen != new_region:
			chosen = new_region
			queue_redraw()


func _ready() -> void:
	resized.connect(queue_redraw)


## From map units to pixels of this control.
func placement() -> Transform2D:
	var zoom := minf(size.x / StateShapes.SIZE.x, size.y / StateShapes.SIZE.y)
	return Transform2D(0.0, Vector2(zoom, zoom), 0.0, (size - StateShapes.SIZE * zoom) * 0.5)


func place_of(region: RallyRegion) -> Vector2:
	return placement() * StateShapes.project(region.longitude, region.latitude)


func _draw() -> void:
	var to_screen := placement()
	draw_texture_rect(relief, to_screen * Rect2(Vector2.ZERO, StateShapes.SIZE), false)
	for ring in shapes.rings:
		_outline(to_screen * ring, BORDER, 1.2)
	for region in regions:
		if region != chosen:
			var is_locked := region in locked
			_draw_state(region, to_screen, LOCKED_TINT if is_locked else REGION_TINT, LOCKED_BORDER if is_locked else REGION_BORDER, 1.6)
	if chosen:
		_draw_state(chosen, to_screen, CHOSEN_LOCKED_TINT if chosen in locked else CHOSEN_TINT, CHOSEN_BORDER, 2.6)
	_draw_scale(to_screen)
	_draw_compass(to_screen * Vector2(900.0, 470.0), 26.0)


func _draw_state(region: RallyRegion, to_screen: Transform2D, tint: Color, border: Color, width: float) -> void:
	for ring in shapes.rings_of(region.state):
		var line := to_screen * ring
		draw_colored_polygon(line, tint)
		_outline(line, border, width)


func _outline(ring: PackedVector2Array, colour: Color, width: float) -> void:
	ring.append(ring[0])
	draw_polyline(ring, colour, width, true)


## True to the map: the projection has the same scale nearly everywhere.
func _draw_scale(to_screen: Transform2D) -> void:
	var length := SCALE_MILES / StateShapes.MILES_PER_RADIAN * StateShapes.UNITS_PER_RADIAN * to_screen.get_scale().x
	var left := to_screen * Vector2(556.0, 588.0)
	draw_line(left, left + Vector2(length, 0.0), INK, 1.5)
	for share: float in [0.0, 0.5, 1.0]:
		var tick := left + Vector2(length * share, 0.0)
		draw_line(tick + Vector2(0.0, -5.0), tick, INK, 1.5)
	draw_string(get_theme_font(&"font", &"Caption"), left + Vector2(0.0, -12.0), "%d miles" % roundi(SCALE_MILES), HORIZONTAL_ALIGNMENT_CENTER, length, 14, INK)


func _draw_compass(middle: Vector2, reach: float) -> void:
	for i in 8:
		var point := Vector2.UP.rotated(i * PI / 4.0) * reach * (1.0 if i % 2 == 0 else 0.5)
		var side := point.normalized().orthogonal() * reach * 0.14
		draw_colored_polygon(PackedVector2Array([middle, middle + side + point * 0.2, middle + point]), INK)
		draw_colored_polygon(PackedVector2Array([middle, middle - side + point * 0.2, middle + point]), INK.darkened(0.6))
	draw_string(get_theme_font(&"font", &"Caption"), middle + Vector2(-20.0, -reach - 5.0), "N", HORIZONTAL_ALIGNMENT_CENTER, 40.0, 16, INK)
