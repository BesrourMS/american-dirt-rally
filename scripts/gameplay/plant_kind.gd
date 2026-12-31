@tool
class_name PlantKind
extends Resource
## One sort of plant and where it likes to grow. StageScenery scatters each kind in its
## list; add an entry there for a new plant, no code needed.

@export var mesh: Mesh
## Cheaper stand-in drawn beyond `detail_distance`. Optional.
@export var far_mesh: Mesh
@export var detail_distance := 130.0
## The far mesh is drawn up close too, and `mesh` only adds detail to it.
@export var keeps_far_mesh := false
## Beyond this distance the plant is not drawn at all. 0 = always drawn.
@export var view_distance := 0.0
@export var material: Material
@export var casts_shadow := true

@export_group("Where it grows")
## Average gap between candidates, metres.
@export var spacing := 8.0
## A crop: sown in straight rows along X, `spacing` apart, instead of growing where it likes. The
## mesh is a piece of a row, as long as the spacing.
@export var in_rows := false
## Grows only along the trail, not along the road. The distances below then count from it.
@export var along_trail := false
## Allowed distance from the road edge, metres.
@export var road_gap := 5.0
@export var road_reach := 1000.0
## The part of the stage where it grows, seen from above: x and z in metres. Empty = everywhere.
@export var area := Rect2()
## Heights between which it grows, in metres: for treelines.
@export var lowest := -1000.0
@export var highest := 1000.0
## Slopes between which it grows, in metres up per metre.
@export var flattest := 0.0
@export var steepest := 10.0
## Grows only this close to a stream or pond, in metres, at most 20. 0 = anywhere.
@export_range(0.0, 20.0, 0.5) var near_water := 0.0
## Keeps this far away from a stream, a pond or a dry river bed, in metres. Off by default: plants
## stand in dry beds too.
@export var shore_gap := -100.0
## The deepest water it stands in, in metres. 0 = only on dry land.
@export var wades := 0.0
## Floats on the water instead of standing on its bed, like water lilies.
@export var floats := false
## Chance of growing at a candidate spot, inside and outside of its groves.
@export_range(0.0, 1.0) var density_in_groves := 0.8
@export_range(0.0, 1.0) var density_outside := 0.06
## Kinds with the same number share groves; different numbers grow apart.
@export var grove_seed := 0

@export_group("Look")
@export var smallest := 0.8
@export var largest := 1.4
## Every plant is tinted somewhere between these two.
@export var tint_a := Color.WHITE
@export var tint_b := Color.WHITE
## Trunk radius for collisions, metres. 0 = drive straight through.
@export var trunk_radius := 0.0
