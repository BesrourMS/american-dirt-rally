class_name KeyNames
## What is printed on the keys of this keyboard, or on the switches of TouchControls on a phone. Keys are bound by position, so "W / Up" on a
## QWERTY keyboard becomes "Z / Up" on an AZERTY one.

const SWITCHES := { "toggle_four_wheel": "4WD", "toggle_diff_lock": "LOCK", "reset_vehicle": "RESET" }


## All keys of an action: "E", or "W / Up".
static func of(action: String) -> String:
	if TouchScreen.is_used and SWITCHES.has(action):
		return SWITCHES[action]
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
	if not DisplayServer.get_name() in ["headless", "web"]:  # No keyboard layout to ask there.
		place = DisplayServer.keyboard_get_keycode_from_physical(place)
	return OS.get_keycode_string(place)


## {four_wheel} and {diff_lock} in the advice of a trail become the keys on this keyboard.
static func fill_in(advice: String) -> String:
	if TouchScreen.is_used:  # The switches have the names of what they do.
		return advice.replace("{four_wheel}: 4WD", "Touch 4WD").replace("   {diff_lock}: diff lock", " and LOCK")
	return advice.format({ "four_wheel": of("toggle_four_wheel"), "diff_lock": of("toggle_diff_lock") })
