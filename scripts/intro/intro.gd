class_name Intro
extends Node3D
## The opening sequence: an engine starts in the dark, two trucks run through a canyon, and the
## title lands with the last chord. Any key, click or touch goes straight on to the map.
##
## The trucks are the real ones, on a small stage of their own, driven by RoadPilots without a
## cut from the first shot to the last; only the camera jumps. The shots are listed in
## Intro.tscn. Their lengths fit the music, which has a beat every half second.

## The picture is covered: the menu can be opened behind the curtain, which then goes up.
signal covered

const START_AT := 26.0  ## Metres along the road.
const GAP := 13.0  ## Between the two trucks, metres.
const SETTLE := 40  ## Physics steps until the trucks rest on their springs.
const CRANK_TIME := 1.9  ## Seconds in the dark, with the starter and a blip of the throttle.
const CRANK_LOUDNESS := 0.8  ## Of the truck meanwhile, when there is no music yet.
const BLIP := Vector2(1.0, 1.5)  ## When the throttle is pressed meanwhile, seconds.
const CURTAIN_UP := 0.7
const CURTAIN_DOWN := 0.6
const CURTAIN_DOWN_SKIPPED := 0.25
const LOGO_HOME := Vector2(218.0, 56.0)  ## The middle of the title on the map.
const LOGO_HOME_SCALE := 0.35
const BOW := 1.7  ## From the middle of a truck to where it throws up the water, metres.
const MIN_CLEARANCE := 0.35  ## Lowest place for the camera above the ground, metres.

@export var valley: PackedScene
## The first one is the star: it leads, and its sounds are heard.
@export var trucks: Array[PackedScene]
@export var shots: Array[IntroShot]
## The colour of the map, on which the curtain goes up.
@export var map_colour := Color(0.063, 0.078, 0.094)

## Played from the first picture on. Set it before the intro enters the tree.
var music: Music

var _stage: RallyStage
var _trucks: Array[PickupTruck] = []
var _pilots: Array[RoadPilot] = []
var _sources := {}  ## Every SoundSource of the first truck -> its usual unit_size.
var _truck_loudness := 0.0
var _shot := -1  ## Index of the current shot, or -1 before the first.
var _shot_time := 0.0
var _is_over := false
var _shaking := FastNoiseLite.new()
var _clock := 0.0
var _words_motion: Tween
var _curtain_motion: Tween

@onready var _camera: Camera3D = $Camera
@onready var _bow_wave: GPUParticles3D = $BowWave
@onready var _curtain: ColorRect = %Curtain
@onready var _bars: Control = %Bars
@onready var _words: Label = %Words
@onready var _logo: GameLogo = %Logo
@onready var _waiting: Control = %Waiting
@onready var _hint: Label = %Hint


func _ready() -> void:
	_logo.hide()
	_words.hide()
	_bars.modulate.a = 0.0
	_shaking.frequency = 0.9
	_camera.make_current()
	_play()


func _input(event: InputEvent) -> void:
	var is_press := event.is_pressed() and not event.is_echo()
	if is_press and (event is InputEventKey or event is InputEventMouseButton or event is InputEventJoypadButton or event is InputEventScreenTouch):
		get_viewport().set_input_as_handled()
		skip()


func skip() -> void:
	_finish(CURTAIN_DOWN_SKIPPED)


func _play() -> void:
	_stage = valley.instantiate()
	_stage.is_gradual = true
	add_child(_stage)
	if not _stage.is_built:
		await _stage.built
	await get_tree().physics_frame  # The new ground has to exist for the trucks.
	if _is_over:
		return
	for scene in trucks:
		_add_truck(scene)
	for i in SETTLE:
		await get_tree().physics_frame
	await _look_at_everything()
	if _is_over:
		return
	await _start_engine()
	if _is_over:
		return
	_set_off()
	if music:
		music.play_piece(music.opening, 0.0)
	_waiting.hide()
	_next_shot()
	_curtain_motion = create_tween().set_parallel()
	_curtain_motion.tween_property(_curtain, "modulate:a", 0.0, CURTAIN_UP).set_trans(Tween.TRANS_SINE)
	_curtain_motion.tween_property(_bars, "modulate:a", 1.0, CURTAIN_UP)


func _add_truck(scene: PackedScene) -> void:
	var truck: PickupTruck = scene.instantiate()
	if _trucks:
		truck.get_node("Audio").free()  # All trucks share the same buses, so only one can be heard.
	add_child(truck)
	if _trucks.is_empty():
		for source: SoundSource in truck.find_children("*", "SoundSource", true, false):
			_sources[source] = source.unit_size
		_set_truck_loudness(CRANK_LOUDNESS)
	var pilot := RoadPilot.new(_stage.road())
	pilot.side = 0.0 if _trucks.is_empty() else 1.1
	truck.driver = pilot
	truck.terrain = _stage.terrain
	truck.pedals = PickupTruck.Pedals.HELD
	truck.place_at(_stage.road_restart(_stage.road(), START_AT - GAP * _trucks.size()))
	_trucks.append(truck)
	_pilots.append(pilot)


## Less than 1 sounds as if the truck stood further away than it does.
func _set_truck_loudness(share: float) -> void:
	_truck_loudness = share
	for source: SoundSource in _sources:
		source.unit_size = _sources[source] * share


## Shows every shot for one frame behind the curtain. Graphics cards prepare materials when they
## first see them, and that would make the picture stumble at every cut.
func _look_at_everything() -> void:
	for i in shots.size():
		if _is_over:
			return
		_aim(shots[i], 0.0)
		await get_tree().process_frame
	_aim(shots[1], 0.0)  # Close to the truck, whose starter is heard next.


func _start_engine() -> void:
	for truck in _trucks:
		truck.engine.start()
	var time := 0.0
	while time < CRANK_TIME and not _is_over:
		for pilot in _pilots:
			pilot.speed = 100.0 if time > BLIP.x and time < BLIP.y else 0.0
		await get_tree().physics_frame
		time += get_physics_process_delta_time()


## The trucks are already rolling when the picture comes up.
func _set_off() -> void:
	for truck in _trucks:
		truck.pedals = PickupTruck.Pedals.DRIVER
		truck.linear_velocity = -truck.global_basis.z * shots[0].speed
		truck.gear = truck.specs.gear_speeds_kmh.size()
		for i in range(truck.gear - 1, 0, -1):
			if shots[0].speed * 3.6 < truck.specs.gear_speeds_kmh[i - 1] * 0.96:
				truck.gear = i


func _physics_process(_delta: float) -> void:
	if _shot < 0 or _trucks.is_empty():
		return
	var shot := shots[_shot]
	_pilots[0].speed = shot.speed
	_pilots[0].is_sliding = shot.is_sliding
	if _pilots.size() > 1:  # It keeps its distance, and stops short.
		var gap := _pilots[0].offset - _pilots[1].offset
		_pilots[1].speed = maxf(shot.speed + (gap - GAP) * 0.6, 0.0) if shot.speed > 0.0 else 0.0
	_throw_up_water(_trucks[0])


## A truck this fast pushes a wall of water ahead of it, more than the spray of its tyres.
func _throw_up_water(truck: PickupTruck) -> void:
	var wheel := truck.wheels()[0]
	_bow_wave.emitting = wheel.on_ground and wheel.water > 0.06
	if _bow_wave.emitting:
		_bow_wave.global_transform = Transform3D(_along_road(_pilots[0].offset), truck.global_position - truck.global_basis.z * BOW)
		_bow_wave.global_position.y = wheel.contact.y + wheel.water


func _process(delta: float) -> void:
	_clock += delta
	if _shot < 0 or _trucks.is_empty():
		return
	_shot_time += delta
	if _shot_time >= shots[_shot].seconds and not _is_over:
		if _shot + 1 == shots.size():
			_finish(CURTAIN_DOWN)
		else:
			_next_shot()
	_aim(shots[_shot], _shot_time / shots[_shot].seconds)


func _next_shot() -> void:
	_shot_time = maxf(_shot_time - shots[_shot].seconds, 0.0) if _shot >= 0 else 0.0
	_shot += 1
	_say(shots[_shot].words)
	_set_truck_loudness(shots[_shot].truck_loudness)
	if _shot + 1 == shots.size():
		_logo.land()
		_hint.hide()


## Puts the camera where a shot wants it. `share` runs from 0 to 1 over the shot.
func _aim(shot: IntroShot, share: float) -> void:
	var beside := Transform3D(_along_road(_pilots[0].offset), _trucks[0].get_global_transform_interpolated().origin)
	var stand := beside if shot.rides_along else Transform3D(_along_road(shot.road_offset), _stage.road_point(shot.road_offset))
	var place := stand * shot.from.lerp(shot.to, share)
	place.y = maxf(place.y, _stage.height_at(place) + MIN_CLEARANCE)
	var time := _clock * 9.0
	place += Vector3(_shaking.get_noise_1d(time), _shaking.get_noise_1d(time + 300.0), 0.0) * shot.shake
	_camera.look_at_from_position(place, beside * shot.look_from.lerp(shot.look_to, share))
	_camera.fov = lerpf(shot.lens_from, shot.lens_to, share)


## Level, and turned the way the road runs. A truck that slides turns away from it, but the
## camera should not swing round with it.
func _along_road(offset: float) -> Basis:
	var way := _stage.road_point(offset + 4.0) - _stage.road_point(offset - 4.0)
	return Basis.looking_at(way * Vector3(1.0, 0.0, 1.0))


func _say(words: String) -> void:
	if _words_motion:
		_words_motion.kill()
	_words.visible = words != ""
	if not _words.visible:
		return
	_words.text = words
	_words.modulate.a = 0.0
	_words.position.x = 24.0
	_words_motion = create_tween().set_parallel()
	_words_motion.tween_property(_words, "modulate:a", 1.0, 0.18)
	_words_motion.tween_property(_words, "position:x", 64.0, 0.45).set_trans(Tween.TRANS_QUART).set_ease(Tween.EASE_OUT)
	# Until the cut it goes on moving, but hardly.
	_words_motion.chain().tween_property(_words, "position:x", 72.0, 4.0)


## Closes the curtain, lets the menu open behind it, and gives way to it.
func _finish(seconds: float) -> void:
	if _is_over:
		return
	_is_over = true
	set_process_input(false)
	_waiting.hide()
	_hint.hide()
	for motion: Tween in [_words_motion, _curtain_motion]:
		if motion:
			motion.kill()
	var closing := create_tween().set_parallel()
	if _curtain.modulate.a == 1.0:  # Nothing has been shown yet.
		closing.tween_property(_curtain, "color", map_colour, seconds)
	else:
		_curtain.color = map_colour
		closing.tween_property(_curtain, "modulate:a", 1.0, seconds).set_trans(Tween.TRANS_SINE)
	closing.tween_property(_words, "modulate:a", 0.0, seconds)
	closing.tween_property(_bars, "modulate:a", 0.0, seconds)
	closing.tween_method(_set_truck_loudness, _truck_loudness, 0.01, seconds)
	if _logo.visible:
		_logo.fly_to(LOGO_HOME, LOGO_HOME_SCALE, seconds + 0.25)
	await closing.finished
	set_process(false)
	set_physics_process(false)
	covered.emit()
	_bars.hide()
	_clear_stage()
	var leaving := create_tween().set_parallel()
	leaving.tween_property(_curtain, "modulate:a", 0.0, 0.5).set_trans(Tween.TRANS_SINE)
	leaving.tween_property(_logo, "modulate:a", 0.0, 0.25).set_delay(0.25)
	await leaving.finished
	if _stage and not _stage.is_built:
		await _stage.built  # Skipped so early that the land is still being built.
	queue_free()


func _clear_stage() -> void:
	for truck in _trucks:
		truck.queue_free()
	_sources.clear()
	_trucks.clear()
	_pilots.clear()
	if _stage.is_built:
		_stage.queue_free()
		_stage = null
	else:
		_stage.hide()
