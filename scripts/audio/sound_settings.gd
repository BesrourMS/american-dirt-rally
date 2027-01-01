class_name SoundSettings
extends RefCounted
## How loud the player wants each group of sounds, kept in a file in the player's own folder.
##
## Every group is one audio bus. The faders in the Audio tab of the editor stay what they are, the
## game's own mix: the player's 100 % is what they say, and less turns them down from there.

const FILE := "user://settings.cfg"
const SECTION := "volume"
const DEFAULTS := {
	"master": 0.35,
	"environment": 0.55,
	"music": 0.7,
	"vehicle": 0.5,
	"engine": 1.0
}
## The groups in the order in which the menu lists them, and the bus of each.
const BUSES := {
	"master": &"Master", "engine": &"Engine", "vehicle": &"Vehicle", "environment": &"Nature", "music": &"Music" }

static var _mix := {}  ## The faders as the game was made with, read before anything is changed.

var _path := FILE
var _file := ConfigFile.new()
var _is_changed := false


func _init(path := FILE) -> void:
	_path = path

	if FileAccess.file_exists(_path) and _file.load(_path) != OK:
		push_warning("The settings in %s cannot be read, restoring defaults." % _path)
		_file.clear()

	for group: String in BUSES:
		if not _file.has_section_key(SECTION, group):
			_file.set_value(SECTION, group, DEFAULTS[group])
			_is_changed = true

		if not _mix.has(group):
			_mix[group] = AudioServer.get_bus_volume_db(_bus_of(group))

		_apply(group)

	if _is_changed:
		save()


## From 0, silent, to 1.
func volume(group: String) -> float:
	var share: Variant = _file.get_value(SECTION, group, 1.0)
	return clampf(share, 0.0, 1.0) if share is float or share is int else 1.0


## Can be heard at once. Call `save` when the player has let go of the slider.
func set_volume(group: String, share: float) -> void:
	if is_equal_approx(share, volume(group)):
		return
	_file.set_value(SECTION, group, clampf(share, 0.0, 1.0))
	_is_changed = true
	_apply(group)


func reset() -> void:
	for group: String in BUSES:
		set_volume(group, 1.0)


func save() -> void:
	if not _is_changed:
		return
	_is_changed = false
	var error := _file.save(_path)
	if error != OK:
		push_warning("The settings could not be saved: %s." % error_string(error))


## Ears count in ratios, so the loudness follows the square of the slider: half way sounds about
## half as loud.
func _apply(group: String) -> void:
	var share := volume(group)
	var bus := _bus_of(group)
	AudioServer.set_bus_mute(bus, share <= 0.0)
	AudioServer.set_bus_volume_db(bus, _mix[group] + linear_to_db(maxf(share * share, 0.0001)))


func _bus_of(group: String) -> int:
	return AudioServer.get_bus_index(BUSES[group])
