class_name MiniMap
extends CanvasLayer
## The small map in the corner while driving, with the route as a strip under it. One key goes
## from the view that follows the truck to the whole stage and to no map; the choice is kept.

const FILE := "user://map.cfg"
const NAMES := ["MAP:  FOLLOWS THE TRUCK", "MAP:  WHOLE STAGE", "MAP:  OFF"]

enum Mode { FOLLOW, WHOLE, OFF }

var mode := Mode.FOLLOW

var _stage: RallyStage
var _is_driving := false

@onready var _plate: Control = %Plate
@onready var _map: StageMap = %Map
@onready var _strip: RouteStrip = %Strip
@onready var _distance: Label = %Distance
@onready var _rally: RallyDirector


func _ready() -> void:
	var file := ConfigFile.new()
	if file.load(FILE) == OK:
		mode = clampi(file.get_value("map", "mode", Mode.FOLLOW), Mode.FOLLOW, Mode.OFF) as Mode
	_apply()


func setup(stage: RallyStage, rally: RallyDirector) -> void:
	_stage = stage
	_rally = rally
	_map.setup(stage, rally)
	_strip.setup(stage.route(), rally)


func clear() -> void:
	_stage = null
	_map.clear()
	_strip.clear()
	set_driving(false)


## It is only there while somebody drives, not behind the menus.
func set_driving(is_driving: bool) -> void:
	_is_driving = is_driving
	_apply()


## The next view. Returns what to tell the player.
func switch_mode() -> String:
	mode = ((mode + 1) % Mode.size()) as Mode
	_apply()
	var file := ConfigFile.new()
	file.set_value("map", "mode", mode)
	file.save(FILE)
	return NAMES[mode]


func _apply() -> void:
	_plate.visible = _is_driving and mode != Mode.OFF
	_map.view = StageMap.View.WHOLE if mode == Mode.WHOLE else StageMap.View.FOLLOW
	set_process(_plate.visible)


func _process(_delta: float) -> void:
	var route := _stage.route()
	_distance.text = "%.1f / %.1f km" % [_map.progress() / 1000.0, route.length() / 1000.0]
