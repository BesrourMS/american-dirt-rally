extends SceneTree
## Photographs every truck of the game in the garage, for the cards there: assets/pictures/trucks.
##
##     godot --path . -s tools/picture_trucks.gd
##
## Run it again after changing a truck's looks. It needs a window. A new truck also needs its
## picture entered in its specs, as `picture`.

const MAIN := "res://scenes/main/Main.tscn"
const WORKSHOP := "res://scenes/garage/Workshop.tscn"
const FOLDER := "res://assets/pictures/trucks/"
const SIZE := Vector2i(1280, 720)
const SMALL := Vector2i(384, 216)


func _initialize() -> void:
	_photograph()


func _photograph() -> void:
	await process_frame
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(FOLDER))
	var sheet := SubViewport.new()
	sheet.size = SIZE
	sheet.own_world_3d = true
	sheet.msaa_3d = Viewport.MSAA_4X
	sheet.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(sheet)
	var workshop: Workshop = (load(WORKSHOP) as PackedScene).instantiate()
	sheet.add_child(workshop)
	for scene: PackedScene in _trucks():
		workshop.show_truck(scene)
		workshop.look_from(&"front")
		workshop.zoom_by(1.16)
		workshop.hurry()
		for i in 12:
			await process_frame
		await RenderingServer.frame_post_draw
		var picture := sheet.get_texture().get_image()
		picture.convert(Image.FORMAT_RGB8)
		picture.resize(SMALL.x, SMALL.y, Image.INTERPOLATE_LANCZOS)
		var file := FOLDER + workshop.truck().specs.resource_path.get_file().get_basename() + ".webp"
		picture.save_webp(ProjectSettings.globalize_path(file), true, 0.9)
		print(file)
	quit()


func _trucks() -> Array:
	var state := (load(MAIN) as PackedScene).get_state()
	for i in state.get_node_property_count(0):
		if state.get_node_property_name(0, i) == &"trucks":
			return state.get_node_property_value(0, i)
	return []
