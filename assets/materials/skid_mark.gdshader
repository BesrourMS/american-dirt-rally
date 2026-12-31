shader_type spatial;
// Tyre marks: the print of the tread in the ground, soft at its edges. They darken what they lie on, so that light and shadow
// go on across them. COLOR.a = how hard the tyre was working.
render_mode unshaded, blend_mul, depth_draw_never, shadows_disabled, fog_disabled;

uniform vec3 colour : source_color = vec3(0.60, 0.55, 0.50); // What is left of the ground's own colour.

varying float along;
varying float away;

void vertex() {
	// Nudge towards the camera so the strip never flickers against the ground.
	vec4 view = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	away = length(view.xyz);
	view.xyz *= 1.0 - min(0.06 / away, 0.02);
	POSITION = PROJECTION_MATRIX * view;
	vec3 root = MODEL_MATRIX[3].xyz;
	along = UV.y;
}

void fragment() {
	float x = (UV.x - 0.5) * 2.0;
	float side = abs(x);
	// Blocks of the tread: two rows down the middle and one along each shoulder, leaning towards each other.
	float row = side > 0.52 ? 1.0 : 0.0;
	float phase = fract(along * 3.0 + side * (row > 0.5 ? 0.5 : -0.9) + (x > 0.0 ? 0.5 : 0.0) + row * 0.25);
	float block = smoothstep(0.02, 0.10, phase) * smoothstep(0.74, 0.62, phase) * smoothstep(0.02, 0.07, abs(side - 0.52)) * smoothstep(0.0, 0.05, side);
	block = mix(block, 0.62, smoothstep(9.0, 26.0, away));
	float ends = 1.0 - smoothstep(0.80, 1.0, side);
	float share = COLOR.a * ends * mix(0.45, 1.0, block);
	ALBEDO = mix(vec3(1.0), colour, share);
}
