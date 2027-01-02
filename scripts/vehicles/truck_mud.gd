class_name TruckMud
extends MeshInstance3D
## Mud on the bodywork. It builds up while the tyres throw it, and water washes it off.

const MOST := 0.8  ## Never quite covers the roof, so the paint stays recognisable.
const COVERING := 0.10  ## Share gained per second with all wheels working in deep mud.
const WASHING := 0.22  ## Share lost per second in water up to the hubs.

var amount := 0.0  ## 0 = only the usual road dirt, 1 = plastered.

var _truck: PickupTruck
var _paints: Array[ShaderMaterial] = []


func _ready() -> void:
	_truck = get_parent()
	for i in get_surface_override_material_count():
		var paint := get_active_material(i) as ShaderMaterial
		if paint and paint.shader.resource_path.ends_with("truck_body.gdshader"):
			_paints.append(paint)
	_show()


func _physics_process(delta: float) -> void:
	var gained := 0.0
	for wheel in _truck.wheels():
		if not wheel.on_ground:
			continue
		if wheel.water > 0.1:
			gained -= WASHING * 0.25 * clampf(wheel.water / 0.4, 0.0, 1.0)
		else:
			var working := clampf((absf(wheel.ground_speed) * 0.5 + wheel.scrub) / 6.0, 0.0, 1.0)
			gained += COVERING * 0.25 * wheel.ground.splatter * working
	if gained != 0.0:
		amount = clampf(amount + gained * delta, 0.0, MOST)
		_show()


## Starts it out with that much mud.
func cover(share: float) -> void:
	amount = share
	_show()


## Makes the truck clean again.
func wash() -> void:
	amount = 0.0
	_show()


func _show() -> void:
	for paint in _paints:
		paint.set_shader_parameter("wet_mud", amount)
