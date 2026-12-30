class_name SoundSource
extends Node3D
## One place that many sounds come from, like the exhaust or an axle.
##
## Works like an AudioStreamPlayer3D: louder when near, and panned to where it is on screen. It
## does not use one, because Godot's 3D players replace their volume settings 120 times a second
## and free the old ones without asking the audio thread. On a busy PC that crashes the game now
## and then (found in 4.4.1 and 4.8). So a plain player runs here without ever being changed: its
## sounds are mixed inside it, and distance and direction are set on a bus of its own.

const NO_VOICE := AudioStreamPlaybackPolyphonic.INVALID_ID
const SILENT_DB := -80.0

## A bus of its own in default_bus_layout.tres, whose first effect is a Panner.
@export var bus: StringName
@export_range(1, 64) var voices := 16
## Distance, in metres, where sounds have their normal loudness.
@export var unit_size := 7.0
## The most that coming closer can add, in dB.
@export var max_db := 6.0
## How far to the side a sound can move: 1 = into one ear only.
@export_range(0.0, 1.0) var width := 0.6

var _mixer: AudioStreamPlaybackPolyphonic
var _bus_index := 0
var _panner: AudioEffectPanner


func _ready() -> void:
	var sounds := AudioStreamPolyphonic.new()
	sounds.polyphony = voices
	var player := AudioStreamPlayer.new()
	player.stream = sounds
	player.bus = bus
	add_child(player)
	player.play()
	_mixer = player.get_stream_playback()
	_bus_index = AudioServer.get_bus_index(bus)
	_panner = AudioServer.get_bus_effect(_bus_index, 0)
	_place()


func _process(_delta: float) -> void:
	_place()


## Loudness and direction as heard from the camera.
func _place() -> void:
	var camera := get_viewport().get_camera_3d()
	if not camera:
		return
	var from_camera := global_position * camera.global_transform.orthonormalized()
	var distance := maxf(from_camera.length(), 0.1)
	AudioServer.set_bus_volume_db(_bus_index, clampf(linear_to_db(unit_size / distance), SILENT_DB, max_db))
	# Straight ahead and behind are the middle. Very close by, direction fades away.
	_panner.pan = from_camera.x / distance * width * minf(distance / 2.0, 1.0)


## Starts a sound and returns its voice, a number to adjust or end it with.
func start(sound: AudioStream, gain := 1.0, pitch := 1.0, from := 0.0) -> int:
	return _mixer.play_stream(sound, from, _to_db(gain), pitch)


func adjust(voice: int, gain: float, pitch: float) -> void:
	_mixer.set_stream_volume(voice, _to_db(gain))
	_mixer.set_stream_pitch_scale(voice, pitch)


func end(voice: int) -> void:
	_mixer.stop_stream(voice)


func is_sounding(voice: int) -> bool:
	return voice != NO_VOICE and _mixer.is_stream_playing(voice)


func _to_db(gain: float) -> float:
	return linear_to_db(gain) if gain > 0.0001 else SILENT_DB
