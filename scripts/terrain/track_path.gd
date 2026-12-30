@tool
class_name TrackPath
extends Path3D
## A road or a trail: its line, its width, and what lies along it.

## Width in metres along the path (0 = start, 1 = end).
@export var width: Curve
## The ground wherever no section says otherwise.
@export var ground: Ground
@export var bank := 0.35
@export var sections: Array[TrackSection]
## Stretches, from x to y metres, that are buried or closed: a reset puts no truck there.
@export var blocked := PackedVector2Array()

const CLEARANCE := 6.0  ## Room between a truck and a blocked stretch after a reset, metres.


func length() -> float:
	return curve.get_baked_length()


## Keeps an offset on the path: past the end, a closed road starts again and others stop.
func on_path(offset: float) -> float:
	return fposmod(offset, length()) if curve.closed else clampf(offset, 0.0, length())


## The offset itself, or the nearest one outside a blocked stretch.
func unblocked(offset: float) -> float:
	for stretch in blocked:
		var before := stretch.x - CLEARANCE
		var after := stretch.y + CLEARANCE
		if offset > before and offset < after:
			var is_before_free := before > 0.0
			var is_after_free := after < length()
			return before if is_before_free and (offset - before < after - offset or not is_after_free) else after
	return offset


## The middle of the path at an offset, in the world.
func point(offset: float) -> Vector3:
	return to_global(curve.sample_baked(on_path(offset)))


func half_width(offset: float) -> float:
	return width.sample_baked(on_path(offset) / length()) * 0.5


func section_at(offset: float) -> TrackSection:
	for section in sections:
		if section.contains(offset):
			return section
	return null


func ground_at(offset: float) -> Ground:
	var section := section_at(offset)
	return section.ground if section and section.ground and section.strength(offset) > 0.5 else ground


## What the terrain shader paints there: see Ground.paint.
func paint_at(offset: float) -> Color:
	const BLEND := 2.0  # Metres before and after the border over which the paint changes.
	var paint := ground.paint
	for section in sections:
		if section.ground:
			var middle := TrackSection.FADE * 0.5
			var share := smoothstep(-BLEND, BLEND, offset - section.from - middle) * smoothstep(-BLEND, BLEND, section.to - middle - offset)
			paint = paint.lerp(section.ground.paint, share)
	return paint


func relief(offset: float, lateral: float) -> float:
	var section := section_at(offset)
	return section.relief(offset, lateral) if section else 0.0


func bank_at(offset: float) -> float:
	var section := section_at(offset)
	return lerpf(bank, section.bank, section.strength(offset)) if section else bank
