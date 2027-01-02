class_name GameLogo
extends Control
## The title of the game, over the track of a tyre. The wind can bring it grain by grain and blow
## it away again, or it lands with a blow, and then it can fly to a smaller place.

const LAND_TIME := 0.14
const LAND_FROM := 2.6  ## Times its size.
const DRIFT_TIME := 8.0  ## After landing it keeps growing, too slowly to notice.
const ROOM := 980.0  ## Width that it needs, pixels. On a narrower screen it is smaller.
const FAINT := 0.9  ## Its size while the wind brings it.

## Without the tyre track and the names of the regions, as it stands above the map.
@export var is_plain := false

var _motion: Tween
var _letters: Array[CanvasItem] = []
var _looks: Array[ShaderMaterial] = []

@onready var _track: TyreTrack = $Track
@onready var _title: Control = $Title
@onready var _regions: Control = $Regions


func _ready() -> void:
	_track.visible = not is_plain
	_regions.visible = not is_plain
	_letters = [$Title/RailLeft, $Title/RailRight, $Title/American, $Title/Words/Dirt, $Title/Words/Rally]


## The wind brings it, over that many seconds, and light runs over the letters.
func form(seconds: float) -> void:
	_start()
	_track.hide()
	_regions.hide()
	scale = Vector2.ONE * _fit() * FAINT
	_set_look(true, &"comes")
	_motion.tween_method(_set_look.bind(&"gone"), 1.0, 0.0, seconds).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_motion.parallel().tween_property(self, "scale", Vector2.ONE * _fit(), DRIFT_TIME)
	_motion.parallel().tween_method(_set_look.bind(&"glint"), -0.1, 1.1, 1.1).set_delay(seconds * 0.75)


## The wind takes it away again.
func blow_away(seconds: float) -> void:
	if _motion:
		_motion.kill()
	_set_look(false, &"comes")
	_motion = create_tween()
	_motion.tween_method(_set_look.bind(&"gone"), 0.0, 1.0, seconds).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN)
	_motion.parallel().tween_property(self, "scale", scale * 1.06, seconds).set_ease(Tween.EASE_IN)
	_motion.tween_callback(hide)


## It falls onto the screen.
func land() -> void:
	_start()
	_track.show()
	_regions.show()
	var full := Vector2.ONE * _fit()
	scale = full * LAND_FROM
	modulate.a = 0.0
	_regions.modulate.a = 0.0
	_track.share = 0.0
	_set_look(0.0, &"gone")
	_motion.tween_property(self, "scale", full, LAND_TIME).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	_motion.parallel().tween_property(self, "modulate:a", 1.0, LAND_TIME * 0.7)
	_motion.tween_callback(_tremble)
	_motion.tween_property(_track, "share", 1.0, 0.7).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_motion.parallel().tween_property(_regions, "modulate:a", 1.0, 0.6).set_delay(0.5)
	_motion.parallel().tween_method(_set_look.bind(&"glint"), -0.1, 1.1, 1.3).set_delay(0.6)
	_motion.parallel().tween_property(self, "scale", full * 1.05, DRIFT_TIME)


## For time that has passed without its motion noticing.
func catch_up(seconds: float) -> void:
	if _motion and _motion.is_valid():
		_motion.custom_step(seconds)


## Shrinks to a place on the screen, given for its middle.
func fly_to(place: Vector2, size_share: float, seconds: float) -> void:
	if _motion:
		_motion.kill()
	var middle := position + pivot_offset
	_motion = create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN_OUT)
	_motion.tween_property(self, "position", position + place - middle, seconds)
	_motion.tween_property(self, "scale", Vector2.ONE * size_share, seconds)
	_motion.tween_property(_track, "modulate:a", 0.0, seconds * 0.5)
	_motion.tween_property(_regions, "modulate:a", 0.0, seconds * 0.5)


func _start() -> void:
	if _motion:
		_motion.kill()
	if _looks.is_empty():  # Its own ones: the logo on the map has the same letters.
		for letter in _letters:
			letter.material = letter.material.duplicate()
			_looks.append(letter.material)
	pivot_offset = size * 0.5
	modulate.a = 1.0
	_set_look(-1.0, &"glint")
	show()
	_motion = create_tween()


func _fit() -> float:
	return minf(get_viewport_rect().size.x / ROOM, 1.0)


func _set_look(value: Variant, what: StringName) -> void:
	var corner := get_global_transform()
	for look in _looks:
		look.set_shader_parameter(&"logo", Vector4(corner.origin.x, corner.origin.y, size.x * corner.get_scale().x, size.y * corner.get_scale().y))
		look.set_shader_parameter(what, value)


func _tremble() -> void:
	var home := _title.position
	var blow := create_tween()
	for i in 7:
		var way := Vector2(13.0, 8.0).rotated(i * 2.4) * (1.0 - i / 7.0)
		blow.tween_property(_title, "position", home + way, 0.03)
	blow.tween_property(_title, "position", home, 0.04)
