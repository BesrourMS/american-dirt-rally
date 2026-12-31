class_name RegionProgress
extends RefCounted
## Which special challenges have been won, and so which regions are open. Kept in a file in the
## player's own folder.
##
## The regions are played in their order. One is open when every challenge before it is won, so
## there is nothing else to save, and nothing that could contradict it.

const FILE := "user://progress.cfg"
const SECTION := "challenges"

var regions: Array[RallyRegion]
var is_all_open := false  ## For trying things out: see Main.

var _path := FILE
var _file := ConfigFile.new()


func _init(path := FILE) -> void:
	_path = path
	if FileAccess.file_exists(_path) and _file.load(_path) != OK:
		push_warning("The progress in %s cannot be read, so the game starts from the beginning." % _path)
		_file.clear()


func is_won(region: RallyRegion) -> bool:
	return region.challenge != null and _file.get_value(SECTION, region.challenge.stage.id, 0) is Dictionary


func is_open(region: RallyRegion) -> bool:
	return is_all_open or region_to_win(region) == null


## The region whose challenge has to be won next to come closer to opening this one, or null if
## it is open.
func region_to_win(region: RallyRegion) -> RallyRegion:
	for earlier in regions:
		if earlier == region:
			return null
		if earlier.challenge and not is_won(earlier):
			return earlier
	return null


## The region that opens after this one, or null after the last.
func region_after(region: RallyRegion) -> RallyRegion:
	var next := regions.find(region) + 1
	return regions[next] if next > 0 and next < regions.size() else null


## The region a stage belongs to, or null for the practice stage.
func region_of(info: StageInfo) -> RallyRegion:
	for region in regions:
		if info in region.stages:
			return region
	return null


## Whether a stage may be driven at all. Every way into a stage has to ask this.
func may_drive(info: StageInfo) -> bool:
	var region := region_of(info)
	return region == null or is_open(region)


## Saves a won challenge at once. Returns the region it opened, or null if none did.
func win(region: RallyRegion, result: StageResult) -> RallyRegion:
	var next := region_after(region)
	var was_open := next == null or is_open(next)
	if not is_won(region):
		_file.set_value(SECTION, region.challenge.stage.id, {
			"truck": result.truck, "time": result.total(), "limit": result.time_limit })
		var error := _file.save(_path)
		if error != OK:
			push_warning("The progress could not be saved: %s." % error_string(error))
	return next if next and not was_open and is_open(next) else null
