@tool
class_name TyreTrack
extends Control
## The track that a mud tyre leaves across the screen: rows of slanted lugs, worn out at both ends.

@export var colour := Color(0.20, 0.13, 0.08, 0.85)
@export var lug := Vector2(26.0, 20.0)  ## Size of one lug, pixels.
@export var gap := 12.0  ## Between two lugs in a row.
@export var rows := 4
## How much of it has been driven so far, from 0 to 1.
@export_range(0.0, 1.0) var share := 1.0:
	set(value):
		share = value
		queue_redraw()


func _draw() -> void:
	var step := lug.x + gap
	var count := ceili(size.x / step)
	var row_height := size.y / rows
	for row in rows:
		var is_edge := row == 0 or row == rows - 1
		var slant := row_height * (0.55 if row < rows / 2.0 else -0.55)
		for i in count:
			var x := i * step + (0.0 if row % 2 == 0 else step * 0.5)
			var along := x / size.x
			if along > share:
				break
			# Thin at both ends, as if the tyre had only touched the ground there.
			var strength := smoothstep(0.0, 0.18, along) * smoothstep(0.0, 0.18, 1.0 - along)
			var worn := fposmod(sin(i * 12.9898 + row * 78.233) * 43758.5453, 1.0)
			if worn > 0.35 + strength:
				continue
			var y := row * row_height + (row_height - lug.y) * 0.5
			var wide := lug.x * (0.72 if is_edge else 1.0)
			var shape := PackedVector2Array([Vector2(x, y), Vector2(x + wide, y), Vector2(x + wide + slant, y + lug.y), Vector2(x + slant, y + lug.y)])
			draw_colored_polygon(shape, Color(colour, colour.a * strength * lerpf(0.6, 1.0, worn)))
