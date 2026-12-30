class_name MapMenu
extends CanvasLayer
## The first screen: the map of the United States, the region under the cursor, and its stage.
## It only reports which stage the player picked.

signal stage_picked(info: StageInfo)
signal quit_picked

const NOT_DRIVEN := Color(0.80, 0.75, 0.67)
const DONE := Color(0.42, 0.90, 0.40)

var _regions: Array[RallyRegion]
var _practice: StageInfo
var _records: StageRecords
var _trucks: Array[String]
var _markers: Array[RegionMarker] = []
var _shown: StageInfo  ## The stage whose card is open, or null.

@onready var _map: UsMap = %UsMap
@onready var _drive: Button = %DriveButton
@onready var _practice_button: Button = %PracticeButton


func _ready() -> void:
	hide()
	_drive.pressed.connect(func() -> void: stage_picked.emit(_shown))
	_practice_button.pressed.connect(_on_practice_pressed)
	_practice_button.focus_entered.connect(_show_practice)
	_practice_button.mouse_entered.connect(_practice_button.grab_focus)
	(%QuitButton as Button).pressed.connect(quit_picked.emit)
	_map.resized.connect(_place_markers)


## Call it once, before `open`.
func setup(regions: Array[RallyRegion], practice: StageInfo, trucks: Array[String]) -> void:
	_regions = regions
	_practice = practice
	_trucks = trucks
	_map.regions = regions
	_practice_button.text = "PRACTICE:  %s" % practice.title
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


## `last` is the stage the player comes from, or null.
func open(records: StageRecords, last: StageInfo) -> void:
	_records = records
	show()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	for marker in _markers:
		marker.is_done = marker.region.stages.any(_is_done)
	if last == _practice and last:
		_practice_button.grab_focus()
		return
	for marker in _markers:
		if last in marker.region.stages or (last == null and marker.region.stages):
			marker.grab_focus()
			return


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
	_show_stage(region.stages[0] if region.stages else null)
	for marker in _markers:
		if marker.region == region:
			_drive.focus_neighbor_left = _drive.get_path_to(marker)
			_drive.focus_neighbor_top = _drive.get_path_to(marker)


func _show_practice() -> void:
	_map.chosen = null
	%RegionTitle.text = "PRACTICE"
	%Area.text = "An invented place, not on the map"
	%Landscape.text = _practice.description
	%Later.hide()
	_show_stage(_practice)
	_drive.focus_neighbor_left = _drive.get_path_to(_practice_button)
	_drive.focus_neighbor_top = NodePath()


func _show_stage(info: StageInfo) -> void:
	_shown = info
	%Card.visible = info != null
	if not info:
		return
	%StageName.text = info.title
	%StageSummary.text = info.summary()
	%Ground.text = info.ground
	var is_done := _is_done(info)
	%Status.text = "COMPLETED" if is_done else "NOT COMPLETED YET"
	%Status.add_theme_color_override("font_color", DONE if is_done else NOT_DRIVEN)
	var lines := PackedStringArray()
	for truck in _trucks:
		var best := _records.best(info, truck)
		lines.append("%s   %s" % [StageResult.clock(best.total()) if best else "-:--.--", truck])
	%Times.text = "\n".join(lines)


func _is_done(info: StageInfo) -> bool:
	return _trucks.any(func(truck: String) -> bool: return _records.best(info, truck) != null)


## The first press opens the card, the button on it starts the stage.
func _on_marker_pressed(marker: RegionMarker) -> void:
	marker.grab_focus()
	if _shown:
		_drive.grab_focus()


func _on_practice_pressed() -> void:
	_practice_button.grab_focus()
	_drive.grab_focus()
