shader_type spatial;
// Low-poly plants: vertex colours x per-plant tint, softened light and a light breeze.
render_mode specular_disabled, diffuse_lambert_wrap;

uniform float sway = 0.012; // Metres of movement per metre of height.
uniform float softness : hint_range(0.0, 1.0) = 0.35;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float phase = TIME * 1.3 + root.x * 0.35 + root.z * 0.23;
	float height = max(VERTEX.y, 0.0);
	// A plant right on top of the camera would fill the screen, so it ducks away.
	VERTEX *= smoothstep(1.8, 4.2, distance(root.xz, CAMERA_POSITION_WORLD.xz));
	VERTEX.x += (sin(phase) + 0.5 * sin(phase * 2.3)) * sway * height;
	if (!OUTPUT_IS_SRGB) { // Only the Mobile and Forward+ renderers need this.
		COLOR.rgb = pow(COLOR.rgb, vec3(2.2));
	}
}

void fragment() {
	ALBEDO = COLOR.rgb;
	ROUGHNESS = softness; // Width of the wrapped light.
	SPECULAR = 0.0; // No sky glints.
}
