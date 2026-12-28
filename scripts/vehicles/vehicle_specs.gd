class_name VehicleSpecs
extends Resource
## Everything that makes one truck drive differently from another.
## Create one .tres per truck in assets/vehicles; PickupTruck reads it.

@export var display_name := "Pickup"

@export_group("Engine and brakes")
@export var top_speed_kmh := 135.0
@export var reverse_speed_kmh := 35.0
## Launch acceleration in m/s². It fades out towards top speed.
@export var acceleration := 7.0
## Braking in m/s², before the tyres run out of grip.
@export var braking := 13.0
## Share of the engine force sent to the front axle: 0 = rear-wheel drive, 0.5 = 4x4.
@export_range(0.0, 1.0, 0.05) var front_drive_share := 0.0

@export_group("Handling")
@export var front_grip := 1.05
@export var rear_grip := 1.0
## Grip kept once the tyres are fully sliding. Lower values make longer slides.
@export_range(0.3, 1.0, 0.01) var slide_grip := 0.8
## Slip angle, in degrees, where the tyres grip best.
@export_range(3.0, 25.0, 0.5) var peak_slip_degrees := 9.0
## How much rear grip the throttle uses up. Higher values make power slides easier.
@export_range(0.0, 1.0, 0.05) var power_slide := 0.7
## Rear cornering grip kept while the handbrake is on.
@export_range(0.0, 1.0, 0.05) var handbrake_grip := 0.4
@export_range(15.0, 45.0, 1.0) var max_steer_degrees := 34.0

@export_group("Driver assists")
## How strongly the front wheels steer into a slide by themselves.
@export_range(0.0, 1.0, 0.05) var counter_steer_assist := 0.75
## The widest slide the player can hold, in degrees. Wider ones are pulled back.
@export_range(10.0, 90.0, 1.0) var max_slide_degrees := 32.0
## How briskly the truck straightens up when the steering is released.
@export_range(0.0, 20.0, 0.5) var slide_recovery := 8.0

@export_group("Suspension")
@export var wheel_radius := 0.42
@export var suspension_length := 0.32
## Bounces per second. Lower values are softer.
@export_range(1.0, 4.0, 0.1) var suspension_frequency := 1.9
@export_range(0.1, 1.0, 0.05) var suspension_damping := 0.45
## Body roll in corners: 0 = none, 1 = realistic.
@export_range(0.0, 1.0, 0.05) var body_roll := 0.35
