class_name IntroCue
extends Resource
## Something that happens at a moment of a shot: a sound, or something on the set or the screen.

## What a sound belongs to. Each has its own volume in the sound settings of the game.
enum Group {
	EFFECT,  ## It belongs to nothing that can be seen, like the hit under the title. It goes with the music.
	NATURE,  ## The air of a place.
	ENGINE,
	VEHICLE,  ## Tyres, stones, springs, water.
}

## Seconds after the shot begins. Less than 0 is before the cut, and fits a sound that swells into it.
@export var at := 0.0
@export var sound: AudioStream
@export_range(-40.0, 12.0, 0.5) var loudness_db := 0.0
@export var group := Group.EFFECT
## The name of a function to call, without arguments: one of the set's script or of the intro's.
@export var action: StringName
