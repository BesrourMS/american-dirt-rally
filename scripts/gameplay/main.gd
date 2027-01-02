extends Node3D
## Entry point: plays the intro, shows the map, loads the stage picked there, connects it with
## the truck, camera, displays and menus, and turns keys and menu buttons into actions.
## RallyDirector decides what the timed stage allows, RegionProgress which stages are open.

## The trucks to choose from. The first one is there until the player picks another.
@export var trucks: Array[PackedScene]
@export var garage: PackedScene
@export var intro: PackedScene
## Without it, the game opens on the map. It is played once, when the game is started.
@export var with_intro := true
@export var regions: Array[RallyRegion]
## A stage that is in none of the regions. It is always open.
@export var practice: StageInfo
## Opens every region without its challenge, to try stages out. Exported games ignore it.
@export var all_regions_open := false

## Where the picked truck is kept. Empty = nowhere, for tests.
var garage_file := TruckChoice.FILE

## What to do in the next physics step. Teleporting has to happen there: done from the input
## step, the camera would still see the truck at its old position and fly across the map.
var _request := Callable()

var _stage: RallyStage  ## Null while the map is open.
var _truck: PickupTruck  ## There only while a stage is.
var _choice: TruckChoice
var _garage: Garage  ## Null while it is closed.
var _intro: Intro  ## Gone once it has given way to the map.
var _last_stage: StageInfo
var _is_loading := false
var _volumes: SoundSettings

@onready var _camera: ChaseCamera = $ChaseCamera
@onready var _hud: RacingHUD = $RacingHUD
@onready var _guide: TrailGuide = $TrailGuide
@onready var _rally: RallyDirector = $RallyDirector
@onready var _stage_hud: StageHUD = $StageHUD
@onready var _menus: StageMenus = $StageMenus
@onready var _map: MapMenu = $MapMenu
@onready var _loading: LoadingScreen = $LoadingScreen
@onready var _mini_map: MiniMap = $MiniMap
@onready var _touch: TouchControls = $TouchControls
@onready var _map_screen: MapScreen = $MapScreen
@onready var _sound_menu: SoundMenu = $SoundMenu
@onready var _music: Music = $Music


## Before the menus are ready: they arrange themselves for a phone if it is one.
func _enter_tree() -> void:
	TouchScreen.fit(get_window())


func _ready() -> void:
	get_tree().auto_accept_quit = false
	_touch.small_map = _mini_map.plate()
	_volumes = SoundSettings.new()
	_rally.progress.regions = regions
	_rally.progress.is_all_open = all_regions_open and OS.is_debug_build()
	_rally.progress.catch_up(_rally.records)
	_choice = TruckChoice.new(_truck_names(), garage_file)
	_check_challenges()
	_guide.hud = _hud
	_rally.results_ready.connect(_show_results)
	_menus.start_picked.connect(_ask.bind(_start_run.bind(null)))
	_menus.challenge_picked.connect(_ask.bind(_start_challenge))
	_menus.again_picked.connect(_ask.bind(_start_again))
	_menus.free_drive_picked.connect(_ask.bind(_drive_freely))
	_menus.menu_picked.connect(_ask.bind(_open_menu))
	_menus.truck_picked.connect(_ask.bind(_switch_truck))
	_menus.garage_picked.connect(_open_garage)
	_menus.map_picked.connect(_ask.bind(_open_map))
	_menus.resume_picked.connect(_set_paused.bind(false))
	_menus.sound_picked.connect(_open_sound_menu)
	_menus.stage_map_picked.connect(_open_stage_map)
	_map_screen.closed.connect(_on_stage_map_closed)
	_menus.quit_picked.connect(_quit)
	_map.stage_picked.connect(func(info: StageInfo) -> void: _ask(_open_stage.bind(info)))
	_map.sound_picked.connect(_open_sound_menu)
	_map.garage_picked.connect(_open_garage)
	_map.quit_picked.connect(_quit)
	_map.setup(regions, practice, _truck_specs())
	_map.truck = _truck_specs()[_choice.index]
	_sound_menu.closed.connect(_on_sound_menu_closed)
	if with_intro and intro and not Intro.has_played:
		_play_intro()
	else:
		_open_map()


func _unhandled_input(event: InputEvent) -> void:
	if not _stage or _is_loading or _garage:
		return
	if event.is_action_pressed("pause"):
		if _is_somebody_driving():
			_set_paused(not get_tree().paused)
	elif event.is_action_pressed("stage_map"):
		if _rally.mode != RallyDirector.Mode.FINISHED:
			_open_stage_map()
	elif get_tree().paused:
		return
	elif event.is_action_pressed("reset_vehicle"):
		_ask(_reset_truck)
	elif event.is_action_pressed("restart_stage"):
		_ask(_start_again)
	elif event.is_action_pressed("switch_truck"):
		if _rally.mode in [RallyDirector.Mode.MENU, RallyDirector.Mode.FREE]:
			_ask(_switch_truck)
		else:
			_hud.show_message("Change trucks in the stage menu")
	elif event.is_action_pressed("minimap_mode"):
		if _hud.visible:
			_hud.show_message(_mini_map.switch_mode())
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
		_volumes.save()
		if _truck:
			_truck.process_mode = Node.PROCESS_MODE_DISABLED
		for player: AudioStreamPlayer in find_children("*", "AudioStreamPlayer", true, false):
			player.stop()
		await get_tree().create_timer(0.1).timeout
		if is_instance_valid(_intro):
			await _intro.stop_loading()
		get_tree().quit()
	elif what == NOTIFICATION_WM_GO_BACK_REQUEST:
		_go_back()
	elif what == NOTIFICATION_APPLICATION_PAUSED:  # Somebody calls, or the phone is put away.
		_volumes.save()
		if _is_somebody_driving() and not get_tree().paused:
			_set_paused(true)


## The back button of a phone: one step back, wherever the player is, and out of the game from the map.
func _go_back() -> void:
	var is_covered := _garage != null or _sound_menu.visible or _map_screen.visible
	if is_instance_valid(_intro):
		_intro.skip()
	elif _is_loading:
		return
	elif not _stage and not is_covered:
		_quit()
	elif _stage and not is_covered and _rally.mode == RallyDirector.Mode.MENU:
		_ask(_open_map)
	elif _stage and not is_covered and _rally.mode == RallyDirector.Mode.FINISHED:
		_ask(_open_menu)
	else:
		var press := InputEventAction.new()
		press.action = &"pause"
		press.pressed = true
		Input.parse_input_event(press)


func _is_somebody_driving() -> bool:
	return _stage != null and not _is_loading and _rally.mode in [RallyDirector.Mode.COUNTDOWN, RallyDirector.Mode.RUNNING, RallyDirector.Mode.FREE]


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
	_mini_map.set_driving(not is_paused)
	_touch.set_driving(not is_paused)
	if is_paused:
		_menus.open_pause(_rally.mode != RallyDirector.Mode.FREE, _rally.challenged != null)
	else:
		_menus.close()


## Opens over the map or the pause menu. There is always music while it is open, so that its
## slider can be heard.
func _open_sound_menu() -> void:
	_music.play_piece(_music.menu, 0.4)
	_sound_menu.open(_volumes)


func _on_sound_menu_closed() -> void:
	if get_tree().paused:
		_music.fade_out()
		_menus.refocus_pause()
	else:
		_map.refocus()


## The garage opens over the map or over the menu before the start.
func _open_garage() -> void:
	if _garage:
		return
	var info := _stage.route().info if _stage else _map.stage_ahead()
	_garage = garage.instantiate()
	_garage.setup(trucks, _truck_specs(), _choice.index, info, _rally.progress.challenge_on(info), _rally.records)
	_garage.closed.connect(_close_garage)
	_garage.chosen.connect(_on_truck_chosen)
	get_tree().paused = true
	add_child(_garage)


func _close_garage() -> void:
	get_tree().paused = false
	remove_child(_garage)
	_garage.queue_free()
	_garage = null
	if _stage:
		_menus.refocus_garage()
	else:
		_map.refocus_garage()


func _on_truck_chosen(index: int) -> void:
	_close_garage()
	if _stage:
		_ask(_use_truck.bind(index))
	else:
		_choice.pick(index)
		_map.truck = _truck_specs()[index]


## The large map of the stage. The race waits while it is open.
func _open_stage_map() -> void:
	get_tree().paused = true
	_touch.set_driving(false)
	_map_screen.open()


func _on_stage_map_closed() -> void:
	if _menus.is_open():
		get_tree().paused = _rally.mode != RallyDirector.Mode.MENU  # Over the pause menu it still waits.
		_menus.refocus_stage_map()
	else:
		get_tree().paused = false
		_touch.set_driving(true)
		Input.mouse_mode = Input.MOUSE_MODE_HIDDEN


## The displays of the truck, which are there only while somebody drives.
func _show_displays(is_driving: bool) -> void:
	_hud.visible = is_driving
	_mini_map.set_driving(is_driving)
	_touch.set_driving(is_driving)
	if is_driving:
		_hud.show_controls(_mini_map.mode != MiniMap.Mode.OFF)


# ----------------------------------------------------------- intro, map and loading

## The intro removes itself, once it has given way to the map.
func _play_intro() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
	_intro = intro.instantiate()
	_intro.music = _music
	_intro.quality = $PictureQuality
	_intro.covered.connect(_on_intro_covered)
	add_child(_intro)


func _on_intro_covered() -> void:
	_camera.make_current()
	_open_map()


func _open_map() -> void:
	_leave_stage()
	_music.play_piece(_music.menu)
	_map.open(_rally.records, _rally.progress, _last_stage, _rally.opened)
	_rally.opened = null  # It unlocks only once.


## Loads a stage behind the loading screen, then opens its menu. This is the only way into a
## stage, so this is where closed regions stay closed.
func _open_stage(info: StageInfo) -> void:
	if not _rally.progress.may_drive(info):
		return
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
	_mini_map.setup(_stage, _rally)
	_map_screen.setup(_stage, _rally)
	await get_tree().physics_frame  # The new ground has to exist for the truck.
	_add_truck()
	_open_menu()
	_loading.close()
	_is_loading = false


## Takes the stage and the truck away.
func _leave_stage() -> void:
	_menus.close()
	_show_displays(false)
	if not _stage:
		return
	_mini_map.clear()
	_map_screen.clear()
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
	_show_displays(false)
	_music.play_piece(_music.menu)
	_show_menu()


func _show_menu() -> void:
	var info := _stage.route().info
	_menus.open_start(info, _rally.records, _truck.specs, _truck_names(), _rally.progress.challenge_on(info), _rally.progress)


## The special challenge that is driven on this stage.
func _start_challenge() -> void:
	_start_run(_rally.progress.challenge_on(_stage.route().info))


## Once more what was driven last: a challenge starts again as a challenge, with all its time.
func _start_again() -> void:
	_start_run(_rally.challenged)


## Puts everything back and starts the countdown. `region` is null for a run without a limit.
func _start_run(region: RallyRegion) -> void:
	_menus.close()
	_music.fade_out()
	_stage.restore()
	(_truck.get_node("Body") as TruckMud).wash()
	_truck.drivetrain.release()
	_truck.engine.start()
	_place_truck(_rally.start_spot())
	_rally.begin(region)
	_hud.reset_cost = " (%s%d s)" % ["-" if region else "+", roundi(StageResult.RESET_PENALTY)]
	_show_displays(true)


func _drive_freely() -> void:
	_menus.close()
	_music.fade_out()
	_rally.drive_freely()
	_hud.reset_cost = ""
	_show_displays(true)


func _show_results(result: StageResult, best_before: StageResult) -> void:
	_show_displays(false)
	_stage_hud.hide_run()
	_music.play_piece(_music.menu, 3.0)
	_menus.open_results(result, best_before, _rally.at_stake, _rally.opened, _rally.progress)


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
	_use_truck(_choice.index + 1)


## Puts another truck where the old one is.
func _use_truck(index: int) -> void:
	var spot := _stage.recovery_transform(_truck.global_position)
	_remove_truck()
	_choice.pick(index)
	_add_truck()
	_map.truck = _truck.specs
	if _rally.mode == RallyDirector.Mode.MENU:
		_place_truck(_rally.start_spot())
		_show_menu()
	else:
		_place_truck(spot)
		_hud.show_message(_truck.specs.display_name)


func _add_truck() -> void:
	_truck = trucks[_choice.index].instantiate()
	_truck.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(_truck)
	_truck.terrain = _stage.terrain
	_truck.overturned.connect(_ask.bind(_reset_truck))
	_camera.target = _truck
	_hud.truck = _truck
	_touch.truck = _truck
	_guide.truck = _truck
	_rally.truck = _truck
	_truck.engine.start()


func _remove_truck() -> void:
	_camera.target = null
	_hud.truck = null
	_touch.truck = null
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
	for specs in _truck_specs():
		names.append(specs.display_name)
	return names


func _truck_specs() -> Array[VehicleSpecs]:
	var all: Array[VehicleSpecs] = []
	for scene in trucks:
		all.append(_specs_of(scene))
	return all


## Mistakes in the region and challenge files that would leave a region closed for good: a truck
## that was added to the game but not to a challenge, a challenge on a stage that the map does not
## lead to, and two stages that share one id, and with it their times and wins.
func _check_challenges() -> void:
	var ids := {}
	for region in regions:
		for info in region.stages:
			if ids.has(info.id):
				push_warning("Two stages have the id %s." % info.id)
			ids[info.id] = true
		if region.challenge and (region.stages.is_empty() or region.challenge.stage != region.stages[0]):
			push_warning("The challenge of %s is not on the stage that the map shows there." % region.title)
		for specs in _truck_specs():
			if region.challenge and region.challenge.limit_for(specs) <= 0.0:
				push_warning("%s has no time limit in the challenge of %s." % [specs.display_name, region.title])


## The specs of a truck without putting it on the stage.
func _specs_of(scene: PackedScene) -> VehicleSpecs:
	var state := scene.get_state()
	for i in state.get_node_property_count(0):
		if state.get_node_property_name(0, i) == &"specs":
			return state.get_node_property_value(0, i)
	return null
