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
			var code := event.physical_keycode
			if DisplayServer.get_name() != "headless":  # No keyboard layout to ask there.
				code = DisplayServer.keyboard_get_keycode_from_physical(code)
			names.append(OS.get_keycode_string(code))
		choices.append(" ".join(names))
	return " / ".join(choices)
