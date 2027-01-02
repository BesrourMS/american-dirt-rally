class_name PictureQuality
extends Node
## How much of the picture the graphics card has to work out. High is what the project settings
## and the stages say; the lower levels leave things out. On "auto" the game starts high and goes
## down a level by itself when the picture stutters.
##
## Every button in the group "picture_quality" shows the choice and changes it. The stages do not
## know about this: their light and air are adjusted as they enter the game. A SubViewport in the
## group "picture_view", like the one of the garage, gets the same sharpness as the game itself.

enum Level { LOW, MEDIUM, HIGH }

const FILE := "user://picture.cfg"
const BUTTONS := &"picture_quality"
const VIEWS := &"picture_view"
const FULL := &"full_picture"
const AUTO := 3  ## Comes after the levels when a button is pressed.
const NAMES := ["LOW", "MEDIUM", "HIGH"]
const SETTLE := 6.0  ## Seconds on a stage before the frames are counted.
const WATCH := 5.0  ## Seconds that they are counted for.
const SLOW_FRAME := 1.0 / 38.0  ## Longer ones count as slow, seconds.
const TOO_MANY := 0.6  ## This share of slow frames is a stutter.
## What the lower levels leave out of the air and the light.
const LEFT_OUT := {
	Level.HIGH: [],
	Level.MEDIUM: ["volumetric_fog_enabled", "ssil_enabled"],
	Level.LOW: ["volumetric_fog_enabled", "ssil_enabled", "ssr_enabled", "ssao_enabled"],
}
const SHARPNESS := {Level.HIGH: 1.0, Level.MEDIUM: 0.85, Level.LOW: 0.67}  ## Of the 3D picture.
const SHADOW_SIZE := {Level.HIGH: 1.0, Level.MEDIUM: 1.0, Level.LOW: 0.5}
const SHADOW_REACH := {Level.HIGH: 1.0, Level.MEDIUM: 0.8, Level.LOW: 0.5}
## The same levels on a phone or tablet, whose chip has a tenth of the power: fewer points, which
## its small screen hides, and shadows only near the truck.
const SHARPNESS_ON_PHONE := {Level.HIGH: 0.9, Level.MEDIUM: 0.72, Level.LOW: 0.55}
const SHADOW_REACH_ON_PHONE := {Level.HIGH: 0.45, Level.MEDIUM: 0.32, Level.LOW: 0.2}
const DETAIL_ON_PHONE := 0.55  ## How close full plants are drawn, as a share of what a PC draws.

## A level, or AUTO.
var choice := AUTO:
	set(new_choice):
		choice = new_choice
		if choice != AUTO:
			level = choice as Level
var level := Level.HIGH

var _air: WorldEnvironment  ## Of the stage that is there now.
var _sun: DirectionalLight3D
var _sun_reach := 0.0  ## How far its shadows go, metres, as the stage has it.
var _smoothing := Viewport.MSAA_4X  ## What the project settings say.
var _shadow_size := 4096
var _since_start := 0.0
var _watched := 0.0
var _frames := 0
var _slow_frames := 0


func _ready() -> void:
	if TouchScreen.is_used:
		level = _best()
		StageScenery.detail_share = DETAIL_ON_PHONE
	_smoothing = get_viewport().msaa_3d
	_shadow_size = ProjectSettings.get_setting_with_override("rendering/lights_and_shadows/directional_shadow/size")
	var file := ConfigFile.new()
	if file.load(FILE) == OK:
		level = clampi(file.get_value("picture", "level", Level.HIGH), Level.LOW, Level.HIGH) as Level
		choice = clampi(file.get_value("picture", "choice", AUTO), Level.LOW, AUTO)
	get_tree().node_added.connect(_on_node_added)
	for button: Button in get_tree().get_nodes_in_group(BUTTONS):
		button.pressed.connect(_on_button_pressed)
	_apply()


## Runs while a stage is on screen. Loading and a window in the background do not count.
func _process(_delta: float) -> void:
	if choice != AUTO or level == Level.LOW or not _is_driving():
		_since_start = 0.0
		_start_watch()
		return
	var frame := get_process_delta_time() / maxf(Engine.time_scale, 0.01)
	_since_start += frame
	if _since_start < SETTLE:
		return
	_watched += frame
	_frames += 1
	if frame > SLOW_FRAME:
		_slow_frames += 1
	if _watched >= WATCH:
		if _slow_frames > _frames * TOO_MANY:
			lower()
			_since_start = 0.0
		_start_watch()


func _is_driving() -> bool:
	if not is_instance_valid(_air) or not _air.is_inside_tree() or get_tree().paused:
		return false
	var stage := _air.get_parent() as RallyStage
	return stage != null and stage.is_built and get_window().has_focus()


func _start_watch() -> void:
	_watched = 0.0
	_frames = 0
	_slow_frames = 0


## For the intro, which changes its light from shot to shot: call it after every change.
func light(air: WorldEnvironment, sun: DirectionalLight3D) -> void:
	_air = air
	_sun = sun
	_sun_reach = sun.directional_shadow_max_distance
	_light_stage(_air.environment)


## Leaves something out, if the player lets the game choose.
func lower() -> void:
	if choice == AUTO and level > Level.LOW:
		level = (level - 1) as Level
		_apply()
		_save()


func _on_button_pressed() -> void:
	# Auto, high, medium, low, and round again.
	choice = Level.HIGH if choice == AUTO else (choice - 1 if choice > Level.LOW else AUTO)
	if choice == AUTO:
		level = _best()
	_apply()
	_save()


## Where "auto" begins. A phone does not try the highest level by itself.
func _best() -> Level:
	return Level.MEDIUM if TouchScreen.is_used else Level.HIGH


## The light of a stage that enters the game. Its own script sets things up first.
func _on_node_added(node: Node) -> void:
	if node.is_in_group(VIEWS):
		_apply.call_deferred()
	if node.get_viewport() != get_viewport():
		return  # The garage has its own light.
	if node is WorldEnvironment:
		_air = node
		_apply.call_deferred()
	elif node is DirectionalLight3D:
		_sun = node
		_sun_reach = _sun.directional_shadow_max_distance


func _apply() -> void:
	for button: Button in get_tree().get_nodes_in_group(BUTTONS):
		button.text = "GRAPHICS:  %s" % (NAMES[choice] if choice != AUTO else "AUTO" if level == Level.HIGH else "AUTO, %s" % NAMES[level])
	for view: Viewport in [get_viewport()] + get_tree().get_nodes_in_group(VIEWS):
		view.msaa_3d = [Viewport.MSAA_DISABLED, mini(_smoothing, Viewport.MSAA_2X), _smoothing][level]
		view.scaling_3d_mode = Viewport.SCALING_3D_MODE_BILINEAR if level == Level.HIGH or TouchScreen.is_used else Viewport.SCALING_3D_MODE_FSR
		view.scaling_3d_scale = (SHARPNESS_ON_PHONE if TouchScreen.is_used else SHARPNESS)[level]
		view.fsr_sharpness = 0.7  # Leaves would sparkle with more.
		view.mesh_lod_threshold = [4.0, 2.0, 1.0][level]
	RenderingServer.directional_shadow_atlas_set_size(roundi(_shadow_size * SHADOW_SIZE[level]), true)
	if is_instance_valid(_air) and is_instance_valid(_sun) and _air.environment:
		_light_stage(_air.environment)


func _light_stage(air: Environment) -> void:
	if not air.has_meta(FULL):  # What the stage itself says. The same air may come back with it.
		var found := {}
		for part: String in LEFT_OUT[Level.LOW]:
			found[part] = air.get(part)
		air.set_meta(FULL, found)
	var full: Dictionary = air.get_meta(FULL)
	for part: String in full:
		air.set(part, full[part] and not part in LEFT_OUT[level])
	_sun.directional_shadow_max_distance = _sun_reach * (SHADOW_REACH_ON_PHONE if TouchScreen.is_used else SHADOW_REACH)[level]
	if TouchScreen.is_used:
		_sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
		_sun.directional_shadow_split_1 = 0.25
		_sun.directional_shadow_blend_splits = false


func _save() -> void:
	var file := ConfigFile.new()
	file.set_value("picture", "choice", choice)
	file.set_value("picture", "level", level)
	file.save(FILE)
