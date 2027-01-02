class_name StageHUD
extends CanvasLayer
## Display of a timed run: clock, checkpoints, penalties, the countdown, and the difference to
## the best time at every checkpoint. In a special challenge also the time that is left.

const FASTER := UiColours.GOOD
const SLOWER := UiColours.BAD
const AMBER := UiColours.WARN
const CALM := UiColours.TEXT
const HURRY_FROM := 30.0  ## Seconds left from where the time turns amber,
const ALARM_FROM := 10.0  ## and red, with a beat every second.
const BESIDE_PAUSE := 66.0  ## Pixels that the pause button of a phone takes.

var _run: StageRun
var _gate_count := 0
var _count_fade: Tween
var _flash_fade: Tween
var _limit_colour := CALM

@onready var _plate: Control = %RunPlate
@onready var _title: Label = %StageTitle
@onready var _clock: Label = %Clock
@onready var _penalty: Label = %Penalty
@onready var _checkpoint: Label = %Checkpoint
@onready var _gate_bar: ProgressBar = %GateBar
@onready var _distance: Label = %Distance
@onready var _best_time: Label = %BestTime
@onready var _split_plate: Control = %SplitPlate
@onready var _split_title: Label = %SplitTitle
@onready var _split_value: Label = %SplitValue
@onready var _count: Label = %Count
@onready var _warning: Label = %Warning
@onready var _limit_plate: Control = %LimitPlate
@onready var _time_left: Label = %TimeLeft
@onready var _limit_bar: ProgressBar = %LimitBar


func _ready() -> void:
	hide_run()
	if TouchScreen.is_used:
		TouchScreen.keep_clear($Root)
		for plate: Control in [_limit_plate, _split_plate]:  # The pause button has the corner.
			plate.position.x -= BESIDE_PAUSE


func show_run(route: StageRoute, run: StageRun, best: StageResult) -> void:
	_run = run
	_gate_count = route.gates.size() - 1
	var is_challenge := run.result.time_limit > 0.0
	_title.text = "SPECIAL CHALLENGE" if is_challenge else route.info.title
	_limit_plate.visible = is_challenge
	_limit_plate.scale = Vector2.ONE
	_limit_colour = Color.TRANSPARENT  # Sets the colours anew.
	_limit_bar.max_value = maxf(run.result.time_limit, 1.0)
	# The two plates share a corner: the splits move down when the time limit needs it.
	_split_plate.position.y = _limit_plate.position.y + (_limit_plate.size.y + 12.0 if is_challenge else 0.0)
	_best_time.text = "BEST  %s" % (StageResult.clock(best.total()) if best else "-:--.--")
	_split_plate.hide()
	_count.hide()
	_plate.show()
	set_process(true)
	_process(0.0)


func hide_run() -> void:
	_run = null
	set_process(false)
	for part: Control in [_plate, _split_plate, _count, _warning, _limit_plate]:
		part.hide()


func show_finish(is_challenge_won := false) -> void:
	_process(0.0)
	_warning.hide()
	if is_challenge_won:
		PanelMotion.pop(_limit_plate)
		show_count("YOU WON!", FASTER)
	else:
		show_count("FINISH")


func show_time_up() -> void:
	_process(0.0)
	_warning.hide()
	PanelMotion.pop(_limit_plate)
	show_count("TIME UP", SLOWER)


## The last seconds of a time limit: a number in the middle, and the plate beats with it.
func show_last_second(seconds: int) -> void:
	PanelMotion.pop(_limit_plate)
	if seconds > 0:
		show_count(str(seconds), SLOWER)


func _process(_delta: float) -> void:
	var result := _run.result
	_clock.text = StageResult.clock(result.driving_time)
	_penalty.visible = result.penalty() > 0.0
	_penalty.text = "+%d s PENALTY" % roundi(result.penalty())
	_checkpoint.text = "CHECKPOINT  %d / %d" % [mini(_run.next_gate, _gate_count), _gate_count]
	_gate_bar.value = _run.next_gate / float(maxi(_gate_count, 1))
	var is_last := _run.next_gate >= _gate_count
	_distance.text = "%s  %d m" % ["FINISH" if is_last else "NEXT", ceili(_run.metres_to_checkpoint() / 10.0) * 10]
	_warning.visible = not _run.is_finished and (_run.is_lost or _run.is_wrong_way)
	if result.time_limit > 0.0:
		_show_time_left(result.time_left())
	_warning.text = "OFF COURSE\n%s: back to the course" % KeyNames.of("reset_vehicle") if _run.is_lost else "WRONG WAY"


func _show_time_left(seconds: float) -> void:
	_time_left.text = StageResult.clock(seconds)
	_limit_bar.value = seconds
	var colour := SLOWER if seconds <= ALARM_FROM else (AMBER if seconds <= HURRY_FROM else CALM)
	if colour != _limit_colour:
		_limit_colour = colour
		_time_left.add_theme_color_override("font_color", colour)
		_limit_bar.self_modulate = AMBER if colour == CALM else colour


## Big text in the middle: the countdown, "GO!" and "FINISH".
func show_count(text: String, colour := AMBER) -> void:
	_count.add_theme_color_override("font_color", colour)
	if _count_fade:
		_count_fade.kill()
	_count.text = text
	_count.modulate.a = 1.0
	_count.show()
	_count_fade = create_tween()
	_count_fade.tween_interval(0.55 if text.length() < 4 else 1.4)
	_count_fade.tween_property(_count, "modulate:a", 0.0, 0.35)
	_count_fade.tween_callback(_count.hide)


## The time at a checkpoint. `best` is the best run's time there, or -1 without one.
func flash_split(number: int, time: float, best: float) -> void:
	var text := StageResult.clock(time)
	var colour := AMBER
	if best >= 0.0:
		text = StageResult.difference(time, best)
		colour = FASTER if time <= best else SLOWER
	_flash("CHECKPOINT %d" % number, text, colour)


func flash_penalty(seconds: float, reason: String) -> void:
	# In a challenge the penalty is taken from the time that is left.
	_flash(reason, "%s%d s" % ["-" if _run.result.time_limit > 0.0 else "+", roundi(seconds)], SLOWER)


func _flash(title: String, value: String, colour: Color) -> void:
	if _flash_fade:
		_flash_fade.kill()
	_split_title.text = title
	_split_value.text = value
	_split_value.add_theme_color_override("font_color", colour)
	_split_plate.modulate.a = 1.0
	_split_plate.show()
	_flash_fade = create_tween()
	_flash_fade.tween_interval(2.4)
	_flash_fade.tween_property(_split_plate, "modulate:a", 0.0, 0.5)
	_flash_fade.tween_callback(_split_plate.hide)
