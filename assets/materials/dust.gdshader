shader_type spatial;
// Clouds of dust, and spray: flat pictures that turn towards the camera, but take the light of the sun like clouds do. It
// wraps round them, shines through their edges, and stops where something throws a shadow on them.
render_mode depth_draw_never, cull_disabled, specular_disabled;

uniform sampler2D puffs : repeat_disable, filter_linear_mipmap; // 4 x 4, see tools/generate_effect_textures.py.
uniform sampler2D depths : hint_depth_texture, repeat_disable, filter_nearest;
uniform float softness = 0.6; // Metres over which it fades where it meets the ground.
uniform vec2 near_fade = vec2(1.0, 4.6); // Distance from the camera at which it is gone, and at which it is all there.
uniform float strength = 1.0;
uniform float through : hint_range(0.0, 1.0) = 0.5; // Light that shines through it towards the camera.
uniform float glitter : hint_range(0.0, 1.0) = 0.0; // Of water.

varying float thick;
varying vec2 turn; // Cosine and sine of the angle it is turned by.

void vertex() {
	float s = sin(INSTANCE_CUSTOM.x);
	float c = cos(INSTANCE_CUSTOM.x);
	mat4 turned = mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
	turned = turned * mat4(vec4(c, -s, 0.0, 0.0), vec4(s, c, 0.0, 0.0), vec4(0.0, 0.0, 1.0, 0.0), vec4(0.0, 0.0, 0.0, 1.0));
	float size = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * turned * mat4(vec4(size, 0.0, 0.0, 0.0), vec4(0.0, size, 0.0, 0.0), vec4(0.0, 0.0, size, 0.0), vec4(0.0, 0.0, 0.0, 1.0));
	turn = vec2(c, s);
	float which = floor(fract(sin(float(INSTANCE_ID) * 12.9898) * 43758.5453) * 16.0);
	UV = (UV + vec2(mod(which, 4.0), floor(which / 4.0))) * 0.25;
}

void fragment() {
	vec4 puff = texture(puffs, UV);
	vec4 behind = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, textureLod(depths, SCREEN_UV, 0.0).r, 1.0);
	float room = VERTEX.z - behind.z / behind.w;
	float away = -VERTEX.z;
	ALPHA = clamp(puff.a * COLOR.a * strength, 0.0, 1.0) * smoothstep(0.0, softness, room) * smoothstep(near_fade.x, near_fade.y, away);
	vec2 tilt = puff.rg * 2.0 - 1.0;
	vec2 seen = tilt.x * vec2(turn.x, -turn.y) + tilt.y * vec2(turn.y, turn.x);
	NORMAL = normalize(vec3(seen, sqrt(max(1.0 - dot(tilt, tilt), 0.05))));
	thick = puff.a;
	ALBEDO = COLOR.rgb * mix(0.72, 1.06, puff.b);
	ROUGHNESS = 1.0;
	AO = mix(0.7, 1.0, puff.b);
}

void light() {
	float facing = dot(NORMAL, LIGHT);
	float around = clamp(facing * 0.55 + 0.45, 0.0, 1.0);
	float shine = pow(clamp(dot(-LIGHT, VIEW), 0.0, 1.0), 6.0) * through * (1.6 - thick) * 1.8;
	DIFFUSE_LIGHT += (around + shine) * ATTENUATION * LIGHT_COLOR / PI;
	if (glitter > 0.0) {
		SPECULAR_LIGHT += pow(clamp(dot(NORMAL, normalize(LIGHT + VIEW)), 0.0, 1.0), 40.0) * glitter * ATTENUATION * LIGHT_COLOR;
	}
}
