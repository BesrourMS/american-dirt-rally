class_name TruckChoice
extends RefCounted
## Which truck the player drives. The garage and the T key change it; it is kept on disk by the
## truck's name, so that the list of trucks may change.

const FILE := "user://garage.cfg"

var index := 0

var _names: Array[String]
var _file := FILE


## `file` is empty in tests, which then start with the first truck and leave nothing behind.
func _init(names: Array[String], file := FILE) -> void:
	_names = names
	_file = file
	var saved := ConfigFile.new()
	if _file and saved.load(_file) == OK:
		index = maxi(_names.find(saved.get_value("garage", "truck", "")), 0)


func pick(new_index: int) -> void:
	index = posmod(new_index, _names.size())
	if _file:
		var saved := ConfigFile.new()
		saved.set_value("garage", "truck", _names[index])
		saved.save(_file)
