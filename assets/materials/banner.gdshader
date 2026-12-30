shader_type spatial;
// The board of a start or finish arch: dark, with a chequered band along the top and bottom.

uniform float width = 10.0; // Metres; the board's box is stretched to it.
uniform vec3 board : source_color = vec3(0.075, 0.06, 0.05);
uniform vec3 light : source_color = vec3(0.90, 0.87, 0.80);
uniform vec3 trim : source_color = vec3(0.95, 0.62, 0.13);
const float SQUARE = 0.13;

varying vec2 place;

void vertex() {
	place = vec2(VERTEX.x * width, VERTEX.y);
}

void fragment() {
	float from_edge = 0.575 - abs(place.y);
	vec2 cell = floor(vec2(place.x, from_edge) / SQUARE);
	float is_light = mod(cell.x + cell.y, 2.0);
	vec3 colour = mix(board, trim, step(from_edge, SQUARE * 2.0 + 0.035));
	colour = mix(colour, mix(board, light, is_light), step(from_edge, SQUARE * 2.0));
	ALBEDO = colour;
	ROUGHNESS = 0.8;
	SPECULAR = 0.2;
}
