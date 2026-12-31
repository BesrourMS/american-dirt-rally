shader_type canvas_item;
// The dark ground of the map screen, with the height lines of a hiking map faintly on it.

uniform vec4 colour : source_color = vec4(0.063, 0.078, 0.094, 1.0);
uniform vec4 line_colour : source_color = vec4(0.62, 0.70, 0.78, 1.0);
uniform float strength : hint_range(0.0, 0.3) = 0.055;
uniform float hills = 300.0; // Size of one hill, pixels.
uniform float steps = 9.0; // Lines from the lowest to the highest place.

varying vec2 place;

void vertex() {
	place = VERTEX;
}

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float noise(vec2 p) {
	vec2 cell = floor(p);
	vec2 f = fract(p);
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(mix(hash(cell), hash(cell + vec2(1.0, 0.0)), f.x), mix(hash(cell + vec2(0.0, 1.0)), hash(cell + vec2(1.0)), f.x), f.y);
}

void fragment() {
	vec2 p = place / hills;
	float height = noise(p) * 0.62 + noise(p * 2.1 + 7.3) * 0.27 + noise(p * 4.3 + 2.9) * 0.11;
	float level = height * steps;
	float away = abs(fract(level - 0.5) - 0.5) / max(fwidth(level), 0.0001);
	float line = 1.0 - smoothstep(0.35, 1.35, away);
	float is_main = step(abs(mod(floor(level + 0.5), 4.0)), 0.5);
	COLOR = vec4(mix(colour.rgb, line_colour.rgb, line * strength * mix(1.0, 1.9, is_main)), 1.0);
}
