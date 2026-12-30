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
## Seconds for the engine to answer the pedal. Heavier trucks feel slower to respond.
@export_range(0.0, 1.0, 0.05) var throttle_lag := 0.25
@export_range(0.0, 1.0, 0.05) var brake_lag := 0.12

@export_group("Engine sound")
@export var engine_voice: EngineVoice
## Raises or lowers the engine's whole tone. Lower sounds like a bigger engine.
@export_range(0.7, 1.4, 0.01) var engine_tone := 1.0
@export var idle_rpm := 700.0
## Revs while the clutch slips, pulling away with the pedal down.
@export var launch_rpm := 1900.0
@export var redline_rpm := 4900.0

@export_group("Gearbox")
## Speed where each forward gear runs out, in km/h.
@export var gear_speeds_kmh: PackedFloat32Array = [38.0, 72.0, 106.0, 145.0]
## Pull of each gear, as a multiplier of the acceleration above.
@export var gear_pull: PackedFloat32Array = [1.25, 1.1, 0.95, 0.85]
## Seconds without drive while changing up.
@export_range(0.0, 0.6, 0.02) var shift_time := 0.2

@export_group("Drivetrain")
@export var has_four_wheel_drive := true
## Which axles the differential lock works on.
@export var has_rear_lock := true
@export var has_front_lock := false
## How much more pull the wheel with the better grip can get than the other one, while the
## differential is not locked. 1 = a plain open differential, 3 = a strong limited-slip one.
@export_range(1.0, 5.0, 0.1) var rear_diff_bias := 2.5
@export_range(1.0, 5.0, 0.1) var front_diff_bias := 1.3
## Slowing down caused by turning the front axle along in 4WD, in m/s².
@export_range(0.0, 1.0, 0.05) var four_wheel_drag := 0.25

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
## Extra push that swings the tail round while the handbrake is on.
@export_range(0.0, 10.0, 0.5) var handbrake_turn := 4.0
## Seconds for the rear tyres to grip again after the handbrake is released.
@export_range(0.05, 2.0, 0.05) var handbrake_release := 0.5
@export_range(15.0, 45.0, 1.0) var max_steer_degrees := 34.0
## How fast the steering answers a key press, when slow and at top speed.
@export var steer_rate_slow := 5.5
@export var steer_rate_fast := 3.0

@export_group("Driver assists")
## How strongly the front wheels steer into a slide by themselves.
@export_range(0.0, 1.0, 0.05) var counter_steer_assist := 0.75
## The widest slide the player can hold, in degrees. Wider ones are pulled back.
@export_range(10.0, 90.0, 1.0) var max_slide_degrees := 32.0
## Share of that angle still allowed at top speed. Lower values stop fishtailing.
@export_range(0.1, 1.0, 0.05) var fast_slide_share := 0.5
## How briskly the truck straightens up when the steering is released.
@export_range(0.0, 20.0, 0.5) var slide_recovery := 8.0

@export_group("Suspension")
@export var wheel_radius := 0.42
@export var suspension_length := 0.4
## Bounces per second. Lower values are softer.
@export_range(1.0, 4.0, 0.1) var suspension_frequency := 1.9
## Damping while the springs compress, and while they push back. More of the
## second stops the truck from hopping after a landing.
@export_range(0.1, 1.5, 0.05) var suspension_damping := 0.4
@export_range(0.1, 1.5, 0.05) var rebound_damping := 0.8
## Body roll in corners: 0 = none, 1 = realistic.
@export_range(0.0, 1.0, 0.05) var body_roll := 0.35

@export_group("Camera")
## Raises the chase camera, in metres, so a tall cab does not hide the road.
@export_range(0.0, 1.5, 0.05) var camera_lift := 0.0
