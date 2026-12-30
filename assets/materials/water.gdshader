shader_type spatial;
// Still water. COLOR.r = its depth in metres, up to 1.
render_mode cull_disabled, shadows_disabled;

uniform sampler2D ripples : hint_normal, repeat_enable, filter_linear_mipmap;
uniform vec3 shallow : source_color = vec3(0.30, 0.25, 0.165);
uniform vec3 deep : source_color = vec3(0.075, 0.095, 0.075);

varying vec2 place;

void vertex() {
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
	TANGENT = vec3(1.0, 0.0, 0.0);
	BINORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float depth = COLOR.r;
	vec3 a = texture(ripples, place * 0.16 + TIME * vec2(0.021, 0.013)).rgb;
	vec3 b = texture(ripples, place * 0.27 - TIME * vec2(0.015, 0.024)).rgb;
	NORMAL_MAP = (a + b) * 0.5;
	// Calmer in the distance, where single ripples would only flicker.
	NORMAL_MAP_DEPTH = 0.30 / (1.0 + length(VERTEX) * 0.06);
	float murky = smoothstep(0.02, 0.45, depth);
	ALBEDO = mix(shallow, deep, murky);
	// The very edge fades out; from half a metre on, the bed cannot be seen.
	ALPHA = smoothstep(0.0, 0.04, depth) * mix(0.55, 0.96, murky);
	ROUGHNESS = 0.07;
	SPECULAR = 0.6;
}
