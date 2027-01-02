shader_type spatial;
// Dust and spray behind the trucks of the intro. Nothing is simulated: where a puff is follows from the moment it was thrown up,
// so the whole trail is there at every cut, in slow motion too. See TakeDust.
// INSTANCE_CUSTOM = the speed it was thrown with (x, y, z) and the moment (w). COLOR.a = how thick it is.
render_mode depth_draw_never, cull_disabled, specular_disabled, skip_vertex_transform;

#include "puff.gdshaderinc"

uniform float clock = 0.0; // Seconds since the take began.
uniform float life = 4.0; // Seconds until the last of it is gone.
uniform vec2 size = vec2(0.7, 4.2); // Metres across, at first and at last.
uniform float drag = 2.6; // How quickly the air stops it, per second.
uniform float gravity = 0.0;
uniform vec3 wind = vec3(0.5, 0.28, 0.1);

void vertex() {
	float luck = fract(sin(float(INSTANCE_ID) * 78.233) * 43758.5453);
	float age = clock - INSTANCE_CUSTOM.w;
	float span = life * (0.65 + 0.35 * luck);
	float share = age / span;
	NORMAL = vec3(0.0, 0.0, 1.0);
	if (share <= 0.0 || share >= 1.0) {
		VERTEX = vec3(0.0, 0.0, 1.0); // Not thrown up yet, or gone: a single point behind the camera.
	} else {
		vec3 flown = INSTANCE_CUSTOM.xyz * (drag > 0.0 ? (1.0 - exp(-drag * age)) / drag : age);
		flown += wind * age + vec3(0.0, -0.5 * gravity * age * age, 0.0);
		float angle = (luck - 0.5) * (12.0 + age * 0.5);
		turn = vec2(cos(angle), sin(angle));
		float wide = mix(size.x, size.y, sqrt(share)) * (0.7 + 0.6 * fract(luck * 7.0));
		vec2 corner = vec2(VERTEX.x * turn.x + VERTEX.y * turn.y, VERTEX.y * turn.x - VERTEX.x * turn.y) * wide;
		vec3 middle = MODEL_MATRIX[3].xyz + flown + vec3(0.0, wide * 0.30, 0.0);
		VERTEX = (VIEW_MATRIX * vec4(middle, 1.0)).xyz + vec3(corner, 0.0);
		COLOR.a *= smoothstep(0.0, 0.05, share) * pow(1.0 - share, 1.6);
		UV = picture_of(INSTANCE_ID, UV);
	}
}
