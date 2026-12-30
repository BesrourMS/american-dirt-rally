class_name TyreAudio
extends Node3D
## Tyres on the ground: rolling, sliding and spinning, one set per axle. The sound comes from
## whichever wheel of the axle works hardest, and each Ground brings its own recordings. On
## loose stones the single crunches heard at walking pace blend into a dense rattle as the
## truck speeds up. In water, wading takes over.

const WADING := 0.04  ## Water depth, in metres, from where it can be heard.

@export var wade_sound: AudioStream
@export var splash_sounds: Array[AudioStream]


class Axle:
	var source: SoundSource
	var roll: LoopVoice
	var crunch: LoopVoice
	var slide: LoopVoice
	var spin: LoopVoice
	var wade: LoopVoice
	var splash: HitVoice
	var depth := 0.0  ## Water around the deepest wheel.

	func _init(at: SoundSource, splashes: Array[AudioStream]) -> void:
		source = at
		roll = LoopVoice.new(at)
		crunch = LoopVoice.new(at)
		slide = LoopVoice.new(at)
		spin = LoopVoice.new(at)
		wade = LoopVoice.new(at)
		splash = HitVoice.new(at, splashes, 1.12)


var front: Axle
var rear: Axle

var _truck: PickupTruck


func setup(truck: PickupTruck) -> void:
	_truck = truck
	front = Axle.new($Front, splash_sounds)
	rear = Axle.new($Rear, splash_sounds)


func _process(delta: float) -> void:
	_sound(front, true, delta)
	_sound(rear, false, delta)


func _sound(axle: Axle, is_front: bool, delta: float) -> void:
	var loudest: TruckWheel = null
	var slide := 0.0
	var spin := 0.0
	var rolling := 0.0
	var depth := 0.0
	var churning := 0.0
	var middle := Vector3.ZERO
	for wheel in _truck.wheels():
		if wheel.is_front != is_front:
			continue
		if not loudest or wheel.scrub > loudest.scrub:
			loudest = wheel
		middle += wheel.ray.global_position * 0.5
		if wheel.on_ground:
			rolling += 0.5
			slide = maxf(slide, wheel.scrub - wheel.wheelspin)
			spin = maxf(spin, wheel.wheelspin)
			depth = maxf(depth, wheel.water)
			churning = maxf(churning, absf(wheel.tread_speed))
	if not loudest.ground:
		return  # It has not touched the ground yet.
	var ground := loudest.ground
	var speed := absf(_truck.forward_speed())
	var pace := clampf(speed / 32.0, 0.0, 1.2)
	var walking := smoothstep(0.3, 4.0, speed) * lerpf(1.0, 0.25, smoothstep(6.0, 18.0, speed))
	var dry := 1.0 - 0.8 * smoothstep(WADING, 0.25, depth)
	axle.source.global_position = middle.lerp(loudest.ray.global_position, smoothstep(1.0, 5.0, loudest.scrub))
	axle.roll.sound(ground.roll_sound, pow(pace, 0.65) * rolling * dry, 0.75 + pace * 0.5, delta)
	axle.crunch.sound(ground.crunch_sound, walking * rolling * dry, 0.8 + clampf(speed / 14.0, 0.0, 1.0) * 0.5, delta)
	axle.slide.sound(ground.slide_sound, smoothstep(1.0, 9.0, slide) * 0.8 * dry, 0.8 + clampf(slide / 14.0, 0.0, 1.0) * 0.35, delta)
	axle.spin.sound(ground.spin_sound, smoothstep(0.8, 7.0, spin) * 0.8 * dry, 0.7 + clampf(spin / 8.0, 0.0, 1.5) * 0.4, delta)
	var wading := smoothstep(0.4, 7.0, maxf(speed, churning)) if depth > WADING else 0.0
	axle.wade.sound(wade_sound, wading, 0.75 + clampf(speed / 14.0, 0.0, 1.0) * 0.45, delta)
	if depth > WADING and axle.depth <= WADING and speed > 1.5:
		axle.splash.hit(clampf(speed / 9.0, 0.2, 1.0))
	axle.depth = depth
