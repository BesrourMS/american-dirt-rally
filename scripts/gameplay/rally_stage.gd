@tool
class_name RallyStage
extends Node3D
## Builds a rally stage around its "Road", and around its "Trail" if it has one. Any other
## TrackPath in the scene is a side road, every Stream is a creek, every DryWash a dry one and every
## Bluff a cliff. LandFeatures are dry lakes, badlands and hollows, Bridges carry a road, and
## Surroundings are land beyond the border. The markers under "Landmarks" pull the land up or down to them: that is how mountains
## are placed.
##
## StageTerrain shapes the land, StageScenery adds plants, farms, fences and signs, and
## TrailObstacles puts rocks and logs on the trail. This script holds the settings and
## answers the questions of the rest of the game.
##
## To reshape the stage: open the scene, move the points of the Road or Trail curve, then
## press "Rebuild Stage" in the inspector. It is also rebuilt every time it loads.

signal built

const RESTART_GAP := 9.0  ## How far before an obstacle a reset puts the truck, metres.

@export_tool_button("Rebuild Stage", "Reload") var rebuild_action: Callable = build

@export var size := Vector2i(608, 480)  ## Terrain size in metres; multiples of 16.
@export var random_seed := 7
@export var land: LandStyle
## Distance along the road where the truck starts.
@export var start_offset := 12.0

@export_group("Ground")
## What covers the land away from the roads.
@export var grass: Ground
@export var terrain_material: Material
@export var trail_material: Material

## Builds in small steps, so that a loading screen can move. Set it before the stage enters the
## tree, then wait for `built`.
var is_gradual := false
var is_built := false
var progress := 0.0  ## How much of it is built, from 0 to 1, for the loading screen.

var terrain: StageTerrain

const STEP_TIME := 24  ## Milliseconds of work between two pictures of the loading screen.

var _generated: Node3D
var _roads: Array[TrackPath] = []
var _last_rest := 0

@onready var _road: TrackPath = $Road
@onready var _trail: TrackPath = get_node_or_null("Trail")
@onready var _scenery: StageScenery = $Scenery


func _ready() -> void:
	build()
	if not Engine.is_editor_hint():
		($WorldEnvironment as WorldEnvironment).environment.ssao_enabled = _has_ambient_occlusion()


## The Compatibility renderer draws SSAO from Godot 4.6 on, and logs a warning before that.
func _has_ambient_occlusion() -> bool:
	match RenderingServer.get_current_rendering_method():
		"forward_plus": return true
		"gl_compatibility": return Engine.get_version_info().hex >= 0x040600
	return false


func build() -> void:
	_last_rest = Time.get_ticks_msec()
	is_built = false
	if has_node("Generated"):
		get_node("Generated").free()
	_generated = Node3D.new()
	_generated.name = "Generated"
	# Nothing here moves, except the things that can be knocked over.
	_generated.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	add_child(_generated)
	terrain = StageTerrain.new()
	terrain.name = "Terrain"
	terrain.grass = grass
	for pond: StillWater in find_children("*", "StillWater", false):
		pond.settle()
		terrain.ponds.append(pond)
	for feature: LandFeature in find_children("*", "LandFeature", false):
		feature.settle()
		terrain.features.append(feature)
	for wash: DryWash in find_children("*", "DryWash", false):
		wash.settle()
		terrain.washes.append(wash)
	for bluff: Bluff in find_children("*", "Bluff", false):
		bluff.settle()
		terrain.bluffs.append(bluff)
	for bridge: Bridge in find_children("*", "Bridge", false):
		bridge.settle()
		terrain.bridges.append(bridge)
	_generated.add_child(terrain)
	_roads.clear()
	var streams: Array[TrackPath] = []
	for path: TrackPath in find_children("*", "TrackPath", false):
		if path is Stream:
			streams.append(path)
		elif path != _trail:
			_roads.append(path)
	var landmarks := PackedVector3Array()
	for marker: Marker3D in find_children("*", "Marker3D"):
		landmarks.append(marker.position)
	var sites := PackedVector3Array()
	if has_node("Buildings"):
		get_node("Buildings").physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
		for building: Node3D in get_node("Buildings").get_children():
			sites.append(building.position)
	await terrain.shape(size, _roads, _trail, streams, landmarks, sites, land if land else LandStyle.new(), random_seed, _rest)
	progress = 0.4
	await terrain.build(terrain_material, trail_material, _rest)
	progress = 0.65
	for water in terrain.ponds + streams:
		_generated.add_child(water.build_surface(terrain), true)
	for around: Surroundings in find_children("*", "Surroundings", false):
		_generated.add_child(around.build(terrain, Vector2(size), terrain_material), true)
	for bridge in terrain.bridges:
		_generated.add_child(bridge.build(), true)
	_build_borders()
	var obstacles := get_node_or_null("Trail/Obstacles") as TrailObstacles
	if obstacles:
		obstacles.populate(self, _trail, _generated)
	await _scenery.populate(self, _generated, _rest)
	if route():
		route().prepare(self)
	is_built = true
	progress = 1.0
	built.emit()


## Lets the loading screen draw now and then. Does nothing in the editor and in tests.
func _rest() -> void:
	if is_gradual and Time.get_ticks_msec() - _last_rest > STEP_TIME:
		await get_tree().process_frame
		_last_rest = Time.get_ticks_msec()


## Puts the stage back as it was: signs stand again and wheel tracks are gone.
func restore() -> void:
	get_tree().call_group(KnockOver.GROUP, "stand_up")
	if terrain.fine:
		terrain.fine.level_tracks()


# ---------------------------------------------------------------- questions

func height_at(point: Vector3) -> float:
	return terrain.height_at(point)


## Metres past the edge of the nearest road or trail: negative on it.
func road_distance(point: Vector3) -> float:
	return terrain.path_distance(point)


## Where the trees stand.
func trees() -> PackedVector3Array:
	return _scenery.trees


func road() -> TrackPath:
	return _road


## The main road first, then the side roads.
func roads() -> Array[TrackPath]:
	return _roads


func trail() -> TrackPath:
	return _trail


## The course of the timed stage, or null on a stage without one.
func route() -> StageRoute:
	return get_node_or_null("Route")


func road_length() -> float:
	return _road.length()


## Centre of the road, measured along the lap. Wraps around at the start.
func road_point(offset: float) -> Vector3:
	return _road.point(offset)


func road_half_width(offset: float) -> float:
	return _road.half_width(offset)


func start_transform() -> Transform3D:
	return road_restart(_road, start_offset)


func nearest_road_transform(point: Vector3) -> Transform3D:
	var best := _road
	var shortest := INF
	for path in _roads:
		var away := path.to_local(point).distance_to(path.curve.get_closest_point(path.to_local(point)))
		if away < shortest:
			shortest = away
			best = path
	return road_restart(best, best.curve.get_closest_offset(best.to_local(point)))


## Where a truck that needs help is put: on the nearest road, or on the trail just before
## the obstacle that stopped it.
func recovery_transform(point: Vector3) -> Transform3D:
	return trail_restart(terrain.trail_offset(point)) if terrain.is_by_trail(point) else nearest_road_transform(point)


## On a road at an offset, facing along it.
func road_restart(path: TrackPath, offset: float) -> Transform3D:
	offset = path.unblocked(offset)
	if not path.curve.closed:
		offset = clampf(offset, 0.0, path.length() - 4.0)
	return stand_at(path.point(offset), path.point(offset + 3.0))


## On the trail at an offset, or before the obstacle there.
func trail_restart(offset: float) -> Transform3D:
	var section := _trail.section_at(offset)
	if section and section.title:
		offset = section.from - RESTART_GAP
	offset = clampf(offset, 0.0, _trail.length() - 4.0)
	return stand_at(_trail.to_global(_trail.curve.sample_baked(offset)), _trail.to_global(_trail.curve.sample_baked(offset + 3.0)))


## On the main road at an offset, facing along it.
func _road_transform(offset: float) -> Transform3D:
	return road_restart(_road, offset)


## A place for a truck on the ground at `here`, facing towards `next`.
func stand_at(here: Vector3, next: Vector3) -> Transform3D:
	here.y = height_at(here)
	next.y = height_at(next)
	return Transform3D(Basis.looking_at(next - here), here + Vector3.UP * 0.25)


# ----------------------------------------------------------------- borders

## Invisible walls just inside the terrain border.
func _build_borders() -> void:
	var half := Vector2(size) * 0.5 - Vector2(8.0, 8.0)
	var walls: Array[Transform3D] = [
		Transform3D(Basis.IDENTITY, Vector3(half.x, 0.0, 0.0)),
		Transform3D(Basis(Vector3.UP, PI), Vector3(-half.x, 0.0, 0.0)),
		Transform3D(Basis(Vector3.UP, -PI / 2.0), Vector3(0.0, 0.0, half.y)),
		Transform3D(Basis(Vector3.UP, PI / 2.0), Vector3(0.0, 0.0, -half.y)),
	]
	var box := BoxShape3D.new()
	box.size = Vector3(4.0, 800.0, maxf(size.x, size.y))  # Higher than any mountain.
	_generated.add_child(SolidBody.create("Borders", box, walls, 0.1, SolidBody.LAYER_WORLD))
