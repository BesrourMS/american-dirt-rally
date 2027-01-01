@tool
class_name StageRoute
extends Node3D
## The course of a timed stage: where it runs, its checkpoints, and which ways are closed.
##
## The legs are joined into one line. A place on it is given as the distance driven since the
## start, so a route may use the same road twice.


## A line across the route that the truck has to cross between the posts.
class Gate:
	var distance := 0.0
	var place := Transform3D.IDENTITY  ## Middle of the line, facing along the route.
	var half_width := 5.0
	var is_finish := false


## A stretch of the route that is announced to the driver, such as deep mud.
class Stretch:
	var title := ""
	var advice := ""
	var from := 0.0  ## Metres since the start,
	var to := 0.0


const STEP := 2.0  ## Spacing of the points of the line, metres.
const RUN_OUT := 40.0  ## Metres of the line behind the finish.
const BEHIND := 40.0  ## How far back and ahead `locate` looks for the truck.
const AHEAD := 90.0

## Name, description and measurements, as the menus show them.
@export var info: StageInfo
@export var legs: Array[RouteLeg]
@export var closures: Array[RouteClosure]

@export_group("Scenes")
@export var post_scene: PackedScene
@export var arch_scene: PackedScene
@export var barrier_scene: PackedScene

var gates: Array[Gate] = []  ## In driving order. The last one is the finish.
var start_gate: Gate

var _stage: RallyStage
var _line := PackedVector3Array()
var _starts := PackedFloat32Array()  ## Distance where each leg begins.


## Joins the legs and finds the gates. Called by RallyStage once the land exists.
func prepare(stage: RallyStage) -> void:
	_stage = stage
	_line.clear()
	_starts.clear()
	gates.clear()
	for leg in legs:
		var path := _path(leg.path)
		_starts.append(_line.size() * STEP)
		# The line goes on behind the finish, to notice a truck that drives past beside the arch.
		var extra := RUN_OUT if leg == legs[-1] else 0.0
		for i in int((leg.to - leg.from + extra) / STEP):
			_line.append(path.point(leg.from + i * STEP))
		for offset in leg.checkpoints:
			gates.append(_gate(leg, offset))
	start_gate = _gate(legs[0], legs[0].from)
	var finish := _gate(legs[-1], legs[-1].to)
	finish.is_finish = true
	gates.append(finish)
	if info and (info.length != roundi(length()) or info.checkpoints != gates.size() - 1):
		push_warning("%s is now %d m long with %d checkpoints: correct that in %s." % [info.title, roundi(length()), gates.size() - 1, info.resource_path])


func length() -> float:
	return gates[-1].distance


func point(distance: float) -> Vector3:
	var at := clampf(distance / STEP, 0.0, _line.size() - 1.001)
	return _line[int(at)].lerp(_line[int(at) + 1], at - int(at))


## The middle of the route between two distances.
func line(from: float, to: float) -> PackedVector3Array:
	var points := PackedVector3Array([point(from)])
	for i in range(floori(from / STEP) + 1, ceili(to / STEP)):
		points.append(_line[clampi(i, 0, _line.size() - 1)])
	points.append(point(to))
	return points


## The parts of the route that lead over the trail: x = where they begin, y = where they end.
func trail_parts() -> PackedVector2Array:
	var parts := PackedVector2Array()
	for i in legs.size():
		if _path(legs[i].path) == _stage.trail():
			parts.append(Vector2(_starts[i], _starts[i] + legs[i].to - legs[i].from))
	return parts


## Everything on the way that the driver is told about, in driving order.
func stretches() -> Array[Stretch]:
	var found: Array[Stretch] = []
	for i in legs.size():
		var leg := legs[i]
		for section in _path(leg.path).sections:
			if section.title and section.to > leg.from and section.from < leg.to:
				var stretch := Stretch.new()
				stretch.title = section.title
				stretch.advice = section.advice
				stretch.from = _starts[i] + maxf(section.from, leg.from) - leg.from
				stretch.to = _starts[i] + minf(section.to, leg.to) - leg.from
				found.append(stretch)
	return found


func direction(distance: float) -> Vector3:
	return ((point(distance + 1.5) - point(distance - 1.5)) * Vector3(1.0, 0.0, 1.0)).normalized()


func is_on_trail(distance: float) -> bool:
	return _path(legs[_leg_at(distance)].path) == _stage.trail()


## Metres until the next leg, if that one follows the trail. Otherwise INF.
func metres_to_trail(distance: float) -> float:
	var next := _leg_at(distance) + 1
	if next < legs.size() and _path(legs[next].path) == _stage.trail() and _path(legs[next - 1].path) != _stage.trail():
		return _starts[next] - distance
	return INF


## Where on the route a position is, looking only near `around`: x = distance since the start,
## y = how far beside the route.
func locate(spot: Vector3, around: float) -> Vector2:
	var here := Vector2(spot.x, spot.z)
	var best := Vector2(around, INF)
	var first := maxi(int((around - BEHIND) / STEP), 0)
	var last := mini(int((around + AHEAD) / STEP), _line.size() - 2)
	for i in range(first, last + 1):
		var a := Vector2(_line[i].x, _line[i].z)
		var ab := Vector2(_line[i + 1].x, _line[i + 1].z) - a
		var share := clampf((here - a).dot(ab) / maxf(ab.length_squared(), 0.01), 0.0, 1.0)
		var away := here.distance_to(a + ab * share)
		if away < best.y:
			best = Vector2((i + share) * STEP, away)
	return best


## Where a truck that needs help goes: back onto the route, before a trail obstacle.
func recovery(distance: float) -> Transform3D:
	var leg := legs[_leg_at(distance)]
	var offset := leg.from + distance - _starts[_leg_at(distance)]
	var path := _path(leg.path)
	return _stage.trail_restart(offset) if path == _stage.trail() else _stage.road_restart(path, offset)


func _leg_at(distance: float) -> int:
	for i in range(legs.size() - 1, 0, -1):
		if distance >= _starts[i]:
			return i
	return 0


func _path(path_name: String) -> TrackPath:
	return _stage.get_node(path_name)


func _gate(leg: RouteLeg, offset: float) -> Gate:
	var path := _path(leg.path)
	var gate := Gate.new()
	gate.distance = _starts[legs.find(leg)] + offset - leg.from
	gate.half_width = path.half_width(offset) + 0.9
	gate.place = across(leg.path, offset)
	return gate


## The middle of a road or trail at an offset, on the ground, facing along it.
func across(path_name: String, offset: float) -> Transform3D:
	var path := _path(path_name)
	var here := path.point(offset)
	var way := (path.point(offset + 1.0) - path.point(offset - 1.0)) * Vector3(1.0, 0.0, 1.0)
	here.y = _stage.height_at(here)
	return Transform3D(Basis.looking_at(way), here)


func width_at(path_name: String, offset: float) -> float:
	return _path(path_name).half_width(offset) * 2.0


func ground_height(spot: Vector3) -> float:
	return _stage.height_at(spot)
