class_name FilmCamera
extends Camera3D
## The camera of the intro. An IntroShot says where it is; this adds the hand that holds it, the
## focus, and a view that suits the shape of the screen.

const STEPS := 1.7  ## How quickly the hand moves, times a second.
const MIN_BLUR := 0.02
const SHARP := 0.16  ## Share of the distance in front of and behind the subject that is sharp.

## What the truck adds to the shaking of the hand, from 0 to 1: dropped every frame, so the intro
## sets it anew.
var rumble := 0.0

var _hand := FastNoiseLite.new()
var _clock := 0.0
var _focus := CameraAttributesPractical.new()
var _can_blur := RenderingServer.get_current_rendering_method() != "gl_compatibility"


func _ready() -> void:
	physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	_hand.frequency = 1.0
	_hand.fractal_octaves = 2
	attributes = _focus


func film(shot: IntroShot, share: float, delta: float) -> void:
	_clock += delta
	var pose := shot.pose(share)
	var hold := deg_to_rad(shot.shake) * (1.0 + rumble)
	var turn := Vector3(_noise(0.0), _noise(70.0), _noise(140.0) * 0.6) * hold
	global_transform = pose * Transform3D(Basis.from_euler(turn), Vector3.ZERO)
	var screen := get_viewport().get_visible_rect().size
	fov = shot.lens_at(share, screen.x / maxf(screen.y, 1.0))
	_set_focus(shot, share)


func _noise(row: float) -> float:
	return _hand.get_noise_2d(_clock * STEPS, row) + 0.35 * _hand.get_noise_2d(_clock * STEPS * 7.0, row + 35.0) * rumble


func _set_focus(shot: IntroShot, share: float) -> void:
	var is_blurred := shot.blur > MIN_BLUR and _can_blur
	_focus.dof_blur_far_enabled = is_blurred
	_focus.dof_blur_near_enabled = is_blurred
	if not is_blurred:
		return
	var away := shot.focus_distance(share)
	_focus.dof_blur_amount = 0.11 * shot.blur
	_focus.dof_blur_far_distance = away * (1.0 + SHARP)
	_focus.dof_blur_far_transition = away * 1.6
	_focus.dof_blur_near_distance = away * (1.0 - SHARP * 2.0)
	_focus.dof_blur_near_transition = away * 0.5
