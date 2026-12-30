@tool
class_name Badlands
extends LandFeature
## Soft clay hills that rare cloudbursts have cut into sharp ridges and gullies.

## From the crests down to the gullies, in metres.
@export var relief := 17.0
## Metres from one big ridge to the next.
@export var spacing := 40.0
@export var random_seed := 5

var _ridges := FastNoiseLite.new()
var _bend := FastNoiseLite.new()


func settle() -> void:
	super()
	_ridges.seed = random_seed
	_ridges.frequency = 1.0 / spacing
	_ridges.fractal_type = FastNoiseLite.FRACTAL_RIDGED
	_ridges.fractal_octaves = 3
	_ridges.fractal_gain = 0.42
	_bend.seed = random_seed + 1
	_bend.frequency = 0.45 / spacing


## The crests keep the height of the land; the gullies are cut into it.
func shape(x: float, z: float, land: float) -> float:
	var out := spread(x, z)
	if out >= 1.2:
		return land
	var aside := _bend.get_noise_2d(x, z) * spacing * 0.5
	var crest := _ridges.get_noise_2d(x + aside, z - aside) * 0.5 + 0.5
	return land - relief * (1.0 - crest) * (1.0 - smoothstep(0.75, 1.2, out))
