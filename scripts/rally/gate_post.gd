class_name GatePost
extends KnockOver
## A flag beside the route. Two of them make a checkpoint; their colour tells its state.

enum State { WAITING, NEXT, PASSED, MISSED }

const COLOURS := {
	State.WAITING: Color(0.80, 0.74, 0.62), State.NEXT: Color(1.0, 0.52, 0.06),
	State.PASSED: Color(0.22, 0.55, 0.26), State.MISSED: Color(0.70, 0.12, 0.08) }

@onready var _flag: MeshInstance3D = $Flag
@onready var _numbers: Array[Label3D] = [$Front, $Back]


func show_state(number: int, state: State) -> void:
	for label in _numbers:
		label.text = str(number)
	var paint: StandardMaterial3D = _flag.material_override
	paint.albedo_color = COLOURS[state]
	paint.emission_enabled = state == State.NEXT
	paint.emission = COLOURS[state]
