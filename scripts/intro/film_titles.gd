class_name FilmTitles
extends Control
## What can be read while the intro plays: the headline of a shot, the state it is filmed in with
## its place on the way across the country, and how to skip it all. And the black bars of the
## cinema, which are only as high as the shape of the screen leaves room for.

const EDGE := 64.0  ## Space beside the words, in pixels.
const ARRIVAL := 0.45  ## Seconds in which words come in.
const LEAVING := 0.25
const NARROW := 900.0  ## On screens narrower than this, in pixels, the words get smaller.

## The states in the order in which the film visits them.
@export var route: PackedStringArray

var _bar := 0.0  ## How far the bars have closed in, from 0 to 1.

@onready var _top: ColorRect = $TopBar
@onready var _bottom: ColorRect = $BottomBar
@onready var _words: Label = $Words
@onready var _state: Control = $State
@onready var _name: Label = $State/Name
@onready var _note: Label = $State/Note
@onready var _way: RouteLine = $State/Way
@onready var _skip: Button = $Skip


func _ready() -> void:
	resized.connect(_fit)
	_words.hide()
	_state.hide()
	_way.stops = route
	_fit()


## The bars close in as the film begins.
func open() -> void:
	create_tween().tween_method(_set_bars, 0.0, 1.0, 1.2).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


func hide_hint() -> void:
	create_tween().tween_property(_skip, "modulate:a", 0.0, 0.3)


## The words of a shot, `time` seconds after it began.
func show_at(shot: IntroShot, time: float) -> void:
	_words.visible = shot.words != ""
	if _words.visible:
		_words.text = shot.words
		_bring(_words, time, shot.seconds)
	_state.visible = shot.place != ""
	if not _state.visible:
		return
	_name.text = shot.place
	_note.text = shot.place_note
	_bring(_state, time, shot.seconds)
	var stop := route.find(shot.place)
	if stop >= 0:
		_way.reached = lerpf(maxf(stop - 1.0, 0.0), stop, smoothstep(0.0, 0.9, time))


## They slide in, go on moving but hardly, and fade just before the cut.
func _bring(words: Control, time: float, seconds: float) -> void:
	var come := 1.0 - pow(1.0 - clampf(time / ARRIVAL, 0.0, 1.0), 4.0)
	words.modulate.a = clampf(time / (ARRIVAL * 0.5), 0.0, 1.0) * clampf((seconds - time) / LEAVING, 0.0, 1.0)
	words.position.x = EDGE * words.scale.x - 46.0 * (1.0 - come) + time * 5.0


func _set_bars(share: float) -> void:
	_bar = share
	_fit()


func _fit() -> void:
	var room := clampf((size.y - size.x / Intro.PICTURE_RATIO) * 0.5, 0.0, size.y * Intro.MOST_BAR) * _bar
	_top.size = Vector2(size.x, room)
	_bottom.position = Vector2(0.0, size.y - room)
	_bottom.size = Vector2(size.x, room)
	var small := clampf(size.x / NARROW, 0.45, 1.0)
	_words.scale = Vector2.ONE * small
	_words.position.y = size.y - maxf(room, 30.0) - (_words.size.y + 18.0) * small
	_state.scale = Vector2.ONE * small
	_state.position.y = size.y - maxf(room, 30.0) - (_state.size.y + 22.0) * small
