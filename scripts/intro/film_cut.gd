class_name FilmCut
extends Control
## Covers the picture for a moment while one shot gives way to the next: with black, with a flash,
## or with dust that blows across it.

const BEFORE := 0.6  ## The cover comes that much faster than it goes.
const FLASH := Color(1.0, 0.90, 0.74)

var _dust: ShaderMaterial

@onready var _plain: ColorRect = $Plain
@onready var _cloud: ColorRect = $Dust


func _ready() -> void:
	_dust = _cloud.material
	_plain.hide()
	_cloud.hide()


## Looks at the cuts on both sides of the current shot. `starts` = when every shot begins.
func show_at(shots: Array[IntroShot], starts: PackedFloat32Array, current: int, time: float) -> void:
	_plain.hide()
	_cloud.hide()
	_show_cut(shots[current], time - starts[current])
	if current + 1 < shots.size():
		_show_cut(shots[current + 1], time - starts[current + 1])


## `since` = seconds since the cut, less than 0 before it.
func _show_cut(shot: IntroShot, since: float) -> void:
	if shot.entrance == IntroShot.Entrance.CUT:
		return
	var lasts := shot.entrance_seconds * (BEFORE if since < 0.0 else 1.0)
	var cover := 1.0 - smoothstep(0.0, lasts, absf(since))
	if cover <= 0.0:
		return
	if shot.entrance == IntroShot.Entrance.DUST:
		_cloud.show()
		_dust.set_shader_parameter(&"cover", cover)
		_dust.set_shader_parameter(&"travel", since)
		_dust.set_shader_parameter(&"ratio", size.x / maxf(size.y, 1.0))
		return
	_plain.show()
	_plain.color = Color.BLACK if shot.entrance == IntroShot.Entrance.FROM_BLACK else FLASH
	_plain.color.a = cover * cover if shot.entrance == IntroShot.Entrance.FLASH else cover
