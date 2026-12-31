class_name RoadPilot
extends TruckDriver
## Follows a road by itself and keeps a speed. The trucks of the intro are driven by it.

const LOOK_AHEAD := 5.0  ## Metres, and as many again per m/s below.
const LOOK_AHEAD_TIME := 0.42
const SLACK := 1.5  ## m/s above the wanted speed before it brakes.
const SLIDE_ANGLE := 0.75  ## Between the truck and the road when it has slid to a stop, radians.

var speed := 0.0  ## Wanted speed, m/s. 0 stops the truck.
## Metres to the right of the middle of the road.
var side := 0.0
## Where on the road the truck is, metres. Reads true from the first step on.
var offset := 0.0
## Stops the truck across the road instead of along it.
var is_sliding := false

var _road: TrackPath


func _init(road: TrackPath) -> void:
	_road = road


func drive(truck: PickupTruck) -> void:
	offset = _road.curve.get_closest_offset(_road.to_local(truck.global_position))
	var pace := truck.forward_speed()
	var ahead := offset + LOOK_AHEAD + pace * LOOK_AHEAD_TIME
	var goal := _road.point(ahead)
	goal += (_road.point(ahead + 1.0) - goal).normalized().cross(Vector3.UP) * side
	var way := truck.to_local(goal)
	# Half of a slide is steered against here, the other half by the truck itself.
	var turn := atan2(-way.x, -way.z) + (truck.slide_angle() * 0.5 if pace > 5.0 else 0.0)
	wheel = clampf(turn * 3.0, -1.0, 1.0)
	accelerator = clampf((speed - pace) * 0.6 + 0.25, 0.0, 1.0) if speed > 0.0 else 0.0
	brake = clampf((pace - speed) * 0.25, 0.0, 1.0) if pace > speed + SLACK else 0.0
	handbrake = is_sliding
	if is_sliding:
		var along := truck.global_basis.inverse() * (_road.point(offset + 1.0) - _road.point(offset - 1.0))
		var turned := atan2(along.x, -along.z)  # Positive when the nose points left of the road.
		wheel = clampf((SLIDE_ANGLE - turned) * 2.5 - truck.angular_velocity.y * 0.9, -1.0, 1.0)
		brake = 0.6
	elif speed == 0.0:
		brake = 0.9 if pace > 0.3 else 0.0
