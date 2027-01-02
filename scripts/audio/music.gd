class_name Music
extends RecordedSound
## The soundtrack: one piece for the intro, one behind the map and the menus. While a truck is
## being driven there is none, so that the engine can be heard.

const SILENT_DB := -60.0

@export var opening: AudioStream
@export var menu: AudioStream

var _voice := NO_VOICE
var _playing: AudioStream
var _volume := SILENT_DB  ## Of the piece that is playing, in dB.
var _fade: Tween


## Starts a piece, unless it is already playing. The one before it fades out meanwhile.
func play_piece(piece: AudioStream, fade_in := 1.2) -> void:
	if piece == _playing:
		return
	fade_out(maxf(fade_in, 0.4))
	_playing = piece
	_volume = SILENT_DB if fade_in > 0.0 else 0.0
	_voice = start(piece, _volume)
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
	_fading(voice, SILENT_DB, seconds).tween_callback(end.bind(voice))


## Goes on where a piece stands, so that turning round half way makes no jump.
func _fading(voice: int, goal_db: float, seconds: float) -> Tween:
	var fade := create_tween()
	var from := db_to_linear(_volume)
	fade.tween_method(_fade_voice.bind(voice), from, db_to_linear(goal_db), seconds)
	return fade


func _fade_voice(gain: float, voice: int) -> void:
	var loudness := linear_to_db(maxf(gain, 0.001))
	if voice == _voice:
		_volume = loudness
	set_loudness(voice, loudness)
