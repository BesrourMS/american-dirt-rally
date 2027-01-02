extends RefCounted
## What is driven for the intro, for tools/make_film_sets.gd.
##
## set: the stage, what is left out of it (the first letters of a node's name), and the drives. A drive = `seconds` of film after a
## `run_up`, and its cast. Every truck starts at `at` metres of a road (`back` = the other way round)
## with a `speed`, and with tyres of less `grip` its wheels spin more; or it stands at a `spot` (x, z and the way it faces, in degrees). Its script gives
## orders to its RoadPilot: [second, {what: value}], where second 0 is the start of the run-up. In
## another light, of a `sun` in that direction, the distant land is `relit` with another material.

const HELD := PickupTruck.Pedals.HELD
const DRIVER := PickupTruck.Pedals.DRIVER
const STOPPING := PickupTruck.Pedals.STOPPING

const SETS := {
	"Colorado": {
		"stage": "res://scenes/tracks/LostLodePass.tscn", "sun": Vector3(0.88, 0.17, -0.44), "land_shadows": true,
		"relit": {"res://assets/materials/distance/colorado_land.tres": "res://assets/materials/distance/dawn_land.tres"},
		"drives": {
			"valley": {"seconds": 9.0, "run_up": 1.5, "cast": [
				{"truck": "rancher", "at": 395.0, "back": true, "speed": 21.0, "side": 0.4, "script": [[0.0, {"speed": 22.0}]]},
				{"truck": "classic", "at": 364.0, "back": true, "speed": 21.0, "side": -0.5, "script": [[0.0, {"speed": 22.5}]]},
			]},
			"launch": {"seconds": 4.0, "run_up": 1.0, "cast": [
				{"truck": "rancher", "road": "ShelfRoad", "at": 560.0, "mud": 0.25, "dust": 0.5, "grip": 0.72, "script": [[0.2, {"least_throttle": 0.9}], [1.3, {"pedals": DRIVER, "least_throttle": 1.0, "speed": 40.0}]]},
			]},
			"duel": {"seconds": 6.0, "run_up": 1.5, "cast": [
				{"truck": "rancher", "at": 250.0, "speed": 24.0, "side": 1.3, "mud": 0.3, "script": [[0.0, {"speed": 25.0}]]},
				{"truck": "classic", "at": 241.0, "speed": 24.0, "side": -1.5, "mud": 0.3, "script": [[0.0, {"speed": 25.6}]]},
			]},
			"hairpin": {"seconds": 5.0, "run_up": 1.0, "cast": [
				{"truck": "rancher", "road": "ShelfRoad", "at": 400.0, "speed": 15.0, "side": -1.0, "mud": 0.4, "grip": 0.8, "script": [
					[0.0, {"speed": 16.5}], [2.7, {"is_locking": true, "slide": -1.1}], [3.0, {"is_locking": false, "least_throttle": 0.9, "slide": -0.95}],
					[4.8, {"slide": -0.2, "speed": 26.0}], [5.2, {"slide": 0.0}]]},
			]},
			"plume": {"seconds": 5.0, "run_up": 2.0, "cast": [
				{"truck": "rancher", "at": 420.0, "speed": 28.0, "script": [[0.0, {"speed": 30.0}]]},
				{"truck": "classic", "at": 392.0, "speed": 28.0, "side": 0.8, "script": [[0.0, {"speed": 30.5}]]},
			]},
		},
	},
	"Wyoming": {
		"stage": "res://scenes/tracks/SagehenRim.tscn",
		"drives": {
			"ranch": {"seconds": 5.0, "run_up": 1.5, "cast": [
				{"truck": "roustabout", "road": "RanchRoad", "at": 1235.0, "back": true, "speed": 22.0, "mud": 0.2, "script": [[0.0, {"speed": 24.0}]]},
			]},
		},
	},
	"Texas": {
		"stage": "res://scenes/tracks/QuitasolBreaks.tscn",
		"drives": {
			"canyon": {"seconds": 5.0, "run_up": 1.5, "cast": [
				{"truck": "classic", "at": 905.0, "speed": 27.0, "mud": 0.2, "script": [[0.0, {"speed": 29.0}]]},
			]},
		},
	},
	"Florida": {
		"stage": "res://scenes/tracks/LimpkinStrand.tscn",
		"drives": {
			"cypress": {"seconds": 4.5, "run_up": 1.0, "cast": [
				{"truck": "homesteader", "road": "Trail", "at": 222.0, "speed": 10.0, "mud": 0.35, "script": [[0.0, {"speed": 12.0, "least_throttle": 1.0}]]},
			]},
		},
	},
	"California": {
		"stage": "res://scenes/tracks/BorrascaWash.tscn", "sun": Vector3(0.88, 0.085, 0.47), "land_shadows": true,
		"without": ["stake"],
		"relit": {"res://assets/materials/distance/california_land.tres": "res://assets/materials/distance/sunset_land.tres"},
		"drives": {
			"jump": {"seconds": 4.0, "run_up": 1.5, "cast": [
				{"truck": "jackrabbit", "at": 632.0, "speed": 30.0, "mud": 0.15, "script": [[0.0, {"speed": 31.0}]]},
			]},
			"lake": {"seconds": 6.0, "run_up": 1.5, "cast": [
				{"truck": "rancher", "at": 1030.0, "back": true, "speed": 25.0, "mud": 0.45, "dust": 2.4, "script": [
					[0.0, {"speed": 26.0}], [3.5, {"speed": 0.0, "is_locking": true, "slide": 0.8}]]},
			]},
			"lineup": {"seconds": 0.1, "run_up": 0.5, "cast": [
				{"truck": "classic", "spot": [-334.8, -184.4, 54.0], "mud": 0.3},
				{"truck": "jackrabbit", "spot": [-329.2, -195.0, 70.0], "mud": 0.3},
				{"truck": "roustabout", "spot": [-334.1, -177.2, 50.0], "mud": 0.3},
				{"truck": "homesteader", "spot": [-322.9, -198.4, 75.0], "mud": 0.3},
			]},
		},
	},
}
