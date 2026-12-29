@tool
class_name Surface
## Driving surfaces and how they feel. Add a row to PROPERTIES for each new surface.

enum Type { DIRT, GRASS }

## grip: tyre grip multiplier. drag: speed lost per second, as a fraction of speed.
## dust: how much dust tyres raise, 0 to 1.
const PROPERTIES := {
	Type.DIRT: { "grip": 1.0, "drag": 0.012, "dust": 1.0 },
	Type.GRASS: { "grip": 0.78, "drag": 0.21, "dust": 0.3 },
}


static func grip(type: Type) -> float:
	return PROPERTIES[type]["grip"]


static func drag(type: Type) -> float:
	return PROPERTIES[type]["drag"]


static func dust(type: Type) -> float:
	return PROPERTIES[type]["dust"]
