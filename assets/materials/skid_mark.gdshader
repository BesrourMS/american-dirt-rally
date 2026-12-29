shader_type spatial;
// Tyre marks: dark, soft-edged strips lying just above the ground.
// COLOR.a = how hard the tyre was sliding.
render_mode unshaded, depth_draw_never, shadows_disabled;

uniform vec3 colour : source_color = vec3(0.16, 0.10, 0.065);

void vertex() {
	// Nudge towards the camera so the strip never flickers against the ground.
	vec4 view = MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	view.xyz *= 1.0 - min(0.06 / length(view.xyz), 0.02);
	POSITION = PROJECTION_MATRIX * view;
}

void fragment() {
	float across = abs(UV.x - 0.5) * 2.0;
	ALBEDO = colour;
	ALPHA = COLOR.a * (1.0 - smoothstep(0.55, 1.0, across)) * 0.62;
}
