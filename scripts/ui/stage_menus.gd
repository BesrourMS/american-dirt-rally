class_name StageMenus
extends CanvasLayer
## The menus around a stage: before the start, while paused, and the results. They only report
## what the player picked.

signal start_picked
signal challenge_picked
## The same kind of run again: the special challenge if it was one.
signal again_picked
signal truck_picked
signal free_drive_picked
signal resume_picked
signal menu_picked
signal map_picked
signal sound_picked
signal quit_picked

const GOOD := Color(0.42, 0.90, 0.40)
const BAD := Color(1.0, 0.42, 0.30)
const PLAIN := Color(1.0, 0.78, 0.22)
const EDGE := Color(0.93, 0.62, 0.13)  ## Of a panel that has nothing special to say.

@onready var _start: Control = %Start
@onready var _pause: Control = %Pause
@onready var _results: Control = %Results
@onready var _restart_button: Button = %PauseRestart
@onready var _challenge_button: Button = %ChallengeButton
@onready var _map_button: Button = %ResultsMapButton


func _ready() -> void:
	%StartButton.pressed.connect(start_picked.emit)
	_challenge_button.pressed.connect(challenge_picked.emit)
	%TruckButton.pressed.connect(truck_picked.emit)
	%FreeButton.pressed.connect(free_drive_picked.emit)
	for button: Button in [%StartMapButton, _map_button]:
		button.pressed.connect(map_picked.emit)
	%PauseSound.pressed.connect(sound_picked.emit)
	%ResumeButton.pressed.connect(resume_picked.emit)
	for button: Button in [%AgainButton, _restart_button]:
		button.pressed.connect(again_picked.emit)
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


## `region` is null for a stage without a special challenge.
func open_start(info: StageInfo, records: StageRecords, truck: VehicleSpecs, truck_names: Array[String], region: RallyRegion, progress: RegionProgress) -> void:
	%StartTitle.text = info.title
	%StartLength.text = info.summary()
	%StartDescription.text = info.description
	var lines := PackedStringArray()
	for truck_name in truck_names:
		var best := records.best(info, truck_name)
		lines.append("%s   %s" % [StageResult.clock(best.total()) if best else "-:--.--", truck_name])
	%StartRecords.text = "\n".join(lines)
	var was_open := _start.visible
	%TruckButton.text = "TRUCK:  %s" % truck.display_name.to_upper()
	var is_open_task := _show_challenge(truck, region, progress)
	if was_open:
		PanelMotion.pop(%ChallengeCard, 0.03)
	_open(_start, null if was_open else (_challenge_button if is_open_task else %StartButton))


## What the special challenge asks of this truck. Returns whether it is still to be won.
func _show_challenge(truck: VehicleSpecs, region: RallyRegion, progress: RegionProgress) -> bool:
	var has_challenge := region != null and region.challenge != null
	%ChallengeCard.visible = has_challenge
	_challenge_button.visible = has_challenge
	if not has_challenge:
		return false
	var limit := region.challenge.limit_for(truck)
	var is_won := progress.is_won(region)
	var next := progress.region_after(region)
	_challenge_button.disabled = limit <= 0.0
	%ChallengeState.text = "WON" if is_won else "TO WIN"
	%ChallengeState.add_theme_color_override("font_color", GOOD if is_won else PLAIN)
	%ChallengeLimit.text = "%s with %s" % [StageResult.clock(limit), truck.display_name] if limit > 0.0 else "No time limit is set for %s" % truck.display_name
	if is_won:
		%ChallengeGoal.text = "Drive it again as often as you like."
	elif next:
		%ChallengeGoal.text = "Finish before the time runs out to open %s." % next.title.capitalize()
	else:
		%ChallengeGoal.text = "The last one: finish before the time runs out."
	return not is_won and limit > 0.0


func open_pause(is_timed: bool, is_challenge: bool) -> void:
	_restart_button.text = "RESTART CHALLENGE" if is_challenge else ("RESTART STAGE" if is_timed else "START STAGE")
	_open(_pause, %ResumeButton)


## Gives the focus back after another panel has covered the pause menu.
func refocus_pause() -> void:
	%PauseSound.grab_focus()


## `opened` is the region that this run has opened, or null.
func open_results(result: StageResult, best_before: StageResult, opened: RallyRegion) -> void:
	var is_challenge := result.time_limit > 0.0
	var is_best := not result.is_time_up and (best_before == null or result.total() < best_before.total())
	var title := "NEW BEST TIME" if is_best else "STAGE COMPLETE"
	if is_challenge:
		title = "TIME IS UP" if result.is_time_up else "CHALLENGE WON"
	var mood := BAD if result.is_time_up else (GOOD if is_best or is_challenge else PLAIN)
	%ResultsTitle.text = title
	%ResultsTitle.add_theme_color_override("font_color", mood)
	(_results.get_theme_stylebox("panel") as StyleBoxFlat).border_color = mood if is_challenge else EDGE
	%ResultsTruck.text = "%s   Special challenge" % result.truck if is_challenge else result.truck
	%DrivingTime.text = StageResult.clock(result.driving_time)
	%MissedName.text = _count("Missed checkpoint", "Missed checkpoints", result.missed)
	%MissedTime.text = "+%d s" % roundi(result.missed * StageResult.MISSED_PENALTY)
	%ResetsName.text = _count("Reset", "Resets", result.resets)
	%ResetsTime.text = "+%d s" % roundi(result.resets * StageResult.RESET_PENALTY)
	%TotalTime.text = StageResult.clock(result.total())
	%BeforeName.text = "Best before" if is_best else "Best time"
	%BeforeTime.text = StageResult.clock(best_before.total()) if best_before else "none"
	%Difference.text = StageResult.difference(result.total(), best_before.total()) if best_before and not result.is_time_up else ""
	_show_verdict(result, opened)
	%AgainButton.text = "TRY AGAIN" if result.is_time_up else "DRIVE AGAIN"
	_map_button.visible = is_challenge
	_map_button.text = "ON TO %s" % opened.title if opened else "US MAP"
	# What the player most likely wants next comes first.
	_map_button.get_parent().move_child(_map_button, %ResultsMenuButton.get_index() - (2 if opened else 1))
	_open(_results, _map_button if opened else %AgainButton)


## The part of the results that only a special challenge has.
func _show_verdict(result: StageResult, opened: RallyRegion) -> void:
	%Verdict.visible = result.time_limit > 0.0
	if not %Verdict.visible:
		return
	%LimitName.text = "Time limit   %s" % StageResult.clock(result.time_limit)
	if result.is_time_up:
		%LimitLeft.text = "%d m to go" % result.metres_left
		%VerdictText.text = "Not this time. The next region stays closed until you win."
	else:
		%LimitLeft.text = "%s left" % StageResult.clock(result.time_left())
		%VerdictText.text = "%s is open now." % opened.title.capitalize() if opened else "Won within the time limit."
	%LimitLeft.add_theme_color_override("font_color", BAD if result.is_time_up else GOOD)
	(%Verdict.get_theme_stylebox("panel") as StyleBoxFlat).border_color = BAD if result.is_time_up else GOOD


func _count(one: String, many: String, number: int) -> String:
	return "%s:  %d" % [one if number == 1 else many, number]


func _open(panel: Control, focus: Button) -> void:
	for other: Control in [_start, _pause, _results]:
		other.visible = other == panel  # An open one is not hidden first: that would drop its focus.
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if focus:  # It was not open yet.
		PanelMotion.enter(panel, Vector2(0.0, 0.5) if panel == _start else Vector2(0.5, 0.5))
		focus.grab_focus()
