class_name VehicleAudio
extends Node3D
## All the sounds of one truck. Each child looks after its own part (engine, tyres, chassis)
## and only reads the truck's state, so any of them can be changed or removed on its own.


func _ready() -> void:
	var truck := get_parent() as PickupTruck
	for part in get_children():
		if truck:
			part.call("setup", truck)
		else:
			part.process_mode = Node.PROCESS_MODE_DISABLED  # The scene was opened on its own.
