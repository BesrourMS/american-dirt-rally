class_name StuntTruck
extends Node3D
## One of the trucks of the game, acting in the intro: it plays back a TruckTake, and its lamps and
## wheels follow. Without a take it stands where it is put and only its engine works, see `pedal`.
## It makes no sound. Like in any film, that is recorded separately: see tools/film_sound.

const FLARE := preload("res://assets/materials/lamp_flare.tres")
const GLARE := 1.0  ## How strongly its lamps dazzle the camera.
const SHUDDER := 0.0035  ## How far an engine shakes the body when it idles, metres.
const TORQUE := 0.022  ## How far the body leans away from a blip of the throttle, radians.

var truck: PickupTruck
var take: TruckTake
## For a truck that stands: how far the throttle is pressed, from 0 to 1.
var pedal := 0.0

var _dust: TakeDust
var _marked := 0  ## Frames of the take whose tyre marks lie on the ground.
var _body: Node3D
var _body_home := Transform3D.IDENTITY
var _lean := 0.0
var _clock := 0.0
var _lamps: Array[Node] = []
var _flare: ShaderMaterial
var _was_running := false

@onready var _marks: SkidMarks = truck.get_node("SkidMarks")


func _init(scene: PackedScene, recorded: TruckTake = null, dust_share := 1.0) -> void:
	take = recorded
	truck = scene.instantiate()
	# It is moved by hand: nothing may push it, and nothing it passes through may be pushed.
	truck.freeze = true
	truck.freeze_mode = RigidBody3D.FREEZE_MODE_STATIC
	truck.collision_layer = 0
	truck.collision_mask = 0
	truck.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	truck.set_physics_process(false)
	truck.get_node("Audio").free()
	_body = truck.get_node("Body")
	_body_home = _body.transform
	_lamps = truck.find_children("Lamp*", "SpotLight3D")
	_flare = FLARE.duplicate()
	for lamp: Node3D in _lamps:
		lamp.add_child(_new_flare())
	add_child(truck)
	if take:
		_dust = TakeDust.new(take, dust_share)
		add_child(_dust)


func _ready() -> void:
	truck.set_physics_process(false)
	if take:
		(truck.get_node("Body") as TruckMud).cover(take.mud)
		for dust: Node3D in truck.find_children("Dust", "WheelDust"):
			dust.hide()
		light_lamps(true)
	else:
		truck.engine.stop()
		truck.engine.rpm = 0.0
		truck.pose_at_rest()


## Shows the take at a moment. `pace` < 1 is slow motion.
func play(time: float) -> void:
	take.perform(truck, time)
	_dust.show_at(time)
	_lay_marks(mini(int(time * TruckTake.RATE), take.count() - 1))


## The engine of a truck that stands, and how it shakes the body.
func idle(delta: float) -> void:
	_clock += delta
	var engine := truck.engine
	engine.update(delta, truck.specs, pedal, pedal * PickupTruck.FREE_REVS, 1.0)
	if engine.is_running() and not _was_running and engine.is_on:
		_lean = TORQUE * 1.6  # It rocks as it catches.
	_was_running = engine.is_running() and engine.is_on
	var working := engine.is_on and engine.rpm > 50.0
	var revs := engine.rpm / truck.specs.redline_rpm
	_lean = lerpf(_lean, TORQUE * engine.effort * (1.0 - revs * 0.5), 1.0 - exp(-delta * 9.0))
	var beat := _clock * clampf(engine.rpm / 60.0, 3.0, 24.0) * TAU * 0.5
	var shaking := SHUDDER * (1.0 if engine.is_running() else 1.9) * (1.0 - revs * 0.6) if working else 0.0
	_body.transform = _body_home.rotated_local(Vector3.BACK, _lean + sin(beat) * shaking * 0.9)
	_body.position += Vector3(sin(beat * 1.37), sin(beat * 0.93 + 1.0), 0.0) * shaking * 0.5


func light_lamps(is_on: bool) -> void:
	for lamp: Node3D in _lamps:
		lamp.visible = is_on
	_flare.set_shader_parameter(&"power", GLARE if is_on else 0.0)


func _new_flare() -> MeshInstance3D:
	var flare := MeshInstance3D.new()
	var sheet := QuadMesh.new()
	sheet.size = Vector2(2.0, 2.0)
	flare.mesh = sheet
	flare.material_override = _flare
	flare.extra_cull_margin = 30.0  # It is larger than its sheet.
	flare.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return flare


## Puts down the marks of its tyres up to a frame. After a cut that is all of them so far.
func _lay_marks(until: int) -> void:
	while _marked <= until:
		for i in TruckTake.WHEELS:
			var normal := take.spot_of_wheel(_marked, i, TruckTake.UP_X)
			var spot := take.spot_of_wheel(_marked, i) - normal * take.of_wheel(_marked, i, TruckTake.SINK)
			_marks.mark(truck.wheels()[i], spot, normal, take.of_wheel(_marked, i, TruckTake.MARK))
		_marked += 1
