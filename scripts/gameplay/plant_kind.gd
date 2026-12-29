@tool
class_name PlantKind
extends Resource
## One sort of plant and where it likes to grow. StageScenery scatters each kind in its
## list; add an entry there for a new plant, no code needed.

@export var mesh: Mesh
## Cheaper stand-in drawn beyond `detail_distance`. Optional.
@export var far_mesh: Mesh
@export var detail_distance := 130.0
## Beyond this distance the plant is not drawn at all. 0 = always drawn.
@export var view_distance := 0.0
@export var material: Material
@export var casts_shadow := true

@export_group("Where it grows")
## Average gap between candidates, metres.
@export var spacing := 8.0
## Allowed distance from the road edge, metres.
@export var road_gap := 5.0
@export var road_reach := 1000.0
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
