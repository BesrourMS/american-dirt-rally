class_name IntroShot
extends Resource
## One shot of the intro: how long it lasts, what the trucks do, and where the camera is.
##
## Places are measured in metres from the truck if the camera rides along, or else from a point
## on the road: x to the right, y up and z backwards, seen along the road there.

@export var seconds := 2.0
## Shown in large letters meanwhile.
@export var words := ""

@export_group("Trucks")
## Metres per second. 0 brakes.
@export var speed := 24.0
## Brings the first truck to a stop sideways, with the handbrake.
@export var is_sliding := false
## How loud the first truck is beside the music. Close shots need less of it.
@export var truck_loudness := 0.45

@export_group("Camera")
@export var rides_along := false
## The point on the road where a camera stands that does not ride along, metres from its start.
@export var road_offset := 0.0
@export var from := Vector3(4.0, 1.5, 0.0)
@export var to := Vector3(4.0, 1.5, 0.0)
## What it looks at, measured from the truck, whether it rides along or not.
@export var look_from := Vector3(0.0, 1.0, 0.0)
@export var look_to := Vector3(0.0, 1.0, 0.0)
## Angle of view from top to bottom, degrees. Small angles bring far things close.
@export var lens_from := 50.0
@export var lens_to := 50.0
## How much the camera trembles, metres.
@export var shake := 0.0
