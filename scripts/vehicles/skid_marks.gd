class_name SkidMarks
extends MultiMeshInstance3D
## Marks left by sliding or locked tyres. Each mark is a chain of short flat strips; the
## oldest strips are reused, so the cost never grows. Decal nodes would be simpler, but
## the Compatibility renderer only draws them from Godot 4.8 on.

const STRIPS := 600
const LENGTH := 0.4  ## Metres of travel per strip.
const WIDTH := 0.24

var _next := 0
var _last := {}  ## Wheel -> where its current mark ends. Absent while it leaves none.


func _ready() -> void:
	top_level = true
	global_transform = Transform3D.IDENTITY
	var strip := PlaneMesh.new()
	strip.size = Vector2.ONE
	multimesh = MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	multimesh.mesh = strip
	multimesh.instance_count = STRIPS
	for i in STRIPS:
		multimesh.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ZERO), Vector3.ZERO))
	# The strips end up all over the stage, so skip the bounds check instead of redoing it.
	custom_aabb = AABB(Vector3.ONE * -2000.0, Vector3.ONE * 4000.0)


## Call every physics tick for every wheel. `strength` 0 ends the wheel's current mark.
func mark(wheel: Object, contact: Vector3, normal: Vector3, strength: float) -> void:
	if strength <= 0.0:
		_last.erase(wheel)
		return
	if not _last.has(wheel):
		_last[wheel] = contact
		return
	var along: Vector3 = contact - _last[wheel]
	var travelled := along.length()
	if travelled < LENGTH:
		return
	if travelled < 3.0:  # Longer means the truck was put somewhere else.
		var side := along.cross(normal).normalized()
		var placing := Basis(side * WIDTH, normal, -along)
		multimesh.set_instance_transform(_next, Transform3D(placing, contact - along * 0.5 + normal * 0.015))
		multimesh.set_instance_color(_next, Color(1.0, 1.0, 1.0, strength))
		_next = (_next + 1) % STRIPS
	_last[wheel] = contact
