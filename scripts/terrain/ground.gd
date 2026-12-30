@tool
class_name Ground
extends Resource
## One kind of ground: how it holds a tyre, how soft it is, what it looks and sounds like.
## There is one .tres per kind in assets/ground. Water is not a ground but lies on top of
## one: see Pond.

@export var display_name := "Dirt"

@export_group("Grip")
@export_range(0.1, 1.5, 0.01) var grip := 1.0
## Speed lost per second, as a share of the speed.
@export_range(0.0, 1.0, 0.001) var drag := 0.012

@export_group("Softness")
## How far a wheel sinks in under its normal load, in metres. 0 = hard ground.
@export_range(0.0, 0.4, 0.005) var give := 0.0
## The deepest a wheel can dig itself in by spinning, in metres.
@export_range(0.0, 0.6, 0.01) var depth := 0.0
## How fast a spinning wheel digs: metres per second, for each m/s of wheelspin.
@export_range(0.0, 0.1, 0.001) var digging := 0.0
## How hard the ground holds back a wheel that has sunk in. 1 = like loose earth.
@export_range(0.0, 2.0, 0.05) var stickiness := 1.0

@export_group("Effects")
## Dust raised by the tyres, 0 to 1, and its colour next to the usual gravel dust.
@export_range(0.0, 1.0, 0.05) var dust := 1.0
@export var dust_tint := Color.WHITE
## Colour of the lumps a slipping tyre throws up.
@export var clod_colour := Color(0.36, 0.24, 0.15)
## Colour of the water that splashes up where a stream runs over this ground.
@export var water_tint := Color.WHITE
## Stones that rattle against the truck, 0 to 1.
@export_range(0.0, 1.0, 0.05) var stones := 1.0
## Mud that sticks to the bodywork, 0 to 1.
@export_range(0.0, 1.0, 0.05) var splatter := 0.0

@export_group("Sound")
@export var roll_sound: AudioStream
## Single crunches heard at walking pace. Empty for ground that has none.
@export var crunch_sound: AudioStream
@export var slide_sound: AudioStream
@export var spin_sound: AudioStream

@export_group("Look")
## What the terrain shader paints: red = mud, green = sand, blue = rock, alpha = asphalt.
## All zero = plain earth.
@export var paint := Color(0.0, 0.0, 0.0, 0.0)


func is_soft() -> bool:
	return depth > 0.0
