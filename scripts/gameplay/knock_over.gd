class_name KnockOver
extends RigidBody3D
## A sign, post or barrier that stays frozen until a truck runs into it, then goes flying.
## It never slows the truck down. Calling `stand_up` on the group puts them all back.

const GROUP := &"knock_over"

var _home := Transform3D.IDENTITY


func _ready() -> void:
	add_to_group(GROUP)
	physics_interpolation_mode = PHYSICS_INTERPOLATION_MODE_OFF  # Until it flies.


func stand_up() -> void:
	if freeze:
		return
	freeze = true
	linear_velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	transform = _home
	physics_interpolation_mode = PHYSICS_INTERPOLATION_MODE_OFF


## Shows it standing, or takes it away.
func set_present(is_present: bool) -> void:
	if visible != is_present:
		stand_up()
		visible = is_present


func _on_trigger_body_entered(body: Node3D) -> void:
	if visible and freeze and body is PickupTruck and body.linear_velocity.length() > 2.0:
		_launch.call_deferred(body.linear_velocity)


## A frozen body ignores its velocity, so it has to be released first.
func _launch(push: Vector3) -> void:
	_home = transform
	physics_interpolation_mode = PHYSICS_INTERPOLATION_MODE_ON
	reset_physics_interpolation()
	freeze = false
	linear_velocity = push * 0.8 + Vector3.UP * (2.0 + push.length() * 0.18)
	angular_velocity = push.cross(Vector3.DOWN) * 0.3 + Vector3.UP * randf_range(-3.0, 3.0)
