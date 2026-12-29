extends Node3D
## Entry point: connects the stage, truck, camera and HUD, and handles the
## reset, truck change and pause keys.

## The trucks to choose from. The one placed in the scene is the first to be driven.
@export var trucks: Array[PackedScene]

var _reset_requested := false
var _switch_requested := false

@onready var _stage: RallyStage = $RallyStage01
@onready var _truck: PickupTruck = $PickupTruck
@onready var _camera: ChaseCamera = $ChaseCamera
@onready var _hud: RacingHUD = $RacingHUD


func _ready() -> void:
	_connect_truck()
	_place_truck(_stage.start_transform())
	_hud.show_controls()
	_hud.show_truck_name()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		get_tree().paused = not get_tree().paused
		_hud.set_paused(get_tree().paused)
	elif event.is_action_pressed("reset_vehicle") and not get_tree().paused:
		_reset_requested = true
	elif event.is_action_pressed("switch_truck") and not get_tree().paused:
		_switch_requested = true


## Teleporting has to happen in the physics step. Done from the input step, the
## camera would still see the truck at its old position and fly across the map.
func _physics_process(_delta: float) -> void:
	if not get_tree().paused:
		if _switch_requested:
			_switch_truck()
		elif _reset_requested:
			_reset_truck()
	_switch_requested = false
	_reset_requested = false


## Puts the truck back on the nearest piece of road, facing the right way.
func _reset_truck() -> void:
	_place_truck(_stage.nearest_road_transform(_truck.global_position))


## Swaps in the next truck on the nearest piece of road.
func _switch_truck() -> void:
	var spot := _stage.nearest_road_transform(_truck.global_position)
	var current := 0
	for i in trucks.size():
		if trucks[i].resource_path == _truck.scene_file_path:
			current = i
	remove_child(_truck)
	_truck.queue_free()
	_truck = trucks[(current + 1) % trucks.size()].instantiate()
	_truck.process_mode = Node.PROCESS_MODE_PAUSABLE
	add_child(_truck)
	_connect_truck()
	_place_truck(spot)
	_hud.show_truck_name()


func _connect_truck() -> void:
	_truck.surface_lookup = _stage.surface_at
	_truck.overturned.connect(_reset_truck)
	_camera.target = _truck
	_hud.truck = _truck


func _place_truck(spot: Transform3D) -> void:
	_truck.place_at(spot)
	_camera.snap()
