class_name RallyDirector
extends Node
## Leads the player through a stage: menu, countdown, the timed run, results, or free driving.
## A run can be the special challenge of a region: then it has to end before the truck's time
## limit does. Any other finished run on the same stage wins the challenge too, if it was as fast.
##
## Main owns the truck and moves it; this script decides what is allowed when, and tells the
## displays, flags and sounds what happens. The rules themselves are in StageRun.

signal results_ready(result: StageResult, best_before: StageResult)

enum Mode { MENU, COUNTDOWN, RUNNING, FINISHED, FREE }

const COUNTS := 3
const FIRST_COUNT_AFTER := 1.4  ## Seconds between standing on the line and the "3".
const RESULTS_AFTER := 2.6  ## Seconds from the finish line to the results.
const START_GAP := 0.5  ## Metres between the bumper and the start line.
const LAST_SECONDS := 10  ## Of a time limit, counted down aloud.
const BUMPER := 3.0  ## From the middle of a truck to its bumper, a little rounded up, metres.

var mode := Mode.MENU
var records := StageRecords.new()
var progress := RegionProgress.new()
var run: StageRun
## The region whose challenge this run is, or null.
var challenged: RallyRegion
## The region whose challenge was still to be won on this stage when the run began, or null. The
## run can win it, whether it is the challenge or not.
var at_stake: RallyRegion
## The region that the last run opened, or null.
var opened: RallyRegion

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
var _last_tick := 0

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
	challenged = null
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
	challenged = null
	_marks.reset()
	_marks.start_arch.show_lamps(0)
	_hud.hide_run()
	_apply_mode()


func drive_freely() -> void:
	mode = Mode.FREE
	run = null
	challenged = null
	_marks.reset()
	_marks.start_arch.show_lamps(0)
	_hud.hide_run()
	_apply_mode()


## Starts the countdown. The truck has to stand at `start_spot` already. With a region, the run is
## its special challenge, and the truck gets its full time limit, however the last run ended.
func begin(region: RallyRegion = null) -> void:
	mode = Mode.COUNTDOWN
	challenged = region
	opened = null
	at_stake = progress.challenge_on(_route.info)
	if at_stake and progress.is_won(at_stake):
		at_stake = null
	_last_tick = LAST_SECONDS + 1
	var limit := region.challenge.limit_for(truck.specs) if region else 0.0
	_best = records.best(_route.info, truck.specs.display_name)
	_countdown = COUNTS + FIRST_COUNT_AFTER
	_shown_count = 0
	run = StageRun.new(_route, truck.specs.display_name, truck.nose(), limit)
	run.checkpoint_passed.connect(_on_checkpoint_passed)
	run.checkpoint_missed.connect(_on_checkpoint_missed)
	run.finished.connect(_on_finished)
	run.time_ran_out.connect(_on_time_ran_out)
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
			if mode != Mode.RUNNING:
				return  # It has just ended.
			_guide.metres_to_trail = _route.metres_to_trail(run.progress)
			_guide.is_quiet = not _route.is_on_trail(run.progress) and _guide.metres_to_trail == INF
			_marks.show_run(run.next_gate, run.progress)
			if challenged:
				_count_last_seconds()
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


func _count_last_seconds() -> void:
	var seconds := ceili(run.result.time_left())
	if seconds < _last_tick:
		_last_tick = seconds
		_hud.show_last_second(seconds)
		_sounds.sound(_sounds.tick)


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
	# The time decides, not the button that the run was started with.
	var has_won := challenged != null
	if at_stake and at_stake.challenge.is_won_by(run.result):
		has_won = true
		opened = progress.win(at_stake, run.result)
	_marks.show_run(run.next_gate, run.progress)
	_hud.show_finish(has_won)
	_sounds.sound(_sounds.won if has_won else _sounds.finish)
	_apply_mode()


## A lost challenge ends like a finished stage: the marshals stop the truck, then the results
## come up. It counts for nothing, not even for the best times.
func _on_time_ran_out() -> void:
	mode = Mode.FINISHED
	_since_finish = 0.0
	_hud.show_time_up()
	_sounds.sound(_sounds.lost)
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
