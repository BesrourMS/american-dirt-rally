@tool
class_name SolidBody
## Makes static bodies: one body holding the same shape at many places.

const LAYER_WORLD := 1
const LAYER_PROPS := 4


static func create(label: String, shape: Shape3D, places: Array[Transform3D], friction: float, layer: int) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = label
	body.collision_layer = layer
	body.collision_mask = 0
	body.physics_material_override = PhysicsMaterial.new()
	body.physics_material_override.friction = friction
	for place in places:
		add_shape(body, shape, place)
	return body


static func add_shape(body: StaticBody3D, shape: Shape3D, place: Transform3D) -> void:
	var id := body.create_shape_owner(body)
	body.shape_owner_set_transform(id, place)
	body.shape_owner_add_shape(id, shape)
