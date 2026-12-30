class_name CourseMarks
extends Node3D
## Everything that shows the course on the ground: arches at the start and finish, flags at the
## checkpoints, and barriers across the ways that are not part of it.

const SAME_PLACE := 5.0  ## Gates closer together than this share their flags, metres.
const BARRIER_WIDTH := 2.4


## One pair of flags or an arch. The route can pass it more than once.
class Spot:
	var gates: Array[int] = []
	var posts: Array[GatePost] = []
	var arch: StageArch


var start_arch: StageArch

var _route: StageRoute
var _spots: Array[Spot] = []
var _barriers: Array[Array] = []  ## One list of KnockOver per closure.
var _missed := {}  ## Gates driven past in this run.


func build(route: StageRoute) -> void:
	_route = route
	start_arch = _put_arch(route.start_gate)
	start_arch.set_words("START")
	start_arch.show_lamps(0)
	var places: Array[Vector3] = []
	for i in range(route.gates.size() - 1, -1, -1):  # The finish first: its arch replaces flags.
		var gate := route.gates[i]
		var spot: Spot = null
		for k in places.size():
			if places[k].distance_to(gate.place.origin) < SAME_PLACE:
				spot = _spots[k]
		if not spot:
			spot = Spot.new()
			_spots.append(spot)
			places.append(gate.place.origin)
			if gate.is_finish:
				spot.arch = _put_arch(gate)
				spot.arch.hide_lamps()
			else:
				for side: float in [-1.0, 1.0]:
					spot.posts.append(_put_post(gate, side * gate.half_width))
		spot.gates.push_front(i)
	for closure in route.closures:
		_barriers.append(_put_barriers(closure))
	reset()


## Before a run, and in free driving: every flag waits and every way is open.
func reset() -> void:
	_missed.clear()
	_show_flags(-1)
	for row in _barriers:
		for barrier: KnockOver in row:
			barrier.set_present(false)


## The flags and barriers for a truck that has to drive through gate `next` now.
func show_run(next: int, progress: float) -> void:
	_show_flags(next)
	for i in _barriers.size():
		var closure := _route.closures[i]
		var is_closed := progress >= closure.closed_from and progress < closure.closed_until
		for barrier: KnockOver in _barriers[i]:
			barrier.set_present(is_closed)


func mark_missed(gate: int) -> void:
	_missed[gate] = true


func _show_flags(next: int) -> void:
	for spot in _spots:
		# Where the route comes by twice, the first pass counts until it is done.
		var index := spot.gates[-1]
		for gate in spot.gates:
			if gate >= next:
				index = gate
				break
		if spot.arch:
			spot.arch.set_words("FINISH" if _route.gates[index].is_finish else "CHECKPOINT %d" % (index + 1))
		var state := GatePost.State.WAITING
		if index == next:
			state = GatePost.State.NEXT
		elif index < next:
			state = GatePost.State.MISSED if _missed.has(index) else GatePost.State.PASSED
		for post in spot.posts:
			post.show_state(index + 1, state)


func _put_arch(gate: StageRoute.Gate) -> StageArch:
	var arch: StageArch = _route.arch_scene.instantiate()
	add_child(arch, true)
	arch.transform = gate.place
	arch.set_half_width(gate.half_width + 0.5)
	return arch


func _put_post(gate: StageRoute.Gate, lateral: float) -> GatePost:
	var post: GatePost = _route.post_scene.instantiate()
	add_child(post, true)
	post.transform = _on_ground(gate.place.translated_local(Vector3(lateral, 0.0, 0.0)))
	return post


func _put_barriers(closure: RouteClosure) -> Array:
	var middle := _route.across(closure.path, closure.offset)
	var width := _route.width_at(closure.path, closure.offset)
	var count := ceili(width / BARRIER_WIDTH)
	var row := []
	for i in count:
		var barrier: KnockOver = _route.barrier_scene.instantiate()
		add_child(barrier, true)
		barrier.transform = _on_ground(middle.translated_local(Vector3((i - (count - 1) * 0.5) * BARRIER_WIDTH, 0.0, 0.0)))
		row.append(barrier)
	return row


func _on_ground(place: Transform3D) -> Transform3D:
	place.origin.y = _route.ground_height(place.origin)
	return place
