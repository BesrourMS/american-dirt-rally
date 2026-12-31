@tool
class_name Floodwater
extends StillWater
## The water of a swamp: it stands at the height of the node over all land that lies lower, on the
## stage and beyond its border. Its depth follows from the land alone, so hollows, canals and wheel
## tracks fill up by themselves.

const REACH := 2600.0  ## Metres from the middle of the stage to the end of the water.
const SQUARES := 40  ## The sheet is divided this often in both directions, for exact distances.


func depth_at(point: Vector3) -> float:
	return maxf(position.y - point.y, 0.0)


func build_surface(_terrain: StageTerrain) -> MeshInstance3D:
	var sheet := PlaneMesh.new()
	sheet.size = Vector2.ONE * REACH * 2.0
	sheet.subdivide_width = SQUARES
	sheet.subdivide_depth = SQUARES
	var surface := MeshInstance3D.new()
	surface.name = "Water"
	surface.mesh = sheet
	surface.material_override = _suited_material()
	surface.position = position
	surface.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return surface


## With glow, the Compatibility renderer keeps the picture at a quarter of its brightness, and before
## Godot 4.6 a shader that reads the picture gets it like that.
func _suited_material() -> Material:
	var mood := get_node_or_null(^"../WorldEnvironment") as WorldEnvironment
	var is_dimmed: bool = RenderingServer.get_current_rendering_method() == "gl_compatibility" and Engine.get_version_info().hex < 0x040600
	if not is_dimmed or not mood or not mood.environment.glow_enabled:
		return material
	var brighter := material.duplicate() as ShaderMaterial
	brighter.set_shader_parameter(&"screen_scale", 4.0)
	return brighter
