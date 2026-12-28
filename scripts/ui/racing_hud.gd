class_name RacingHUD
extends CanvasLayer
## In-race display. Phase 1 shows speed, a stuck hint and the paused label.

const KMH_TO_MPH := 0.621371
## Input actions in the same order as the rows of the key list.
const KEY_ROWS := [["accelerate"], ["brake"], ["steer_left", "steer_right"], ["handbrake"], ["reset_vehicle"], ["pause"]]

var truck: PickupTruck

@onready var _speed: Label = %Speed
@onready var _speed_metric: Label = %SpeedMetric
@onready var _speed_bar: ProgressBar = %SpeedBar
@onready var _controls: Control = %Controls
@onready var _keys: GridContainer = %Keys
@onready var _stuck_hint: Control = %StuckHint
@onready var _paused: Control = %Paused


func _ready() -> void:
	for i in KEY_ROWS.size():
		var label: Label = _keys.get_child(i * 2)
		label.text = _key_names(KEY_ROWS[i])


func _process(_delta: float) -> void:
	var kmh := truck.speed_kmh()
	_speed.text = str(roundi(kmh * KMH_TO_MPH))
	_speed_metric.text = "%d km/h" % roundi(kmh)
	_speed_bar.value = kmh / truck.specs.top_speed_kmh
	_stuck_hint.visible = truck.is_stuck


func set_paused(is_paused: bool) -> void:
	_paused.visible = is_paused
	_controls.visible = is_paused


## Shows the key list, then fades it out after a few seconds.
func show_controls() -> void:
	_controls.show()
	var tween := create_tween()
	tween.tween_interval(6.0)
	tween.tween_property(_controls, "modulate:a", 0.0, 0.8)
	tween.tween_callback(func() -> void:
		_controls.visible = _paused.visible
		_controls.modulate.a = 1.0)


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
