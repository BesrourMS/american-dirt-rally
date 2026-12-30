# American Dirt Rally

Arcade rally game for Godot 4: old-school pickup trucks on the dirt roads of the American West and beyond.
**Current state: Phase 2: the US map with four regions, Colorado, Wyoming, Texas and California. Florida follows.**

## Launch

1. Install Godot 4.4 or newer (standard build, no .NET needed).
2. In the Project Manager choose **Import** and pick `project.godot`.
3. Press **F5**.

The first open imports the assets and takes a few seconds. `Import > Use Multiple Threads` is off on purpose: with it on, the
Godot 4.8 editor sometimes crashed during that first import.

## Controls

| Key | Action |
| --- | --- |
| W / Up | Accelerate |
| S / Down | Brake, then reverse |
| A D / Left Right | Steer |
| Space | Handbrake |
| E | 2WD / 4WD |
| Q | Differential lock on / off |
| R | Reset the truck on the road, or on the trail before the obstacle that stopped it. Costs 5 s in a timed stage |
| Backspace | Start or restart the stage |
| T | Change truck (in the stage menu and in free drive) |
| I | Engine on / off (accelerating also starts it) |
| Escape | Pause menu |
| Enter, arrow keys | Use the map and the menus; the mouse works too |

Keys are bound by position, so on AZERTY the letters are Z, S, Q and D to drive, and A for the differential lock.
Change any of them in Project Settings > Input Map.

## The map

The game opens on a map of the United States. Pick a pin to see its region: the landscape, the stage, whether you have completed it, and
your best time with each truck. A green pin means completed. Grey pins are regions whose stages are still to come.

- **Colorado: Lost Lode Pass**, 2.4 km, about two and a half minutes. Up a valley, along an old wagon road with two creek crossings, a
  bog, a rockslide and a steep climb, then past a silver mine and over the pass to a lake.
- **Wyoming: Sagehen Rim**, 2.8 km, about two and a half minutes, and the most open stage. Flat out over the jumps of a sagebrush plain,
  down an old wagon grade through red cliffs, across a creek, then up to a lake below granite peaks.
- **Texas: Quitasol Breaks**, 3.0 km, a little under three minutes. Straight white farm roads with square corners between cotton and
  sorghum, over the edge of the plain and down a canyon wall, up a red river with three fords, then a climb to the opposite rim.
- **California: Borrasca Wash**, 2.6 km, about two and a half minutes. Flat out over a dry lake at sunrise, along a ridge with a drop on
  both sides, up a sandy wash and through a narrow gorge to a palm spring, then up hairpins to a view over the lake.
- **Practice: Pine Hollow**, 3.3 km, about three minutes. One lap of a road, then an off-road trail and a fast run to the finish.

**What is real and what is not.** The state borders come from the US Census Bureau, and every pin lies where its landscape lies. The
landscapes are modelled on real ones:

- Lost Lode Pass on the San Juan Mountains: mining roads on narrow shelves, U-shaped valleys, volcanic rock stained red by iron, scree,
  spruce and golden aspens in late September, and bare tundra above the treeline. Read more:
  [Alpine Loop, Bureau of Land Management](https://www.blm.gov/visit/alpine-loop).
- Sagehen Rim on the foot of the Wind River Range in June: sagebrush with balsamroot, lupine and paintbrush, a valley of red Triassic rock
  under a salmon-coloured sandstone rim, wagon ruts, boulders left by glaciers, and a lake at the foot of the granite. Read more:
  [Red Canyon, GeoWyo](https://geowyo.com/red-canyon.html), [South Pass, National Park Service](https://www.nps.gov/places/000/south-pass.htm).

- Quitasol Breaks on the eastern edge of the Llano Estacado in the Panhandle, on a late afternoon in September: a treeless plain with
  roads of white caliche, grain elevators, oil pumps and irrigation machines, and below it canyon walls in four layers (pale caliche,
  tan sandstone, coloured shale, red clay with white gypsum) with hoodoos, juniper, mesquite, yucca and prickly pear, and a shallow
  river on sand and quicksand. Read more:
  [Caprock Canyons](https://tpwd.texas.gov/state-parks/caprock-canyons/nature) and
  [Palo Duro Canyon, Texas Parks and Wildlife](https://tpwd.texas.gov/state-parks/palo-duro-canyon/nature).
- Borrasca Wash on the Anza-Borrego Desert, on a March morning in a year with rain: a dry lake with the last masts of the radio
  telescope that once stood on Clark Dry Lake, gravel slopes with ocotillo, cholla, brittlebush, sand verbena and desert sunflower,
  clay badlands in tilted layers, dry washes with smoke trees, a spring with California fan palms, bare granite mountains, and the
  Salton Sea on the horizon. Read more:
  [Geological Gems, California State Parks](https://www.parks.ca.gov/pages/734/files/GeoGem%20Note%2054%20Anza%20Borrego%20Desert%20State%20Park.pdf),
  [Borrego Palm Canyon](https://www.parks.ca.gov/pages/638/files/bpc%20trail%20guide%20final%20pms%20336.pdf) and
  [Clark's Dry Lake](https://en.wikipedia.org/wiki/Field_Clark%27s_Dry_Lake).

The stages themselves are invented. They are not real roads, no real trails run like them, and their heights were drawn by hand, not taken
from survey data. Heights and distances are squeezed: the real mountains climb far more, and the real landscapes lie much further apart.

## Rally rules

- The clock starts at "GO!" and stops when the front bumper crosses the finish line.
- Checkpoints lie between flags: orange = next, green = passed, red = missed. **A missed one costs 10 s.**
- **A reset costs 5 s**, also after rolling over. It puts the truck back on the course, on the trail before the obstacle.
- Barriers close the wrong way at the fork. Whoever leaves the course is told so, and has to reset.
- At each checkpoint the display shows the difference to your best run with the same truck, penalties included.
- The best time of each truck is saved on this computer in `records.cfg`, in the project's user folder
  (*Project > Open User Data Folder* in the editor). Delete the file to start over.

**Free drive** has no clock, and every way is open. In Pine Hollow the road is a 2.4 km circuit; about 100 m after the start the trail
leaves on the left and meets the road again 420 m later.

Driving tips:

- Keep steering into a slide to hold it, let go to straighten up. The truck is loose in slow corners and steadier when fast.
- For hairpins, brake, turn in and pull the handbrake for about half a second, then accelerate out.

## Trucks

| | The Rancher | The Classic |
| --- | --- | --- |
| Look | Silver work truck: raked cab with an interior, wide flares, steel flatbed | Red late-1970s pickup, long hood |
| Drive | 2WD or 4WD, locks both axles | 2WD or 4WD, locks the rear axle |
| Character | Calmer: higher top speed, slower steering | Livelier: slides wide under power |

The game starts with the first truck in the `Trucks` list on the root of `Main.tscn`.

## Drivetrain

- **2WD:** only the rear wheels pull. Turns tightest and slides under power; the choice for fast dirt.
- **4WD:** all wheels pull. Climbs far steeper and pulls out of corners with little wheelspin, but pushes wide when you overdo it
  and has a slightly lower top speed.
- **Diff lock:** both wheels of an axle turn together. Without it, one wheel on slippery ground or in the air holds back the other.
  On firm ground the locked wheels fight each other, so the truck turns much wider: switch it off again.

None of this is a bonus on paper: `scripts/vehicles/drivetrain.gd` works out the speed and pull of every wheel. The `Drivetrain`
group in each truck's file sets what it has: 4WD, which axles lock, and how much its differentials resist (`Rear Diff Bias`).

## Terrain

**Lost Lode Pass:** the creek is shallow enough for any mode. The beaver bog needs 4WD, the rockslide 4WD and the diff lock at walking
pace, the climb 4WD, and the washout the diff lock. Off the road, scree and rock are slippery.

**Sagehen Rim:** the seven big crests on the gravel roads throw the truck 20 to 30 metres at full speed; keep it straight. The dry wash
needs 4WD or a run-up, the gumbo (wet clay) 4WD, and the gullies the diff lock or 4WD.

**Quitasol Breaks:** four crests on the farm roads throw the truck 25 to 35 metres. The quicksand and the deep sand need 4WD or about
30 km/h; whoever stops in them sinks. The fords are shallow. In the gypsum gullies the diff lock nearly doubles the speed. The last
straight runs along the canyon's edge, without a guard rail.

**Borrasca Wash:** the lake bed is smooth and a little slippery. The blow sand needs 4WD or about 30 km/h. In the whoops, find a speed at
which the truck floats. The clay hills need the diff lock: without it even 4WD digs in. The mud at the palm spring needs 4WD at any
speed.

**Pine Hollow:** gravel, a stretch of old asphalt, and grass beside it. On the trail, in this order:

| Obstacle | How to take it |
| --- | --- |
| Wet mud | Slippery but shallow. Any mode. |
| Water crossing | Shallow on the left. Deep water slows the truck hard and takes away grip. |
| Soft sand | 4WD, or enough speed. Slow in 2WD, the rear wheels dig in. |
| Deep mud | 4WD. In 2WD only flat out, from about 45 km/h (28 mph). |
| Twisted ground | Wheels lift off. At walking pace only the diff lock keeps the truck moving. |
| Rocks | The slower, the less speed each hit costs. 4WD and diff lock. |
| Fallen tree | Over it in 4WD, or through the narrow gap on the right. |
| Steep climb | 4WD, or a run-up in 2WD. |
| Steep descent | Brake before the edge. |

- **Soft ground remembers.** Wheels sink in, leave tracks, and dig themselves a hole when they spin. An old track rolls more easily than
  fresh mud. Puddles mark the weakest spots.
- **Stuck?** Switch on 4WD, then the diff lock. If that is not enough, rock the truck: back a little, then full throttle, and again. That
  wears the edge of the hole down. A hint on screen says what to try next.

## Where things are

| Path | What it is |
| --- | --- |
| `scenes/main/Main.tscn` | Entry point |
| `assets/regions/*.tres` | The regions on the map: name, landscape, longitude and latitude, stages |
| `assets/stages/*.tres` | What the map and the menus show about each stage |
| `scenes/ui/MapMenu.tscn`, `scripts/ui/us_map.gd` | The map screen, and the map itself |
| `assets/maps/` | State outlines and relief picture, with the licence of the outlines |
| `scenes/tracks/LostLodePass.tscn` | Colorado |
| `scenes/tracks/SagehenRim.tscn` | Wyoming |
| `scenes/tracks/QuitasolBreaks.tscn` | Texas |
| `scenes/tracks/BorrascaWash.tscn` | California |
| `scenes/props/` | Mine buildings, cabin, rockslide, ranch gate, snow fence, windpump, sheep wagon, grain elevator, oil pump, irrigation machine, cotton, hoodoos, trailer, water tank |
| `scripts/rally/stage_run.gd` | The rules: clock, checkpoints, penalties, finish |
| `scripts/rally/stage_route.gd` | The course: legs, checkpoints, closed ways |
| `scripts/rally/rally_director.gd` | Menu, countdown, run, results |
| `scripts/rally/stage_records.gd` | Best times on disk |
| `scenes/rally/` | Flags, arch and barriers |
| `scenes/ui/StageHUD.tscn`, `StageMenus.tscn` | Clock and splits; start, pause and results menus |
| `scenes/tracks/RallyStage01.tscn` | Pine Hollow; its `Scenery` node holds plants, farms, fences and signs |
| `scenes/vehicles/PickupTruck.tscn` | The Classic, and the base every other truck inherits from |
| `scenes/vehicles/Rancher.tscn` | The Rancher: its own body, wheels, weight, collision boxes |
| `scenes/vehicles/WheelDust.tscn` | Dust and flying dirt from one tyre |
| `scenes/ui/RacingHUD.tscn` | Speed, gear, revs, drive mode, advice and hints |
| `assets/vehicles/*.tres` | All handling numbers, one file per truck |
| `assets/ground/*.tres` | Every kind of ground: grip, softness, dust, sounds and paint |
| `scripts/terrain/track_section.gd` | A stretch of road or trail with its own ground, shape or obstacle |
| `scripts/terrain/stage_terrain.gd` | The land, and what a tyre finds at any point of it |
| `scripts/terrain/fine_ground.gd` | The trail's surface in 25 cm squares, with wheel tracks |
| `scripts/terrain/land_style.gd` | How hilly and rugged a stage is |
| `scripts/terrain/pond.gd`, `stream.gd` | Ponds and lakes; running water |
| `scripts/terrain/bluff.gd` | Long cliffs, canyon walls in steps, and buttes |
| `scripts/terrain/playa.gd`, `badlands.gd`, `dry_wash.gd` | Dry lakes, clay ridges and gullies, dry river beds |
| `scripts/terrain/surroundings.gd` | Land beyond the border, as far as the haze, for flat country |
| `scripts/gameplay/prop_line.gd` | Fences and power lines drawn as a line |
| `scripts/terrain/trail_obstacles.gd` | Rocks, the fallen tree and the signs |
| `scripts/vehicles/truck_wheel.gd` | One wheel: how it climbs over edges, sinks in and digs |
| `scripts/vehicles/truck_engine.gd` | Engine revs, starter and ignition |
| `scripts/vehicles/drivetrain.gd` | 2WD, 4WD, differentials and wheel speeds |
| `scripts/audio/stage_ambience.gd` | Breeze, insects, birds and running water; set per stage on its `Ambience` node |
| `scenes/vehicles/VehicleAudio.tscn` | All sounds of a truck: engine, tyres, chassis |
| `assets/audio/v6_truck.tres` | The V6: which loop plays at which revs |
| `default_bus_layout.tres` | Volume of engine, tyres, chassis, nature and interface |
| `tools/generate_sounds.py` | Source of every sound; not needed to play |
| `tools/generate_placeholder_assets.py`, `generate_colorado_assets.py`, `generate_wyoming_assets.py`, `generate_texas_assets.py`, `generate_california_assets.py` | Source of the models and textures; not needed to play |
| `tools/build_us_map.py` | Source of the map; not needed to play |

**Tune a truck:** open its file in `assets/vehicles` and edit it in the inspector. Hover a property for its description.

**Change the sound:** the **Audio** tab at the bottom of the editor has one fader each for Engine, Tyres, Chassis, Nature and Interface. Every truck
has its own `Engine Tone`, idle and redline in its file in `assets/vehicles`. To use real recordings, replace the WAV files in
`assets/audio/engine` with seamless loops recorded at the revs in their names, or make a new `EngineVoice` resource and give it
to the truck as its `Engine Voice`. All sounds are synthesised by `tools/generate_sounds.py`, so there is nothing to license. Add new
sounds through a `SoundSource` (`scripts/audio/sound_source.gd`) instead of a player of their own; the file explains why.

**Add a truck:** right-click `PickupTruck.tscn` and choose *New Inherited Scene*. Change the `Body` mesh, the four wheels, the two
collision boxes, `Mass`, `Center of Mass`, `Inertia` and `Specs`, then add the scene to the `Trucks` list on the root of `Main.tscn`.
Put each wheel at the height `wheel radius + suspension length - 0.129`, so the tyres just touch the ground (for a suspension
frequency of 1.55). Keep the centre of mass low: a truck tips over at `half the track width / centre of mass height`, which should
stay well above `front_grip`.

**Swap The Classic's body:** in `PickupTruck.tscn`, change the `Mesh` of the `Body` node to `truck_boxy.obj` or `truck_classic.obj`.
Paint, mud and lamps follow by themselves, because every body uses the same material slots in the same order (`TRUCK_SLOTS` in
the asset generator). The driving does not change either: the truck's `Inertia` is set by hand, not taken from the shapes.

**Add a stage:** make a scene with a `RallyStage` as its root; `LostLodePass.tscn` shows all the parts. `Road` is where the truck starts,
`Trail` is optional, and any further `TrackPath` is a side road. A `Stream` is a creek. The markers under `Landmarks` pull the land up or
down to them: that is how mountains are placed. A `Bluff` is a cliff: draw its upper edge, and
the land falls away on the right of the line. With more `Tiers` it goes down like stairs, and a line that closes anticlockwise is a
butte. `Playa` and `Badlands` nodes shape the land within an ellipse, a `DryWash` along a line. A `Surroundings` node adds land beyond the border, and a `PropLine` is a fence or a power line. Things under `Buildings` are set down on the land. `Land` on the root says how hilly and
rugged it is. Then make a `StageInfo` in `assets/stages`, give it to the stage's `Route`, and add it to a region. When its length or number of
checkpoints is wrong, the stage says so in the Output panel.

**Add a region:** make a `RallyRegion` in `assets/regions` and add it to the `Regions` list on the root of `Main.tscn`. Its pin follows from
its longitude and latitude.

**Reshape the track:** open the stage scene, select `Road` (press **F** to frame it), move its curve points, then select the
root node and press **Rebuild Stage**. Road width along the lap is the `Width` curve on the `Road` node. The same goes for `Trail`.

**Change the stage:** select `Route` in the stage scene. Each entry in `Legs` is a stretch of the road or the trail with its checkpoints, in
metres along that road or trail. `Closures` are the barriers. The penalties are at the top of `scripts/rally/stage_result.gd`. Best
times only count for the route they were driven on, so they start afresh when its length or number of checkpoints changes.

**Change an obstacle:** select `Trail` and open `Sections` in the inspector. Each entry says where it starts and ends (metres along the
trail), which ground it has, its shape (ruts, humps, tilt, rocks, log, whoops, ledges) and how high that is. Add an entry for a new one; its sign and
its advice on screen come from `Title` and `Advice`. Keep entries from overlapping, and mud and sand on the trail: the road has no
fine surface to sink into.

**Change a ground:** open its file in `assets/ground`. `Give` is how far a wheel sinks in by itself, `Depth` how deep it can dig, and
`Stickiness` how hard that holds it back. All tyre sounds of a ground are set there too.

**Change the scenery:** select `Scenery` in the stage scene. Each entry in `Plants` is one kind of plant with its
mesh, spacing, distance from the road and colours; add an entry for a new kind. `In Rows` makes it a crop. Then press **Rebuild Stage** on the root node.

**On a slow PC:** in Project Settings turn down `MSAA 3D` first, then `Anisotropic Filtering Level`. After that, lower the
sun's `Max Distance` for shadows, then raise the `Spacing` of the grass entries in `Plants` (higher means fewer).

**Change the mood:** the `WorldEnvironment` and `Sun` nodes in the stage scene hold all the lighting. Keep `Ambient Light > Color`
set: without a colour, Godot ignores the ambient `Energy` value.

**Renderer:** the game uses Compatibility, which runs on the widest range of PCs and is the only one that exports to the web.
It also runs in Forward+, but looks darker there until the lighting is adjusted. Contact shadows (SSAO) need Godot 4.6 or newer;
older versions simply run without them.
