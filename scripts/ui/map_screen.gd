class_name MapScreen
extends CanvasLayer
## The large map of the stage. It opens over the race, which waits meanwhile, over the pause
## menu and over the menu before the start. The list beside it names everything on the way.

signal closed

const PAN_SPEED := 620.0  ## Pixels per second.
const ZOOM_SPEED := 2.4  ## Times closer per second.
const GATE_ICON := preload("res://assets/ui/icons/flag.svg")
const STRETCH_ICON := preload("res://assets/ui/icons/four_wheel.svg")
const START_ICON := preload("res://assets/ui/icons/map_start.svg")
const FINISH_ICON := preload("res://assets/ui/icons/map_finish.svg")

var _stage: RallyStage
var _rally: RallyDirector
var _entries: Array[Button] = []
var _places := PackedFloat32Array()  ## Where each entry of the list is on the route.

@onready var _map: StageMap = %Map
@onready var _strip: RouteStrip = %Strip
@onready var _list: VBoxContainer = %List
@onready var _advice: Label = %Advice
@onready var _truck_button: Button = %TruckViewButton
@onready var _whole_button: Button = %WholeButton


func _ready() -> void:
	hide()
	set_process(false)
	%CloseButton.pressed.connect(close)
	_truck_button.pressed.connect(_show_truck)
	_whole_button.pressed.connect(_show_whole)
	%CloserButton.pressed.connect(func() -> void: _map.zoom_by(1.45))
	%FartherButton.pressed.connect(func() -> void: _map.zoom_by(1.0 / 1.45))
	_map.place_picked.connect(_on_place_picked)
	if TouchScreen.is_used:
		TouchScreen.keep_clear(%Panel)
		TouchScreen.grow_buttons(%Panel)


func setup(stage: RallyStage, rally: RallyDirector) -> void:
	_stage = stage
	_rally = rally
	_map.setup(stage, rally)
	_strip.setup(stage.route(), rally)
	var info := stage.route().info
	%Title.text = info.title
	_fill_list()


func clear() -> void:
	hide()
	set_process(false)
	_stage = null
	_map.clear()
	_strip.clear()


func open() -> void:
	show()
	set_process(true)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	PanelMotion.enter(%Panel)
	%Hint.text = "Drag: move    Two fingers: zoom" if TouchScreen.is_used else "%s %s %s %s: move    %s %s: zoom    %s: close" % [KeyNames.printed(KEY_W), KeyNames.printed(KEY_A), KeyNames.printed(KEY_S), KeyNames.printed(KEY_D), KeyNames.printed(KEY_Q), KeyNames.printed(KEY_E), KeyNames.of("stage_map")]
	var run := _rally.run
	var length := _stage.route().length()
	%Progress.text = "%d m driven, %d m to go" % [roundi(run.progress), maxi(roundi(length - run.progress), 0)] if run else _stage.route().info.summary()
	_show_states()
	_show_whole()
	var next := _next_entry()
	_entries[next].grab_focus.call_deferred()
	_advice.text = _advice_of(next)


func close() -> void:
	hide()
	set_process(false)
	closed.emit()


func _unhandled_input(event: InputEvent) -> void:
	if visible and (event.is_action_pressed("pause") or event.is_action_pressed("stage_map")):
		get_viewport().set_input_as_handled()  # Or the game would take it for its own key.
		close()


func _process(delta: float) -> void:
	var way := Vector2(_held(KEY_D) - _held(KEY_A), _held(KEY_S) - _held(KEY_W))
	if way != Vector2.ZERO:
		_map.push(way.normalized() * PAN_SPEED * delta)
	var closer := _held(KEY_E) - _held(KEY_Q)
	if closer != 0.0:
		_map.zoom_by(pow(ZOOM_SPEED, closer * delta))


func _held(key: Key) -> float:
	return 1.0 if Input.is_physical_key_pressed(key) else 0.0


func _show_whole() -> void:
	_map.chosen = -1.0
	_map.view = StageMap.View.WHOLE


func _show_truck() -> void:
	_map.chosen = -1.0
	_map.view = StageMap.View.FOLLOW


# --------------------------------------------------------------------- list

func _fill_list() -> void:
	for entry in _entries:
		_list.remove_child(entry)
		entry.queue_free()
	_entries.clear()
	_places.clear()
	var route := _stage.route()
	var rows: Array[Array] = [[0.0, START_ICON, "START", 0.0]]
	for i in route.gates.size() - 1:
		rows.append([route.gates[i].distance, GATE_ICON, "CHECKPOINT %d" % (i + 1), route.gates[i].distance])
	for stretch in route.stretches():
		rows.append([stretch.from, STRETCH_ICON, stretch.title, (stretch.from + stretch.to) * 0.5])
	rows.append([route.length() + 0.1, FINISH_ICON, "FINISH", route.length()])
	rows.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	for row in rows:
		var entry := Button.new()
		entry.theme_type_variation = &"ListEntry"
		entry.icon = row[1]
		entry.text = row[2]
		entry.alignment = HORIZONTAL_ALIGNMENT_LEFT
		entry.expand_icon = true
		entry.custom_minimum_size.y = 42.0 if TouchScreen.is_used else 30.0
		var metres := Label.new()
		metres.name = "Metres"
		metres.theme_type_variation = &"Caption"
		metres.text = "%d m" % roundi(minf(row[0], route.length()))
		metres.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		metres.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		metres.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		metres.offset_right = -10.0
		metres.mouse_filter = Control.MOUSE_FILTER_IGNORE
		entry.add_child(metres)
		if row[1] in [START_ICON, FINISH_ICON]:  # They have colours of their own.
			for state: String in ["normal", "focus", "hover", "pressed", "hover_pressed"]:
				entry.add_theme_color_override("icon_%s_color" % state, Color.WHITE)
		_list.add_child(entry)
		_places.append(row[3])
		entry.pressed.connect(_on_entry_pressed.bind(_entries.size()))
		entry.focus_entered.connect(_on_entry_focused.bind(_entries.size()))
		entry.focus_entered.connect(metres.add_theme_color_override.bind("font_color", UiColours.INK))
		entry.focus_exited.connect(metres.remove_theme_color_override.bind("font_color"))
		_entries.append(entry)


## What is behind the truck is dimmed; a missed checkpoint stays red.
func _show_states() -> void:
	var run := _rally.run
	var gate := 0
	for i in _entries.size():
		var colour := UiColours.TEXT
		var is_gate := _entries[i].icon == GATE_ICON
		if run and is_gate and gate in run.missed_gates:
			colour = UiColours.BAD
		elif run and (gate < run.next_gate if is_gate else _places[i] < run.progress):
			colour = UiColours.GOOD if is_gate else UiColours.MUTED
		elif _entries[i].icon == STRETCH_ICON:
			colour = UiColours.WARN
		gate += 1 if is_gate else 0
		_entries[i].add_theme_color_override("font_color", colour)
		if _entries[i].icon in [GATE_ICON, STRETCH_ICON]:
			_entries[i].add_theme_color_override("icon_normal_color", colour)


## The first entry that is still ahead of the truck.
func _next_entry() -> int:
	if _rally.run:
		for i in _places.size():
			if _places[i] > _rally.run.progress:
				return i
	return 0


func _advice_of(entry: int) -> String:
	for stretch in _stage.route().stretches():
		if stretch.title == _entries[entry].text and absf((stretch.from + stretch.to) * 0.5 - _places[entry]) < 1.0:
			return "%s\n%s" % [stretch.title, KeyNames.fill_in(stretch.advice)]
	return ""


## The arrow keys go through the list; only pressing an entry moves the map there.
func _on_entry_focused(entry: int) -> void:
	_advice.text = _advice_of(entry)
	_map.chosen = _places[entry]


func _on_entry_pressed(entry: int) -> void:
	_entries[entry].grab_focus()
	_map.show_place(_places[entry])


func _on_place_picked(distance: float) -> void:
	for i in _places.size():
		if absf(_places[i] - distance) < 1.0:
			_entries[i].grab_focus()
