class_name RacingHUD
extends CanvasLayer
## In-race display: speed, gear, revs, drivetrain, handbrake, short messages, advice for
## what lies ahead, and a way out when stuck.

const KMH_TO_MPH := 0.621371
## Input actions in the same order as the rows of the key list.
const KEY_ROWS := [["accelerate"], ["brake"], ["steer_left", "steer_right"], ["handbrake"],
	["toggle_four_wheel"], ["toggle_diff_lock"], ["stage_map"], ["minimap_mode"], ["reset_vehicle"],
	["restart_stage"], ["switch_truck"], ["ignition"], ["pause"]]

## Comes after advice to use 4WD, on a truck that has none.
const NO_FOUR_WHEEL := "This truck has no 4WD: lock the diff and keep it moving."
const CORNER := 30.0  ## From the left edge to the key list, pixels,
const BESIDE_MAP := 300.0  ## and to its place next to the small map.

const LAMP_OFF := UiColours.DIM
const LAMP_ON := UiColours.BAD
const ENGAGED := UiColours.ACCENT_LETTERS

var truck: PickupTruck:
	set(new_truck):
		truck = new_truck
		set_process(truck != null)
		if truck:
			truck.drivetrain.changed.connect(_on_drivetrain_changed)

## Added to the reset hint, such as " (+5 s)".
var reset_cost := ""

var _shown_speed := -1
var _shown_gear := 0
var _fade: Tween
var _message_fade: Tween

@onready var _speed: Label = %Speed
@onready var _speed_metric: Label = %SpeedMetric
@onready var _rev_bar: RevDial = %RevBar
@onready var _rpm: Label = %Rpm
@onready var _drive_mode: Label = %DriveMode
@onready var _diff_lock: Label = %DiffLock
@onready var _gear: Label = %Gear
@onready var _handbrake: Label = %Handbrake
@onready var _controls: Control = %Controls
@onready var _keys: GridContainer = %Keys
@onready var _message: Label = %Message
@onready var _stuck_hint: Label = %StuckHint
@onready var _advice: Control = %Advice
@onready var _advice_title: Label = %AdviceTitle
@onready var _advice_text: Label = %AdviceText


func _ready() -> void:
	set_process(truck != null)
	for i in KEY_ROWS.size():
		var label: Label = _keys.get_child(i * 2)
		label.text = KeyNames.of_all(KEY_ROWS[i])
	if TouchScreen.is_used:
		_make_room_for_thumbs()


## On a phone the dial is smaller and stands above the pedals, and the switches there are also the
## lamps that show what is on.
func _make_room_for_thumbs() -> void:
	TouchScreen.keep_clear($Root)
	$Root/DrivePlate.hide()
	var dial: Control = $Root/Dial
	dial.pivot_offset = dial.size
	dial.scale = Vector2.ONE * 0.62
	dial.position += Vector2(0.0, -164.0)


func _process(_delta: float) -> void:
	var kmh := truck.speed_kmh()
	if roundi(kmh) != _shown_speed:
		_shown_speed = roundi(kmh)
		_speed.text = str(roundi(kmh * KMH_TO_MPH))
		_speed_metric.text = "%d km/h" % _shown_speed
	_rev_bar.redline_rpm = truck.specs.redline_rpm
	_rev_bar.value = truck.engine.rpm / truck.specs.redline_rpm
	_rpm.text = "%d rpm" % (roundi(truck.engine.rpm / 50.0) * 50)
	if truck.gear != _shown_gear:
		_shown_gear = truck.gear
		_gear.text = str(truck.gear) if truck.gear > 0 else "R"
	_handbrake.modulate = LAMP_ON if truck.handbrake else LAMP_OFF
	var drivetrain := truck.drivetrain
	_drive_mode.text = "4WD" if drivetrain.four_wheel else "2WD"
	_drive_mode.modulate = ENGAGED if drivetrain.four_wheel else Color.WHITE
	_diff_lock.modulate = ENGAGED if drivetrain.is_locked else LAMP_OFF
	if truck.is_stuck and not _stuck_hint.visible:
		_stuck_hint.text = _way_out()
	_stuck_hint.visible = truck.is_stuck


func _on_drivetrain_changed() -> void:
	show_message(truck.drivetrain.mode_name())
	_stuck_hint.text = _way_out()


## The next thing to try with a stuck truck.
func _way_out() -> String:
	if TouchScreen.is_used:
		return _way_out_by_touch()
	var reset := "%s: reset%s" % [KeyNames.of("reset_vehicle"), reset_cost]
	if truck.global_basis.y.y < 0.5:
		return reset
	if not truck.drivetrain.four_wheel and truck.specs.has_four_wheel_drive:
		return "Stuck? %s: 4WD" % KeyNames.of("toggle_four_wheel")
	if not truck.drivetrain.is_locked and truck.specs.has_rear_lock:
		return "Stuck? %s: diff lock" % KeyNames.of("toggle_diff_lock")
	return "Rock it: back a little, then full throttle.  %s" % reset


## The same in words that fit the names on the screen.
func _way_out_by_touch() -> String:
	var reset := "touch RESET%s" % reset_cost
	if truck.global_basis.y.y < 0.5:
		return "On its side: %s" % reset
	if not truck.drivetrain.four_wheel and truck.specs.has_four_wheel_drive:
		return "Stuck? Touch 4WD"
	if not truck.drivetrain.is_locked and truck.specs.has_rear_lock:
		return "Stuck? Touch LOCK"
	return "Rock it: back a little, then full gas. Or %s" % reset


## Shows or hides the key list for good. It takes the corner where the small map is otherwise.
func set_paused(is_paused: bool) -> void:
	_stop_fade()
	_controls.visible = is_paused and not TouchScreen.is_used
	_controls.position.x = CORNER


## Shows the key list, beside the small map if that is there, then fades it out after a few seconds.
func show_controls(is_beside_map := false) -> void:
	_stop_fade()
	if TouchScreen.is_used:
		return  # There are no keys.
	_controls.show()
	_controls.position.x = BESIDE_MAP if is_beside_map else CORNER
	_fade = create_tween()
	_fade.tween_interval(6.0)
	_fade.tween_property(_controls, "modulate:a", 0.0, 0.8)
	_fade.tween_callback(_controls.hide)


## Shows what lies ahead and how to take it, until `hide_advice` is called.
func show_advice(title: String, text: String) -> void:
	_advice_title.text = title
	_advice_text.text = KeyNames.fill_in(text)
	if truck and not truck.specs.has_four_wheel_drive and "4WD" in text:
		_advice_text.text += "\n" + NO_FOUR_WHEEL
	_advice_text.visible = text != ""
	_advice.show()


func hide_advice() -> void:
	_advice.hide()


## Shows a few words in the middle of the screen for a moment.
func show_message(text: String) -> void:
	if _message_fade:
		_message_fade.kill()
	_message.text = text
	_message.modulate.a = 1.0
	_message.show()
	_message_fade = create_tween()
	_message_fade.tween_interval(1.8)
	_message_fade.tween_property(_message, "modulate:a", 0.0, 0.5)
	_message_fade.tween_callback(_message.hide)


func _stop_fade() -> void:
	if _fade:
		_fade.kill()
	_controls.modulate.a = 1.0
