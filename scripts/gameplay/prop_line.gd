@tool
class_name PropLine
extends Path3D
## The same thing again and again along a line: a fence of many bays, or poles with their wires.
## The curve is drawn on the map; every piece stands on the land. StageScenery puts them up.

## One piece. It starts at the origin and runs along +X to the next one.
@export var mesh: Mesh
## Length of a piece, in metres.
@export var gap := 3.0
## How high and wide it is for whoever runs into it. No width = only the post at its start. No
## height either = nothing to run into.
@export var solid := Vector2(1.3, 0.2)
## Radius of that post, and of the gap that plants leave around it.
@export var post := 0.2


## Where the pieces stand: each one's X axis reaches exactly to the next one's foot.
func pieces(stage: RallyStage) -> Array[Transform3D]:
	var places: Array[Transform3D] = []
	var count := int(curve.get_baked_length() / gap)
	for i in count:
		var here := _foot(stage, i * gap)
		var along := _foot(stage, (i + 1) * gap) - here
		if along.length() > gap * 1.25 or along.length() < gap * 0.8:
			continue  # Over the edge of a cliff.
		if solid.y > 0.0 and minf(stage.road_distance(here), stage.road_distance(here + along)) < 1.0:
			continue  # Never across a road.
		var way := along.normalized()
		var side := way.cross(Vector3.UP).normalized()
		places.append(Transform3D(Basis(along / gap, Vector3.UP, side), here))
	return places


func _foot(stage: RallyStage, offset: float) -> Vector3:
	var spot := to_global(curve.sample_baked(offset))
	spot.y = stage.height_at(spot)
	return spot
