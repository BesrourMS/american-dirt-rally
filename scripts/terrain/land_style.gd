@tool
class_name LandStyle
extends Resource
## The character of the land away from the roads: how hilly and rugged it is, how it rises at
## the border, and where the ground is too steep for soil. One per stage.

@export_group("Relief")
## Low country: away from the roads all land lies at `flat_height`, plus the hills. Roads become
## causeways through it.
@export var is_flat := false
@export var flat_height := 0.0
## Height of the rolling hills, in metres, and how many of them fit into a metre.
@export var hill_height := 11.0
@export_range(0.001, 0.1, 0.001) var hill_frequency := 0.011
## Height above which the land is a tableland without hills.
@export var table_from := 100000.0
## Height of sharp ridges and gullies, for mountains. 0 = none.
@export var crag_height := 0.0
@export_range(0.001, 0.1, 0.001) var crag_frequency := 0.012
## Heights between which the ridges grow to their full size, so that valley floors stay smooth.
@export var crags_from := -100.0
@export var crags_full := -99.0
## How gently heights blend from one place to the next: metres, squared.
@export var softness := 250.0
## Metres beside a road over which its own level gives way to the land. Less makes steep
## cuttings and drops, as on a road along a mountainside.
@export_range(4.0, 23.0, 0.5) var verge := 18.0

@export_group("Border")
## Height of the rise that hides the edge of the map, how much it varies, and its width.
@export var rim_height := 17.0
@export var rim_variation := 14.0
@export var rim_width := 62.0

@export_group("Cover")
## What tyres find where the land is steep. Empty = the same as everywhere.
@export var steep_ground: Ground
## Slope from where that begins: 0.5 = half a metre up per metre.
@export var steep_from := 0.6
