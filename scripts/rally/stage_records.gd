class_name StageRecords
extends RefCounted
## Best times, one per stage and truck, kept in a file in the player's own folder.

const FILE := "user://records.cfg"

var _path := FILE
var _file := ConfigFile.new()


func _init(path := FILE) -> void:
	_path = path
	if FileAccess.file_exists(_path) and _file.load(_path) != OK:
		push_warning("The best times in %s cannot be read, so a new list is started." % _path)
		_file.clear()


## The best run on a stage with one truck, or null. Runs on an older version of the stage,
## with another length or other checkpoints, do not count.
func best(info: StageInfo, truck: String) -> StageResult:
	var data: Variant = _file.get_value(info.id, truck, 0)
	if not data is Dictionary or data.get("route") != _shape_of(info):
		return null
	var time: Variant = data.get("time")
	var splits: Variant = data.get("splits")
	if not time is float or time <= 0.0 or not splits is PackedFloat32Array or splits.size() != info.checkpoints:
		return null
	var result := StageResult.new()
	result.truck = truck
	result.driving_time = time
	result.missed = maxi(int(data.get("missed", 0)), 0)
	result.resets = maxi(int(data.get("resets", 0)), 0)
	result.splits = splits
	return result


## Saves a run if it beats the best one with the same truck. Returns whether it did.
func submit(info: StageInfo, result: StageResult) -> bool:
	var old := best(info, result.truck)
	if old and old.total() <= result.total():
		return false
	_file.set_value(info.id, result.truck, {
		"route": _shape_of(info), "time": result.driving_time, "missed": result.missed,
		"resets": result.resets, "splits": result.splits })
	var error := _file.save(_path)
	if error != OK:
		push_warning("The best time could not be saved: %s." % error_string(error))
	return true


## Changes when the route does.
func _shape_of(info: StageInfo) -> String:
	return "%d m, %d checkpoints" % [info.length, info.checkpoints]
