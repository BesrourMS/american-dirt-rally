class_name WheelDust
extends Node3D
## Dust and flying dirt from one tyre. PickupTruck tells it how hard the tyre is working.

@onready var _dust: GPUParticles3D = $Dust
@onready var _clods: GPUParticles3D = $Clods


## `dust` and `clods` go from 0 (none) to 1 (as much as the emitters give).
func show_effort(contact: Vector3, dust: float, clods: float) -> void:
	global_position = contact
	_set_flow(_dust, dust)
	_set_flow(_clods, clods)


func _set_flow(particles: GPUParticles3D, flow: float) -> void:
	particles.emitting = flow > 0.03
	if particles.emitting:
		particles.amount_ratio = flow
