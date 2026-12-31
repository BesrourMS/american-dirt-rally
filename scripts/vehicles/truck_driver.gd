class_name TruckDriver
extends RefCounted
## Whoever sits at the wheel of a PickupTruck. This one is the player, with the keys of the
## input map; RoadPilot is another.

var accelerator := 0.0  ## From 0 to 1, like the brake.
var brake := 0.0
var wheel := 0.0  ## -1 = right, +1 = left.
var handbrake := false


## Called by the truck in every physics step, before it uses the values above.
func drive(_truck: PickupTruck) -> void:
	accelerator = Input.get_action_strength("accelerate")
	brake = Input.get_action_strength("brake")
	wheel = Input.get_axis("steer_right", "steer_left")
	handbrake = Input.is_action_pressed("handbrake")
