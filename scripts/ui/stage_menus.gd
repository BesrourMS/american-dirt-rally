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
signal stage_map_picked
signal garage_picked
signal sound_picked
signal quit_picked

const GOOD := UiColours.GOOD
const BAD := UiColours.BAD
const PLAIN := UiColours.ACCENT_LETTERS
const EDGE := Color(1.0, 1.0, 1.0, 0.08)  ## Of a panel that has nothing special to say.
const FASTEST := 165.0  ## Full bars on the truck card: km/h,
const FIRMEST := 13.0  ## m/s² when braking,
const QUICKEST_SPRINT := 3.6  ## and seconds to 60 mph.
const SLOWEST_SPRINT := 9.0  ## An empty bar.
const KMH_TO_MPH := 0.621371
const METRES_TO_INCHES := 39.37

@onready var _start: Control = %Start
@onready var _pause: Control = %Pause
@onready var _results: Control = %Results
@onready var _backdrop: CanvasLayer = %Backdrop
@onready var _truck_card: Control = %TruckCard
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
	for button: Button in [%StageMapButton, %PauseMap]:
		button.pressed.connect(stage_map_picked.emit)
	%GarageButton.pressed.connect(garage_picked.emit)
	%PauseSound.pressed.connect(sound_picked.emit)
	%ResumeButton.pressed.connect(resume_picked.emit)
	for button: Button in [%AgainButton, _restart_button]:
		button.pressed.connect(again_picked.emit)
	for button: Button in [%PauseMenuButton, %ResultsMenuButton]:
		button.pressed.connect(menu_picked.emit)
	%PauseQuit.pressed.connect(quit_picked.emit)
	if TouchScreen.is_used:
		_arrange_for_fingers()
	close()


## Larger buttons, two in a row. The best times move over to the truck, where there is room.
func _arrange_for_fingers() -> void:
	(_start.get_theme_stylebox("panel") as StyleBox).content_margin_left += TouchScreen.side_margin(get_window())
	TouchScreen.move_in_from_right(_truck_card)
	for panel: Control in [_start, _pause, _results, _truck_card]:
		TouchScreen.grow_buttons(panel)
	TouchScreen.put_side_by_side([%StartButton, %FreeButton] as Array[Button])
	TouchScreen.put_side_by_side([%GarageButton, %StageMapButton] as Array[Button])
	TouchScreen.put_side_by_side([%ResultsMenuButton, %AgainButton, _map_button] as Array[Button])
	TouchScreen.hide_quit(%PauseQuit)
	var card: Control = _truck_card.get_node("Rows")
	for part: Control in [%StartRecords, _start.get_node("Rows/RecordsTitle")]:
		part.reparent(card, false)
		card.move_child(part, 0)


func close() -> void:
	for panel: Control in [_start, _pause, _results, _truck_card]:
		panel.hide()
	_backdrop.hide()
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN  # No pointer in the picture while driving.


func is_open() -> bool:
	return _start.visible or _pause.visible or _results.visible


## `region` is the one whose special challenge is driven here, or null.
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
	%GarageButton.text = "GARAGE" if TouchScreen.is_used else "GARAGE:  %s" % truck.display_name.to_upper()
	var is_open_task := _show_challenge(truck, region, progress)
	_show_truck(truck)
	if was_open:
		PanelMotion.pop(%ChallengeCard, 0.03)
	_open(_start, null if was_open else (_challenge_button if is_open_task else %StartButton))


## The card of the truck that waits at the start line.
func _show_truck(truck: VehicleSpecs) -> void:
	%TruckName.text = truck.display_name.to_upper()
	%TopSpeed.text = "%d mph" % roundi(truck.top_speed_kmh * KMH_TO_MPH)
	%TopSpeedBar.value = truck.top_speed_kmh / FASTEST
	%Sprint.text = "%.1f s" % truck.zero_to_sixty
	%SprintBar.value = inverse_lerp(SLOWEST_SPRINT, QUICKEST_SPRINT, truck.zero_to_sixty)
	%Brakes.text = "%.1f m/s²" % truck.braking
	%BrakesBar.value = truck.braking / FIRMEST
	%Tyres.text = "%d in" % roundi(truck.wheel_radius * 2.0 * METRES_TO_INCHES)
	%Drive.text = "2WD / 4WD" if truck.has_four_wheel_drive else "2WD"
	var locks := PackedStringArray()
	if truck.has_front_lock:
		locks.append("FRONT")
	if truck.has_rear_lock:
		locks.append("REAR")
	%Locks.text = " + ".join(locks) if locks else "NONE"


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


func refocus_garage() -> void:
	%GarageButton.grab_focus()


## The same after the large map, over whichever menu it was open.
func refocus_stage_map() -> void:
	(%PauseMap if _pause.visible else %StageMapButton).grab_focus()


## `at_stake` is the region whose challenge was still to be won before this run, and `opened` the
## one that the run has opened. Both can be null.
func open_results(result: StageResult, best_before: StageResult, at_stake: RallyRegion, opened: RallyRegion, progress: RegionProgress) -> void:
	var is_challenge := result.time_limit > 0.0
	var has_won := not result.is_time_up and (is_challenge or (at_stake != null and progress.is_won(at_stake)))
	var is_best := not result.is_time_up and (best_before == null or result.total() < best_before.total())
	var title := "NEW BEST TIME" if is_best else "STAGE COMPLETE"
	if is_challenge or has_won:
		title = "TIME IS UP" if result.is_time_up else "CHALLENGE WON"
	var mood := BAD if result.is_time_up else (GOOD if is_best or has_won else PLAIN)
	%ResultsTitle.text = title
	%ResultsTitle.add_theme_color_override("font_color", mood)
	(_results.get_theme_stylebox("panel") as StyleBoxFlat).border_color = mood if is_challenge or has_won else EDGE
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
	_show_verdict(result, has_won, at_stake, opened, progress)
	%AgainButton.text = "TRY AGAIN" if result.is_time_up else "DRIVE AGAIN"
	_map_button.visible = is_challenge or has_won
	_map_button.text = "ON TO %s" % opened.title if opened else "US MAP"
	# What the player most likely wants next comes first.
	_map_button.get_parent().move_child(_map_button, %ResultsMenuButton.get_index() - (2 if opened else 1))
	_open(_results, _map_button if opened else %AgainButton)


## What the run means for the special challenge of the region. Plain runs show it too while the
## challenge is still to be won, so that nobody has to guess why the next region is closed.
func _show_verdict(result: StageResult, has_won: bool, at_stake: RallyRegion, opened: RallyRegion, progress: RegionProgress) -> void:
	var limit := result.time_limit if result.time_limit > 0.0 or at_stake == null else at_stake.challenge.limit_of(result)
	%Verdict.visible = limit > 0.0
	if not %Verdict.visible:
		return
	var mood := BAD if result.is_time_up else (GOOD if has_won else PLAIN)
	%LimitName.text = "Time limit   %s" % StageResult.clock(limit)
	if result.is_time_up:
		%LimitLeft.text = "%d m to go" % result.metres_left
		%VerdictText.text = "Not this time. The next region stays closed until you win."
	elif has_won:
		%LimitLeft.text = "%s left" % StageResult.clock(limit - result.total())
		%VerdictText.text = "%s is open now." % opened.title.capitalize() if opened else "Won within the time limit."
	else:
		var next := progress.region_after(at_stake)
		%LimitLeft.text = "%s over" % StageResult.clock(result.total() - limit)
		%VerdictText.text = "Too slow to open %s. Finish within the limit." % next.title.capitalize() if next else "Too slow to win the challenge. Finish within the limit."
	%LimitLeft.add_theme_color_override("font_color", mood)
	(%Verdict.get_theme_stylebox("panel") as StyleBoxFlat).border_color = mood


func _count(one: String, many: String, number: int) -> String:
	return "%s:  %d" % [one if number == 1 else many, number]


func _open(panel: Control, focus: Button) -> void:
	for other: Control in [_start, _pause, _results]:
		other.visible = other == panel  # An open one is not hidden first: that would drop its focus.
	_backdrop.visible = panel != _start
	_truck_card.visible = panel == _start
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if focus:  # It was not open yet.
		PanelMotion.enter(panel, Vector2(0.0, 0.5) if panel == _start else Vector2(0.5, 0.5))
		if panel == _start:
			PanelMotion.enter(_truck_card, Vector2.ONE)
		focus.grab_focus()
