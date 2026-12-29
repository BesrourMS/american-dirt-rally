class_name RacingHUD
extends CanvasLayer
## In-race display: speed, gear, handbrake, truck name, a stuck hint and the paused label.

const KMH_TO_MPH := 0.621371
## Input actions in the same order as the rows of the key list.
const KEY_ROWS := [["accelerate"], ["brake"], ["steer_left", "steer_right"], ["handbrake"], ["reset_vehicle"], ["switch_truck"], ["pause"]]

const LAMP_OFF := Color(1.0, 1.0, 1.0, 0.28)
const LAMP_ON := Color(1.0, 0.3, 0.16)

var truck: PickupTruck:
	set(new_truck):
		truck = new_truck
		set_process(truck != null)

var _shown_speed := -1
var _shown_gear := 0
var _fade: Tween
var _name_fade: Tween

@onready var _speed: Label = %Speed
@onready var _speed_metric: Label = %SpeedMetric
@onready var _speed_bar: SegmentBar = %SpeedBar
@onready var _gear: Label = %Gear
@onready var _handbrake: Label = %Handbrake
@onready var _controls: Control = %Controls
@onready var _keys: GridContainer = %Keys
@onready var _truck_name: Label = %TruckName
@onready var _stuck_hint: Control = %StuckHint
@onready var _paused: Control = %Paused


func _ready() -> void:
	set_process(truck != null)
	for i in KEY_ROWS.size():
		var label: Label = _keys.get_child(i * 2)
		label.text = _key_names(KEY_ROWS[i])


func _process(_delta: float) -> void:
	var kmh := truck.speed_kmh()
	if roundi(kmh) != _shown_speed:
		_shown_speed = roundi(kmh)
		_speed.text = str(roundi(kmh * KMH_TO_MPH))
		_speed_metric.text = "%d km/h" % _shown_speed
	_speed_bar.value = clampf(kmh / truck.specs.top_speed_kmh, 0.0, 1.0)
	if truck.gear != _shown_gear:
		_shown_gear = truck.gear
		_gear.text = str(truck.gear) if truck.gear > 0 else "R"
	_handbrake.modulate = LAMP_ON if truck.handbrake else LAMP_OFF
	_stuck_hint.visible = truck.is_stuck


func set_paused(is_paused: bool) -> void:
	_stop_fade()
	_paused.visible = is_paused
	_controls.visible = is_paused


## Shows the key list, then fades it out after a few seconds.
func show_controls() -> void:
	_stop_fade()
	_controls.show()
	_fade = create_tween()
	_fade.tween_interval(6.0)
	_fade.tween_property(_controls, "modulate:a", 0.0, 0.8)
	_fade.tween_callback(_controls.hide)


## Shows which truck is being driven, for a moment.
func show_truck_name() -> void:
	if _name_fade:
		_name_fade.kill()
	_truck_name.text = truck.specs.display_name
	_truck_name.modulate.a = 1.0
	_truck_name.show()
	_name_fade = create_tween()
	_name_fade.tween_interval(1.8)
	_name_fade.tween_property(_truck_name, "modulate:a", 0.0, 0.5)
	_name_fade.tween_callback(_truck_name.hide)


func _stop_fade() -> void:
	if _fade:
		_fade.kill()
	_controls.modulate.a = 1.0


## Keys are bound by position, so show what is printed on this keyboard: "W / Up"
## on QWERTY becomes "Z / Up" on AZERTY.
func _key_names(actions: Array) -> String:
	var choices := PackedStringArray()
	for i in InputMap.action_get_events(actions[0]).size():
		var names := PackedStringArray()
		for action: String in actions:
			var event: InputEventKey = InputMap.action_get_events(action)[i]
			var code := event.physical_keycode
			if DisplayServer.get_name() != "headless":  # No keyboard layout to ask there.
				code = DisplayServer.keyboard_get_keycode_from_physical(code)
			names.append(OS.get_keycode_string(code))
		choices.append(" ".join(names))
	return " / ".join(choices)
