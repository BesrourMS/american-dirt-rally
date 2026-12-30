class_name StageArch
extends Node3D
## The arch over the start or the finish, with three starting lamps.

const LAMP_OFF := Color(0.12, 0.10, 0.09)
const LAMP_RED := Color(1.0, 0.10, 0.05)
const LAMP_GREEN := Color(0.20, 1.0, 0.25)

@onready var _legs: Array[Node3D] = [$Left, $Right]
@onready var _board: MeshInstance3D = $Board
@onready var _words: Array[Label3D] = [$Front, $Back]
@onready var _lamps: Array[MeshInstance3D] = [$Lamps/One, $Lamps/Two, $Lamps/Three]


func set_half_width(half_width: float) -> void:
	_legs[0].position.x = -half_width
	_legs[1].position.x = half_width
	_board.scale.x = half_width * 2.0
	(_board.material_override as ShaderMaterial).set_shader_parameter("width", half_width * 2.0)


func set_words(text: String) -> void:
	for label in _words:
		label.text = text


func hide_lamps() -> void:
	$Lamps.hide()


## Lights `count` lamps in red, or all of them in green.
func show_lamps(count: int, is_go := false) -> void:
	for i in _lamps.size():
		var colour := LAMP_GREEN if is_go else LAMP_RED if i < count else LAMP_OFF
		var glass: StandardMaterial3D = _lamps[i].material_override
		glass.albedo_color = colour
		glass.emission = colour
		glass.emission_energy_multiplier = 0.0 if colour == LAMP_OFF else 2.5
