# American Dirt Rally

Arcade rally prototype for Godot 4: old-school pickup trucks on countryside dirt roads.
**Current state: Phase 1, playable driving prototype.**

## Launch

1. Install Godot 4.4 or newer (standard build, no .NET needed).
2. In the Project Manager choose **Import** and pick `project.godot`.
3. Press **F5**.

## Controls

| Key | Action |
| --- | --- |
| W / Up | Accelerate |
| S / Down | Brake, then reverse |
| A D / Left Right | Steer |
| Space | Handbrake |
| R | Reset the truck on the road |
| Escape | Pause |

Keys are bound by position, so on AZERTY the letters are Z, S, Q and D.

Driving tip: keep steering into a slide to hold it, let go to straighten up.
Tap the handbrake to start the rear sliding in tight corners.

## Where things are

| Path | What it is |
| --- | --- |
| `scenes/main/Main.tscn` | Entry point |
| `scenes/tracks/RallyStage01.tscn` | The circuit |
| `scenes/vehicles/PickupTruck.tscn` | The truck |
| `scenes/ui/RacingHUD.tscn` | Speed display |
| `assets/vehicles/the_classic.tres` | All handling numbers for the truck |
| `scripts/systems/surface.gd` | Grip and drag per surface |
| `tools/generate_placeholder_assets.py` | Source of the placeholder models and textures; not needed to play |

**Tune the truck:** open `the_classic.tres` and edit it in the inspector. Hover a property for its description.

**Reshape the track:** open `RallyStage01.tscn`, select `Road` (press **F** to frame it), move its curve points, then select the
root node and press **Rebuild Stage**. Road width along the lap is the `Road Width` curve on the root node.
