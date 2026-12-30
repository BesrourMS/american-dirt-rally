class_name EngineVoice
extends Resource
## The recordings that make up one engine: loops at rising revs, plus starting and stopping.
## Every loop holds whole engine cycles, so neighbours stay in step while they are blended.

@export_group("Exhaust")
@export var rpms: PackedFloat32Array
@export var pull: Array[AudioStream]  ## With the throttle open, one per entry in `rpms`.
@export var coast: Array[AudioStream]  ## With the throttle closed.

@export_group("Under the hood")
@export var bay_rpms: PackedFloat32Array
@export var bay: Array[AudioStream]  ## Air intake, valve gear and fan.

@export_group("Starting and stopping")
@export var starter: AudioStream
@export var stop: AudioStream
