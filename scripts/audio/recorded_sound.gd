class_name RecordedSound
extends AudioStreamPlayer
## Plays finished recordings that must never falter: the music, and the sound of the intro.
##
## Like SoundSource, one player mixes everything and is never changed itself: only the voices in it
## change their volume. In a browser without threads the game can only mix sound between two
## pictures, and every picture that takes long would be a gap. There the browser plays these
## recordings by itself, which takes a player for each, and its volume may be changed.

const NO_VOICE := AudioStreamPlaybackPolyphonic.INVALID_ID
## What a browser plays by itself does not go through the limiter of the game's mix. This leaves
## room for the loudest moments instead.
const BROWSER_HEADROOM_DB := -3.0

@export_range(1, 64) var voices := 6  ## Sounds that can be heard at the same time.

## Turns everything it plays up or down, on top of the loudness of each sound.
var fader_db := 0.0:
	set = _set_fader

var _mixer: AudioStreamPlaybackPolyphonic  ## Null if the browser does it.
var _loudness := {}  ## Voice -> what it was started with or set to, in dB.
var _players := {}  ## Voice -> AudioStreamPlayer, in a browser.
var _last_voice := 0


func _ready() -> void:
	if is_played_by_browser():
		return
	var sounds := AudioStreamPolyphonic.new()
	sounds.polyphony = voices
	stream = sounds
	play()
	_mixer = get_stream_playback()


static func is_played_by_browser() -> bool:
	return OS.has_feature("web") and not OS.has_feature("threads")


## Starts a recording `from` seconds after its beginning, and returns its voice.
func start(recording: AudioStream, loudness_db := 0.0, from := 0.0) -> int:
	var voice := NO_VOICE
	if _mixer:
		for old: int in _loudness.keys():
			if not _mixer.is_stream_playing(old):
				_loudness.erase(old)
		voice = _mixer.play_stream(recording, from, loudness_db + fader_db)
	else:
		_last_voice += 1
		voice = _last_voice
		var player := AudioStreamPlayer.new()
		player.stream = recording
		player.bus = bus
		player.playback_type = AudioServer.PLAYBACK_TYPE_SAMPLE
		player.volume_db = loudness_db + fader_db + BROWSER_HEADROOM_DB
		player.finished.connect(end.bind(voice))
		_players[voice] = player
		add_child(player)
		player.play(from)
	if voice != NO_VOICE:
		_loudness[voice] = loudness_db
	return voice


func set_loudness(voice: int, loudness_db: float) -> void:
	if not _loudness.has(voice):
		return
	_loudness[voice] = loudness_db
	if _mixer:
		_mixer.set_stream_volume(voice, loudness_db + fader_db)
	else:
		(_players[voice] as AudioStreamPlayer).volume_db = loudness_db + fader_db + BROWSER_HEADROOM_DB


func end(voice: int) -> void:
	if not _loudness.erase(voice):
		return
	if _mixer:
		_mixer.stop_stream(voice)
	else:
		(_players[voice] as AudioStreamPlayer).queue_free()
		_players.erase(voice)


func _set_fader(loudness_db: float) -> void:
	fader_db = loudness_db
	for voice: int in _loudness:
		set_loudness(voice, _loudness[voice])
