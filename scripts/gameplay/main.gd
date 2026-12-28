extends Node3D
## Entry point: connects the stage, truck, camera and HUD, and handles the
## reset and pause keys.

@onready var _stage: RallyStage = $RallyStage01
@onready var _truck: PickupTruck = $PickupTruck
@onready var _camera: ChaseCamera = $ChaseCamera
@onready var _hud: RacingHUD = $RacingHUD


func _ready() -> void:
	_truck.surface_lookup = _stage.surface_at
	_truck.overturned.connect(_reset_truck)
	_hud.truck = _truck
	_place_truck(_stage.start_transform())
	_hud.show_controls()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause"):
		get_tree().paused = not get_tree().paused
		_hud.set_paused(get_tree().paused)
	elif event.is_action_pressed("reset_vehicle") and not get_tree().paused:
		_reset_truck()


## Puts the truck back on the nearest piece of road, facing the right way.
func _reset_truck() -> void:
	_place_truck(_stage.nearest_road_transform(_truck.global_position))


func _place_truck(spot: Transform3D) -> void:
	_truck.place_at(spot)
	_camera.snap()
