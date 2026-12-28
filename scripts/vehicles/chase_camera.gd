class_name ChaseCamera
extends Camera3D
## Third-person camera that trails the truck and swings towards where it is going.

@export var target: PickupTruck
@export var distance := 6.7
@export var height := 2.25
@export var look_height := 1.25
## How quickly the camera swings behind the truck.
@export var turn_response := 4.5
## 0 = always behind the tail, 1 = always along the direction of travel.
@export_range(0.0, 1.0) var follow_slide := 0.45
@export var base_fov := 62.0
@export var top_speed_fov := 82.0

var _yaw := 0.0
var _anchor_y := 0.0
var _pull_back := 0.0


func _ready() -> void:
	# The camera follows the interpolated truck every rendered frame by itself.
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF


## Jump straight behind the target, e.g. after a reset.
func snap() -> void:
	var truck := target.get_global_transform_interpolated()
	_yaw = _yaw_of(-truck.basis.z)
	_anchor_y = truck.origin.y
	_pull_back = 0.0
	_place(truck.origin)


func _process(delta: float) -> void:
	var truck := target.get_global_transform_interpolated()
	var speed := target.linear_velocity.length()
	var speed_ratio := clampf(speed / (target.specs.top_speed_kmh / 3.6), 0.0, 1.0)

	var desired_yaw := _yaw_of(-truck.basis.z)
	if target.forward_speed() > 5.0:
		var travel_yaw := _yaw_of(target.linear_velocity)
		desired_yaw = lerp_angle(desired_yaw, travel_yaw, follow_slide)
	_yaw = lerp_angle(_yaw, desired_yaw, _smooth(turn_response, delta))
	# Follow height more softly than position, so bumps move the truck and not the view.
	_anchor_y = lerpf(_anchor_y, truck.origin.y, _smooth(9.0, delta))
	_pull_back = lerpf(_pull_back, speed_ratio * 0.9, _smooth(2.0, delta))
	fov = lerpf(fov, lerpf(base_fov, top_speed_fov, speed_ratio * speed_ratio), _smooth(4.0, delta))
	_place(truck.origin)


func _place(truck_position: Vector3) -> void:
	var anchor := Vector3(truck_position.x, _anchor_y, truck_position.z)
	var ahead := Vector3(-sin(_yaw), 0.0, -cos(_yaw))
	var focus := anchor + Vector3.UP * look_height
	var spot := anchor - ahead * (distance + _pull_back) + Vector3.UP * height
	# Keep hills from getting between the camera and the truck.
	var query := PhysicsRayQueryParameters3D.create(focus, spot, 1)
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit:
		spot = focus.lerp(hit.position, 0.9) + Vector3.UP * 0.25
	global_position = spot
	look_at(focus + ahead * 2.0)


func _yaw_of(direction: Vector3) -> float:
	return atan2(-direction.x, -direction.z)


func _smooth(rate: float, delta: float) -> float:
	return 1.0 - exp(-rate * delta)
