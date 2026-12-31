class_name EngineAudio
extends Node3D
## The engine, gearbox and axles: exhaust at the back, everything else from under the hood. Gearbox
## and axles have a source of their own, because the player sets their volume with the other
## sounds of the vehicle and not with the engine.

@export var shift_sounds: Array[AudioStream]
@export var four_wheel_sound: AudioStream
@export var diff_lock_sound: AudioStream

const BAY_GAIN := 0.45  ## Intake and valve gear, compared with the exhaust.
const GEARBOX_GAIN := 0.75  ## Fits the gearbox to the engine, whose bus is 2.5 dB lower.

var _truck: PickupTruck
var _gear := 1
var _was_four_wheel := false
var _pull: RpmLoops
var _coast: RpmLoops
var _bay: RpmLoops
var _shift: HitVoice

@onready var _exhaust: SoundSource = $Exhaust
@onready var _hood: SoundSource = $Hood
@onready var _gearbox: SoundSource = $Gearbox


func setup(truck: PickupTruck) -> void:
	_truck = truck
	var voice := truck.specs.engine_voice
	_pull = RpmLoops.new(_exhaust, voice.rpms, voice.pull)
	_coast = RpmLoops.new(_exhaust, voice.rpms, voice.coast)
	_bay = RpmLoops.new(_hood, voice.bay_rpms, voice.bay)
	_shift = HitVoice.new(_gearbox, shift_sounds, 1.05)
	truck.engine.started.connect(func() -> void: _hood.start(voice.starter))
	truck.engine.stopped.connect(func() -> void: _hood.start(voice.stop))
	truck.drivetrain.changed.connect(_play_axles)


func _process(_delta: float) -> void:
	var engine := _truck.engine
	var specs := _truck.specs
	var tone := specs.engine_tone
	# Below idle speed the engine is not firing: it is being cranked or running down.
	var firing := smoothstep(0.35, 0.95, engine.rpm / specs.idle_rpm) if engine.is_running() or not engine.is_on else 0.0
	var revs := engine.rpm / specs.redline_rpm
	# Idling takes a little throttle of its own, and gives the idle its body.
	var effort := maxf(engine.effort, 0.12 * (1.0 - smoothstep(0.15, 0.35, revs)))
	# Pulling hard at low revs is the loudest thing a truck engine does for its speed.
	var lugging := 1.0 + 0.25 * engine.effort * (1.0 - revs)
	_pull.sound(engine.rpm, tone, sqrt(effort) * lugging * firing)
	_coast.sound(engine.rpm, tone, sqrt(1.0 - effort) * 0.62 * firing)
	_bay.sound(engine.rpm, tone, lerpf(0.55, 1.0, engine.effort) * lerpf(0.75, 1.0, revs) * firing * BAY_GAIN)
	if _truck.gear != _gear:
		_gear = _truck.gear
		_shift.hit((0.8 if engine.effort > 0.4 else 0.45) * GEARBOX_GAIN)


## A heavy clunk for the front axle, an air valve and a click for the diff lock. Letting go
## sounds a little higher than engaging.
func _play_axles() -> void:
	var drivetrain := _truck.drivetrain
	var is_axle := drivetrain.four_wheel != _was_four_wheel
	_was_four_wheel = drivetrain.four_wheel
	var engaged := drivetrain.four_wheel if is_axle else drivetrain.is_locked
	_gearbox.start(four_wheel_sound if is_axle else diff_lock_sound, 1.4 * GEARBOX_GAIN, 1.0 if engaged else 1.15)
