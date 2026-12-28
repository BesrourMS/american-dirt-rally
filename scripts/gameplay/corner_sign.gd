extends RigidBody3D
## Chevron board that stays frozen until a truck runs into it, then goes flying.
## It never slows the truck down.


func _on_trigger_body_entered(body: Node3D) -> void:
	if not freeze or not body is PickupTruck:
		return
	var push: Vector3 = body.linear_velocity
	if push.length() < 2.0:
		return
	set_deferred("freeze", false)
	linear_velocity = push * 0.8 + Vector3.UP * (1.5 + push.length() * 0.15)
	angular_velocity = push.cross(Vector3.DOWN) * 0.35
