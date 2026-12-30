class_name InterfaceAudio
extends AudioStreamPlayer
## Sounds that belong to the game and not to a place: starting lamps, checkpoints, results.
## One player mixes them all, so starting a sound never cuts off another.

@export var count: AudioStream
@export var go: AudioStream
@export var checkpoint: AudioStream
@export var penalty: AudioStream
@export var finish: AudioStream
@export var click: AudioStream


func _ready() -> void:
	var mixer := AudioStreamPolyphonic.new()
	mixer.polyphony = 6
	stream = mixer
	play()


func sound(recording: AudioStream) -> void:
	(get_stream_playback() as AudioStreamPlaybackPolyphonic).play_stream(recording)
