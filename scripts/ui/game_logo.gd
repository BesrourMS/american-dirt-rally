class_name GameLogo
extends Control
## The title of the game, over the track of a tyre. It lands with a blow, and can fly to a
## smaller place.

const LAND_TIME := 0.16
const DRIFT_TIME := 8.0  ## After landing it keeps growing, too slowly to notice.

## Without the tyre track and the names of the regions, as it stands above the map.
@export var is_plain := false

var _motion: Tween

@onready var _track: TyreTrack = $Track
@onready var _title: Control = $Title
@onready var _regions: Control = $Regions


func _ready() -> void:
	_track.visible = not is_plain
	_regions.visible = not is_plain


func land() -> void:
	show()
	pivot_offset = size * 0.5
	scale = Vector2.ONE * 1.9
	modulate.a = 0.0
	_regions.modulate.a = 0.0
	_track.share = 0.0
	_motion = create_tween()
	_motion.tween_property(self, "scale", Vector2.ONE, LAND_TIME).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	_motion.parallel().tween_property(self, "modulate:a", 1.0, LAND_TIME * 0.7)
	_motion.tween_callback(_tremble)
	_motion.tween_property(_track, "share", 1.0, 0.7).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_motion.parallel().tween_property(_regions, "modulate:a", 1.0, 0.6).set_delay(0.5)
	_motion.parallel().tween_property(self, "scale", Vector2.ONE * 1.05, DRIFT_TIME)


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


func _tremble() -> void:
	var home := _title.position
	var blow := create_tween()
	for i in 5:
		var way := Vector2(9.0, 5.0).rotated(i * 2.4) * (1.0 - i / 5.0)
		blow.tween_property(_title, "position", home + way, 0.03)
	blow.tween_property(_title, "position", home, 0.04)
