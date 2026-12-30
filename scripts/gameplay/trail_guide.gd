class_name TrailGuide
extends Node
## Tells the driver what comes next on the trail, early enough to change the drive mode.

const NOTICE := 16.0  ## Metres before a section where its advice appears,
const NOTICE_TIME := 1.6  ## plus what the truck covers in this many seconds.
const FORK_NOTICE := 110.0  ## Metres before the trail turns off, when the route follows it.
const ON_TRAIL := 1.5  ## Metres past the trail's edge that still count as being on it.
const SHORTEST := 2.5  ## Seconds an advice stays at least.

var stage: RallyStage:
	set(new_stage):
		stage = new_stage
		_shown = null
		set_physics_process(stage != null)
var truck: PickupTruck
var hud: RacingHUD
var is_quiet := false  ## True while the trail is not part of what the driver is doing.
var metres_to_trail := INF  ## Set while a stage's route is about to turn onto the trail.

var _shown: TrackSection
var _shown_for := 0.0


func _ready() -> void:
	set_physics_process(stage != null)


func _physics_process(delta: float) -> void:
	_shown_for += delta
	var next := _section_ahead()
	if next == _shown or (_shown and not next and _shown_for < SHORTEST):
		return
	_shown = next
	_shown_for = 0.0
	if next:
		hud.show_advice(next.title, next.advice)
	else:
		hud.hide_advice()


## The announced section the truck is in or heading for, or null.
func _section_ahead() -> TrackSection:
	var trail := stage.trail()
	if is_quiet or not trail or not truck:
		return null
	if metres_to_trail > 0.0 and metres_to_trail < FORK_NOTICE:
		return trail.sections[0]
	var spot := truck.global_position
	if stage.terrain.trail_distance(spot) > ON_TRAIL:
		return null
	var offset := stage.terrain.trail_offset(spot)
	var reach := NOTICE + truck.linear_velocity.length() * NOTICE_TIME
	for section in trail.sections:
		if section.title and offset < section.to and offset > section.from - reach:
			return section
	return null
