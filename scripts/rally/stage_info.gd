class_name StageInfo
extends Resource
## What the menus show about a stage without loading it. The stage's Route uses the same
## resource, and warns when the length or the number of checkpoints no longer fits.

## Never changes: the best times are filed under it.
@export var id := ""
@export var title := ""
@export_multiline var description := ""
## Shown on the map, such as "Mountain road, creek crossings, mud".
@export var ground := ""
## Loaded only when the stage is opened.
@export_file("*.tscn") var scene := ""
## The land seen from above, two pixels per metre, made by tools/bake_stage_maps.gd. Loaded
## together with the stage.
@export_file("*.webp") var map := ""

@export_group("Measured")
@export var length := 0  ## From the start line to the finish, in whole metres.
@export var checkpoints := 0


## "2.4 km   14 checkpoints".
func summary() -> String:
	return "%.1f km   %d checkpoints" % [length / 1000.0, checkpoints]
