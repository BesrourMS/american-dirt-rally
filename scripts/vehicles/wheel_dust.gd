class_name WheelDust
extends Node3D
## Dust, flying lumps and spray from one tyre. PickupTruck tells it how hard the tyre works.

@onready var _dust: GPUParticles3D = $Dust
@onready var _clods: GPUParticles3D = $Clods
@onready var _spray: GPUParticles3D = $Spray


## `dust`, `clods` and `spray` go from 0 (none) to 1 (as much as the emitters give).
## `depth` is that of the water: spray flies up from its surface.
func show_effort(contact: Vector3, ground: Ground, dust: float, clods: float, spray: float, depth: float) -> void:
	global_position = contact
	_spray.global_position = contact + Vector3.UP * depth
	if ground:
		(_dust.process_material as ParticleProcessMaterial).color = ground.dust_tint
		(_clods.process_material as ParticleProcessMaterial).color = ground.clod_colour
		(_spray.process_material as ParticleProcessMaterial).color = ground.water_tint
	_set_flow(_dust, dust)
	_set_flow(_clods, clods)
	_set_flow(_spray, spray)


func _set_flow(particles: GPUParticles3D, flow: float) -> void:
	particles.emitting = flow > 0.03
	if particles.emitting:
		particles.amount_ratio = flow
