class_name Spinner
extends Node3D
## Turns evenly about its own Z axis, like the wheel of a windpump in a steady wind.

@export var turns_per_minute := 26.0


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF  # It turns with the pictures.


func _process(delta: float) -> void:
	rotate_object_local(Vector3.BACK, turns_per_minute / 60.0 * TAU * delta)
