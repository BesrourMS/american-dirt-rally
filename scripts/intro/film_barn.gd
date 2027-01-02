class_name FilmBarn
extends FilmSet
## The barn before sunrise, where the intro looks at the truck from close by: its lamps go on, a
## strip of light runs along its sides, and its engine is started. The cues of the shots call the
## functions below.

const BLIP_DEPTH := 0.75
const PEDAL_DOWN := 0.14  ## Seconds from nothing to the floor,
const PEDAL_UP := 0.55  ## and back.
const LAMP_TIME := 0.07  ## Seconds until the filament glows.
const LAMP_GLOW := 11.0
const FAN_RATIO := 1.2  ## Turns of the fan for one of the crankshaft.
const ROCKING := 0.011  ## How far the engine leans on its mounts when it is revved, radians,
const TREMBLE := 0.0011  ## and how much it trembles, metres.
const BLUR_FROM := 15.0  ## Turns per second above which the blades are only a shimmer.

@export var truck: PackedScene
## Where the strip of light begins and ends, and how long it takes along the truck.
@export var strip_from := Vector3(-2.6, 2.3, 5.0)
@export var strip_to := Vector3(-2.6, 2.3, -5.0)
@export var strip_seconds := 1.5

var _clock := 0.0
var _is_lit := false
var _glow := 0.0
var _run := 1.0  ## Where the strip of light is: 0 = at the nose, 1 = gone.
var _pedal_goal := 0.0
var _lean := 0.0
var _glass: StandardMaterial3D

@onready var _place: Node3D = $Place
@onready var _strip: Node3D = $Strip
@onready var _below: Node3D = $Below
@onready var _engine: Node3D = $Bay/Engine
@onready var _fan: Node3D = $Bay/Engine/Fan
@onready var _pulley: Node3D = $Bay/Engine/Pulley
@onready var _smoke: GPUParticles3D = $Smoke


func _ready() -> void:
	star = StuntTruck.new(truck)
	_place.add_child(star)
	_strip.hide()
	_smoke.emitting = false
	_take_lamp_glass()
	star.light_lamps(false)


func act(_time: float, delta: float) -> void:
	if delta <= 0.0:
		return
	_clock += delta
	_glow = move_toward(_glow, LAMP_GLOW if _is_lit else 0.0, LAMP_GLOW / LAMP_TIME * delta)
	_glass.emission_energy_multiplier = _glow
	_run += delta / strip_seconds
	_strip.visible = _run < 1.0
	_strip.position = strip_from.lerp(strip_to, minf(_run, 1.0))
	_work_pedal(delta)
	star.idle(delta)
	_smoke.emitting = star.truck.engine.is_running() and star.truck.engine.is_on
	_shake_engine(delta)


# ------------------------------------------------------------------- the cues

func lamps_on() -> void:
	star.light_lamps(true)
	_is_lit = true


## The strip of light runs along the truck from its nose to its tail.
func run_light() -> void:
	_run = 0.0


## Two lamps on the floor behind the truck, for the axle and the springs.
func light_below() -> void:
	_below.show()


func dark_below() -> void:
	_below.hide()


func start_engine() -> void:
	star.truck.engine.start()


## A short press on the pedal.
func blip() -> void:
	_pedal_goal = BLIP_DEPTH


## The pedal goes down and stays there.
func floor_it() -> void:
	_pedal_goal = 1.0


func _work_pedal(delta: float) -> void:
	star.pedal = move_toward(star.pedal, _pedal_goal, delta / (PEDAL_DOWN if star.pedal < _pedal_goal else PEDAL_UP))
	if star.pedal >= _pedal_goal and _pedal_goal < 1.0:
		_pedal_goal = 0.0


# --------------------------------------------------------------------- details

func _shake_engine(delta: float) -> void:
	var engine := star.truck.engine
	var turns := engine.rpm / 60.0
	_fan.rotation.z -= minf(turns * FAN_RATIO, BLUR_FROM) * TAU * delta  # Faster, it would seem to stand still.
	_pulley.rotation.z -= minf(turns, BLUR_FROM) * TAU * delta
	var goal := ROCKING * (engine.effort + (0.5 if engine.is_on and not engine.is_running() else 0.0))
	_lean = lerpf(_lean, goal, 1.0 - exp(-delta * 10.0))
	var working := minf(turns / 9.0, 1.0)
	var beat := _clock * clampf(turns, 2.0, 21.0) * TAU
	_engine.rotation.z = _lean + sin(beat * 0.5) * 0.003 * working
	_engine.position.x = sin(beat) * TREMBLE * working
	_engine.position.y = sin(beat * 1.31) * TREMBLE * 0.6 * working


## All trucks share the glass of their lamps, but only this one is dark.
func _take_lamp_glass() -> void:
	for part: MeshInstance3D in star.truck.find_children("*", "MeshInstance3D", true, false):
		for i in part.get_surface_override_material_count():
			var look := part.get_active_material(i) as StandardMaterial3D
			if look and look.resource_path.ends_with("headlamp.tres"):
				if not _glass:
					_glass = look.duplicate()
					_glass.emission_energy_multiplier = 0.0
				part.set_surface_override_material(i, _glass)
