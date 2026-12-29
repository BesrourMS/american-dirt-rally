shader_type spatial;
// Roadside grass: like foliage.gdshader, but two-sided, and it shrinks into the ground
// with distance so it never pops in or out.
render_mode specular_disabled, cull_disabled;

uniform float sway = 0.10;
uniform float shrink_from = 34.0;
uniform float shrink_to = 50.0;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float phase = TIME * 1.9 + root.x * 0.5 + root.z * 0.4;
	VERTEX *= 1.0 - smoothstep(shrink_from, shrink_to, distance(root, CAMERA_POSITION_WORLD));
	VERTEX.x += (sin(phase) + 0.5 * sin(phase * 2.7)) * sway * VERTEX.y;
	if (!OUTPUT_IS_SRGB) { // Only the Mobile and Forward+ renderers need this.
		COLOR.rgb = pow(COLOR.rgb, vec3(2.2));
	}
}

void fragment() {
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz); // Lit like the ground.
}
