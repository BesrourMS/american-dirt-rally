class_name HitVoice
extends RefCounted
## A short sound with one or more recordings. Each time it picks another one, at a slightly
## different pitch, so it never sounds like a machine gun.

var _source: SoundSource
var _recordings: Array[AudioStream]
var _pitch_spread := 1.0
var _last := -1
var _voice := SoundSource.NO_VOICE


## `pitch_spread` is the largest change in pitch, up or down: 1.1 = 10 %.
func _init(source: SoundSource, recordings: Array[AudioStream], pitch_spread := 1.0) -> void:
	_source = source
	_recordings = recordings
	_pitch_spread = pitch_spread


func hit(gain := 1.0, pitch := 1.0) -> void:
	var pick := randi() % _recordings.size()
	if pick == _last:
		pick = (pick + 1) % _recordings.size()
	_last = pick
	_voice = _source.start(_recordings[pick], gain, pitch * pow(_pitch_spread, randf_range(-1.0, 1.0)))


func is_playing() -> bool:
	return _source.is_sounding(_voice)
