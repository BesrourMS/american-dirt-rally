class_name FilmSet
extends Node3D
## A place where the intro is filmed: a piece of a stage, cut out by tools/make_film_sets.gd so that
## it holds only what the cameras see, with the light of the scene around it.

## The Compatibility renderer, which every browser uses, knows no light that bounces back from the
## ground. Its shadows would be black, so the light of the sky is that much stronger there,
@export var plain_ambient := 2.0
## and the whole picture that much brighter.
@export var plain_exposure := 1.1

## The light in the air. Only one set can be lit at a time, so the intro hangs it up when it
## films here.
var air: Environment
## A truck that belongs to the place, for shots without takes.
var star: StuntTruck

@onready var sun: DirectionalLight3D = get_node_or_null("Sun")


func _enter_tree() -> void:
	var holder := get_node_or_null("Air") as WorldEnvironment  # It is a node so that the editor shows it.
	if holder:
		air = holder.environment
		holder.free()
		if RenderingServer.get_current_rendering_method() == "gl_compatibility":
			air = air.duplicate()
			air.ambient_light_energy *= plain_ambient
			air.tonemap_exposure *= plain_exposure
			air.tonemap_agx_contrast = 1.0
			air.adjustment_contrast = 1.0
	if RenderingServer.get_current_rendering_method() == "mobile":
		_lighten_shadows()


## As on a stage: with the Mobile renderer a plant's picture casts its shadow, see StageScenery.
func _lighten_shadows() -> void:
	for plants: GeometryInstance3D in find_children("*", "MultiMeshInstance3D", true, false):
		if plants.get_instance_shader_parameter(&"near_until") != null:
			plants.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


## Called in every frame for the set that is being shown. `time` = seconds since the film came here.
func act(_time: float, _delta: float) -> void:
	pass
