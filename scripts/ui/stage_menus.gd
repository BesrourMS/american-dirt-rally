class_name StageMenus
extends CanvasLayer
## The menus around a stage: before the start, while paused, and the results. They only report
## what the player picked.

signal start_picked
signal truck_picked
signal free_drive_picked
signal resume_picked
signal menu_picked
signal map_picked
signal quit_picked

const NEW_BEST := Color(0.42, 0.90, 0.40)

@onready var _start: Control = %Start
@onready var _pause: Control = %Pause
@onready var _results: Control = %Results
@onready var _restart_button: Button = %PauseRestart


func _ready() -> void:
	%StartButton.pressed.connect(start_picked.emit)
	%TruckButton.pressed.connect(truck_picked.emit)
	%FreeButton.pressed.connect(free_drive_picked.emit)
	%StartMapButton.pressed.connect(map_picked.emit)
	%ResumeButton.pressed.connect(resume_picked.emit)
	%AgainButton.pressed.connect(start_picked.emit)
	_restart_button.pressed.connect(start_picked.emit)
	for button: Button in [%PauseMenuButton, %ResultsMenuButton]:
		button.pressed.connect(menu_picked.emit)
	%PauseQuit.pressed.connect(quit_picked.emit)
	close()


func close() -> void:
	for panel: Control in [_start, _pause, _results]:
		panel.hide()
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN  # No pointer in the picture while driving.


func is_open() -> bool:
	return _start.visible or _pause.visible or _results.visible


func open_start(info: StageInfo, records: StageRecords, truck: String, truck_names: Array[String]) -> void:
	%StartTitle.text = info.title
	%StartLength.text = info.summary()
	%StartDescription.text = info.description
	var lines := PackedStringArray()
	for truck_name in truck_names:
		var best := records.best(info, truck_name)
		lines.append("%s   %s" % [StageResult.clock(best.total()) if best else "-:--.--", truck_name])
	%StartRecords.text = "\n".join(lines)
	var was_open := _start.visible
	%TruckButton.text = "TRUCK:  %s" % truck.to_upper()
	_open(_start, null if was_open else %StartButton)


func open_pause(is_timed: bool) -> void:
	_restart_button.text = "RESTART STAGE" if is_timed else "START STAGE"
	_open(_pause, %ResumeButton)


func open_results(result: StageResult, best_before: StageResult) -> void:
	var is_best := best_before == null or result.total() < best_before.total()
	%ResultsTitle.text = "NEW BEST TIME" if is_best else "STAGE COMPLETE"
	%ResultsTitle.add_theme_color_override("font_color", NEW_BEST if is_best else Color(1.0, 0.78, 0.22))
	%ResultsTruck.text = result.truck
	%DrivingTime.text = StageResult.clock(result.driving_time)
	%MissedName.text = _count("Missed checkpoint", "Missed checkpoints", result.missed)
	%MissedTime.text = "+%d s" % roundi(result.missed * StageResult.MISSED_PENALTY)
	%ResetsName.text = _count("Reset", "Resets", result.resets)
	%ResetsTime.text = "+%d s" % roundi(result.resets * StageResult.RESET_PENALTY)
	%TotalTime.text = StageResult.clock(result.total())
	%BeforeName.text = "Best before" if is_best else "Best time"
	%BeforeTime.text = StageResult.clock(best_before.total()) if best_before else "none"
	%Difference.text = StageResult.difference(result.total(), best_before.total()) if best_before else ""
	_open(_results, %AgainButton)


func _count(one: String, many: String, number: int) -> String:
	return "%s:  %d" % [one if number == 1 else many, number]


func _open(panel: Control, focus: Button) -> void:
	for other: Control in [_start, _pause, _results]:
		other.visible = other == panel  # An open one is not hidden first: that would drop its focus.
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if focus:
		focus.grab_focus()
