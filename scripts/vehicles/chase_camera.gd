class_name ChaseCamera
extends Camera3D
## Third-person camera that trails the truck and swings towards where it is going.
##
## Everything it follows is smoothed on its own: heading, height, slope, distance and
## field of view. That keeps bumps in the truck and out of the picture.

## The truck to follow, or null while there is none.
var target: PickupTruck:
	set(truck):
		target = truck
		set_process(target != null)

@export_group("Framing")
@export var distance := 6.4
@export var height := 2.2
@export var look_height := 1.25
## Extra distance at top speed, and while the truck is in the air.
@export var speed_distance := 0.9
@export var air_distance := 1.3
@export var base_fov := 60.0
@export var top_speed_fov := 80.0

@export_group("Motion")
## How quickly the camera swings behind the truck.
@export var turn_response := 4.5
## 0 = always behind the tail, 1 = always along the direction of travel.
@export_range(0.0, 1.0) var follow_slide := 0.5
## How far, in metres, the view leans into a corner to show more of it.
@export var corner_look := 1.3
## Seconds taken to follow changes in height. Higher values ignore more bumps.
@export var height_smoothing := 0.24
## How much of a hill's slope the camera tilts with.
@export_range(0.0, 1.0) var follow_slope := 0.45

const MIN_CLEARANCE := 1.1  ## Never closer to the ground than this, metres.
## After a teleport the interpolated position can lag behind for a moment; for this many
## physics ticks the camera uses the real one.
const SNAP_TICKS := 4

var _yaw := 0.0
var _anchor_y := 0.0
var _anchor_speed := 0.0
var _slope := 0.0
var _lean := 0.0
var _extra_distance := 0.0
var _lift := 0.0
var _snap_tick := 0


func _ready() -> void:
	# The camera follows the interpolated truck every rendered frame by itself.
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	set_process(target != null)


## Jump straight behind the target, e.g. after a reset. Call it from the physics step.
func snap() -> void:
	var truck := target.global_transform
	_yaw = _yaw_of(-truck.basis.z)
	_anchor_y = truck.origin.y
	_anchor_speed = 0.0
	_slope = 0.0
	_lean = 0.0
	_extra_distance = 0.0
	_lift = 0.0
	fov = base_fov
	_snap_tick = Engine.get_physics_frames()
	_place(truck.origin)


func _process(delta: float) -> void:
	var has_settled := Engine.get_physics_frames() - _snap_tick > SNAP_TICKS
	var truck := target.get_global_transform_interpolated() if has_settled else target.global_transform
	var velocity := target.linear_velocity
	var speed := velocity.length()
	var speed_ratio := clampf(speed / (target.specs.top_speed_kmh / 3.6), 0.0, 1.0)
	var is_flying := target.grounded_wheels == 0 and speed > 5.0

	var desired_yaw := _yaw_of(-truck.basis.z)
	var desired_slope := 0.0
	var desired_lean := 0.0
	if target.forward_speed() > 5.0:
		desired_yaw = lerp_angle(desired_yaw, _yaw_of(velocity), follow_slide)
		# Look towards the inside of the corner.
		desired_lean = clampf(target.angular_velocity.y / 1.2, -1.0, 1.0) * corner_look
		desired_slope = clampf(velocity.y / speed, -0.3, 0.3) * follow_slope
	if is_flying:
		desired_slope = _slope  # Hold the view still during a jump.
	_yaw = lerp_angle(_yaw, desired_yaw, _smooth(turn_response, delta))
	_lean = lerpf(_lean, desired_lean, _smooth(2.5, delta))
	_slope = lerpf(_slope, desired_slope, _smooth(1.4, delta))
	_follow_height(truck.origin.y, delta)

	var extra := speed_ratio * speed_distance + (air_distance if is_flying else 0.0)
	_extra_distance = lerpf(_extra_distance, extra, _smooth(2.0, delta))
	fov = lerpf(fov, lerpf(base_fov, top_speed_fov, pow(speed_ratio, 1.6)), _smooth(3.0, delta))
	_place(truck.origin)


## Critically damped spring: no overshoot, and no jerk when the ground is rough.
func _follow_height(goal: float, delta: float) -> void:
	var omega := 2.0 / height_smoothing
	var offset := _anchor_y - goal
	var drift := (_anchor_speed + omega * offset) * delta
	var decay := exp(-omega * delta)
	_anchor_speed = (_anchor_speed - omega * drift) * decay
	_anchor_y = goal + (offset + drift) * decay


func _place(truck_position: Vector3) -> void:
	var anchor := Vector3(truck_position.x, _anchor_y, truck_position.z)
	var ahead := Vector3(-sin(_yaw), 0.0, -cos(_yaw))
	var left := Vector3(ahead.z, 0.0, -ahead.x)
	var reach := distance + _extra_distance
	var lift := target.specs.camera_lift
	var focus := anchor + Vector3.UP * (look_height + lift)
	var spot := anchor - ahead * reach + Vector3.UP * (height + lift - _slope * reach)
	global_position = _clear_of_ground(focus, spot)
	look_at(focus + ahead * 2.0 + left * _lean)


## Raises the camera over hills that get in the way, easing back down afterwards.
func _clear_of_ground(focus: Vector3, spot: Vector3) -> Vector3:
	var space := get_world_3d().direct_space_state
	var down := PhysicsRayQueryParameters3D.create(spot + Vector3.UP * 12.0, spot + Vector3.DOWN * MIN_CLEARANCE, 1)
	var ground := space.intersect_ray(down)
	var needed := 0.0
	if ground:
		needed = maxf(ground.position.y + MIN_CLEARANCE - spot.y, 0.0)
	_lift = needed if needed > _lift else lerpf(_lift, needed, _smooth(3.0, get_process_delta_time()))
	spot.y += _lift
	var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(focus, spot, 1))
	return focus.lerp(hit.position, 0.9) if hit else spot


func _yaw_of(direction: Vector3) -> float:
	return atan2(-direction.x, -direction.z)


func _smooth(rate: float, delta: float) -> float:
	return 1.0 - exp(-rate * delta)
