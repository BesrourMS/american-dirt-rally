class_name Workshop
extends Node3D
## The barn with the turntable. It shows one truck, turns it, and moves the camera around it.
##
## The truck is the very scene that is driven, with its processing switched off. The camera stays
## at the front of the barn: the truck turns, not the room.

## Where to look from: how far the turntable has turned and how high the camera is, in degrees;
## how near it is, as a share of the distance from which the whole truck fits; and what it looks
## at, as shares of the truck's half length and height.
const VIEWS := {
	&"front": [146.0, 7.0, 1.0, Vector2(0.0, 0.42)],
	&"side": [90.0, 4.0, 1.0, Vector2(0.0, 0.42)],
	&"rear": [-34.0, 9.0, 1.0, Vector2(0.0, 0.42)],
	&"wheel": [116.0, 3.0, 0.42, Vector2(-0.56, 0.27)],
	&"cab": [112.0, 11.0, 0.52, Vector2(-0.12, 0.70)],
	&"bed": [38.0, 24.0, 0.62, Vector2(0.52, 0.52)],
}
const AUTO_TURN := 7.0  ## Degrees per second while nobody touches it,
const IDLE_AFTER := 3.5  ## and seconds until that starts.
const DRAG_TURN := 0.35  ## Degrees per pixel.
const DRAG_TILT := 0.12
const LOWEST := 1.0  ## Degrees that the camera may look down.
const HIGHEST := 38.0
const NEAREST := 0.36  ## Shares of the distance from which the whole truck fits.
const FARTHEST := 1.12
const GLIDE := 5.0  ## How quickly the camera follows what is asked of it, per second.
const STEERING := 0.24  ## The front wheels point a little to the side, radians.
const DROP := 0.085  ## Metres a truck sinks into its springs when it is set down.

## Share of the picture's width that panels cover on its right, and of its height at the bottom.
var covered := 0.0
var covered_below := 0.0

var _truck: PickupTruck
var _half := Vector2(2.6, 1.9)  ## Half length and height of the truck, metres.
var _turn := 146.0  ## Where the turntable is, degrees,
var _turn_goal := 146.0  ## and where it is going.
var _tilt := 7.0
var _tilt_goal := 7.0
var _near := 1.0
var _near_goal := 1.0
var _aim := Vector2(0.0, 0.42)
var _aim_goal := Vector2(0.0, 0.42)
var _idle := 0.0
var _raised := 0.0
var _setting_down: Tween

@onready var _table: Node3D = $Turntable
@onready var _camera: Camera3D = $Camera
@onready var _floor: ShaderMaterial = ($Floor as MeshInstance3D).get_active_material(0)


## The truck on the turntable.
func truck() -> PickupTruck:
	return _truck


## Puts another truck on the turntable.
func show_truck(scene: PackedScene) -> void:
	if _truck:
		_table.remove_child(_truck)
		_truck.queue_free()
	_truck = scene.instantiate()
	_truck.process_mode = Node.PROCESS_MODE_DISABLED
	_truck.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	_truck.get_node("Audio").free()  # Nothing to hear: it only stands there.
	_table.add_child(_truck)
	for lamp: SpotLight3D in _truck.find_children("*", "SpotLight3D"):
		lamp.hide()
	var box := (_truck.get_node("Body") as MeshInstance3D).get_aabb()
	_half = Vector2(box.size.z * 0.5, box.end.y)
	_set_raised(DROP)
	if _setting_down:
		_setting_down.kill()
	_setting_down = create_tween()
	_setting_down.tween_method(_set_raised, DROP, 0.0, 0.9).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)
	_turn -= 70.0  # It comes round into the light.


func look_from(view: StringName) -> void:
	var place: Array = VIEWS[view]
	_turn_goal = _turn + wrapf(place[0] - _turn, -180.0, 180.0)
	_tilt_goal = place[1]
	_near_goal = place[2]
	_aim_goal = place[3]
	_idle = 0.0 if view == &"front" else -8.0  # Time to look at a part.


## Turned with a mouse or a finger, in pixels.
func drag(way: Vector2) -> void:
	_turn_goal += way.x * DRAG_TURN * lerpf(0.5, 1.0, _near)
	_tilt_goal = clampf(_tilt_goal + way.y * DRAG_TILT, LOWEST, HIGHEST)
	_idle = 0.0


func zoom_by(factor: float) -> void:
	_near_goal = clampf(_near_goal / factor, NEAREST, FARTHEST)
	_idle = minf(_idle, 0.0)


func _process(delta: float) -> void:
	_idle += delta
	if _idle > IDLE_AFTER:
		_turn_goal += AUTO_TURN * delta
	var share := 1.0 - exp(-GLIDE * delta)
	_turn = lerpf(_turn, _turn_goal, share)
	_tilt = lerpf(_tilt, _tilt_goal, share)
	_near = lerpf(_near, _near_goal, share)
	_aim = _aim.lerp(_aim_goal, share)
	_table.rotation.y = deg_to_rad(_turn)
	_floor.set_shader_parameter(&"turned", _table.rotation.y)
	_place_camera()


## Goes there at once, for a photograph.
func hurry() -> void:
	_turn = _turn_goal
	_tilt = _tilt_goal
	_near = _near_goal
	_aim = _aim_goal
	if _setting_down:
		_setting_down.kill()
	_set_raised(0.0)
	_process(0.0)


func _place_camera() -> void:
	var picture := get_viewport().get_visible_rect().size
	var wide := tan(deg_to_rad(_camera.fov) * 0.5) * picture.x / maxf(picture.y, 1.0)  # Half of what it sees at one metre.
	var high := tan(deg_to_rad(_camera.fov) * 0.5)
	var free := 1.0 - covered
	# Far enough for the truck to fit between the edge and the panel, whichever way it stands.
	var whole := maxf(_half.x * 1.20 / (wide * free), _half.y * 0.72 / (high * (1.0 - covered_below))) + _half.x * 0.30
	var distance := whole * _near
	var target := _table.basis * Vector3(0.0, 0.0, _aim.x * _half.x) + Vector3.UP * _aim.y * _half.y
	var tilt := deg_to_rad(_tilt)
	_camera.position = target + Vector3(0.0, sin(tilt), cos(tilt)) * distance
	_camera.rotation = Vector3(-tilt, 0.0, 0.0)
	# The truck moves to the middle of what the panels leave free.
	_camera.position += _camera.basis * Vector3(wide * covered, -high * covered_below, 0.0) * distance


func _set_raised(height: float) -> void:
	_raised = height
	_truck.position.y = height
	_truck.pose_at_rest(STEERING, height)
