class_name TruckLimit
extends Resource
## How long one truck may take for one special challenge.

@export var truck: VehicleSpecs
## From "GO!" to the finish line. Penalties for resets and missed checkpoints use it up too.
@export_range(10.0, 1200.0, 1.0, "or_greater", "suffix:s") var seconds := 180.0
