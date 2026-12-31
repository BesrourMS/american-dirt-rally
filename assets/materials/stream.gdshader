shader_type spatial;
// A mountain stream. COLOR.r = its depth in metres, up to 1; COLOR.g = how steeply it falls;
// UV.y = metres along it. It flows towards larger UV.y.
render_mode cull_disabled, shadows_disabled;

uniform sampler2D ripples : hint_normal, repeat_enable, filter_linear_mipmap;
uniform sampler2D foam_pattern : repeat_enable, filter_linear_mipmap;
uniform vec3 shallow : source_color = vec3(0.35, 0.37, 0.31);
uniform vec3 deep : source_color = vec3(0.10, 0.20, 0.20);
uniform float speed = 1.5; // Metres per second.
uniform float white_water = 1.0; // Less for a slow, sandy river.
uniform float clearness = 1.0; // How far one sees into the shallows.
uniform float dullness = 0.08; // Muddy water mirrors less of the sky.

varying vec2 place;

void vertex() {
	place = VERTEX.xz;
	TANGENT = vec3(1.0, 0.0, 0.0);
	BINORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float depth = COLOR.r;
	float fall = COLOR.g;
	float flow = speed * (1.0 + 1.2 * fall);
	vec2 along = vec2(UV.x * 5.0, UV.y);
	vec3 a = texture(ripples, along * vec2(0.22, 0.13) - vec2(0.0, TIME * flow * 0.13)).rgb;
	vec3 b = texture(ripples, along * vec2(0.37, 0.24) + vec2(0.31, -TIME * flow * 0.20)).rgb;
	NORMAL_MAP = (a + b) * 0.5;
	NORMAL_MAP_DEPTH = 0.42 / (1.0 + length(VERTEX) * 0.09);
	float streaks = texture(foam_pattern, along * vec2(0.30, 0.085) - vec2(0.0, TIME * flow * 0.085)).r;
	float lace = texture(foam_pattern, along * vec2(0.55, 0.21) - vec2(0.2, TIME * flow * 0.21)).r;
	// White water where it is steep, and a little along stones and banks.
	float foam = smoothstep(0.62, 0.80, streaks * 0.6 + lace * 0.4 + 0.16 * fall + 0.10 * (1.0 - smoothstep(0.03, 0.22, depth))) * white_water;
	float murky = smoothstep(0.02, 0.60, depth);
	ALBEDO = mix(mix(shallow, deep, murky), vec3(0.90, 0.93, 0.94), foam);
	ALPHA = smoothstep(0.0, 0.05, depth) * max(mix(1.0 - 0.55 * clearness, 0.88, murky), foam * 0.9);
	ROUGHNESS = mix(dullness, 0.7, foam);
	SPECULAR = 0.58 - 0.4 * dullness;
}
