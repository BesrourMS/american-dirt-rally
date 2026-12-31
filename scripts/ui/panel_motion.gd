class_name PanelMotion
## How panels and numbers move into the picture, so that all menus do it alike.

const SECONDS := 0.24


## A panel comes a little closer and fades in. It keeps its place, whatever its layout.
static func enter(panel: Control, from := Vector2(0.5, 0.5)) -> void:
	panel.pivot_offset = panel.size * from
	panel.scale = Vector2.ONE * 0.94
	panel.modulate.a = 0.0
	var motion := _motion_of(panel)
	motion.tween_property(panel, "scale", Vector2.ONE, SECONDS).set_trans(Tween.TRANS_BACK)
	motion.parallel().tween_property(panel, "modulate:a", 1.0, SECONDS * 0.7).set_trans(Tween.TRANS_SINE)


## Something that has just changed jumps once.
static func pop(part: Control, strength := 0.12) -> void:
	part.pivot_offset = part.size * 0.5
	var motion := _motion_of(part)
	motion.tween_property(part, "scale", Vector2.ONE * (1.0 + strength), 0.09)
	motion.tween_property(part, "scale", Vector2.ONE, 0.32).set_trans(Tween.TRANS_BACK)


## Only one motion at a time: a new one replaces the last.
static func _motion_of(part: Control) -> Tween:
	var last: Tween = part.get_meta(&"motion") if part.has_meta(&"motion") else null
	if last:
		last.kill()
	var motion := part.create_tween().set_ease(Tween.EASE_OUT)
	part.set_meta(&"motion", motion)
	return motion
