class_name Garage
extends CanvasLayer
## Where the player looks at the trucks and picks one. Main opens it over the map or over the menu
## of a stage, and frees it when it closes. It only reports what was picked.

signal chosen(index: int)
signal closed

const KMH_TO_MPH := 0.621371
const METRES_TO_INCHES := 39.37
const METRES_TO_FEET := 3.281
const KILOS_TO_POUNDS := 2.2046
const STRONGEST := 330.0  ## Full bars: horsepower,
const FASTEST := 165.0  ## km/h,
const SLOWEST_SPRINT := 9.0  ## and the seconds to 60 mph at which that bar is empty,
const QUICKEST_SPRINT := 3.6  ## and full.
const TURN_SPEED := 420.0  ## Pixels of dragging that a held key counts for, per second.
const ZOOM_SPEED := 2.0  ## Times closer per second.
const DRAG_FROM := 4.0
const LIT := UiColours.ACCENT_LETTERS
const LEAVE_AFTER := 0.5  ## Seconds between choosing and the garage closing: the engine starts.

var _scenes: Array[PackedScene]
var _trucks: Array[VehicleSpecs]
var _current := 0  ## The truck the player has,
var _shown := -1  ## and the one on the turntable.
var _stage: StageInfo
var _region: RallyRegion
var _records: StageRecords
var _cards: Array[Button] = []
var _shown_in_frame := -1  ## When that truck came.
var _was_shown := false  ## Whether a card was on the turntable already when it was pressed.
var _is_leaving := false
var _press := Vector2.INF

@onready var _picture: TextureRect = %Picture
@onready var _sheet: SubViewport = %Sheet
@onready var _workshop: Workshop = %Workshop
@onready var _panel: Control = %Panel
@onready var _strip: HBoxContainer = %Trucks
@onready var _views: HBoxContainer = %Views
@onready var _choose: Button = %ChooseButton
@onready var _sounds: InterfaceAudio = $Sounds


## Call it before the garage enters the tree. `stage` is what the player drives next, and
## `region` is where that is, or null for the practice stage.
func setup(scenes: Array[PackedScene], trucks: Array[VehicleSpecs], current: int, stage: StageInfo, region: RallyRegion, records: StageRecords) -> void:
	_scenes = scenes
	_trucks = trucks
	_current = current
	_stage = stage
	_region = region
	_records = records


func _ready() -> void:
	_picture.texture = _sheet.get_texture()
	_picture.gui_input.connect(_on_picture_input)
	_panel.resized.connect(_fit)
	get_viewport().size_changed.connect(_fit)
	get_viewport().disable_3d = true  # Nobody sees the stage meanwhile.
	_choose.pressed.connect(_take)
	%BackButton.pressed.connect(close)
	for button: Button in _views.get_children():
		button.pressed.connect(_workshop.look_from.bind(StringName(button.name.to_lower())))
	for i in _trucks.size():
		_add_card(i)
	_join_focus()
	%Hint.text = "Drag: turn     Two fingers: nearer" if TouchScreen.is_used else "Drag, or %s %s %s %s: turn     Wheel, or %s %s: nearer     Left Right: next truck" % [KeyNames.printed(KEY_A), KeyNames.printed(KEY_D), KeyNames.printed(KEY_W), KeyNames.printed(KEY_S), KeyNames.printed(KEY_Q), KeyNames.printed(KEY_E)]
	if TouchScreen.is_used:
		_arrange_for_fingers()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_fit()
	if _trucks.is_empty():
		return  # Opened by itself in the editor.
	_show_truck(_current)
	_workshop.look_from(&"front")
	_cards[_current].grab_focus()
	PanelMotion.enter(_panel, Vector2(1.0, 0.5))


## Larger buttons, and only what helps to choose.
func _arrange_for_fingers() -> void:
	TouchScreen.move_in_from_right(_panel)
	for part: Control in [_strip, _views, $Root/Title, %Hint]:
		TouchScreen.keep_clear(part, true, part == _strip)
	TouchScreen.grow_buttons(_panel)
	TouchScreen.grow_buttons(_views, 42.0)
	_views.position.y -= 12.0
	%Description.hide()
	(_panel.get_node("Rows/Facts") as Control).hide()


func _exit_tree() -> void:
	get_viewport().disable_3d = false


func close() -> void:
	if not _is_leaving:
		_is_leaving = true
		closed.emit()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()
		close()


func _process(delta: float) -> void:
	var way := Vector2(_held(KEY_D) - _held(KEY_A), _held(KEY_W) - _held(KEY_S))
	if way != Vector2.ZERO:
		_workshop.drag(way * Vector2(1.0, 0.6) * TURN_SPEED * delta)
	var nearer := _held(KEY_E) - _held(KEY_Q)
	if nearer != 0.0:
		_workshop.zoom_by(pow(ZOOM_SPEED, nearer * delta))


func _held(key: Key) -> float:
	return 1.0 if Input.is_physical_key_pressed(key) else 0.0


func _on_picture_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		match event.button_index:
			MOUSE_BUTTON_LEFT:
				_press = event.position if event.pressed else Vector2.INF
			MOUSE_BUTTON_WHEEL_UP when event.pressed:
				_workshop.zoom_by(1.1)
			MOUSE_BUTTON_WHEEL_DOWN when event.pressed:
				_workshop.zoom_by(1.0 / 1.1)
	elif event is InputEventMouseMotion and _press != Vector2.INF:
		_workshop.drag(event.relative)
	elif event is InputEventMagnifyGesture:
		_workshop.zoom_by(event.factor)
	elif event is InputEventPanGesture:
		_workshop.drag(-event.delta * 12.0)


## The picture gets as many pixels as the window has there, not as many as the menus count in.
func _fit() -> void:
	var view := get_viewport()
	var room := view.get_visible_rect().size
	_sheet.size = Vector2i(room * view.get_final_transform().get_scale()).max(Vector2i(64, 64))
	_workshop.covered = clampf((_panel.size.x + 24.0) / maxf(room.x, 1.0), 0.0, 0.6)
	_workshop.covered_below = clampf(150.0 / maxf(room.y, 1.0), 0.0, 0.4)  # The cards.


# -------------------------------------------------------------------- cards

func _add_card(index: int) -> void:
	var specs := _trucks[index]
	var card: Button = (%Card as Button).duplicate()
	card.show()
	(card.get_node("Face/Picture") as TextureRect).texture = specs.picture
	(card.get_node("Name") as Label).text = specs.display_name.to_upper()
	(card.get_node("Mine") as Control).visible = index == _current
	card.focus_entered.connect(_show_truck.bind(index))
	card.focus_entered.connect((card.get_node("Name") as Label).add_theme_color_override.bind("font_color", LIT))
	card.focus_exited.connect((card.get_node("Name") as Label).add_theme_color_override.bind("font_color", UiColours.TEXT))
	card.gui_input.connect(_on_card_input.bind(index))
	card.pressed.connect(_on_card_pressed.bind(index))
	_strip.add_child(card)
	_cards.append(card)


## The arrow keys go from card to card, and only from there to the buttons.
func _join_focus() -> void:
	for i in _cards.size():
		var card := _cards[i]
		var next: Control = _cards[i + 1] if i + 1 < _cards.size() else _choose
		card.focus_neighbor_right = card.get_path_to(next)
		card.focus_neighbor_left = card.get_path_to(_cards[maxi(i - 1, 0)])
		card.focus_neighbor_top = card.get_path_to(_views.get_child(0))


## The first click on a card puts the truck on the turntable, the next one takes it.
func _on_card_input(event: InputEvent, index: int) -> void:
	# The same click has already given the card the focus, and with it shown the truck.
	if event.is_pressed() and not event.is_echo():
		_was_shown = index == _shown and _shown_in_frame != Engine.get_process_frames()


func _on_card_pressed(index: int) -> void:
	if _was_shown:
		_take()
	else:
		_show_truck(index)


func _show_truck(index: int) -> void:
	if index == _shown or _is_leaving:
		return
	_shown = index
	_shown_in_frame = Engine.get_process_frames()
	_workshop.show_truck(_scenes[index])
	_workshop.look_from(&"front")
	var specs := _trucks[index]
	%TruckName.text = specs.display_name.to_upper()
	%Style.text = specs.body_style
	%Description.text = specs.description
	%EngineName.text = specs.engine_name
	_show_stats(specs, _trucks[_current])
	_show_drive(specs)
	%Weight.text = "%s lb" % _thousands(roundi(_workshop.truck().mass * KILOS_TO_POUNDS / 10.0) * 10)
	%Tyres.text = "%d in" % roundi(specs.wheel_radius * 2.0 * METRES_TO_INCHES)
	%Springs.text = "%d in" % roundi(specs.suspension_length * METRES_TO_INCHES)
	%Circle.text = "%d ft" % roundi(specs.turning_circle * METRES_TO_FEET)
	_show_times(specs)
	for button: Control in [_choose, %BackButton]:
		button.focus_neighbor_left = button.get_path_to(_cards[index])
	for button: Control in _views.get_children():
		button.focus_neighbor_bottom = button.get_path_to(_cards[index])
	_choose.text = "KEEP THIS TRUCK" if index == _current else "TAKE THIS TRUCK"


func _show_stats(specs: VehicleSpecs, mine: VehicleSpecs) -> void:
	%Power.text = "%d hp" % specs.engine_power
	%Speed.text = "%d mph" % roundi(specs.top_speed_kmh * KMH_TO_MPH)
	%Sprint.text = "%.1f s to 60 mph" % specs.zero_to_sixty
	%Handling.text = "%.1f" % (specs.handling() * 10.0)
	%OffRoad.text = "%.1f" % (specs.off_road() * 10.0)
	%Legend.visible = specs != mine
	%Legend.text = "White marks: %s, your truck" % mine.display_name
	var bars := { "Power": _power_of, "Speed": _speed_of, "Sprint": _sprint_of, "Handling": _handling_of, "OffRoad": _off_road_of }
	for stat: String in bars:
		var share: Callable = bars[stat]
		(get_node("%%%sBar" % stat) as StatBar).show_value(share.call(specs), share.call(mine) if specs != mine else -1.0)


func _power_of(specs: VehicleSpecs) -> float: return specs.engine_power / STRONGEST
func _speed_of(specs: VehicleSpecs) -> float: return specs.top_speed_kmh / FASTEST
func _sprint_of(specs: VehicleSpecs) -> float: return inverse_lerp(SLOWEST_SPRINT, QUICKEST_SPRINT, specs.zero_to_sixty)
func _handling_of(specs: VehicleSpecs) -> float: return specs.handling()
func _off_road_of(specs: VehicleSpecs) -> float: return specs.off_road()


## Three lamps, like the ones on the dashboard: 4x4 and the two differential locks.
func _show_drive(specs: VehicleSpecs) -> void:
	var has := { "FourWheel": specs.has_four_wheel_drive, "RearLock": specs.has_rear_lock, "FrontLock": specs.has_front_lock }
	for part: String in has:
		var lamp := get_node("%" + part) as Control
		lamp.modulate = Color.WHITE if has[part] else Color(1.0, 1.0, 1.0, 0.30)
		(lamp.get_node("Line/State") as Label).text = "YES" if has[part] else "NO"
		(lamp.get_node("Line/State") as Label).add_theme_color_override("font_color", LIT if has[part] else UiColours.MUTED)


## What this truck has to do, and has done, on the stage that comes next.
func _show_times(specs: VehicleSpecs) -> void:
	%Times.visible = _stage != null
	if not _stage:
		return
	var limit := _region.challenge.limit_for(specs) if _region and _region.challenge else 0.0
	var best := _records.best(_stage, specs.display_name)
	%StageName.text = _stage.title
	%Limit.text = "LIMIT  %s" % StageResult.clock(limit) if limit > 0.0 else ""
	%Best.text = "BEST  %s" % (StageResult.clock(best.total()) if best else "-:--.--")


func _take() -> void:
	if _is_leaving:
		return
	_is_leaving = true
	_choose.text = "GOOD CHOICE"
	_choose.grab_focus()
	_sounds.sound(_trucks[_shown].engine_voice.starter)
	await get_tree().create_timer(LEAVE_AFTER).timeout
	chosen.emit(_shown)


static func _thousands(number: int) -> String:
	@warning_ignore("integer_division")  # What stands before the comma.
	return "%d,%03d" % [number / 1000, number % 1000] if number >= 1000 else str(number)
