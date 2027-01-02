class_name TouchScreen
## Playing with the fingers: whether that is so, and helpers that give the menus room for them.
##
## To see the game on a PC as it is on a phone, start it with `-- --touch`. The mouse is a finger then.

## On a phone everything is drawn this much larger than on a monitor, which is farther away.
const PHONE_SCALE := 1.2
const TABLET_FROM := 4.2  ## Shorter side of the screen, inches. Tablets need no larger letters.
const BUTTON_HEIGHT := 50.0  ## Enough for a fingertip.
const MAX_FPS := 60  ## Many phones could draw 120 pictures a second, and would be hot and empty soon.

static var is_used := OS.has_feature("mobile") or OS.has_feature("web_android") or OS.has_feature("web_ios") \
		or "--touch" in OS.get_cmdline_user_args()


## Call it before the menus are ready.
static func fit(window: Window) -> void:
	if not is_used:
		return
	if OS.has_feature("mobile"):
		Engine.max_fps = MAX_FPS
	else:
		Input.emulate_touch_from_mouse = true
	window.content_scale_factor = PHONE_SCALE if _is_phone() else 1.0


static func _is_phone() -> bool:
	if not OS.has_feature("mobile"):
		return true
	var pixels := DisplayServer.screen_get_size()
	return minf(pixels.x, pixels.y) / maxf(DisplayServer.screen_get_dpi(), 1.0) < TABLET_FROM


## How much the camera hole at the side of a phone takes away. The same on both sides, because the
## phone can be turned round at any time.
static func side_margin(window: Window) -> float:
	if not OS.has_feature("mobile"):
		return 0.0
	var free := DisplayServer.get_display_safe_area()
	var lost := maxi(free.position.x, DisplayServer.screen_get_size().x - free.end.x)
	return clampf(lost / maxf(window.get_final_transform().get_scale().x, 0.01), 0.0, 120.0)


## Moves the edges of a part of the screen out of the way of the camera hole.
static func keep_clear(part: Control, left := true, right := true) -> void:
	var margin := side_margin(part.get_window())
	if left:
		part.offset_left += margin
	if right:
		part.offset_right -= margin


## The same for a panel that hangs on the right edge: it moves as a whole.
static func move_in_from_right(panel: Control) -> void:
	var margin := side_margin(panel.get_window())
	panel.offset_left -= margin
	panel.offset_right -= margin


static func grow_buttons(panel: Control, height := BUTTON_HEIGHT) -> void:
	for button: Button in panel.find_children("*", "Button", true, false):
		button.custom_minimum_size.y = maxf(button.custom_minimum_size.y, height)


## Puts buttons that stood below each other side by side, where the first one was.
static func put_side_by_side(buttons: Array[Button]) -> void:
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation", 6)
	var place := buttons[0].get_index()
	buttons[0].get_parent().add_child(line)
	line.get_parent().move_child(line, place)
	for button in buttons:
		button.reparent(line, false)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL


## For a phone there is no need to quit: one leaves the game like every other app.
static func hide_quit(button: Button) -> void:
	button.visible = not OS.has_feature("mobile")
