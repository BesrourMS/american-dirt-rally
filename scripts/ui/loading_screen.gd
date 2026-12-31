class_name LoadingScreen
extends CanvasLayer
## Covers the picture while a stage is being built.

@export var pictures: StagePictures

var stage: RallyStage  ## Whose progress the bar shows. Null before it exists.

@onready var _bar: ProgressBar = %Bar


func _ready() -> void:
	close()


func open(info: StageInfo) -> void:
	%Title.text = info.title
	%Summary.text = info.summary()
	%Description.text = info.description
	%Picture.texture = pictures.of(info)
	stage = null
	_bar.value = 0.0
	Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
	show()
	set_process(true)


func close() -> void:
	stage = null
	hide()
	set_process(false)


func _process(_delta: float) -> void:
	if stage:
		_bar.value = lerpf(_bar.value, stage.progress, 0.35)
