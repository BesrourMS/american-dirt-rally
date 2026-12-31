@tool
class_name TrackSection
extends Resource
## A stretch of a road or trail that is different from the rest: other ground, another
## shape, or obstacles to climb over. Distances are in metres along the path.

enum Shape {
	SMOOTH,
	RUTS,  ## Two deep wheel tracks.
	HUMPS,  ## Mounds left and right in turn, which twist the truck until wheels lift.
	TILT,  ## Falls away towards the right.
	ROCKS,  ## Strewn with rocks.
	LOG,  ## A fallen tree across the path, with a narrow way round its end.
	WHOOPS,  ## Mounds right across the path, one after the other.
	LEDGES,  ## Stone steps to climb: each one rises at once and then slowly falls back.
	TIES,  ## The bed of an old railway: timbers right across the path.
}

## Shown to the driver just before the section. Empty = not announced.
@export var title := ""
@export var advice := ""
@export var from := 0.0
@export var to := 20.0
## Empty = the same ground as the rest of the path.
@export var ground: Ground
@export var shape := Shape.SMOOTH
## Depth of the ruts, height of the humps, whoops or steps, largest rock, thickness of the log, or
## how far the timbers stand out of the ground, in metres.
@export var height := 0.0
## Distance from one hump to the next one on the same side, or from one whoop, step or timber to the next.
@export var spacing := 6.0
## Height of the earth banks beside the path, which keep the truck on it.
@export var bank := 0.35

const FADE := 2.5  ## Metres over which a section's shape comes and goes.
const WHEEL_TRACK := 0.86  ## Distance from the middle of the path to each rut.


func contains(offset: float) -> bool:
	return offset >= from and offset < to


## 1 inside the section, falling to 0 at both ends.
func strength(offset: float) -> float:
	return smoothstep(from, from + FADE, offset) * (1.0 - smoothstep(to - FADE, to, offset))


## Height added to the ground. `lateral` is the distance from the middle, right positive.
func relief(offset: float, lateral: float) -> float:
	match shape:
		Shape.RUTS:
			var from_rut := (absf(lateral) - WHEEL_TRACK) / 0.36
			return -height * exp(-from_rut * from_rut) * strength(offset)
		Shape.HUMPS:
			var side := clampf(lateral / 0.45, -1.0, 1.0)
			return height * side * sin((offset - from) / spacing * TAU) * strength(offset)
		Shape.TILT:
			return -height * clampf(lateral / 2.0, -1.0, 1.0) * strength(offset)
		Shape.WHOOPS:
			return height * (0.5 - 0.5 * cos((offset - from) / spacing * TAU)) * strength(offset)
		Shape.LEDGES:
			var part := fposmod(offset - from, spacing)
			return height * (smoothstep(0.0, 0.35, part) - part / spacing) * strength(offset)
	return 0.0
