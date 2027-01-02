class_name TouchControls
extends CanvasLayer
## Driving with the fingers: the left thumb steers, the right one has the pedals. Everything here
## only works the actions of the Input Map, as the keys do, so the rest of the game does not know
## where they come from.
##
## While nobody drives it listens for two fingers that move apart, and passes that on as the
## gesture with which the maps and the garage zoom.

## A finger that first touches down here steers, even if it misses the arrows: share of the screen
## from the left edge, and from the top one.
const STEERING_SHARE := Vector2(0.36, 0.66)

var truck: PickupTruck:
	set(new_truck):
		truck = new_truck
		if truck:
			_four_wheel.visible = truck.specs.has_four_wheel_drive
			_diff_lock.visible = truck.specs.has_rear_lock

## Touching the small map opens the large one.
var small_map: Control

var _is_driving := false
var _steering_finger := -1
var _pads := {}  ## Finger -> the TouchPad that it holds.
var _fingers := {}  ## Finger -> where it is, while nobody drives.
var _all: Array[TouchPad] = []

@onready var _root: Control = $Root
@onready var _steering: SteeringPad = %Steering
@onready var _four_wheel: TouchPad = %FourWheel
@onready var _diff_lock: TouchPad = %DiffLock


func _ready() -> void:
	hide()
	set_process(false)
	set_process_input(TouchScreen.is_used)
	for pad: TouchPad in _root.find_children("*", "TouchPad"):
		_all.append(pad)
	if TouchScreen.is_used:
		TouchScreen.keep_clear(_root)


## They are only there while somebody drives, and nobody holds a pedal that is not there.
func set_driving(is_driving: bool) -> void:
	_is_driving = is_driving and TouchScreen.is_used
	visible = _is_driving
	set_process(_is_driving)
	_fingers.clear()
	if not _is_driving:
		_let_go_of_everything()


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_PAUSED or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		_fingers.clear()
		_let_go_of_everything()


func _process(_delta: float) -> void:
	if truck:
		_four_wheel.is_lit = truck.drivetrain.four_wheel
		_diff_lock.is_lit = truck.drivetrain.is_locked


func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if not _is_driving:
			_feel(event.index, event.position, event.is_pressed())
		elif event.is_pressed():
			_put_down(event.index, event.position)
		else:
			_lift(event.index)
	elif event is InputEventScreenDrag:
		if _is_driving:
			_slide(event.index, event.position)
		else:
			_pinch(event.index, event.position)
	elif event is InputEventMouseMotion and event.device == InputEvent.DEVICE_ID_EMULATION and _fingers.size() > 1:
		get_viewport().set_input_as_handled()  # Two fingers zoom. They do not drag as well.


# ----------------------------------------------------------------- driving

func _put_down(finger: int, spot: Vector2) -> void:
	for pad in _all:
		if pad.is_at(spot):
			_hold(finger, pad)
			return
	if small_map and small_map.is_visible_in_tree() and small_map.get_global_rect().has_point(spot):
		_tap(&"stage_map")
		return
	var share := spot / _root.get_viewport_rect().size
	if _steering_finger == -1 and share.x < STEERING_SHARE.x and share.y > STEERING_SHARE.y:
		_steering_finger = finger
		_steering.is_held = true
		_steer(_steering.value_at(spot))


func _slide(finger: int, spot: Vector2) -> void:
	if finger == _steering_finger:
		_steer(_steering.value_at(spot))
	elif _pads.has(finger) and (_pads[finger] as TouchPad).kind == TouchPad.Kind.HOLD and not (_pads[finger] as TouchPad).is_at(spot):
		for pad in _all:  # The thumb slides from one pedal to the other.
			if pad.kind == TouchPad.Kind.HOLD and pad.is_at(spot, 0.0):
				_lift(finger)
				_hold(finger, pad)
				return


func _lift(finger: int) -> void:
	if finger == _steering_finger:
		_steering_finger = -1
		_steering.is_held = false
		_steer(0.0)
	if not _pads.has(finger):
		return
	var pad: TouchPad = _pads[finger]
	_pads.erase(finger)
	if pad in _pads.values():
		return  # Another finger is still on it.
	pad.is_pressed = false
	if pad.kind == TouchPad.Kind.HOLD:
		Input.action_release(pad.action)


func _hold(finger: int, pad: TouchPad) -> void:
	_pads[finger] = pad
	pad.is_pressed = true
	if pad.kind == TouchPad.Kind.HOLD:
		Input.action_press(pad.action)
	else:
		_tap(pad.action)


func _tap(action: StringName) -> void:
	for is_down: bool in [true, false]:
		var press := InputEventAction.new()
		press.action = action
		press.pressed = is_down
		Input.parse_input_event(press)


func _steer(value: float) -> void:
	_steering.value = value
	for side: Array in [[&"steer_left", -value], [&"steer_right", value]]:
		if side[1] > 0.0:
			Input.action_press(side[0], side[1])
		else:
			Input.action_release(side[0])


func _let_go_of_everything() -> void:
	for finger: int in _pads.keys() + [_steering_finger]:
		_lift(finger)


# ------------------------------------------------------------------- menus

func _feel(finger: int, spot: Vector2, is_down: bool) -> void:
	if is_down:
		_fingers[finger] = spot
	else:
		_fingers.erase(finger)


func _pinch(finger: int, spot: Vector2) -> void:
	if not _fingers.has(finger):
		return
	var before := _spread()
	_fingers[finger] = spot
	if _fingers.size() != 2 or before < 1.0:
		return
	var gesture := InputEventMagnifyGesture.new()
	gesture.factor = clampf(_spread() / before, 0.5, 2.0)
	gesture.position = (_fingers.values()[0] + _fingers.values()[1]) * 0.5
	get_viewport().push_input.call_deferred(gesture, true)


func _spread() -> float:
	return _fingers.values()[0].distance_to(_fingers.values()[1]) if _fingers.size() == 2 else 0.0
