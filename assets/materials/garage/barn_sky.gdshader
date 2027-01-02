shader_type sky;
// What the chrome and the paint in the dark barn of the intro reflect: nearly nothing, two long strips of light overhead, and the
// gap of the door with the first light behind it. It is never seen itself.

float strip(vec3 way, vec2 middle, vec2 half_size) {
	// On a ceiling one metre up.
	vec2 p = way.xz / max(way.y, 0.02) - middle;
	vec2 edge = smoothstep(half_size + 0.10, half_size - 0.10, abs(p));
	return edge.x * edge.y * step(0.0, way.y);
}

void sky() {
	vec3 colour = mix(vec3(0.010, 0.009, 0.008), vec3(0.020, 0.027, 0.042), smoothstep(-0.3, 0.8, EYEDIR.y));
	colour += vec3(0.95, 0.98, 1.05) * 1.5 * strip(EYEDIR, vec2(-0.75, 0.2), vec2(0.14, 2.6));
	colour += vec3(1.0, 0.84, 0.62) * 0.9 * strip(EYEDIR, vec2(1.15, 0.1), vec2(0.18, 2.2));
	float round_to_door = atan(EYEDIR.x, -EYEDIR.z) + 0.62;
	colour += vec3(1.0, 0.58, 0.30) * 2.0 * smoothstep(0.16, 0.10, abs(round_to_door)) * smoothstep(-0.10, 0.0, EYEDIR.y) * smoothstep(0.42, 0.34, EYEDIR.y);
	COLOR = colour;
}
