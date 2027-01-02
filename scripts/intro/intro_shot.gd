class_name IntroShot
extends Resource
## One picture of the intro: where it is filmed, who drives, and what the camera does meanwhile.
##
## The camera moves along points. They count from a place that `stand` chooses, in metres to the
## right, up and back (so -Z is ahead), and the camera passes through all of them smoothly.

enum Stand {
	SET,  ## From the middle of the set.
	ROADSIDE,  ## From where the truck is at the moment `stand_at`: the truck comes, and is gone.
	RIDING,  ## From the truck, wherever it is, without its bumps.
}
## How the picture before this one gives way to it. A cut needs no time.
enum Entrance { CUT, FROM_BLACK, FLASH, DUST }

const LENS_RATIO := 16.0 / 9.0  ## The picture for which the lenses are given.

## How long it is shown. Whole beats of the music, which has one every half second, look best.
@export var seconds := 2.0
## One of the sets of the intro.
@export var film_set: StringName

## How far away things still have shadows, in metres. Only a view from the air needs hundreds of them:
## the fewer, the sharper the shadows are, and the less the graphics card has to do.
@export var shadow_reach := 120.0

@export_group("Trucks")
## What the trucks do. The camera follows the first one.
@export var takes: Array[TruckTake]
## The moment in the takes at which the shot begins, in seconds.
@export var take_from := 0.0
## Less than 1 is slow motion.
@export_range(0.05, 2.0, 0.05) var pace := 1.0

@export_group("Camera")
@export var stand := Stand.ROADSIDE
## For ROADSIDE: seconds from the start of the takes.
@export var stand_at := 0.0
@export var path := PackedVector3Array([Vector3(3.0, 1.0, -6.0)])
## What it looks at, as points that count from the first truck ...
@export var look := PackedVector3Array([Vector3(0.0, 1.0, 0.0)])
## ... or, without this, from where the camera stands.
@export var looks_at_truck := true
## The view from top to bottom in degrees, at first and at last: 10 brings far things near, 70 is wide.
@export var lens := Vector2(40.0, 40.0)
## How far the camera leans to the side, at first and at last, in degrees.
@export var lean := Vector2.ZERO
## 0 = it already moves when the shot begins and still does when it ends, 1 = it starts and stops gently.
@export_range(0.0, 1.0) var softness := 0.0
## Seconds over which the camera evens out how the truck moves.
@export var calm := 0.5
## How unsteady the hand is that holds it, in degrees.
@export var shake := 0.0
## How much everything in front of and behind the truck is out of focus. Browsers cannot show it.
@export_range(0.0, 1.0) var blur := 0.0

@export_group("Cut")
@export var entrance := Entrance.CUT
@export var entrance_seconds := 0.3

@export_group("Words")
## In big letters, like a headline.
@export var words := ""
## The name of a state. It also moves the marker on the line at the bottom.
@export var place := ""
@export var place_note := ""

@export_group("Sound")
## How much louder or softer the music is than usual, in dB. It makes room for the engines.
@export_range(-40.0, 6.0, 0.5) var music_db := 0.0
## What is heard, and what else happens. tools/film_sound makes the sounds to fit the drives and the camera.
@export var cues: Array[IntroCue]


## The moment of the takes that is shown after that share of the shot, from 0 to 1.
func take_time(share: float) -> float:
	return take_from + share * seconds * pace


## Where the camera is and which way it looks.
func pose(share: float) -> Transform3D:
	var soft := lerpf(share, smoothstep(0.0, 1.0, share), softness)
	var truck := takes[0].path_place(take_time(share), calm) if takes else Transform3D.IDENTITY
	var home := Transform3D.IDENTITY
	match stand:
		Stand.ROADSIDE: home = takes[0].path_place(stand_at, calm)
		Stand.RIDING: home = truck
	var eye := home * along(path, soft)
	var goal := (truck if looks_at_truck else home) * along(look, soft)
	var upward := Vector3.UP.rotated(eye.direction_to(goal), deg_to_rad(lerpf(lean.x, lean.y, soft)))
	return Transform3D(Basis.looking_at(goal - eye, upward), eye)


## How far away the subject is, in metres.
func focus_distance(share: float) -> float:
	var eye := pose(share).origin
	var home := takes[0].path_place(take_time(share), calm) if takes and looks_at_truck else Transform3D.IDENTITY
	if takes and not looks_at_truck and stand == Stand.RIDING:
		home = takes[0].path_place(take_time(share), calm)
	return eye.distance_to(home * along(look, share))


## The view from top to bottom for a picture of another shape: a tall one sees more above and below,
## so that what matters still fits between its sides.
func lens_at(share: float, ratio := LENS_RATIO) -> float:
	var high := tan(deg_to_rad(lerpf(lens.x, lens.y, lerpf(share, smoothstep(0.0, 1.0, share), softness))) * 0.5)
	return rad_to_deg(atan(high * clampf(LENS_RATIO / ratio, 1.0, 1.9))) * 2.0


## A point on the smooth line through all the points.
static func along(points: PackedVector3Array, share: float) -> Vector3:
	var last := points.size() - 1
	if last < 1:
		return points[0]
	var at := clampf(share, 0.0, 1.0) * last
	var i := mini(int(at), last - 1)
	# Beyond both ends the line goes on straight.
	var before := points[i - 1] if i > 0 else points[0] * 2.0 - points[1]
	var after := points[i + 2] if i + 2 <= last else points[last] * 2.0 - points[last - 1]
	return points[i].cubic_interpolate(points[i + 1], before, after, at - i)
