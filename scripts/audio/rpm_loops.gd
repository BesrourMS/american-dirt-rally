class_name RpmLoops
extends RefCounted
## Blends a row of engine loops recorded at different revs into one continuous sound.
##
## Only the two loops nearest to the current revs are heard, each shifted by a little, so the
## tone changes character on the way up instead of just getting higher.

var _source: SoundSource
var _rpms: PackedFloat32Array
var _voices: Array[int] = []


func _init(source: SoundSource, rpms: PackedFloat32Array, loops: Array[AudioStream]) -> void:
	_source = source
	_rpms = rpms
	# Started in the same instant and always kept at matching speeds, they stay in step.
	AudioServer.lock()
	for loop in loops:
		_voices.append(source.start(loop, 0.0))
	AudioServer.unlock()


func sound(rpm: float, tone: float, gain: float) -> void:
	var place := _place_of(rpm)
	for i in _voices.size():
		var share := cos(clampf(absf(place - i), 0.0, 1.0) * PI * 0.5) * gain
		_source.adjust(_voices[i], share, maxf(rpm / _rpms[i] * tone, 0.05))


## Where these revs fall in the row: 2.5 is halfway between the third and fourth loop.
func _place_of(rpm: float) -> float:
	for i in _rpms.size() - 1:
		if rpm < _rpms[i + 1]:
			return i + clampf(log(maxf(rpm, 1.0) / _rpms[i]) / log(_rpms[i + 1] / _rpms[i]), 0.0, 1.0)
	return _rpms.size() - 1
