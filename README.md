# American Dirt Rally

Arcade rally prototype for Godot 4: old-school pickup trucks on countryside dirt roads.
**Current state: Phase 1.5, driving prototype with two trucks. No timing or checkpoints yet (Phase 2).**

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
| R | Reset the truck on the road |
| T | Change truck |
| Escape | Pause |

Keys are bound by position, so on AZERTY the letters are Z, S, Q and D.

Driving tips:

- Keep steering into a slide to hold it, let go to straighten up. The truck is loose in slow corners and steadier when fast.
- For hairpins, brake, turn in and pull the handbrake for about half a second, then accelerate out.

## Trucks

| | The Rancher | The Classic |
| --- | --- | --- |
| Look | Silver work truck: raked cab with an interior, wide flares, steel flatbed | Red late-1970s pickup, long hood |
| Drive | 85% rear, 15% front | Rear only |
| Character | Calmer: smaller slides, higher top speed, slower steering | Livelier: slides wide under power |

The game starts with the truck placed in `Main.tscn`. To start with the other one, replace the `PickupTruck` node with
`scenes/vehicles/PickupTruck.tscn` and keep the node name.

## Where things are

| Path | What it is |
| --- | --- |
| `scenes/main/Main.tscn` | Entry point |
| `scenes/tracks/RallyStage01.tscn` | The circuit; its `Scenery` node holds plants, farms, fences and signs |
| `scenes/vehicles/PickupTruck.tscn` | The Classic, and the base every other truck inherits from |
| `scenes/vehicles/Rancher.tscn` | The Rancher: its own body, wheels, weight, collision boxes |
| `scenes/vehicles/WheelDust.tscn` | Dust and flying dirt from one tyre |
| `scenes/ui/RacingHUD.tscn` | Speed, gear, handbrake |
| `assets/vehicles/*.tres` | All handling numbers, one file per truck |
| `scripts/systems/surface.gd` | Grip and drag per surface |
| `tools/generate_placeholder_assets.py` | Source of the placeholder models and textures; not needed to play |

**Tune a truck:** open its file in `assets/vehicles` and edit it in the inspector. Hover a property for its description.

**Add a truck:** right-click `PickupTruck.tscn` and choose *New Inherited Scene*. Change the `Body` mesh, the four wheels, the two
collision boxes, `Mass`, `Center of Mass`, `Inertia` and `Specs`, then add the scene to the `Trucks` list on the root of `Main.tscn`.
Put each wheel at the height `wheel radius + suspension length - 0.129`, so the tyres just touch the ground (for a suspension
frequency of 1.55). Keep the centre of mass low: a truck tips over at `half the track width / centre of mass height`, which should
stay well above `front_grip`.

**Swap The Classic's body:** in `PickupTruck.tscn`, change the `Mesh` of the `Body` node to `truck_boxy.obj` or `truck_classic.obj`.
Paint, mud and lamps follow by themselves, because every body uses the same material slots in the same order (`TRUCK_SLOTS` in
the asset generator). The driving does not change either: the truck's `Inertia` is set by hand, not taken from the shapes.

**Reshape the track:** open `RallyStage01.tscn`, select `Road` (press **F** to frame it), move its curve points, then select the
root node and press **Rebuild Stage**. Road width along the lap is the `Road Width` curve on the root node.

**Change the scenery:** select `Scenery` in the stage scene. Each entry in `Plants` is one kind of plant with its
mesh, spacing, distance from the road and colours; add an entry for a new kind. Then press **Rebuild Stage** on the root node.

**On a slow PC:** in Project Settings turn down `MSAA 3D` first, then `Anisotropic Filtering Level`. After that, lower the
sun's `Max Distance` for shadows, then raise the `Spacing` of the grass entries in `Plants` (higher means fewer).

**Change the mood:** the `WorldEnvironment` and `Sun` nodes in the stage scene hold all the lighting. Keep `Ambient Light > Color`
set: without a colour, Godot ignores the ambient `Energy` value.

**Renderer:** the game uses Compatibility, which runs on the widest range of PCs and is the only one that exports to the web.
It also runs in Forward+, but looks darker there until the lighting is adjusted. Contact shadows (SSAO) need Godot 4.6 or newer;
older versions simply run without them.
