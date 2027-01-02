class_name SoundMenu
extends CanvasLayer
## The volume sliders. They open over the map or the pause menu, work at once, and are saved as
## soon as the player lets go. Each one plays a sample of what it changes, because behind the
## pause menu the truck and the birds are silent.

signal closed

const SAVE_AFTER := 0.5  ## Seconds without a change before the settings are written to disk.
const SAMPLE_GAP := 0.28  ## Shortest time between two samples while a slider is dragged.
const LIT := UiColours.ACCENT_LETTERS

## One short sample per group, in the order of SoundSettings.BUSES. Music needs none: it plays.
@export var samples: Array[AudioStream]

var settings: SoundSettings

var _players := {}  ## Group -> the player that sounds its samples.
var _since_change := INF
var _since_sample := INF
var _is_filling := false

@onready var _groups: Control = %Groups
@onready var _done: Button = %DoneButton


func _ready() -> void:
	hide()
	set_process(false)
	_done.pressed.connect(close)
	(%ResetButton as Button).pressed.connect(_on_reset_pressed)
	for group: String in SoundSettings.BUSES:
		var slider := _slider_of(group)
		slider.value_changed.connect(_on_slider_moved.bind(group))
		slider.focus_entered.connect(_name_of(group).add_theme_color_override.bind("font_color", LIT))
		slider.focus_exited.connect(_name_of(group).remove_theme_color_override.bind("font_color"))
		slider.mouse_entered.connect(slider.grab_focus)
		if TouchScreen.is_used:
			slider.custom_minimum_size.y = 46.0
	if TouchScreen.is_used:
		TouchScreen.grow_buttons(%Panel)
	for i in samples.size():
		if samples[i]:
			_add_player(SoundSettings.BUSES.keys()[i])


func open(sound_settings: SoundSettings) -> void:
	settings = sound_settings
	_fill()
	show()
	set_process(true)
	PanelMotion.enter(%Panel)
	_slider_of("master").grab_focus()


func close() -> void:
	settings.save()
	hide()
	set_process(false)
	closed.emit()


func _unhandled_input(event: InputEvent) -> void:
	if visible and event.is_action_pressed("pause"):
		get_viewport().set_input_as_handled()  # Or the game would take it for its own pause key.
		close()


func _process(delta: float) -> void:
	_since_sample += delta
	_since_change += delta
	if _since_change > SAVE_AFTER:
		_since_change = -INF
		settings.save()


func _on_slider_moved(share: float, group: String) -> void:
	_show_value(group, share)
	if _is_filling:
		return
	settings.set_volume(group, share)
	_since_change = 0.0
	if _players.has(group) and _since_sample > SAMPLE_GAP:
		_since_sample = 0.0
		(_players[group] as AudioStreamPlaybackPolyphonic).play_stream(samples[SoundSettings.BUSES.keys().find(group)])


func _on_reset_pressed() -> void:
	settings.reset()
	settings.save()
	_fill()


func _fill() -> void:
	_is_filling = true
	for group: String in SoundSettings.BUSES:
		_slider_of(group).value = settings.volume(group)
		_show_value(group, settings.volume(group))
	_is_filling = false


func _show_value(group: String, share: float) -> void:
	(_groups.get_node(group + "_value") as Label).text = "%d %%" % roundi(share * 100.0) if share > 0.0 else "OFF"


func _slider_of(group: String) -> HSlider:
	return _groups.get_node(group)


func _name_of(group: String) -> Label:
	return _groups.get_node(group + "_name")


func _add_player(group: String) -> void:
	var mixer := AudioStreamPolyphonic.new()
	mixer.polyphony = 4
	var player := AudioStreamPlayer.new()
	player.stream = mixer
	player.bus = SoundSettings.BUSES[group]
	add_child(player)
	player.play()
	_players[group] = player.get_stream_playback()
