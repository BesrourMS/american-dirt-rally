class_name Music
extends AudioStreamPlayer
## The soundtrack: one piece for the intro, one behind the map and the menus. While a truck is
## being driven there is none, so that the engine can be heard.
##
## Like SoundSource, one player mixes everything, and only the voices in it change their volume.

const SILENT_DB := -60.0

@export var opening: AudioStream
@export var menu: AudioStream

var _mixer: AudioStreamPlaybackPolyphonic
var _voice := AudioStreamPlaybackPolyphonic.INVALID_ID
var _playing: AudioStream
var _loudness := SILENT_DB
var _fade: Tween


func _ready() -> void:
	var pieces := AudioStreamPolyphonic.new()
	pieces.polyphony = 4
	stream = pieces
	play()
	_mixer = get_stream_playback()


## Starts a piece, unless it is already playing. The one before it fades out meanwhile.
func play_piece(piece: AudioStream, fade_in := 1.2) -> void:
	if piece == _playing:
		return
	fade_out(maxf(fade_in, 0.4))
	_playing = piece
	_loudness = SILENT_DB if fade_in > 0.0 else 0.0
	_voice = _mixer.play_stream(piece, 0.0, _loudness)
	if fade_in > 0.0:
		_fade = _fading(_voice, 0.0, fade_in)


func fade_out(seconds := 1.0) -> void:
	if not _playing:
		return
	if _fade:
		_fade.kill()
		_fade = null
	_playing = null
	var voice := _voice
	_fading(voice, SILENT_DB, seconds).tween_callback(_mixer.stop_stream.bind(voice))


## Goes on where a piece stands, so that turning round half way makes no jump.
func _fading(voice: int, goal_db: float, seconds: float) -> Tween:
	var fade := create_tween()
	var from := db_to_linear(_loudness)
	fade.tween_method(_set_loudness.bind(voice), from, db_to_linear(goal_db), seconds)
	return fade


func _set_loudness(gain: float, voice: int) -> void:
	var loudness := linear_to_db(maxf(gain, 0.001))
	if voice == _voice:
		_loudness = loudness
	_mixer.set_stream_volume(voice, loudness)
