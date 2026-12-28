@tool
class_name Surface
## Driving surfaces and how they feel. Add a row to PROPERTIES for each new surface.

enum Type { DIRT, GRASS }

## grip: tyre grip multiplier. drag: speed lost per second, as a fraction of speed.
const PROPERTIES := {
	Type.DIRT: { "grip": 1.0, "drag": 0.012 },
	Type.GRASS: { "grip": 0.78, "drag": 0.21 },
}


static func grip(type: Type) -> float:
	return PROPERTIES[type]["grip"]


static func drag(type: Type) -> float:
	return PROPERTIES[type]["drag"]
