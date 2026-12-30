class_name ChassisAudio
extends Node3D
## Everything that knocks: suspension, stones under the floor, the handbrake lever, crashes.

const HARD_SQUASH := 1.0  ## Spring speed, in m/s, from where a bump can be heard.
const CRASH := 1.2  ## Sudden change of speed, in m/s within one tick.

@export var suspension_sounds: Array[AudioStream]
@export var bottom_sounds: Array[AudioStream]
@export var stone_sounds: Array[AudioStream]
@export var crash_sounds: Array[AudioStream]
@export var handbrake_on: AudioStream
@export var handbrake_off: AudioStream

var crash: HitVoice
var stones: HitVoice
var suspension: HitVoice

var _truck: PickupTruck
var _was_braked := false
var _last_velocity := Vector3.ZERO
var _rest := {}  ## Wheel -> seconds until its suspension may knock again.
var _next_stone := 0.0
var _bottom: HitVoice

@onready var _cab: SoundSource = $Cab
@onready var _floor: SoundSource = $Floor  ## Moves to wherever the latest knock was.


func setup(truck: PickupTruck) -> void:
	_truck = truck
	suspension = HitVoice.new(_floor, suspension_sounds, 1.12)
	_bottom = HitVoice.new(_floor, bottom_sounds, 1.08)
	stones = HitVoice.new(_floor, stone_sounds, 1.35)
	crash = HitVoice.new(_floor, crash_sounds, 1.1)
	truck.placed.connect(func() -> void: _last_velocity = Vector3.ZERO)


func _physics_process(delta: float) -> void:
	if _truck.handbrake != _was_braked:
		_was_braked = _truck.handbrake
		_cab.start(handbrake_on if _was_braked else handbrake_off)
	_listen_for_crashes()
	for wheel in _truck.wheels():
		_listen_to_suspension(wheel, delta)
	_throw_stones(delta)


func _listen_for_crashes() -> void:
	var jolt := (_truck.linear_velocity - _last_velocity) * Vector3(1.0, 0.0, 1.0)
	_last_velocity = _truck.linear_velocity
	if jolt.length() > CRASH and not crash.is_playing():
		_floor.global_position = _truck.global_position - jolt.normalized() + Vector3.UP
		crash.hit(clampf(jolt.length() / 9.0, 0.15, 1.0))


func _listen_to_suspension(wheel: TruckWheel, delta: float) -> void:
	_rest[wheel] = maxf(_rest.get(wheel, 0.0) - delta, 0.0)
	if _rest[wheel] > 0.0 or wheel.squash_speed < HARD_SQUASH:
		return
	_rest[wheel] = 0.22
	var voice := _bottom if wheel.is_bottomed or wheel.squash_speed > 4.0 else suspension
	_floor.global_position = wheel.ray.global_position
	voice.hit(clampf(wheel.squash_speed / 3.0, 0.15, 1.0))


## Stones picked up by the tyres rattle in the wheel arches: more of them the faster the
## truck goes and the more the tyres dig.
func _throw_stones(delta: float) -> void:
	_next_stone -= delta
	if _next_stone > 0.0:
		return
	var wheel: TruckWheel = _truck.wheels().pick_random()
	var speed := _truck.linear_velocity.length()
	var digging := clampf(speed / 30.0, 0.0, 1.0) * 0.6 + clampf((wheel.scrub - 2.0) / 7.0, 0.0, 1.0)
	digging *= wheel.ground.stones if wheel.on_ground else 0.0
	_next_stone = randf_range(0.03, 0.16) / clampf(digging, 0.15, 1.0)
	if digging > 0.12:
		_floor.global_position = wheel.ray.global_position
		stones.hit(digging * randf_range(0.15, 0.9))
