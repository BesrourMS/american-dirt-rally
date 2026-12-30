class_name LoopVoice
extends RefCounted
## A looping sound whose loudness, pitch and recording can change at any moment without a click.

const SILENT := 0.005

var loop: AudioStream  ## What it plays now. Null while silent.

var _source: SoundSource
var _voice := SoundSource.NO_VOICE
var _gain := 0.0


func _init(source: SoundSource) -> void:
	_source = source


## Call every frame. `gain` 0 lets it fade out. Another recording follows once this one has faded.
func sound(wanted: AudioStream, gain: float, pitch: float, delta: float) -> void:
	var goal := gain if wanted == loop else 0.0
	_gain = lerpf(_gain, goal, 1.0 - exp(-delta / 0.05))
	if loop and _gain < SILENT and goal < SILENT:
		_source.end(_voice)
		loop = null
	if not loop and wanted and gain > SILENT:
		loop = wanted
		_gain = 0.0
		_voice = _source.start(loop, _gain, pitch, randf() * loop.get_length())
	if loop:
		_source.adjust(_voice, _gain, clampf(pitch, 0.3, 3.0))
