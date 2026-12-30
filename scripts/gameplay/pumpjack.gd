class_name Pumpjack
extends Node3D
## An oil pump at work. The crank turns evenly; an arm on each side ties its pin to the end of
## the walking beam, so the beam rocks the way the real linkage makes it.

@export var strokes_per_minute := 9.0
## Where in its stroke it starts, from 0 to 1, so that two pumps never nod in step.
@export_range(0.0, 1.0) var starts_at := 0.0

const PIN := 0.72  ## Distance of the crank's pin from its axle, metres.
const TAIL := Vector2(-2.65, 0.0)  ## The rear end of the beam, seen from its bearing.
const ARM_SIDE := 0.56  ## The arms run this far beside the middle.

var _turn := 0.0
var _arm_length := 0.0

@onready var _beam: Node3D = $Beam
@onready var _crank: Node3D = $Crank
@onready var _arms: Array[Node3D] = [$LeftArm, $RightArm]


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF  # It moves with the pictures.
	_turn = starts_at * TAU
	var bearing := Vector2(_beam.position.x, _beam.position.y)
	_arm_length = (bearing + TAIL).distance_to(Vector2(_crank.position.x, _crank.position.y))


func _process(delta: float) -> void:
	_turn = fposmod(_turn + strokes_per_minute / 60.0 * TAU * delta, TAU)
	# The counterweight stands opposite the pin.
	_crank.rotation.z = _turn + PI
	var axle := Vector2(_crank.position.x, _crank.position.y)
	var pin := axle + Vector2.UP.rotated(_turn) * -PIN
	var bearing := Vector2(_beam.position.x, _beam.position.y)
	# The tail is as far from the bearing as the beam is long, and as far from the pin as the
	# arm is: of the two such points it is the left one.
	var between := pin - bearing
	var reach := TAIL.length()
	var along := (reach * reach - _arm_length * _arm_length + between.length_squared()) / (2.0 * between.length())
	var across := sqrt(maxf(reach * reach - along * along, 0.0))
	var way := between.normalized()
	var tail := bearing + way * along + Vector2(way.y, -way.x) * across
	_beam.rotation.z = (tail - bearing).angle() - TAIL.angle()
	var up := tail - pin
	for i in 2:
		_arms[i].position = Vector3(pin.x, pin.y, ARM_SIDE if i == 1 else -ARM_SIDE)
		_arms[i].rotation.z = up.angle() - PI / 2.0
		_arms[i].scale.y = up.length()
