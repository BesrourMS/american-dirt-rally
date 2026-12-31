shader_type spatial;
// Windows and the clear glass of lamps: one sees through it, it mirrors the sky the more the flatter one looks at it, and road
// dust lies on it, except where the wipers go.
render_mode blend_premul_alpha, cull_disabled, depth_draw_never, specular_schlick_ggx, diffuse_burley;

uniform vec3 tint : source_color = vec3(0.30, 0.36, 0.345); // What the glass takes from the light.
uniform float thickness : hint_range(0.0, 1.0) = 0.30; // How much of it.
uniform vec3 dust : source_color = vec3(0.62, 0.52, 0.41);
uniform float dust_amount : hint_range(0.0, 1.0) = 0.5;
uniform float ribs = 0.0; // Upright ribs for each metre, of lamp glass.
uniform sampler2D macro : repeat_enable, filter_linear_mipmap;
uniform vec4 wiper_a = vec4(0.0); // Place of the axle (x, y), and the smallest and largest distance the blade reaches.
uniform vec4 wiper_b = vec4(0.0);
uniform float windscreen = -100.0; // Whatever is in front of this place along the truck is the windscreen.

varying vec3 local;

void vertex() {
	local = VERTEX;
}

float wiped(vec4 wiper) {
	vec2 from = local.xy - wiper.xy;
	float far = length(from);
	return smoothstep(wiper.z - 0.01, wiper.z + 0.01, far) * smoothstep(wiper.w + 0.008, wiper.w - 0.008, far) * step(0.02, from.y);
}

void fragment() {
	vec3 n = NORMAL;
	if (ribs > 0.0) {
		n = normalize(n + normalize((VIEW_MATRIX * MODEL_MATRIX * vec4(1.0, 0.0, 0.0, 0.0)).xyz) * cos(local.x * ribs * TAU) * 0.38);
		NORMAL = n;
	}
	float glance = 1.0 - clamp(abs(dot(n, VIEW)), 0.0, 1.0);
	float mirrored = 0.04 + 0.96 * pow(glance, 5.0);
	vec2 wall = vec2(local.x + local.z, local.y - local.x * 0.15);
	float grime = dust_amount * (0.10 + 0.45 * smoothstep(0.30, 0.52, texture(macro, wall * 0.7).r) * texture(macro, wall * 3.1).a);
	if (local.z < windscreen) {
		grime *= 1.0 + 0.9 * dust_amount;
		grime *= 1.0 - 0.88 * max(wiped(wiper_a), wiped(wiper_b));
	}
	float cover = clamp(thickness + mirrored * 0.6 + grime, 0.0, 1.0);
	ALBEDO = tint * thickness * 0.25 * (1.0 - grime) + dust * grime;
	ALPHA = cover;
	METALLIC = 0.0;
	ROUGHNESS = mix(0.03, 0.55, clamp(grime * 1.6, 0.0, 1.0));
	SPECULAR = 0.75;
}
