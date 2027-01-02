extends SceneTree
## Writes down what the trucks of the intro do, seen from the camera, for the program that makes its sound:
##
##     godot --headless --path . --fixed-fps 60 -s tools/film_log.gd
##     python3 tools/film_sound/make_film_sound.py
##
## Run both after changing a shot, a camera or a drive. They go to tools/film_sound/log.

const FOLDER := "res://tools/film_sound/log/"
const RATE := 120.0  ## Lines per second of the film.
const MARGIN := 2.2  ## Seconds before and after every shot, for sounds that reach across the cut.
const HEARD_AT := 0.6  ## Metres above the ground.
const WHEEL: Array[int] = [TruckTake.DROP, TruckTake.TREAD, TruckTake.ROLL, TruckTake.SCRUB, TruckTake.WHEELSPIN, TruckTake.SINK,
		TruckTake.WATER, TruckTake.ON_GROUND, TruckTake.DUST, TruckTake.CLODS, TruckTake.SPLASH, TruckTake.GROUND]


func _init() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(FOLDER))
	_write.call_deferred()


func _write() -> void:
	await process_frame
	var intro: Intro = (load("res://scenes/intro/Intro.tscn") as PackedScene).instantiate()
	root.add_child(intro)
	var shots: Array[Dictionary] = []
	var start := 0.0
	for n in intro.shots.size():
		var shot := intro.shots[n]
		for k in shot.takes.size():
			_write_truck(shot, shot.takes[k], start, FOLDER + "%02d_%d.csv" % [n, k])
			var grounds := shot.takes[k].grounds.map(func(ground: Ground) -> String: return ground.resource_path.get_file().get_basename())
			shots.append({"shot": n, "truck": k, "start": start, "seconds": shot.seconds, "pace": shot.pace, "grounds": grounds})
		start += shot.seconds
	FileAccess.open(FOLDER + "shots.json", FileAccess.WRITE).store_string(JSON.stringify(shots, "\t"))
	await _write_barn(intro)
	print("Written to ", FOLDER)
	quit()


func _write_truck(shot: IntroShot, take: TruckTake, start: float, path: String) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	for i in int((shot.seconds + MARGIN * 2.0) * RATE):
		var t := i / RATE - MARGIN
		var eye := shot.pose(clampf(t / shot.seconds, 0.0, 1.0))
		var moment := shot.take_from + t * shot.pace
		var frame := clampi(int(moment * TruckTake.RATE), 0, take.count() - 1)
		var spot := take.place_beyond(moment) + Vector3.UP * HEARD_AT
		var seen := (spot - eye.origin) * eye.basis
		var facing := (-take.place(moment).basis.z).dot((eye.origin - spot).normalized())
		var first := frame * TruckTake.FRAME
		var line: Array[float] = [start + t, seen.x, seen.y, seen.z, take.speed_at(frame).length(), take.frames[first + TruckTake.RPM],
				take.frames[first + TruckTake.EFFORT], take.frames[first + TruckTake.BRAKE], facing]
		for wheel in TruckTake.WHEELS:
			for what in WHEEL:
				line.append(take.of_wheel(frame, wheel, what))
		file.store_line(",".join(line.map(func(value: float) -> String: return "%.4f" % value)))


## The engine in the barn is not a recorded drive: the cues start it and press its pedal while the film runs.
func _write_barn(intro: Intro) -> void:
	while intro._shot < 0:
		await process_frame
	var file := FileAccess.open(FOLDER + "barn.csv", FileAccess.WRITE)
	while not intro._is_over:
		var star := intro._set.star
		if star:
			file.store_line("%.4f,%.2f,%.4f" % [intro._time, star.truck.engine.rpm, star.pedal])
		await process_frame
