class_name Intro
extends Node3D
## The opening film of the game. Any key, click or touch goes straight on to the map.
##
## It is a list of shots, edited in Intro.tscn: each says where it is filmed, what the trucks do,
## how the camera moves, and what is heard and read. The trucks are the real ones. They play back
## TruckTakes, drives recorded from the physics of the game, so they are always at the same place
## at the same moment and the cuts fall on the beat of the music. The places are FilmSets, pieces
## of the real stages. tools/make_film_sets.gd makes both.

## The picture is covered: the menu can be opened behind the curtain, which then goes up.
signal covered

const SHOW_WAITING_AFTER := 0.5  ## Seconds. A spinner that only flashes up looks like a mistake.
const CURTAIN_DOWN := 0.6
const CURTAIN_DOWN_SKIPPED := 0.25
const LOGO_HOME := Vector2(218.0, 56.0)  ## The middle of the title on the map.
const LOGO_HOME_SCALE := 0.35
const PICTURE_RATIO := 2.35  ## Width by height of the picture between the black bars,
const MOST_BAR := 0.13  ## and the most that one of them takes of the height of the screen.
const WEAK_DUST := 0.55  ## Share of the dust that phones and browsers draw.
const SLOWEST_DELTA := 0.06  ## Frames longer than this are cut short by the engine; the film is not.
const WATCH := Vector2(1.5, 4.0)  ## The seconds of the film in which slow frames are counted.
const SLOW_FRAME := 1.0 / 32.0
const MUSIC_FADE := 0.25  ## Seconds in which the music makes room for a shot.
const LATE := 0.034  ## A sound that is due longer than this is not started at its beginning.

## The intro has been seen, or skipped. It is not shown again until the game is started anew.
static var has_played := false

@export var shots: Array[IntroShot]
## The places. A shot finds its own by the name of the file.
@export_file("*.tscn") var sets: Array[String] = []
## The colour of the map, on which the curtain goes up.
@export var map_colour := Color(0.063, 0.078, 0.094)

## Played from the first picture on. Set it before the intro enters the tree, like the next one.
var music: Music
## Leaves out of the picture what the graphics card cannot manage. May stay empty.
var quality: PictureQuality

var _sets := {}  ## Name -> FilmSet.
var _cast := {}  ## TruckTake -> StuntTruck.
var _set: FilmSet  ## Where it is being filmed.
var _set_time := 0.0
var _shot := -1  ## Index of the current shot, or -1 before the first.
var _starts := PackedFloat32Array()  ## When every shot begins, in seconds, and when the last one ends.
var _time := 0.0  ## Seconds since the first picture.
var _last_ticks := 0
var _cues: Array[Array] = []  ## [moment, IntroCue], in the order in which they are due.
var _is_over := false
var _is_waiting_for_touch := false
var _slow_frames := 0
var _frames := 0
var _is_watched := false  ## The slow frames have been counted. Once is enough.
var _music_fade: Tween
var _loading := ""  ## The set that is being loaded.

@onready var _camera: FilmCamera = $Camera
@onready var _air: WorldEnvironment = $Air
@onready var _sounds: Array[RecordedSound] = [$Effects, $Nature, $Engine, $Vehicle]  ## In the order of IntroCue.Group.
@onready var _curtain: ColorRect = %Curtain
@onready var _cut: FilmCut = %Cut
@onready var _titles: FilmTitles = %Titles
@onready var _logo: GameLogo = %Logo
@onready var _waiting: Control = %Waiting
@onready var _touch: Label = %Touch
@onready var _skip_button: Button = %Skip


func _ready() -> void:
	has_played = true
	_logo.hide()
	_waiting.hide()
	_touch.hide()
	_skip_button.pressed.connect(skip)
	_camera.make_current()
	_plan()
	_play()


func _exit_tree() -> void:
	if music:
		music.fader_db = 0.0


func _input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE  # Somebody reaches for the button.
	# A finger counts once, not again as the mouse that Godot makes of it.
	var is_press := event.is_pressed() and not event.is_echo() and event.device != InputEvent.DEVICE_ID_EMULATION
	if is_press and (event is InputEventKey or event is InputEventMouseButton or event is InputEventJoypadButton or event is InputEventScreenTouch):
		get_viewport().set_input_as_handled()
		if _is_waiting_for_touch:
			_is_waiting_for_touch = false
		else:
			skip()


func skip() -> void:
	_finish(CURTAIN_DOWN_SKIPPED)


## For a game that is closed meanwhile: loads nothing more, and returns once nothing is being loaded.
func stop_loading() -> void:
	_is_over = true
	if not _loading:
		return
	while ResourceLoader.load_threaded_get_status(_loading) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
		await get_tree().process_frame
	ResourceLoader.load_threaded_get(_loading)  # What nobody picks up would stay in memory.
	_loading = ""


## How long the film is, in seconds.
func length() -> float:
	return _starts[-1]


## Works out when every shot begins and when every cue is due.
func _plan() -> void:
	var start := 0.0
	for shot in shots:
		_starts.append(start)
		for cue in shot.cues:
			_cues.append([start + cue.at, cue])
		start += shot.seconds
	_starts.append(start)
	_cues.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])


# --------------------------------------------------------------- getting ready

func _play() -> void:
	get_tree().create_timer(SHOW_WAITING_AFTER).timeout.connect(func() -> void: _waiting.visible = _shot < 0 and not _is_over)
	await _build_sets()
	if not _is_over:
		await _call_trucks()
	if not _is_over:
		await _look_at_everything()
	# A browser lets nothing be heard before the page has been touched once.
	if not _is_over and OS.has_feature("web"):
		await _wait_for_touch()
	if _is_over:
		return
	_waiting.hide()
	if music:
		music.play_piece(music.opening, 0.0)
	_last_ticks = Time.get_ticks_usec()
	_titles.open()
	_next_shot()
	_curtain.hide()


func _build_sets() -> void:
	for path in sets:
		# Browsers usually have no threads; there it is loaded in one go.
		ResourceLoader.load_threaded_request(path)
		_loading = path
		while ResourceLoader.load_threaded_get_status(path) == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			await get_tree().process_frame
		if _is_over:
			return
		_loading = ""
		var film_set: FilmSet = (ResourceLoader.load_threaded_get(path) as PackedScene).instantiate()
		film_set.hide()
		film_set.process_mode = Node.PROCESS_MODE_DISABLED
		add_child(film_set)
		_sets[StringName(path.get_file().get_basename())] = film_set
		await get_tree().process_frame


func _call_trucks() -> void:
	var is_weak := OS.has_feature("mobile") or OS.has_feature("web")
	for shot in shots:
		for take in shot.takes:
			if _is_over:
				return
			if _cast.has(take):
				continue
			var truck := StuntTruck.new(take.truck, take, WEAK_DUST if is_weak else 1.0)
			_cast[take] = truck
			_sets[shot.film_set].add_child(truck)
			truck.hide()
			await get_tree().process_frame


## Shows every shot for one frame behind the curtain. Graphics cards prepare materials when they
## first see them, and that would make the picture stumble at every cut.
func _look_at_everything() -> void:
	for shot in shots:
		if _is_over:
			return
		_enter(shot)
		_show_shot(shot, 0.5, 0.0)
		await get_tree().process_frame
		await get_tree().process_frame


func _wait_for_touch() -> void:
	_is_waiting_for_touch = true
	_waiting.hide()
	_touch.show()
	while _is_waiting_for_touch:
		await get_tree().process_frame
	_touch.hide()


# ------------------------------------------------------------------- the film

func _process(delta: float) -> void:
	if _shot < 0 or _is_over and not _set:
		return
	var real := _real_delta(delta)
	_time += real
	if real > delta and _logo.visible:
		_logo.catch_up(real - delta)
	_watch_frames(delta)
	_catch_up()
	if _time >= length() and not _is_over:
		_finish(CURTAIN_DOWN)
	if not _set:
		return  # Nothing is left to be shown.
	_show_shot(shots[_shot], clampf((_time - _starts[_shot]) / shots[_shot].seconds, 0.0, 1.0), real)
	_cut.show_at(shots, _starts, _shot, _time)
	_titles.show_at(shots[_shot], _time - _starts[_shot])


## Cuts and cues, one after the other in the order of the film, however many of them a long frame has passed: what happens in the barn needs the barn.
func _catch_up() -> void:
	while not _is_over:
		var cut: float = _starts[_shot + 1] if _shot + 1 < shots.size() else INF
		var cue: float = _cues[0][0] if _cues else INF
		if minf(cut, cue) > _time:
			return
		if cut <= cue:
			_next_shot()
		else:
			_do(_cues.pop_front()[1], _time - cue)


## On a slow computer the engine makes long frames look shorter than they were. The music does not.
func _real_delta(delta: float) -> float:
	var ticks := Time.get_ticks_usec()
	var real := (ticks - _last_ticks) / 1000000.0
	_last_ticks = ticks
	return maxf(delta, real) if delta > SLOWEST_DELTA else delta


func _next_shot() -> void:
	_shot += 1
	_enter(shots[_shot])
	_set_music(shots[_shot].music_db, MUSIC_FADE)


## Fades the music to a loudness. 0 is as loud as it plays in the menu.
func _set_music(loudness_db: float, seconds: float) -> void:
	if not music:
		return
	if _music_fade:
		_music_fade.kill()
	_music_fade = create_tween()
	_music_fade.tween_property(music, "fader_db", loudness_db, seconds)


## Goes to the set of a shot, and brings its trucks.
func _enter(shot: IntroShot) -> void:
	var next: FilmSet = _sets[shot.film_set]
	if next != _set:
		if _set:
			_set.hide()
			_set.process_mode = Node.PROCESS_MODE_DISABLED
		_set = next
		_set_time = 0.0
		_set.show()
		_set.process_mode = Node.PROCESS_MODE_INHERIT
		_air.environment = _set.air
	if _set.sun:
		_set.sun.directional_shadow_max_distance = shot.shadow_reach
		if quality:
			quality.light(_air, _set.sun)
	for take: TruckTake in _cast:
		_cast[take].visible = take in shot.takes


func _show_shot(shot: IntroShot, share: float, delta: float) -> void:
	_set_time += delta
	_set.act(_set_time, delta)
	for take in shot.takes:
		_cast[take].play(shot.take_time(share))
	_camera.rumble = _rumble_of(shot)
	_camera.film(shot, share, delta)


## Trucks that go by make the camera tremble.
func _rumble_of(shot: IntroShot) -> float:
	var most := 0.0
	for take in shot.takes:
		var truck: PickupTruck = _cast[take].truck
		var away := truck.global_position.distance_to(_camera.global_position)
		most = maxf(most, clampf(truck.linear_velocity.length() / 25.0, 0.0, 1.2) * clampf(1.0 - away / 14.0, 0.0, 1.0))
	return most * 2.0


func _do(cue: IntroCue, late: float) -> void:
	if cue.sound:
		# After a long frame it goes on where it would be by now, so that it stays with the picture.
		_sounds[cue.group].start(cue.sound, cue.loudness_db, late if late > LATE else 0.0)
	if not cue.action.is_empty():
		if _set.has_method(cue.action):
			_set.call(cue.action)
		elif has_method(cue.action):
			call(cue.action)
		else:
			push_warning("Nobody in the intro knows what to do for the cue \"%s\"." % cue.action)


## Takes a little out of the picture when it stutters, as the game does on a stage.
func _watch_frames(delta: float) -> void:
	if _time < WATCH.x or _is_watched or not quality:
		return
	_frames += 1
	_slow_frames += int(delta > SLOW_FRAME)
	if _time > WATCH.y:
		if _slow_frames * 2 > _frames:
			quality.lower()
		_is_watched = true


# ---------------------------------------------------------- called by the cues

func form_logo() -> void:
	_logo.form(1.7)


func blow_logo_away() -> void:
	_logo.blow_away(0.9)


func land_logo() -> void:
	_logo.land()
	_titles.hide_hint()


# ----------------------------------------------------------------- the ending

## Closes the curtain, lets the menu open behind it, and gives way to it.
func _finish(seconds: float) -> void:
	if _is_over:
		return
	_is_over = true
	set_process_input(false)
	_waiting.hide()
	_touch.hide()
	var closing := create_tween().set_parallel()
	if _curtain.visible:  # Nothing has been shown yet.
		closing.tween_property(_curtain, "color", map_colour, seconds)
	else:
		_curtain.show()
		_curtain.color = map_colour
		_curtain.modulate.a = 0.0
		closing.tween_property(_curtain, "modulate:a", 1.0, seconds).set_trans(Tween.TRANS_SINE)
	closing.tween_property(_titles, "modulate:a", 0.0, seconds)
	closing.tween_property(_cut, "modulate:a", 0.0, seconds)
	for sounds in _sounds:
		closing.tween_property(sounds, "fader_db", -50.0, seconds)
	_set_music(0.0, seconds)
	if _logo.visible:
		_logo.fly_to(LOGO_HOME, LOGO_HOME_SCALE, seconds + 0.25)
	await closing.finished
	covered.emit()
	_clear_sets()
	_titles.hide()
	_cut.hide()
	var leaving := create_tween().set_parallel()
	leaving.tween_property(_curtain, "modulate:a", 0.0, 0.5).set_trans(Tween.TRANS_SINE)
	leaving.tween_property(_logo, "modulate:a", 0.0, 0.25).set_delay(0.25)
	await leaving.finished
	await stop_loading()  # Skipped so early that it may still go on.
	queue_free()


func _clear_sets() -> void:
	_set = null
	_air.queue_free()
	_cast.clear()
	for film_set: FilmSet in _sets.values():
		film_set.queue_free()
	_sets.clear()
