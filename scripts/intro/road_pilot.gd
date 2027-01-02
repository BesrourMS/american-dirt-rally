class_name RoadPilot
extends TruckDriver
## Follows a road by itself and keeps a speed. It drives the trucks when tools/make_film_sets.gd
## records the takes of the intro.

const LOOK_AHEAD := 5.0  ## Metres, and as many again per m/s below.
const LOOK_AHEAD_TIME := 0.42
const SLACK := 1.5  ## m/s above the wanted speed before it brakes.

var speed := 0.0  ## Wanted speed, m/s. 0 stops the truck.
## Metres to the right of the middle of the road.
var side := 0.0
## Where on the road the truck is, metres. Reads true from the first step on.
var offset := 0.0
## How far the truck should slide, as the angle between its nose and the road in radians: more than
## 0 when the nose points left. 0 = it drives straight.
var slide := 0.0
## The least that it presses the pedal, from 0 to 1, whatever the speed.
var least_throttle := 0.0
## Pulls the handbrake.
var is_locking := false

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
	accelerator = maxf(accelerator, least_throttle)
	brake = clampf((pace - speed) * 0.25, 0.0, 1.0) if pace > speed + SLACK and least_throttle == 0.0 else 0.0
	handbrake = is_locking
	if slide != 0.0:
		var along := truck.global_basis.inverse() * (_road.point(offset + 1.0) - _road.point(offset - 1.0))
		var turned := atan2(along.x, -along.z)  # Positive when the nose points left of the road.
		wheel = clampf((slide - turned) * 2.5 - truck.angular_velocity.y * 0.9, -1.0, 1.0)
		brake = 0.6 if speed == 0.0 else 0.0
	elif speed == 0.0 and least_throttle == 0.0:
		brake = 0.9 if pace > 0.3 else 0.0
