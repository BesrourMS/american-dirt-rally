class_name MapMenu
extends CanvasLayer
## The main menu: the map of the United States, the region under the cursor, its stage and its
## special challenge. Regions that are not open yet show what has to be won first. The map only
## reports what the player picked; Main checks again whether that stage may be driven.

signal stage_picked(info: StageInfo)
signal sound_picked
signal garage_picked
signal quit_picked

const NOT_DRIVEN := UiColours.MUTED
const DONE := UiColours.GOOD
const AMBER := UiColours.ACCENT_LETTERS
const CLOSED := Color(0.30, 0.32, 0.34)  ## Dims the picture of a region that is not open yet.
const UNLOCK_AFTER := 0.7  ## Seconds before a newly opened region unlocks, so that it is seen.

@export var pictures: StagePictures

## The truck that the player drives.
var truck: VehicleSpecs:
	set(new_truck):
		truck = new_truck
		%GarageButton.text = "GARAGE" if TouchScreen.is_used else "GARAGE:  %s" % truck.display_name.to_upper()
		if visible:
			_show_challenge(_map.chosen)

var _regions: Array[RallyRegion]
var _practice: StageInfo
var _records: StageRecords
var _progress: RegionProgress
var _trucks: Array[VehicleSpecs]
var _markers: Array[RegionMarker] = []
var _shown: StageInfo  ## The stage whose card is open, or null.
var _key_region: RallyRegion  ## The region whose challenge opens the one that is shown.

@onready var _map: UsMap = %UsMap
@onready var _drive: Button = %DriveButton
@onready var _practice_button: Button = %PracticeButton
@onready var _times: GridContainer = %Times
@onready var _sounds: InterfaceAudio = $Sounds


func _ready() -> void:
	hide()
	_drive.pressed.connect(func() -> void: stage_picked.emit(_shown))
	_practice_button.pressed.connect(_on_practice_pressed)
	_practice_button.focus_entered.connect(_show_practice)
	_practice_button.mouse_entered.connect(_practice_button.grab_focus)
	(%KeyButton as Button).pressed.connect(func() -> void: _marker_of(_key_region).grab_focus())
	(%SoundButton as Button).pressed.connect(sound_picked.emit)
	(%GarageButton as Button).pressed.connect(garage_picked.emit)
	(%QuitButton as Button).pressed.connect(quit_picked.emit)
	_map.resized.connect(_place_markers)
	if TouchScreen.is_used:
		_arrange_for_fingers()


## Larger buttons, two in a row, and less to read.
func _arrange_for_fingers() -> void:
	var panel: Control = %Panel
	panel.offset_left -= 34.0
	TouchScreen.move_in_from_right(panel)
	_map.offset_right = panel.offset_left - 16.0
	_map.offset_bottom += 14.0
	(panel.get_node("All/Head") as Control).custom_minimum_size.y = 88.0
	%Landscape.hide()
	TouchScreen.grow_buttons(panel)
	TouchScreen.put_side_by_side([_practice_button, %GarageButton] as Array[Button])
	TouchScreen.put_side_by_side([%PictureButton, %SoundButton] as Array[Button])
	TouchScreen.hide_quit(%QuitButton)


## Call it once, before `open`.
func setup(regions: Array[RallyRegion], practice: StageInfo, trucks: Array[VehicleSpecs]) -> void:
	_regions = regions
	_practice = practice
	_trucks = trucks
	_map.regions = regions
	_practice_button.text = "PRACTICE" if TouchScreen.is_used else "PRACTICE:  %s" % practice.title
	for region in regions:
		var marker := RegionMarker.new()
		marker.region = region
		_map.add_child(marker)
		marker.focus_entered.connect(_show_region.bind(region))
		marker.mouse_entered.connect(marker.grab_focus)
		marker.pressed.connect(_on_marker_pressed.bind(marker))
		_markers.append(marker)
	_place_markers()
	_join_focus()


## `last` is the stage the player comes from, or null. `opened` is the region that was won there,
## or null: it unlocks before the player's eyes.
func open(records: StageRecords, progress: RegionProgress, last: StageInfo, opened: RallyRegion = null) -> void:
	_records = records
	_progress = progress
	show()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	for marker in _markers:
		marker.is_done = progress.is_won(marker.region)
		marker.is_locked = not progress.is_open(marker.region) or marker.region == opened
	_map.locked = _markers.filter(func(marker: RegionMarker) -> bool: return marker.is_locked).map(func(marker: RegionMarker) -> RallyRegion: return marker.region)
	PanelMotion.enter(%Panel, Vector2(1.0, 0.5))
	if last == _practice and last:
		_practice_button.grab_focus()
	elif opened:
		_marker_of(opened).grab_focus()
		_unlock(_marker_of(opened))
	else:
		_marker_of(progress.region_of(last) if last else _next_to_win()).grab_focus()


## Gives the focus back after another panel has covered the map.
func refocus() -> void:
	%SoundButton.grab_focus()


func refocus_garage() -> void:
	%GarageButton.grab_focus()


## The stage on the card, or the one that has to be won next.
func stage_ahead() -> StageInfo:
	if _shown:
		return _shown
	var next := _next_to_win()
	return next.stages[0] if next.stages else _practice


## Where a player who comes back tomorrow goes on.
func _next_to_win() -> RallyRegion:
	for region in _regions:
		if region.challenge and not _progress.is_won(region):
			return region
	return _regions[0]


func _marker_of(region: RallyRegion) -> RegionMarker:
	for marker in _markers:
		if marker.region == region:
			return marker
	return null


func _unlock(marker: RegionMarker) -> void:
	await get_tree().create_timer(UNLOCK_AFTER).timeout
	if not visible or not marker.is_locked:
		return
	_sounds.sound(_sounds.unlock)
	marker.is_locked = false
	marker.celebrate()
	_map.locked = _map.locked.filter(func(region: RallyRegion) -> bool: return region != marker.region)
	if marker.has_focus():
		_show_region(marker.region)
		PanelMotion.pop(%Card, 0.05)


func _place_markers() -> void:
	for marker in _markers:
		marker.put_at(_map.place_of(marker.region))


## The arrow keys go from pin to pin, from the pins to the card and back.
func _join_focus() -> void:
	for marker in _markers:
		for other in _markers:
			var way := other.position - marker.position
			if other == marker:
				continue
			for side: Array in [[SIDE_LEFT, Vector2.LEFT], [SIDE_RIGHT, Vector2.RIGHT], [SIDE_TOP, Vector2.UP], [SIDE_BOTTOM, Vector2.DOWN]]:
				if way.normalized().dot(side[1]) < 0.35:
					continue
				var known := marker.get_node_or_null(marker.get_focus_neighbor(side[0])) as RegionMarker
				if not known or _effort(way, side[1]) < _effort(known.position - marker.position, side[1]):
					marker.set_focus_neighbor(side[0], marker.get_path_to(other))
		if marker.get_focus_neighbor(SIDE_BOTTOM).is_empty():
			marker.set_focus_neighbor(SIDE_BOTTOM, marker.get_path_to(_practice_button))
		if marker.get_focus_neighbor(SIDE_RIGHT).is_empty():
			marker.set_focus_neighbor(SIDE_RIGHT, marker.get_path_to(_practice_button))


## Pins straight ahead count as nearer than pins off to the side.
func _effort(way: Vector2, ahead: Vector2) -> float:
	return way.length() / maxf(way.normalized().dot(ahead), 0.05)


func _show_region(region: RallyRegion) -> void:
	_map.chosen = region
	%RegionTitle.text = region.title
	%Area.text = region.area
	%Landscape.text = region.landscape
	%Later.visible = region.stages.is_empty()
	var is_locked := _marker_of(region).is_locked
	_key_region = _progress.region_to_win(region)
	%Locked.visible = is_locked
	%KeyButton.visible = _key_region != null
	if _key_region:
		%LockedText.text = "Win the special challenge in %s first." % _key_region.title.capitalize()
		%KeyButton.text = "SHOW %s" % _key_region.title
	else:
		%LockedText.text = "You have won the way in."  # It unlocks in a moment.
	_show_picture(region.stages[0] if region.stages else null, is_locked)
	_show_stage(region.stages[0] if region.stages and not is_locked else null)
	_show_challenge(region)
	for marker in _markers:
		if marker.region == region:
			_drive.focus_neighbor_left = _drive.get_path_to(marker)
			_drive.focus_neighbor_top = _drive.get_path_to(marker)
			%KeyButton.focus_neighbor_left = %KeyButton.get_path_to(marker)
			%KeyButton.focus_neighbor_top = %KeyButton.get_path_to(marker)


func _show_practice() -> void:
	_map.chosen = null
	%RegionTitle.text = "PRACTICE"
	%Area.text = "An invented place, not on the map"
	%Landscape.text = _practice.description
	%Later.hide()
	%Locked.hide()
	_show_picture(_practice, false)
	_show_stage(_practice)
	_show_challenge(null)
	_drive.focus_neighbor_left = _drive.get_path_to(_practice_button)
	_drive.focus_neighbor_top = NodePath()


func _show_picture(info: StageInfo, is_locked: bool) -> void:
	%Picture.texture = pictures.of(info)
	%Picture.modulate = CLOSED if is_locked else Color.WHITE


func _show_stage(info: StageInfo) -> void:
	_shown = info
	%Card.visible = info != null
	if not info:
		return
	%StageName.text = info.title
	%StageSummary.text = info.summary()
	%Ground.text = info.ground


## The challenge of a region and what it opens, and the times of the player's truck: its limit
## there, and its best so far. If another truck was faster, that one too.
func _show_challenge(region: RallyRegion) -> void:
	var challenge := region.challenge if region else null
	%ChallengeCard.visible = challenge != null
	if challenge:
		var is_won := _progress.is_won(region)
		var next := _progress.region_after(region)
		%ChallengeState.text = "WON" if is_won else "TO WIN"
		%ChallengeState.add_theme_color_override("font_color", DONE if is_won else AMBER)
		if is_won:
			%ChallengeGoal.text = "%s is open." % next.title.capitalize() if next else "Every region is won."
		else:
			%ChallengeGoal.text = "Beat the limit to open %s." % next.title.capitalize() if next else "Beat the limit: this is the last one."
	for cell in _times.get_children():
		_times.remove_child(cell)
		cell.queue_free()
	if not _shown:
		return
	_times.columns = 3 if challenge else 2
	_add_times("", "LIMIT" if challenge else "-", "BEST", NOT_DRIVEN, 14)
	_add_times_of(truck, challenge, Color.WHITE)
	var fastest := _fastest_on(_shown)
	if fastest and fastest != truck:
		_add_times_of(fastest, challenge, NOT_DRIVEN)


func _add_times_of(specs: VehicleSpecs, challenge: RegionChallenge, colour: Color) -> void:
	var limit := challenge.limit_for(specs) if challenge else 0.0
	var best := _records.best(_shown, specs.display_name)
	_add_times(specs.display_name, StageResult.clock(limit) if limit > 0.0 else "-", StageResult.clock(best.total()) if best else "-:--.--", colour, 18)


## The truck with the best time on a stage, or null if none has driven it.
func _fastest_on(info: StageInfo) -> VehicleSpecs:
	var fastest: VehicleSpecs
	var time := INF
	for specs in _trucks:
		var best := _records.best(info, specs.display_name)
		if best and best.total() < time:
			time = best.total()
			fastest = specs
	return fastest


func _add_times(first: String, limit: String, best: String, colour: Color, letters: int) -> void:
	for text: String in [first, limit, best] if _times.columns == 3 else [first, best]:
		var cell := Label.new()
		cell.text = text
		cell.modulate = colour
		cell.theme_type_variation = &"Times"
		cell.add_theme_font_size_override("font_size", letters)
		cell.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		if text != first:
			cell.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_times.add_child(cell)


## The first press opens the card, the button on it starts the stage.
func _on_marker_pressed(marker: RegionMarker) -> void:
	marker.grab_focus()
	if _shown:
		_drive.grab_focus()
	elif _key_region:
		marker.refuse()
		%KeyButton.grab_focus()


func _on_practice_pressed() -> void:
	_practice_button.grab_focus()
	_drive.grab_focus()
