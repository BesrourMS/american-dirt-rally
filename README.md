# American Dirt Rally

Arcade rally game for Godot 4: old-school pickup trucks on the dirt roads of the American West and beyond.
**Current state: five regions on the US map, opened one after the other by timed special challenges, five trucks in a garage, a map of every stage, an opening film, music and volume settings. Version 0.14 adds Android phones and tablets: driving with the fingers, larger menus, and lighter graphics there. Stages, physics, times and the picture on a PC are the same as in 0.13.1.**

## Launch

1. Install Godot 4.8 (standard build, no .NET needed) on a PC with a graphics card that runs Vulkan or Direct3D 12.
2. In the Project Manager choose **Import** and pick `project.godot`.
3. Press **F5**.

The opening film lasts 47 seconds. **Skip intro** in the corner, or any key, click, touch or gamepad button, goes straight to the map. It is shown
once each time the game is started.

The first open imports the assets, which takes a minute or two; later it is quick. `Import > Use Multiple Threads` is off on purpose: with it on, the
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
| M | Large map of the stage. The clock waits while it is open |
| N | Small map: follows the truck, whole stage, off |
| R | Reset the truck on the road, or on the trail before the obstacle that stopped it. Costs 5 s in a timed stage |
| Backspace | Start or restart the stage |
| T | Next truck (in the stage menu and in free drive); the garage shows them all |
| I | Engine on / off (accelerating also starts it) |
| Escape | Pause menu |
| Enter, arrow keys | Use the map and the menus; the mouse works too |

On the large map and in the garage, W A S D and Q E move, turn and zoom, like dragging and the mouse wheel or two fingers.

Keys are bound by position, so on AZERTY the letters are Z, S, Q and D to drive, and A for the differential lock.
Change any of them in Project Settings > Input Map.

## Play it in a browser

*Project > Export > Web* is set up. It needs the export templates of Godot 4.8 (*Editor > Manage Export Templates*). Put the exported files on a web
server; opening `index.html` from the disk does not work. It is exported without threads, so any ordinary web host will do.

- The film waits for **Click or touch to start**, because browsers allow no sound before that.
- The browser plays music and the film by itself. The sounds while driving change all the time, so the game mixes them, between two pictures: when a picture takes longer than
  about 50 ms, they may crackle. If that happens on your players' computers, raise `Audio > Driver > Output Latency.web` in the project settings.
  Leave `Audio > General > Default Playback Type.web` at *Stream*: with *Sample* the engine no longer follows the throttle.
- Browsers use the simpler Compatibility renderer: no reflections on the water from the picture itself, no volumetric haze and no depth of field.
  The film has its own light for it.
- The download is about 400 MB, 275 MB if the server compresses it. Nearly all of it is the textures and the land of the stages; the film is 45 MB.
- For phones, tick *VRAM Texture Compression > For Mobile* in the export. Without it a phone has to unpack every texture, which takes several times
  the memory. The download grows by about half.

## Play it on an Android phone

Copy the APK to the phone, open it there, and allow the installation from this source. It needs a 64-bit phone with Android 7 or newer; 4 GB of memory and
Vulkan 1.1 are recommended, which most phones since 2019 have. The first start takes longest: the phone prepares all materials once.

| Finger | Does |
|---|---|
| Arrows, left | Steer. The farther from the middle, the sharper; slide from one side to the other without letting go |
| GAS, BRAKE | Drive, brake and reverse; the thumb may slide from one to the other |
| HANDBRAKE | As long as it is held |
| 4WD, LOCK | Four-wheel drive and differential lock; orange when on. Trucks without them have no such switch |
| RESET | Back onto the course, for 5 seconds |
| The small map | Opens the large one |
| Two fingers on the map or in the garage | Zoom |
| The phone's back button | One step back; while driving, the pause |

The race pauses by itself when somebody calls. If the picture stutters, the game lowers its graphics after a few seconds; **Graphics** in the menu sets them by hand.

**To build the APK:** install the export templates (*Editor > Manage Export Templates*) and the Android SDK, as Godot's manual says under *Exporting for Android*, then
*Project > Export > Android*. Two things are worth knowing:

- An update installs over the old version only if it is signed with the same key. The one of the APK that came with this project is `tools/android/debug.keystore`
  (user `androiddebugkey`, password `android`): enter it in *Editor Settings > Export > Android*. It is for trying out only. For a shop make a key of your own, keep it
  safe, and decide on the *Unique Name* in the export first, now `com.americandirtrally.game`: it can never be changed once the game is published.
- *Shader Baker* prepares the materials on the PC, so that the phone need not. It takes up to 10 GB of memory; switch it off if the export is broken off.

To see the phone's menus and controls on a PC, start the game with `-- --touch`. The mouse is the finger then.

## The map

After the intro the game opens on a map of the United States. Pick a pin to see its region: the landscape, the stage, its special
challenge, and the time limit and your best time for the truck you have. If another truck was faster, it is named below. Orange = open, green = challenge won, grey with a padlock = locked.

At first only Colorado and the practice stage are open. The regions open in this order: Colorado, Wyoming, Texas, California, Florida.

- **Colorado: Lost Lode Pass**, 2.4 km, about two and a half minutes. Up a valley, along an old wagon road with two creek crossings, a
  bog, a rockslide and a steep climb, then past a silver mine and over the pass to a lake.
- **Wyoming: Sagehen Rim**, 2.8 km, about two and a half minutes, and the most open stage. Flat out over the jumps of a sagebrush plain,
  down an old wagon grade through red cliffs, across a creek, then up to a lake below granite peaks.
- **Texas: Quitasol Breaks**, 3.0 km, a little under three minutes. Straight white farm roads with square corners between cotton and
  sorghum, over the edge of the plain and down a canyon wall, up a red river with three fords, then a climb to the opposite rim.
- **California: Borrasca Wash**, 2.6 km, about two and a half minutes. Flat out over a dry lake at sunrise, along a ridge with a drop on
  both sides, up a sandy wash and through a narrow gorge to a palm spring, then up hairpins to a view over the lake.
- **Florida: Limpkin Strand**, 2.7 km, about two and a half minutes. A white road beside a canal, straight towards a thunderstorm, over a
  plank bridge and through a pine island, then into the swamp: flooded prairie, a cypress strand in water up to the hubs, the ties of an
  old logging railway, black muck, an alligator's pond, and home on the bed of the railway.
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
- Limpkin Strand on Big Cypress, west of Miami, on a summer afternoon in the wet season: land where a hand's breadth of height decides what
  grows. Cypress strands and domes in the hollows, dwarf cypress and sawgrass on flooded marl, slash pine and saw palmetto on limestone,
  hammocks of gumbo-limbo and cabbage palms, limestone roads beside a canal, solution holes, the traces of the cypress loggers, a hunting
  camp on stilts, a swamp buggy, and the storm that builds up in the afternoon. Read more:
  [Ecology of Big Cypress, USGS](https://www.usgs.gov/geology-and-ecology-of-national-parks/ecology-big-cypress-national-preserve),
  [Fire Ecology, National Park Service](https://www.nps.gov/bicy/fire-ecology.htm) and
  [Turner River Road](https://www.nps.gov/thingstodo/turner-river-wagonwheel-birdon-scenic-drive.htm). In the real preserve, racing and
  mudding are [not allowed](https://www.nps.gov/bicy/planyourvisit/designated-trail-implementation.htm).

The stages themselves are invented. They are not real roads, no real trails run like them, and their heights were drawn by hand, not taken
from survey data. Heights and distances are squeezed: the real mountains climb far more, and the real landscapes lie much further apart.

## The map of a stage

- **Small map**, bottom left while you drive. It turns with the truck, so what lies ahead is at the top. The route is orange where you still
  have to go, dashed where it leaves the road, and pale where you have been. The next checkpoint pulses; when it is outside the picture, an
  arrow at the edge points to it. The strip below is the whole route pulled straight: checkpoints, trail and finish.
- **Large map**, with M, or *Stage map* in the menus. The whole route on a map with relief, contour lines, water and woods, and a list of
  everything on the way: start, checkpoints, every named stretch of the trail with the advice for it, and the finish. Drag it or turn the wheel, or pick
  an entry to go there. *Truck* follows the truck, *Whole* shows everything again.
- Checkpoints: white ring = to come, white = next, green = passed, red = missed.

The clock waits while the large map is open. N changes the small one, and the choice is kept in `map.cfg` in the user folder.

## Special challenges

Every region has a special challenge: drive its stage before the time runs out. **Each truck has a time limit of its own.** Winning with
any truck opens the next region.

- Pick **Special challenge** in the stage menu. Its card shows the limit of the truck you are in; *Garage* or T changes the truck.
- The limit starts to run at "GO!" and is shown at the top right. It turns amber for the last 30 seconds and red for the last 10,
  which are also counted aloud. Pausing stops it.
- Penalties come out of the time that is left: a reset costs 5 s, a missed checkpoint 10 s.
- At zero the challenge is lost: the truck is stopped, and nothing is saved. The finish counts only with time left.
- Backspace, *Restart challenge* and *Try again* start it again from the line with the whole limit. The truck cannot be changed during
  a run.
- *Start stage* is the same stage, but the clock does not stop you at the limit. What wins is the time: finish within your truck's limit, penalties
  included, and the challenge is won all the same. If you are slower, the results say by how much, and the run counts for the best times only.

A won challenge is saved at once in `progress.cfg` in the project's user folder, and losing it later takes nothing away. When the game starts, it also
looks at the best times in `records.cfg`: a time within the limit counts as a win. To start over, delete both files.

### Setting the time limits

Open `assets/challenges/<region>.tres` in the Godot editor. Under **Limits** there is one entry per truck: open it and change
**Seconds**. The menus, the map and the display follow by themselves. In a text editor it is the line `seconds = 185.0` below the
truck's name.

| Challenge | Rancher | Classic | Homesteader | Roustabout | Jackrabbit | A test driver needed |
| --- | --- | --- | --- | --- | --- | --- |
| `colorado.tres` | 185 s | 180 s | 190 s | 185 s | 180 s | 134 to 146 s |
| `wyoming.tres` | 190 s | 180 s | 195 s | 190 s | 180 s | 136 to 157 s |
| `texas.tres` | 215 s | 210 s | 220 s | 215 s | 205 s | 161 to 182 s |
| `california.tres` | 205 s | 200 s | 210 s | 205 s | 200 s | 156 to 176 s |
| `florida.tres` | 200 s | 190 s | 205 s | 200 s | 200 s | 155 to 170 s |

The test driver is a script that presses the driving keys, with every truck once flat out and once carefully, without a single mistake. People make some, so
the limits leave room for them. Lower the seconds to make a challenge harder.

- **New truck:** add an entry to `Limits` in every challenge, with the truck's file from `assets/vehicles`. Without one, the button is
  off for that truck, and the Output panel says which limit is missing.
- **Other stage or no challenge:** `Stage` in the same file says which stage is driven; a region whose `Challenge` is empty does not hold
  up the next one.
- **To try stages out:** switch on `All Regions Open` on the root of `Main.tscn`. Exported release builds ignore it.

## Rally rules

- The clock starts at "GO!" and stops when the front bumper crosses the finish line.
- Checkpoints lie between flags: orange = next, green = passed, red = missed. **A missed one costs 10 s.**
- **A reset costs 5 s**, also after rolling over. It puts the truck back on the course, on the trail before the obstacle.
- Barriers close the wrong way at the fork. Whoever leaves the course is told so, and has to reset.
- At each checkpoint the display shows the difference to your best run with the same truck, penalties included.
- The best time of each truck is saved on this computer in `records.cfg`, in the project's user folder
  (*Project > Open User Data Folder* in the editor).

**Free drive** has no clock, and every way is open. In Pine Hollow the road is a 2.4 km circuit; about 100 m after the start the trail
leaves on the left and meets the road again 420 m later.

Driving tips:

- Keep steering into a slide to hold it, let go to straighten up. The truck is loose in slow corners and steadier when fast.
- For hairpins, brake, turn in and pull the handbrake for about half a second, then accelerate out.

## Sound

**Sound** on the map and in the pause menu opens the volume sliders: master, engine, vehicle (tyres, gears, handbrake, knocks),
environment (wind, animals, water, thunder) and music. They work at once, play a sample of what they change, and are saved in
`settings.cfg` in the user folder. Music plays in the opening film and the menus, not while driving, so that the engine can be heard.

## Graphics

**Graphics** on the map and in the pause menu says how much the graphics card has to do. *Auto* starts high and goes down a level by itself
when the picture stutters for five seconds; the button shows it. *High*, *Medium* and *Low* stay where you put them. The choice is saved in
`picture.cfg` in the user folder.

| | High | Medium | Low |
| --- | --- | --- | --- |
| 3D picture | full size, 4 x smoothing | 85 %, sharpened, 2 x | 67 %, sharpened, none |
| Light shafts in the haze, bounced light | yes | no | no |
| Reflections of the surroundings, contact shadows | yes | yes | no |
| Shadows | as the stage says | a little nearer | half as far, half as fine |

## The garage and the trucks

**Garage** on the map and in the stage menu opens the barn. The arrow keys or a click put a truck on the turntable, Enter or a second click takes it.
Turn it, come nearer, or use the buttons for the front, side, rear, wheels, cab and bed. The panel compares it with the truck you have: white marks
on the bars. The choice is kept in `garage.cfg` in the user folder, and every stage starts with that truck. All trucks are there from the beginning.

| | The Rancher | The Classic | The Homesteader | The Roustabout | The Jackrabbit |
| --- | --- | --- | --- | --- | --- |
| Look | Silver work truck, steel flatbed | Red late-1970s pickup, long hood | Green and cream short pickup of the early 1950s, running boards, sun visor, stake sides | Blue crew cab with twin rear wheels, stacks, brush guard | Orange desert racer, wide fenders, light bar, spare wheels in the bed |
| Engine | V6, 223 hp | V6, 240 hp | Straight six, 145 hp | Big V8, 298 hp | Small V8, 315 hp |
| Top speed | 90 mph | 84 mph | 73 mph | 82 mph | 99 mph |
| 0 to 60 mph | 5.6 s | 5.3 s | 6.7 s | 6.1 s | 4.2 s |
| Weight | 1650 kg | 1700 kg | 1350 kg | 2600 kg | 1650 kg |
| Drive | 4x4, both axles lock | 4x4, rear lock | 4x4, rear lock | 4x4, rear lock | Rear wheels only, rear lock |
| Character | Goes nearly everywhere; loose at the tail | Livelier, no bad habits | Turns on a dime, runs out of breath | Climbs like a tractor, slow to turn in | Long soft springs, fastest; needs momentum in mud |

Power, 0 to 60, cornering, turning circle and the steepest climb are measured, not made up: `tools/measure_trucks.gd` drives every truck over a test
ground and writes the numbers into its file. *Handling* and *Off-road* are worked out from them in `scripts/vehicles/vehicle_specs.gd`.

## Drivetrain

- **2WD:** only the rear wheels pull. Turns tightest and slides under power; the choice for fast dirt.
- **4WD:** all wheels pull (not on The Jackrabbit, which has no front drive). Climbs far steeper and pulls out of corners with little wheelspin, but pushes wide when you overdo it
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

**Limpkin Strand:** water brakes harder the deeper it is and the faster the truck goes. The two floods across the first straight are taken at
full speed, but the cypress strand holds the truck to about 30 km/h in 4WD and 20 km/h in 2WD. The buggy ruts and the black muck need
4WD. The solution holes, which the water hides, go much faster with the diff lock. The first bridge comes right after a square corner:
whoever misses it lands in the canal, and only a reset helps.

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
| `scenes/tracks/LimpkinStrand.tscn` | Florida |
| `scenes/garage/Garage.tscn`, `scripts/garage/garage.gd` | The garage: cards, panel, buttons |
| `scenes/garage/Workshop.tscn`, `scripts/garage/workshop.gd` | The barn with the turntable, its light and its camera |
| `scripts/garage/truck_choice.gd` | Which truck the player has; on disk |
| `scripts/ui/stage_map.gd` | Draws the map of a stage, small and large |
| `scenes/ui/MiniMap.tscn`, `MapScreen.tscn`, `scripts/ui/route_strip.gd` | The small map, the large one with its list, and the strip |
| `assets/maps/stages/` | The land of every stage from above |
| `scenes/props/` | Mine buildings, cabin, rockslide, ranch gate, snow fence, windpump, sheep wagon, grain elevator, oil pump, irrigation machine, cotton, hoodoos, trailer, water tank, stilt camp, swamp buggy, boiler, alligator |
| `scripts/rally/stage_run.gd` | The rules: clock, checkpoints, penalties, finish |
| `scripts/rally/stage_route.gd` | The course: legs, checkpoints, closed ways |
| `scripts/rally/rally_director.gd` | Menu, countdown, run, results |
| `scripts/rally/stage_records.gd` | Best times on disk |
| `assets/challenges/*.tres` | The special challenge of each region, with the time limit of each truck |
| `scripts/rally/region_progress.gd` | Which challenges are won, which regions are open; on disk |
| `export_presets.cfg` | How the game is exported for browsers |
| `scenes/intro/Intro.tscn` | The opening film: its list of shots, with trucks, cameras, words and sounds |
| `scenes/intro/Colorado.tscn`, `Barn.tscn`, `Wyoming.tscn` ... | The places where it is filmed, and their light. The land in them comes from `assets/intro/sets` |
| `scripts/intro/intro.gd`, `intro_shot.gd`, `intro_cue.gd` | Plays the shots; what a shot can be told; a sound or an event at a moment |
| `scripts/intro/film_camera.gd`, `film_cut.gd`, `film_titles.gd` | The camera, the cuts through black, light and dust, the words and the black bars |
| `scripts/intro/truck_take.gd`, `stunt_truck.gd`, `take_dust.gd` | A recorded drive, the truck that plays it back, and its dust |
| `scripts/intro/film_barn.gd` | The lamps, the strip of light and the engine in the barn |
| `scenes/ui/GameLogo.tscn` | The title |
| `scenes/ui/SoundMenu.tscn`, `scripts/audio/sound_settings.gd` | Volume sliders; the settings on disk |
| `scripts/ui/picture_quality.gd` | The graphics levels, and what each leaves out, on a PC and on a phone |
| `scenes/ui/TouchControls.tscn`, `scripts/ui/touch_controls.gd`, `touch_pad.gd`, `steering_pad.gd` | Driving with the fingers |
| `scripts/ui/touch_screen.gd` | Whether fingers are used; what makes the menus larger for them, and keeps them clear of the camera hole |
| `assets/android/` | The pictures of the app's icon |
| `assets/ui/menu_theme.tres`, `scripts/ui/ui_colours.gd` | Letters, colours, buttons and panels |
| `assets/pictures/`, `assets/ui/stage_pictures.tres` | The pictures on the loading screen and the map |
| `scripts/audio/music.gd` | Plays the two pieces of music |
| `scripts/audio/recorded_sound.gd` | Plays music and the sound of the film; in a browser the browser itself plays them, so that they never falter |
| `scripts/vehicles/truck_driver.gd` | Who drives a truck: the player, or `scripts/intro/road_pilot.gd` while a drive is recorded for the film |
| `scenes/rally/` | Flags, arch and barriers |
| `scenes/ui/StageHUD.tscn`, `StageMenus.tscn` | Clock and splits; start, pause and results menus |
| `scenes/tracks/RallyStage01.tscn` | Pine Hollow; its `Scenery` node holds plants, farms, fences and signs |
| `scenes/vehicles/PickupTruck.tscn` | The Classic, and the base every other truck inherits from |
| `scenes/vehicles/Rancher.tscn`, `Homesteader.tscn`, `Roustabout.tscn`, `Jackrabbit.tscn` | The other trucks: each its own body, wheels, weight, collision boxes |
| `scenes/vehicles/WheelDust.tscn` | Dust and flying dirt from one tyre |
| `scenes/ui/RacingHUD.tscn` | Speed, gear, revs, drive mode, advice and hints |
| `assets/vehicles/*.tres` | All numbers and words of a truck, one file each |
| `assets/ground/*.tres` | Every kind of ground: grip, softness, dust, sounds and paint |
| `scripts/terrain/track_section.gd` | A stretch of road or trail with its own ground, shape or obstacle |
| `scripts/terrain/stage_terrain.gd` | The land, and what a tyre finds at any point of it |
| `scripts/terrain/fine_ground.gd` | The trail's surface in 25 cm squares, with wheel tracks |
| `scripts/terrain/land_style.gd` | How hilly and rugged a stage is |
| `scripts/terrain/pond.gd`, `stream.gd`, `floodwater.gd` | Ponds and lakes; running water; one level of water over all low land |
| `scripts/terrain/bridge.gd` | Plank bridges that carry a road over water |
| `scripts/terrain/bluff.gd` | Long cliffs, canyon walls in steps, and buttes |
| `scripts/terrain/playa.gd`, `badlands.gd`, `swell.gd`, `dry_wash.gd` | Dry lakes, clay ridges and gullies, hollows and low islands, dry river beds and canals |
| `assets/materials/swamp_water.gdshader` | Dark water that mirrors what is on the screen |
| `scripts/terrain/surroundings.gd` | Land beyond the border, as far as the haze, for flat country |
| `scripts/gameplay/prop_line.gd` | Fences and power lines drawn as a line |
| `scripts/terrain/trail_obstacles.gd` | Rocks, the fallen tree, railway ties and the signs |
| `scripts/vehicles/truck_wheel.gd` | One wheel: how it climbs over edges, sinks in and digs |
| `scripts/vehicles/truck_engine.gd` | Engine revs, starter and ignition |
| `scripts/vehicles/drivetrain.gd` | 2WD, 4WD, differentials and wheel speeds |
| `scripts/audio/stage_ambience.gd` | Breeze, insects, birds, running water and thunder; set per stage on its `Ambience` node |
| `scenes/vehicles/VehicleAudio.tscn` | All sounds of a truck: engine, tyres, chassis |
| `assets/audio/*_truck.tres` | The engines, a V6, a straight six and two V8s: which loop plays at which revs |
| `default_bus_layout.tres` | The mix: volume of engine, tyres, chassis, nature, music and interface |
| `tools/generate_sounds.py`, `generate_music.py` | Source of every sound while driving, and of the music; not needed to play |
| `tools/film_sound/`, `tools/film_log.gd` | Source of the sound of the film: the recordings, and the program that fits them to the picture; not needed to play |
| `assets/audio/film/` | The sound of the film, one file for the engine and one for the ground of every shot |
| `CREDITS.md` | Who made the recordings in the film, and their licence |
| `tools/make_film_sets.gd`, `film_drives.gd` | Records the drives of the film and cuts its places out of the stages. Run it after changing either, see below |
| `tools/generate_engine.py` | Source of the V6 in the film; not needed to play |
| `tools/generate_ground_textures.py`, `generate_skies.py`, `generate_plants.py`, `generate_rocks.py`, `generate_prop_textures.py`, `refine_props.py`, `generate_horizons.py`, `generate_trucks.py`, `generate_effect_textures.py` | Source of the look since version 0.11; not needed to play |
| `tools/generate_placeholder_assets.py`, `generate_colorado_assets.py`, `generate_wyoming_assets.py`, `generate_texas_assets.py`, `generate_california_assets.py`, `generate_florida_assets.py` | Source of the simple shapes that the look was built on, and of the collision shapes; do not run them, they would overwrite the finer models |
| `tools/build_us_map.py` | Source of the US map; not needed to play |
| `tools/bake_stage_maps.gd` | Draws the land for the stage maps. Run it after changing a stage |
| `tools/measure_trucks.gd` | Measures the trucks for the garage. Run it after changing a truck; with `-- --check` it only compares |
| `tools/picture_trucks.gd` | Photographs the trucks for the cards in the garage |
| `tools/generate_workshop.py` | Source of the barn; not needed to play |

**Tune a truck:** open its file in `assets/vehicles` and edit it in the inspector. Hover a property for its description. Then run
`godot --headless --fixed-fps 120 --path . -s tools/measure_trucks.gd`, so that the garage tells the truth.

**Change the sound:** the **Audio** tab at the bottom of the editor has one fader each for Engine, Tyres, Chassis, Gearbox, Nature, Music and Interface.
That is the game's own mix: the player's 100 % is what these faders say. Every truck
has its own `Engine Tone`, idle and redline in its file in `assets/vehicles`. To use real recordings, replace the WAV files in
`assets/audio/engine` with seamless loops recorded at the revs in their names, or make a new `EngineVoice` resource and give it
to the truck as its `Engine Voice`. All sounds while driving are synthesised by `tools/generate_sounds.py`, so there is nothing to license; those of the film are recordings, see `CREDITS.md`. Add new
sounds through a `SoundSource` (`scripts/audio/sound_source.gd`) instead of a player of their own; the file explains why.

**Change the opening film:** open `scenes/intro/Intro.tscn` and select the root. Everything is in the list `Shots`; hover a property for its description.

- **Length.** `Seconds` of a shot. All later shots move along, with their words and sounds. Only the music does not: it has a beat every half
  second, a cut at every place listed in `first_light()` in `tools/generate_music.py`, a second of silence from 41 s, and the last chord at 42 s, where the logo lands.
  Lengths in steps of 0.5 that keep the sum the same always fit. Otherwise change the times there and run it (needs Python with numpy and scipy, and ffmpeg).
- **Camera.** `Path` is the line the camera moves along and `Look` what it looks at, both in metres to the right, up and back; more points make
  a curve. `Stand` says from where they count: the set, the roadside at the moment `Stand At`, or the truck itself. `Lens` is the angle of view at
  the start and at the end, `Lean` tilts it, `Softness` makes it start and stop gently, `Shake` is the hand that holds it, `Blur` the depth of field.
- **Trucks.** `Takes` are recorded drives, `Take From` the moment at which the shot enters them, and `Pace` slow motion.
- **Cuts and words.** `Entrance` is a cut, black, a flash or a wall of dust. `Words`, `Place` and `Place Note` are what can be read.
- **Sound.** Every entry of `Cues` plays a sound or calls a function of the set or of the intro, `At` seconds after the cut; less than 0 is before it. `Group` says which of the
  player's volume settings it follows, `Loudness Db` how loud it is, and `Music Db` of a shot how far the music steps back for it. The trucks themselves are silent: their sound
  is made beforehand, see below. The music is `Opening` on the `Music` node of `Main.tscn`.
- **Light.** In the scenes of the sets, on the nodes `Air` and `Sun`.

The sets hold only what the cameras see. After moving a camera to where it sees something new, and after changing a stage, cut them out again:

    godot --path . --fixed-fps 60 -s tools/make_film_sets.gd -- --keep-takes

Without `--keep-takes` it also drives and records every take again, as `tools/film_drives.gd` says; a name such as `Texas` in front limits it to one
set. It warns when a camera is under the ground. To start without the film, switch off `With Intro` on the root of `Main.tscn`.

**Change the sound of the film:** each shot has one file for the engine and one for the road or the water in `assets/audio/film`, a little longer than the picture, so that
they overlap at the cuts. They are put together from the recordings in `tools/film_sound/recordings`, following the revs, the pedal, every wheel and the distance to the camera,
120 times a second. After changing a shot, a camera or a drive (needs Python with numpy and scipy, and ffmpeg):

    godot --headless --path . --fixed-fps 60 -s tools/film_log.gd
    python3 tools/film_sound/make_film_sound.py

The second line takes the beginnings of names, such as `launch florida`, to make only these, and `--mix film.wav` to write the whole film into one file and print how loud
everything is. `LEVELS` at the top of that file is the mixing desk. For better recordings, replace the files of the same name in `recordings`; engines also need the revs at
which they run, in `engines()` of `engine.py`. To use a finished recording as it is, put it on a cue and leave the program alone.

**Add a truck:** right-click `PickupTruck.tscn` and choose *New Inherited Scene*. Change the `Body` mesh, the four wheels, the two
collision boxes, `Mass`, `Center of Mass`, `Inertia` and `Specs`, then add the scene to the `Trucks` list on the root of `Main.tscn`,
and a time limit for it to every file in `assets/challenges`. It is in the garage then; `tools/measure_trucks.gd` and `tools/picture_trucks.gd` make its
numbers and its picture, and its words are under **Garage** in its specs.
Put each wheel at the height `wheel radius + suspension length - 0.129`, so the tyres just touch the ground (for a suspension
frequency of 1.55). Keep the centre of mass low: a truck tips over at `half the track width / centre of mass height`, which should
stay well above `front_grip`.

**Swap The Classic's body:** in `PickupTruck.tscn`, change the `Mesh` of the `Body` node to `truck_boxy.obj` (the finished one) or `truck_classic.obj`
(an older, simple one). Paint, mud and lamps follow by themselves, because every body uses the same material slots in the same order (`SLOTS` in
`tools/truck_kit.py`). The driving does not change either: the truck's `Inertia` is set by hand, not taken from the shapes.

**Add a stage:** make a scene with a `RallyStage` as its root; `LostLodePass.tscn` shows all the parts. `Road` is where the truck starts,
`Trail` is optional, and any further `TrackPath` is a side road. A `Stream` is a creek. The markers under `Landmarks` pull the land up or
down to them: that is how mountains are placed. A `Bluff` is a cliff: draw its upper edge, and
the land falls away on the right of the line. With more `Tiers` it goes down like stairs, and a line that closes anticlockwise is a
butte. `Playa` and `Badlands` nodes shape the land within an ellipse, a `DryWash` along a line. For flat, wet country switch on `Is Flat` in `Land`, add `Swell` nodes for hollows and islands, and put a
`Floodwater` node at the height of the water. A `Bridge` carries a road over what lies below it. A `Surroundings` node adds land beyond the border, and a `PropLine` is a fence or a power line. Things under `Buildings` are set down on the land. `Land` on the root says how hilly and
rugged it is. Then make a `StageInfo` in `assets/stages`, give it to the stage's `Route`, and add it to a region. `godot --path . -s tools/bake_stage_maps.gd -- <id>` draws its map; enter the picture there as `Map`. Without one the map shows
only the roads. When its length or number of
checkpoints is wrong, the stage says so in the Output panel.

**Add a region:** make a `RallyRegion` in `assets/regions` and add it to the `Regions` list on the root of `Main.tscn`. Its pin follows from
its longitude and latitude, and is grey until the region has a stage. It opens when the challenges of all regions before it in the list are
won; make its own `RegionChallenge` in `assets/challenges`.

**Reshape the track:** open the stage scene, select `Road` (press **F** to frame it), move its curve points, then select the
root node and press **Rebuild Stage**. Road width along the lap is the `Width` curve on the `Road` node. The same goes for `Trail`.

**Change the stage:** select `Route` in the stage scene. Each entry in `Legs` is a stretch of the road or the trail with its checkpoints, in
metres along that road or trail. `Closures` are the barriers. The penalties are at the top of `scripts/rally/stage_result.gd`. Best
times only count for the route they were driven on, so they start afresh when its length or number of checkpoints changes.

**Change an obstacle:** select `Trail` and open `Sections` in the inspector. Each entry says where it starts and ends (metres along the
trail), which ground it has, its shape (ruts, humps, tilt, rocks, log, whoops, ledges, ties) and how high that is. Add an entry for a new one; its sign and
its advice on screen come from `Title` and `Advice`. Keep entries from overlapping, and mud and sand on the trail: the road has no
fine surface to sink into.

**Change a ground:** open its file in `assets/ground`. `Give` is how far a wheel sinks in by itself, `Depth` how deep it can dig, and
`Stickiness` how hard that holds it back. All tyre sounds of a ground are set there too.

**Change the scenery:** select `Scenery` in the stage scene. Each entry in `Plants` is one kind of plant with its
mesh, spacing, distance from the road and colours; add an entry for a new kind. `In Rows` makes it a crop, `Wades` lets it stand in water, and `Floats` lays it on top. Then press **Rebuild Stage** on the root node.

**On a slow PC:** set *Graphics* to *Low* on the map. If that is not enough, lower `Detail Distance` of the entries in `Plants` on the `Scenery`
node of the stages (where they change to their simple versions), then raise the `Spacing` of the grass entries (higher means fewer), then (for
Florida) lower `STEPS` in `swamp_water.gdshader`. What each level leaves out is listed at the top of `scripts/ui/picture_quality.gd`.

**Change the mood:** the `WorldEnvironment` and `Sun` nodes in the stage scene hold all the lighting. Keep `Ambient Light > Color`
set: without a colour, Godot ignores the ambient `Energy` value.

**Renderer:** the game uses Forward+, and Mobile on Android. Reflections, light shafts and contact shadows exist only in Forward+. It still
starts in Compatibility, but the light was not adjusted for it.

## How the look is made

Every picture and model was made for this game by the scripts in `tools`; nothing was bought or copied. Only three things come from
elsewhere: the letters (Barlow, SIL Open Font License, see `assets/ui/fonts/OFL.txt`), the state borders on the map, and the recordings in the film (`CREDITS.md`).

- **Ground:** `terrain.gdshaderinc` and `ground.gdshaderinc` blend sixteen ground pictures with height, normal and roughness. Steep faces
  are painted from three sides, every picture is laid twice in different sizes and turned at random, and stones stand out where two kinds meet.
- **Sky and light:** the sky of each stage is worked out from its sun, haze and clouds by `tools/generate_skies.py`. Sun and fog take their
  colours from the same calculation. The picture is developed with AgX.
- **Plants:** full models near the road, crossed pictures of the same models far away (`tools/generate_plants.py`). Both change at the same distance.
- **Rocks:** what is drawn is finer than what is hit. The trucks still touch the shapes of version 0.10 (`boulder_a/b/c.obj`), which must stay as
  they are; the drawn ones are `boulder_*_look.obj`.
- **Trucks:** bodies, wheels, glass, lamps and cabs come from `tools/generate_trucks.py`. Each part has a material slot of its own; the paint is
  `truck_body.gdshader`, which also carries the dust and mud that `TruckMud` asks for.
- **Garage:** the barn comes from `tools/generate_workshop.py`, its boards, steel and tyres have the same surfaces as the props of the stages, and the view
  through its door is a picture of Sagehen Rim. The trucks in it are the ones that are driven.
- **Interface:** colours, letters, buttons and panels are in `assets/ui/menu_theme.tres`, and the same colours for scripts in
  `scripts/ui/ui_colours.gd`. To restyle everything, start there. The pictures of the stages are in `assets/pictures`.

To change a generated file, change its script and run it again, for example `python3 tools/generate_trucks.py rancher`. The top of each script
says what it needs.
