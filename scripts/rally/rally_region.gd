class_name RallyRegion
extends Resource
## A part of the United States where stages are driven, as the map shows it.

@export var title := ""  ## Such as "COLORADO".
@export var state := ""  ## Its name in the state outlines, such as "Colorado".
@export var area := ""  ## The landscape the stages are modelled on.
@export_multiline var landscape := ""
## Where that landscape really lies, in degrees.
@export var longitude := 0.0
@export var latitude := 0.0
## Empty while the region is still being built.
@export var stages: Array[StageInfo]
## What has to be won here before the next region opens. Empty = the next one opens by itself.
@export var challenge: RegionChallenge
