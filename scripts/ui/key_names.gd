class_name KeyNames
## What is printed on the keys of this keyboard. Keys are bound by position, so "W / Up" on a
## QWERTY keyboard becomes "Z / Up" on an AZERTY one.


## All keys of an action: "E", or "W / Up".
static func of(action: String) -> String:
	return of_all([action])


## The keys of several actions that belong together: "A D / Left Right".
static func of_all(actions: Array) -> String:
	var choices := PackedStringArray()
	for i in InputMap.action_get_events(actions[0]).size():
		var names := PackedStringArray()
		for action: String in actions:
			var event: InputEventKey = InputMap.action_get_events(action)[i]
			names.append(printed(event.physical_keycode))
		choices.append(" ".join(names))
	return " / ".join(choices)


## What is printed on the key at this place of the keyboard.
static func printed(place: Key) -> String:
	if DisplayServer.get_name() != "headless":  # No keyboard layout to ask there.
		place = DisplayServer.keyboard_get_keycode_from_physical(place)
	return OS.get_keycode_string(place)


## {four_wheel} and {diff_lock} in the advice of a trail become the keys on this keyboard.
static func fill_in(advice: String) -> String:
	return advice.format({ "four_wheel": of("toggle_four_wheel"), "diff_lock": of("toggle_diff_lock") })
