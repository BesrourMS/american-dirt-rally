shader_type spatial;
// The glare of a headlight in the lens of the camera: a halo and a thin streak. It is there only as far as the lamp points at the
// camera, and from far away it is larger than life, so that a truck in the distance has eyes.
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

uniform vec3 tint : source_color = vec3(1.0, 0.88, 0.70);
uniform float power = 0.0; // 0 = the lamp is off.
uniform float size = 0.9; // Metres, close by.
uniform float far_share = 0.030; // At least this share of the distance.

varying float facing;

void vertex() {
	vec3 lamp = MODEL_MATRIX[3].xyz;
	vec3 to_eye = CAMERA_POSITION_WORLD - lamp;
	float away = length(to_eye);
	to_eye /= max(away, 0.01);
	facing = pow(clamp(dot(to_eye, -normalize(MODEL_MATRIX[2].xyz)), 0.0, 1.0), 5.0);
	float wide = max(size, away * far_share);
	// A little in front of the glass, or the lamp would hide half of it.
	vec4 middle = VIEW_MATRIX * vec4(lamp + to_eye * min(0.25, away * 0.5), 1.0);
	POSITION = PROJECTION_MATRIX * (middle + vec4(VERTEX.xy * vec2(2.6, 1.0) * wide, 0.0, 0.0));
}

void fragment() {
	vec2 p = (UV * 2.0 - 1.0) * vec2(2.6, 1.0);
	float away = length(p);
	float halo = pow(clamp(1.0 - away, 0.0, 1.0), 3.5) * 0.55 + exp(-away * 22.0) * 2.2;
	float streak = exp(-abs(p.y) * 46.0) * pow(clamp(1.0 - abs(p.x) / 2.6, 0.0, 1.0), 3.0) * 0.5;
	ALBEDO = tint * (halo + streak) * facing * power;
}
