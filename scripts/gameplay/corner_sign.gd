extends RigidBody3D
## Chevron board that stays frozen until a truck runs into it, then goes flying.
## It never slows the truck down.


func _on_trigger_body_entered(body: Node3D) -> void:
	if freeze and body is PickupTruck and body.linear_velocity.length() > 2.0:
		_launch.call_deferred(body.linear_velocity)


## A frozen body ignores its velocity, so it has to be released first.
func _launch(push: Vector3) -> void:
	freeze = false
	linear_velocity = push * 0.8 + Vector3.UP * (2.0 + push.length() * 0.18)
	angular_velocity = push.cross(Vector3.DOWN) * 0.3 + Vector3.UP * randf_range(-3.0, 3.0)
