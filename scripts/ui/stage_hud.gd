class_name StageHUD
extends CanvasLayer
## Display of a timed run: clock, checkpoints, penalties, the countdown, and the difference to
## the best time at every checkpoint.

const FASTER := Color(0.42, 0.90, 0.40)
const SLOWER := Color(1.0, 0.42, 0.30)
const AMBER := Color(1.0, 0.78, 0.22)

var _run: StageRun
var _gate_count := 0
var _count_fade: Tween
var _flash_fade: Tween

@onready var _plate: Control = %RunPlate
@onready var _title: Label = %StageTitle
@onready var _clock: Label = %Clock
@onready var _penalty: Label = %Penalty
@onready var _checkpoint: Label = %Checkpoint
@onready var _distance: Label = %Distance
@onready var _best_time: Label = %BestTime
@onready var _split_plate: Control = %SplitPlate
@onready var _split_title: Label = %SplitTitle
@onready var _split_value: Label = %SplitValue
@onready var _count: Label = %Count
@onready var _warning: Label = %Warning


func _ready() -> void:
	hide_run()


func show_run(route: StageRoute, run: StageRun, best: StageResult) -> void:
	_run = run
	_gate_count = route.gates.size() - 1
	_title.text = route.info.title
	_best_time.text = "BEST  %s" % (StageResult.clock(best.total()) if best else "-:--.--")
	_split_plate.hide()
	_count.hide()
	_plate.show()
	set_process(true)
	_process(0.0)


func hide_run() -> void:
	_run = null
	set_process(false)
	for part: Control in [_plate, _split_plate, _count, _warning]:
		part.hide()


func show_finish() -> void:
	_process(0.0)
	_warning.hide()
	show_count("FINISH")


func _process(_delta: float) -> void:
	var result := _run.result
	_clock.text = StageResult.clock(result.driving_time)
	_penalty.visible = result.penalty() > 0.0
	_penalty.text = "+%d s PENALTY" % roundi(result.penalty())
	_checkpoint.text = "CHECKPOINT  %d / %d" % [mini(_run.next_gate, _gate_count), _gate_count]
	var is_last := _run.next_gate >= _gate_count
	_distance.text = "%s  %d m" % ["FINISH" if is_last else "NEXT", ceili(_run.metres_to_checkpoint() / 10.0) * 10]
	_warning.visible = not _run.is_finished and (_run.is_lost or _run.is_wrong_way)
	_warning.text = "OFF COURSE\n%s: back to the course" % KeyNames.of("reset_vehicle") if _run.is_lost else "WRONG WAY"


## Big text in the middle: the countdown, "GO!" and "FINISH".
func show_count(text: String) -> void:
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
	_flash(reason, "+%d s" % roundi(seconds), SLOWER)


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
