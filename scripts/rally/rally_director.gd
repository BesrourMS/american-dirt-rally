class_name RallyDirector
extends Node
## Leads the player through a stage: menu, countdown, the timed run, results, or free driving.
##
## Main owns the truck and moves it; this script decides what is allowed when, and tells the
## displays, flags and sounds what happens. The rules themselves are in StageRun.

signal results_ready(result: StageResult, best_before: StageResult)

enum Mode { MENU, COUNTDOWN, RUNNING, FINISHED, FREE }

const COUNTS := 3
const FIRST_COUNT_AFTER := 1.4  ## Seconds between standing on the line and the "3".
const RESULTS_AFTER := 2.6  ## Seconds from the finish line to the results.
const START_GAP := 0.5  ## Metres between the bumper and the start line.
const BUMPER := 3.0  ## From the middle of a truck to its bumper, a little rounded up, metres.

var mode := Mode.MENU
var records := StageRecords.new()
var run: StageRun

var truck: PickupTruck:
	set(new_truck):
		truck = new_truck
		_apply_mode()

var _stage: RallyStage
var _route: StageRoute
var _marks: CourseMarks
var _hud: StageHUD
var _guide: TrailGuide
var _best: StageResult  ## What this run is compared with.
var _countdown := 0.0
var _shown_count := 0
var _since_finish := 0.0

@onready var _sounds: InterfaceAudio = $Sounds


func setup(stage: RallyStage, hud: StageHUD, guide: TrailGuide) -> void:
	_stage = stage
	_route = stage.route()
	_hud = hud
	_guide = guide
	_marks = CourseMarks.new()
	_marks.name = "CourseMarks"
	stage.add_child(_marks)
	_marks.build(_route)
	_hud.hide_run()


## Forgets the stage and the truck, which are about to be removed.
func leave() -> void:
	mode = Mode.MENU
	run = null
	truck = null
	_stage = null
	_route = null
	_marks = null
	_hud.hide_run()


## Where the truck stands before the start, with its bumper just behind the line.
func start_spot() -> Transform3D:
	var line := _route.start_gate.place
	var reach := truck.nose().distance_to(truck.global_position + truck.global_basis.y * 0.5) if truck else 2.6
	var here := line.origin + line.basis.z * (reach + START_GAP)
	return _stage.stand_at(here, line.origin)


## True while the clock runs, so that mistakes cost time.
func is_timed() -> bool:
	return mode == Mode.RUNNING


func open_menu() -> void:
	mode = Mode.MENU
	run = null
	_marks.reset()
	_marks.start_arch.show_lamps(0)
	_hud.hide_run()
	_apply_mode()


func drive_freely() -> void:
	mode = Mode.FREE
	run = null
	_marks.reset()
	_marks.start_arch.show_lamps(0)
	_hud.hide_run()
	_apply_mode()


## Starts the countdown. The truck has to stand at `start_spot` already.
func begin() -> void:
	mode = Mode.COUNTDOWN
	_best = records.best(_route.info, truck.specs.display_name)
	_countdown = COUNTS + FIRST_COUNT_AFTER
	_shown_count = 0
	run = StageRun.new(_route, truck.specs.display_name, truck.nose())
	run.checkpoint_passed.connect(_on_checkpoint_passed)
	run.checkpoint_missed.connect(_on_checkpoint_missed)
	run.finished.connect(_on_finished)
	_marks.reset()
	_marks.show_run(0, 0.0)
	_marks.start_arch.show_lamps(0)
	_hud.show_run(_route, run, _best)
	_apply_mode()


## Adds the penalty for a reset and says where the truck goes.
func reset_spot() -> Transform3D:
	run.add_reset()
	_hud.flash_penalty(StageResult.RESET_PENALTY, "RESET")
	_sounds.sound(_sounds.penalty)
	return _route.recovery(maxf(run.progress - BUMPER, 0.0))  # Progress is where the bumper was.


func after_reset() -> void:
	run.relocate(truck.nose())


func _physics_process(delta: float) -> void:
	match mode:
		Mode.COUNTDOWN:
			_count_down(delta)
		Mode.RUNNING:
			run.advance(truck.nose(), truck.linear_velocity, delta)
			_guide.metres_to_trail = _route.metres_to_trail(run.progress)
			_guide.is_quiet = not _route.is_on_trail(run.progress) and _guide.metres_to_trail == INF
			_marks.show_run(run.next_gate, run.progress)
		Mode.FINISHED:
			_since_finish += delta
			if _since_finish >= RESULTS_AFTER and _since_finish - delta < RESULTS_AFTER:
				results_ready.emit(run.result, _best)


func _count_down(delta: float) -> void:
	_countdown -= delta
	var number := ceili(_countdown)
	if _countdown <= 0.0:
		mode = Mode.RUNNING
		_apply_mode()
		_marks.start_arch.show_lamps(COUNTS, true)
		_hud.show_count("GO!")
		_sounds.sound(_sounds.go)
	elif number <= COUNTS and number != _shown_count:
		_shown_count = number
		_marks.start_arch.show_lamps(COUNTS - number + 1)
		_hud.show_count(str(number))
		_sounds.sound(_sounds.count)


func _on_checkpoint_passed(index: int) -> void:
	if not run.is_finished:
		_hud.flash_split(index + 1, run.result.splits[index], _best.splits[index] if _best else -1.0)
		_sounds.sound(_sounds.checkpoint)


func _on_checkpoint_missed(index: int) -> void:
	_marks.mark_missed(index)
	_hud.flash_penalty(StageResult.MISSED_PENALTY, "CHECKPOINT MISSED")
	_sounds.sound(_sounds.penalty)


func _on_finished() -> void:
	mode = Mode.FINISHED
	_since_finish = 0.0
	records.submit(_route.info, run.result)
	_marks.show_run(run.next_gate, run.progress)
	_hud.show_finish()
	_sounds.sound(_sounds.finish)
	_apply_mode()


## Who may work the pedals, and whether the trail's advice is wanted.
func _apply_mode() -> void:
	if truck:
		match mode:
			Mode.MENU, Mode.COUNTDOWN: truck.pedals = PickupTruck.Pedals.HELD
			Mode.FINISHED: truck.pedals = PickupTruck.Pedals.STOPPING
			_: truck.pedals = PickupTruck.Pedals.DRIVER
	if _guide:
		_guide.is_quiet = mode != Mode.FREE
		_guide.metres_to_trail = INF
