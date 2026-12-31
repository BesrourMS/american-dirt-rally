class_name StagePictures
extends Resource
## A photograph of every stage, taken in the game itself. The loading screen and the map show them.

## The id of a stage -> its picture.
@export var pictures: Dictionary[String, Texture2D] = {}


## Null for a stage that has none.
func of(info: StageInfo) -> Texture2D:
	return pictures.get(info.id) if info else null
