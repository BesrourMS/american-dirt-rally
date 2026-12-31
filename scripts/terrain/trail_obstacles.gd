@tool
class_name TrailObstacles
extends Node3D
## Puts the solid things on a trail: rocks to climb, a fallen tree, the timbers of an old railway,
## and a sign before each section that has a title. What stands where is set in the trail's sections.

const SIGN_GAP := 11.0  ## How far before a section its sign stands, metres.

@export var boulders: Array[Mesh]
## What these rocks look like, one for each: finer versions of the same shapes. Empty = as they are.
@export var boulder_looks: Array[Mesh] = []
@export var fallen_tree: Mesh
## A squared timber along X, with its top at height 0. Only needed for sections of the shape TIES.
@export var tie: Mesh
@export var trail_sign: PackedScene
@export var material: Material
## Empty = the same as for the rest.
@export var rock_material: Material

var _stage: RallyStage
var _trail: TrackPath
var _parent: Node3D
var _rng := RandomNumberGenerator.new()
var _rocks: Array[Array] = []  ## Per boulder mesh, where each one stands.


func populate(stage: RallyStage, trail: TrackPath, parent: Node3D) -> void:
	_stage = stage
	_trail = trail
	_parent = parent
	_rng.seed = stage.random_seed + 50
	_rocks.clear()
	for mesh in boulders:
		_rocks.append([])
	for section in trail.sections:
		match section.shape:
			TrackSection.Shape.ROCKS: _strew_rocks(section)
			TrackSection.Shape.LOG: _drop_tree(section)
			TrackSection.Shape.TIES: _lay_ties(section)
		if section.title:
			_put_up_sign(section)
	_build_rocks()


## A point beside the trail's middle line, `lateral` metres to the right, on the ground.
func _spot(offset: float, lateral: float) -> Vector3:
	var here := _trail.to_global(_trail.curve.sample_baked(offset))
	here += _ahead(offset).cross(Vector3.UP) * lateral
	here.y = _stage.height_at(here)
	return here


func _ahead(offset: float) -> Vector3:
	var way := _trail.curve.sample_baked(offset + 0.5) - _trail.curve.sample_baked(offset - 0.5)
	return (way * Vector3(1.0, 0.0, 1.0)).normalized()


# -------------------------------------------------------------------- rocks

## Rocks up to `height` across the whole trail, and big ones on both sides that make it a
## narrow passage.
func _strew_rocks(section: TrackSection) -> void:
	var half := _trail.half_width(section.from)
	var offset := section.from + 1.5
	while offset < section.to - 1.0:
		for lane: float in [-1.7, -0.85, 0.0, 0.85, 1.7]:
			if _rng.randf() < 0.62:
				var tall := section.height * _rng.randf_range(0.4, 1.0) * section.strength(offset)
				var spot := _spot(offset + _rng.randf_range(-0.5, 0.5), lane + _rng.randf_range(-0.3, 0.3))
				_add_rock(spot, maxf(tall * _rng.randf_range(1.3, 1.9), 0.35), tall)
		offset += 1.2
	offset = section.from + 1.0
	while offset < section.to:
		for side: float in [-1.0, 1.0]:
			var big := _rng.randf_range(0.8, 1.35)
			_add_rock(_spot(offset + _rng.randf_range(-0.6, 0.6), side * (half + big * 0.85 + _rng.randf_range(0.0, 0.4))), big, big * 0.75)
		offset += 2.3


## A rock of a given radius that rises `tall` metres above the ground.
func _add_rock(spot: Vector3, radius: float, tall: float) -> void:
	if tall < 0.03:
		return
	var kind := _rng.randi() % boulders.size()
	var turn := Basis(Vector3.UP, _rng.randf() * TAU) * Basis(Vector3.RIGHT, _rng.randf_range(-0.12, 0.12))
	var top := boulders[kind].get_aabb().end.y * radius
	_rocks[kind].append(Transform3D(turn.scaled(Vector3.ONE * radius), spot + Vector3.UP * (tall - top)))


## Every rock's collision shape is the rock itself, so wheels climb what the player sees (`boulder_looks` keep to it).
func _build_rocks() -> void:
	var body := SolidBody.create("Boulders", null, [], 0.4, SolidBody.LAYER_PROPS)
	for kind in boulders.size():
		var places: Array = _rocks[kind]
		if places.is_empty():
			continue
		var faces := boulders[kind].get_faces()
		for place: Transform3D in places:
			var shape := ConvexPolygonShape3D.new()
			shape.points = Transform3D(place.basis) * faces
			SolidBody.add_shape(body, shape, Transform3D(Basis.IDENTITY, place.origin))
		_draw(boulder_looks[kind] if kind < boulder_looks.size() else boulders[kind], places, "Boulders", rock_material if rock_material else material)
	_parent.add_child(body)


func _draw(mesh: Mesh, places: Array, label: String, look: Material) -> void:
	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.mesh = mesh
	multimesh.instance_count = places.size()
	for i in places.size():
		multimesh.set_instance_transform(i, places[i])
	var instance := MultiMeshInstance3D.new()
	instance.name = label
	instance.multimesh = multimesh
	instance.material_override = look
	_parent.add_child(instance, true)


# ------------------------------------------------------------------ timbers

## The rails are gone, but the ties they lay on are still there. Some have rotted away.
func _lay_ties(section: TrackSection) -> void:
	const MISSING := 0.12
	var size := tie.get_aabb().size
	var places: Array[Transform3D] = []
	var bodies: Array[Transform3D] = []
	var offset := section.from + section.spacing
	while offset < section.to:
		var stands_out := section.height * _rng.randf_range(0.55, 1.0) * section.strength(offset)
		if stands_out > 0.02 and _rng.randf() > MISSING:
			var facing := Basis.looking_at(_ahead(offset)).rotated(Vector3.UP, _rng.randf_range(-0.10, 0.10))
			var place := Transform3D(facing, _spot(offset, _rng.randf_range(-0.12, 0.12)) + Vector3.UP * stands_out)
			place = place.rotated_local(Vector3.BACK, _rng.randf_range(-0.03, 0.03))
			places.append(place)
			bodies.append(place.translated_local(Vector3.DOWN * size.y * 0.5))
		offset += section.spacing
	_draw(tie, places, "Ties", material)
	var box := BoxShape3D.new()
	box.size = size
	_parent.add_child(SolidBody.create("Ties", box, bodies, 0.7, SolidBody.LAYER_PROPS), true)


# ----------------------------------------------------------- tree and signs

## The tree lies from the left bank to just right of the middle. Whoever does not want to
## climb it squeezes between its end and a boulder.
func _drop_tree(section: TrackSection) -> void:
	const LENGTH := 7.0
	const PAST_MIDDLE := 0.5  # Where the trunk ends, metres right of the middle.
	const GAP := 2.75
	const SIDES := 10
	var middle := (section.from + section.to) * 0.5
	var radius := section.height * 0.5
	var root := _spot(middle, PAST_MIDDLE - LENGTH) + Vector3.UP * radius * 0.55
	var tip := _spot(middle, PAST_MIDDLE) + Vector3.UP * radius * 0.55
	# It rests on the trail, so its height there counts and not that of the bank.
	root.y = maxf(root.y, tip.y)
	var along := (tip - root).normalized()
	var side := along.cross(Vector3.UP).normalized()
	var place := Transform3D(Basis(along, side.cross(along) * radius, side * radius), root)
	var trunk := MeshInstance3D.new()
	trunk.name = "FallenTree"
	trunk.mesh = fallen_tree
	trunk.material_override = material
	trunk.transform = place
	_parent.add_child(trunk, true)
	var points := PackedVector3Array()
	for x: float in [0.0, LENGTH]:
		for k in SIDES:
			points.append(place.basis * Vector3(x, cos(TAU * k / SIDES), sin(TAU * k / SIDES)))
	var shape := ConvexPolygonShape3D.new()
	shape.points = points
	_parent.add_child(SolidBody.create("Trunk", shape, [Transform3D(Basis.IDENTITY, root)], 0.4, SolidBody.LAYER_PROPS), true)
	for offset: float in [-1.1, 0.7]:
		_add_rock(_spot(middle + offset, PAST_MIDDLE + GAP + 1.0), 1.15, 0.95)


func _put_up_sign(section: TrackSection) -> void:
	var offset := maxf(section.from - SIGN_GAP, 2.0)
	# On the right, unless a road runs there: then the sign belongs on the trail's side of it.
	var spot := _verge(offset, 1.0)
	var left := _verge(offset, -1.0)
	if spot == Vector3.INF or (left != Vector3.INF and not _stage.terrain.is_by_trail(spot)):
		spot = left
	if spot == Vector3.INF:
		return
	var board: Node3D = trail_sign.instantiate()
	board.position = spot
	board.basis = Basis.looking_at(_ahead(offset) + _ahead(offset).cross(Vector3.UP) * 0.25)
	(board.get_node("Words") as Label3D).text = section.title
	_parent.add_child(board, true)


## The first spot off the road and the trail on one side (1 = right, -1 = left), or INF if
## that would be too far away to read a sign.
func _verge(offset: float, side: float) -> Vector3:
	var lateral := _trail.half_width(offset) + 1.3
	while lateral < 7.5:
		var spot := _spot(offset, lateral * side)
		if _stage.road_distance(spot) > 1.2:
			return spot
		lateral += 0.4
	return Vector3.INF
