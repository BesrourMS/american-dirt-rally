extends Node3D
## Entry point: shows the map, loads the stage picked there, connects it with the truck,
## camera, displays and menus, and turns keys and menu buttons into actions. RallyDirector
## decides what the timed stage allows.

## The trucks to choose from. The first one is there at the start.
@export var trucks: Array[PackedScene]
@export var regions: Array[RallyRegion]
## A stage that is in none of the regions.
@export var practice: StageInfo

## What to do in the next physics step. Teleporting has to happen there: done from the input
## step, the camera would still see the truck at its old position and fly across the map.
var _request := Callable()

var _stage: RallyStage  ## Null while the map is open.
var _truck: PickupTruck  ## There only while a stage is.
var _truck_choice := 0
var _last_stage: StageInfo
var _is_loading := false

@onready var _camera: ChaseCamera = $ChaseCamera
@onready var _hud: RacingHUD = $RacingHUD
@onready var _guide: TrailGuide = $TrailGuide
@onready var _rally: RallyDirector = $RallyDirector
@onready var _stage_hud: StageHUD = $StageHUD
@onready var _menus: StageMenus = $StageMenus
@onready var _map: MapMenu = $MapMenu
@onready var _loading: LoadingScreen = $LoadingScreen


func _ready() -> void:
	get_tree().auto_accept_quit = false
	_guide.hud = _hud
	_rally.results_ready.connect(_show_results)
	_menus.start_picked.connect(_ask.bind(_start_stage))
	_menus.free_drive_picked.connect(_ask.bind(_drive_freely))
	_menus.menu_picked.connect(_ask.bind(_open_menu))
	_menus.truck_picked.connect(_ask.bind(_switch_truck))
	_menus.map_picked.connect(_ask.bind(_open_map))
	_menus.resume_picked.connect(_set_paused.bind(false))
	_menus.quit_picked.connect(_quit)
	_map.stage_picked.connect(func(info: StageInfo) -> void: _ask(_open_stage.bind(info)))
	_map.quit_picked.connect(_quit)
	_map.setup(regions, practice, _truck_names())
	_open_map()


func _unhandled_input(event: InputEvent) -> void:
	if not _stage or _is_loading:
		return
	if event.is_action_pressed("pause"):
		if _rally.mode in [RallyDirector.Mode.COUNTDOWN, RallyDirector.Mode.RUNNING, RallyDirector.Mode.FREE]:
			_set_paused(not get_tree().paused)
	elif get_tree().paused:
		return
	elif event.is_action_pressed("reset_vehicle"):
		_ask(_reset_truck)
	elif event.is_action_pressed("restart_stage"):
		_ask(_start_stage)
	elif event.is_action_pressed("switch_truck"):
		if _rally.mode in [RallyDirector.Mode.MENU, RallyDirector.Mode.FREE]:
			_ask(_switch_truck)
		else:
			_hud.show_message("Change trucks in the stage menu")
	elif event.is_action_pressed("toggle_four_wheel"):
		_truck.drivetrain.toggle_four_wheel(_truck.specs)
	elif event.is_action_pressed("toggle_diff_lock"):
		_truck.drivetrain.toggle_lock(_truck.specs)
	elif event.is_action_pressed("ignition"):
		if _truck.engine.is_on:
			_truck.engine.stop()
		else:
			_truck.engine.start()


## Sounds that still play while Godot shuts down are reported as leaks, so end them first.
func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		if _truck:
			_truck.process_mode = Node.PROCESS_MODE_DISABLED
		for player: AudioStreamPlayer in find_children("*", "AudioStreamPlayer", true, false):
			player.stop()
		await get_tree().create_timer(0.1).timeout
		get_tree().quit()


func _physics_process(_delta: float) -> void:
	if _request.is_valid() and not get_tree().paused:
		var request := _request
		_request = Callable()
		request.call()


## Unpauses if needed, and does it in the next physics step.
func _ask(action: Callable) -> void:
	get_tree().paused = false
	_request = action


func _quit() -> void:
	get_tree().root.propagate_notification(NOTIFICATION_WM_CLOSE_REQUEST)


func _set_paused(is_paused: bool) -> void:
	get_tree().paused = is_paused
	_hud.set_paused(is_paused)
	if is_paused:
		_menus.open_pause(_rally.mode != RallyDirector.Mode.FREE)
	else:
		_menus.close()


# ---------------------------------------------------------- map and loading

func _open_map() -> void:
	_leave_stage()
	_map.open(_rally.records, _last_stage)


## Loads a stage behind the loading screen, then opens its menu.
func _open_stage(info: StageInfo) -> void:
	_is_loading = true
	_leave_stage()
	_map.hide()
	_loading.open(info)
	for i in 2:
		await get_tree().process_frame  # Let the loading screen appear first.
	_last_stage = info
	_stage = (load(info.scene) as PackedScene).instantiate()
	_stage.process_mode = Node.PROCESS_MODE_PAUSABLE
	_stage.is_gradual = true
	_loading.stage = _stage
	add_child(_stage)
	if not _stage.is_built:
		await _stage.built
	_guide.stage = _stage
	_rally.setup(_stage, _stage_hud, _guide)
	await get_tree().physics_frame  # The new ground has to exist for the truck.
	_add_truck()
	_open_menu()
	_loading.close()
	_is_loading = false


## Takes the stage and the truck away.
func _leave_stage() -> void:
	_menus.close()
	_hud.hide()
	if not _stage:
		return
	_guide.stage = null
	_hud.hide_advice()
	_remove_truck()
	_rally.leave()
	remove_child(_stage)
	_stage.queue_free()
	_stage = null


# -------------------------------------------------------------------- stage

func _open_menu() -> void:
	_rally.open_menu()
	_stage.restore()
	_place_truck(_rally.start_spot())
	_hud.hide()
	_show_menu()


func _show_menu() -> void:
	_menus.open_start(_stage.route().info, _rally.records, _truck.specs.display_name, _truck_names())


func _start_stage() -> void:
	_menus.close()
	_stage.restore()
	(_truck.get_node("Body") as TruckMud).wash()
	_truck.drivetrain.release()
	_truck.engine.start()
	_place_truck(_rally.start_spot())
	_rally.begin()
	_hud.reset_cost = " (+%d s)" % roundi(StageResult.RESET_PENALTY)
	_hud.show()
	_hud.show_controls()


func _drive_freely() -> void:
	_menus.close()
	_rally.drive_freely()
	_hud.reset_cost = ""
	_hud.show()
	_hud.show_controls()


func _show_results(result: StageResult, best_before: StageResult) -> void:
	_hud.hide()
	_stage_hud.hide_run()
	_menus.open_results(result, best_before)


# -------------------------------------------------------------------- truck

## Puts the truck back on the road, or before the trail obstacle that stopped it. During a
## timed run it goes back onto the course, and that costs time.
func _reset_truck() -> void:
	match _rally.mode:
		RallyDirector.Mode.FREE:
			_place_truck(_stage.recovery_transform(_truck.global_position))
		RallyDirector.Mode.RUNNING:
			_place_truck(_rally.reset_spot())
			_rally.after_reset()


## Swaps in the next truck at the same place.
func _switch_truck() -> void:
	var spot := _stage.recovery_transform(_truck.global_position)
	_remove_truck()
	_truck_choice = (_truck_choice + 1) % trucks.size()
	_add_truck()
	if _rally.mode == RallyDirector.Mode.MENU:
		_place_truck(_rally.start_spot())
		_show_menu()
	else:
		_place_truck(spot)
		_hud.show_message(_truck.specs.display_name)


func _add_truck() -> void:
	_truck = trucks[_truck_choice].instantiate()
	_truck.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(_truck)
	_truck.terrain = _stage.terrain
	_truck.overturned.connect(_ask.bind(_reset_truck))
	_camera.target = _truck
	_hud.truck = _truck
	_guide.truck = _truck
	_rally.truck = _truck
	_truck.engine.start()


func _remove_truck() -> void:
	_camera.target = null
	_hud.truck = null
	_guide.truck = null
	_rally.truck = null
	remove_child(_truck)
	_truck.queue_free()
	_truck = null


func _place_truck(spot: Transform3D) -> void:
	_truck.place_at(spot)
	_camera.snap()


func _truck_names() -> Array[String]:
	var names: Array[String] = []
	for scene in trucks:
		names.append(_specs_of(scene).display_name)
	return names


## The specs of a truck without putting it on the stage.
func _specs_of(scene: PackedScene) -> VehicleSpecs:
	var state := scene.get_state()
	for i in state.get_node_property_count(0):
		if state.get_node_property_name(0, i) == &"specs":
			return state.get_node_property_value(0, i)
	return null
