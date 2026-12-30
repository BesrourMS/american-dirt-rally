@tool
class_name TrackField
extends RefCounted
## For every point of the terrain grid: how far away the nearest of some roads, trails or
## streams is, and how far along it the nearest spot lies. The land, the paint and the grip
## are all read from this.

var paths: Array[TrackPath]
var edge := PackedFloat32Array()  ## Metres past the edge of the path; negative on it.
var lateral := PackedFloat32Array()  ## Metres from its middle, right positive.
var along := PackedFloat32Array()  ## Metres along it.
var owner := PackedByteArray()  ## Which of the paths it is.


## Walks along the paths and fills in the grid points around them. Also adds their heights to
## `heights`, weighted by closeness in `weights`, so that crossing paths blend. Leave those two
## empty for paths that must not shape the land that way.
func _init(tracks: Array[TrackPath], terrain: StageTerrain, heights := PackedFloat32Array(), weights := PackedFloat32Array()) -> void:
	const CORRIDOR := StageTerrain.CORRIDOR
	paths = tracks
	var count := terrain.columns * terrain.rows
	edge.resize(count)
	edge.fill(CORRIDOR)
	lateral.resize(count)
	lateral.fill(CORRIDOR)
	along.resize(count)
	owner.resize(count)
	for index in tracks.size():
		_walk(index, terrain, heights, weights)


func _walk(index: int, terrain: StageTerrain, heights: PackedFloat32Array, weights: PackedFloat32Array) -> void:
	const CELL := StageTerrain.CELL
	const CORRIDOR := StageTerrain.CORRIDOR
	var path := paths[index]
	var columns := terrain.columns
	var rows := terrain.rows
	var origin := terrain.origin
	var shapes_land := not weights.is_empty()
	var curve := path.curve
	var length := curve.get_baked_length()
	var segments := int(length / 2.0)
	var step := length / segments
	var reach := int(CORRIDOR / CELL)
	for s in segments:
		var a := curve.sample_baked(s * step)
		var b := curve.sample_baked((s + 1) * step)
		if curve.closed and s == segments - 1:
			b = curve.sample_baked(0.0)
		var ab := Vector2(b.x - a.x, b.z - a.z)
		var ab_squared := ab.length_squared()
		var ab_length := sqrt(ab_squared)
		var half_width := path.half_width(s * step)
		var column := int((a.x - origin.x) / CELL)
		var row := int((a.z - origin.y) / CELL)
		for r in range(maxi(row - reach, 0), mini(row + reach + 2, rows)):
			var pz := origin.y + r * CELL - a.z
			for c in range(maxi(column - reach, 0), mini(column + reach + 2, columns)):
				var px := origin.x + c * CELL - a.x
				var t := clampf((px * ab.x + pz * ab.y) / ab_squared, 0.0, 1.0)
				var dx := px - ab.x * t
				var dz := pz - ab.y * t
				var squared := dx * dx + dz * dz
				var i := r * columns + c
				if shapes_land:
					var weight := 1.0 / ((squared + 0.6) * (squared + 0.6))
					heights[i] += (a.y + (b.y - a.y) * t) * weight
					weights[i] += weight
				var past_edge := sqrt(squared) - half_width
				if past_edge < edge[i]:
					edge[i] = past_edge
					lateral[i] = (ab.x * pz - ab.y * px) / ab_length
					along[i] = (s + t) * step
					owner[i] = index


## The path that is nearest to a grid point.
func path_at(i: int) -> TrackPath:
	return paths[owner[i]]
