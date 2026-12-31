class_name StageAmbience
extends Node3D
## What a stage sounds like when nobody drives through it: a breeze that comes and goes,
## insects in the verge, birds calling from the trees near the camera, running water, and thunder.
##
## Every stage sets its own sounds, so each region can have its own wildlife.

@export var breeze: AudioStream
@export var breeze_db := -7.0
@export var insects: AudioStream
@export var insects_db := -10.0

@export_group("Birds")
@export var birds: Array[AudioStream]
@export var birds_db := -2.0
## Shortest and longest silence between two calls, in seconds.
@export var quiet_time := Vector2(0.8, 4.5)
## How far from the camera a singing bird can be, in metres.
@export var nearest := 10.0
@export var furthest := 55.0

@export_group("Water")
## Heard from the nearest point of the stage's streams. Needs a SoundSource child "Water".
@export var water: AudioStream
@export var water_db := 0.0

@export_group("Thunder")
## The rumble of a storm that is still far away. Empty = fair weather.
@export var thunder: Array[AudioStream]
@export var thunder_db := -6.0
## Shortest and longest silence between two rolls, in seconds.
@export var thunder_pause := Vector2(12.0, 34.0)

const PERCH := 6.0  ## Height of a bird above the foot of its tree.
const LISTEN_EVERY := 0.1  ## Seconds between two searches for the nearest water.

var _next_call := 2.5
var _song: HitVoice
var _streams: Array[Stream] = []
var _since_search := LISTEN_EVERY
var _storm: AudioStreamPlaybackPolyphonic
var _next_roll := 5.0

@onready var _breeze: AudioStreamPlayer = $Breeze
@onready var _insects: AudioStreamPlayer = $Insects
@onready var _tree: SoundSource = $Bird
@onready var _water: SoundSource = get_node_or_null("Water")


func _ready() -> void:
	_play_loop(_breeze, breeze, breeze_db)
	_play_loop(_insects, insects, insects_db)
	_song = HitVoice.new(_tree, birds, 1.06)
	if thunder:
		_gather_storm()
	if water and _water:
		for stream: Stream in get_parent().find_children("*", "Stream", false):
			_streams.append(stream)
		_water.start(water, db_to_linear(water_db))


func _play_loop(player: AudioStreamPlayer, loop: AudioStream, volume: float) -> void:
	if loop:
		player.stream = loop
		player.volume_db = volume
		player.play(randf() * loop.get_length())


## Thunder comes from the whole sky, so it has no direction.
func _gather_storm() -> void:
	var rolls := AudioStreamPolyphonic.new()
	rolls.polyphony = 2
	var player := AudioStreamPlayer.new()
	player.stream = rolls
	player.bus = _breeze.bus
	add_child(player)
	player.play()
	_storm = player.get_stream_playback()


func _process(delta: float) -> void:
	if _storm:
		_next_roll -= delta
		if _next_roll < 0.0:
			_next_roll = randf_range(thunder_pause.x, thunder_pause.y)
			_storm.play_stream(thunder.pick_random(), 0.0, thunder_db + randf_range(-7.0, 0.0), randf_range(0.85, 1.1))
	_since_search += delta
	if _streams and _since_search >= LISTEN_EVERY:
		_since_search = 0.0
		_follow_water()
	if birds.is_empty() or _song.is_playing():
		return
	_next_call -= delta
	if _next_call > 0.0:
		return
	_next_call = randf_range(quiet_time.x, quiet_time.y)
	var tree := _tree_near_camera()
	if tree != Vector3.INF:
		_tree.global_position = tree + Vector3.UP * PERCH
		_song.hit(db_to_linear(birds_db + randf_range(-5.0, 0.0)))


func _follow_water() -> void:
	var camera := get_viewport().get_camera_3d()
	if not camera:
		return
	var best := INF
	for stream in _streams:
		var spot := stream.to_global(stream.curve.get_closest_point(stream.to_local(camera.global_position)))
		var distance := spot.distance_squared_to(camera.global_position)
		if distance < best:
			best = distance
			_water.global_position = spot


## A random tree within earshot, or INF where there are none.
func _tree_near_camera() -> Vector3:
	var camera := get_viewport().get_camera_3d()
	var stage := get_parent() as RallyStage
	if not camera or not stage or stage.trees().is_empty():
		return Vector3.INF
	var trees := stage.trees()
	for attempt in 60:
		var tree := trees[randi() % trees.size()]
		var distance := tree.distance_to(camera.global_position)
		if distance > nearest and distance < furthest:
			return tree
	return Vector3.INF
