shader_type spatial;
// Rubber with the dust of the road in every groove. COLOR = how much sky a place sees.
render_mode diffuse_burley;

#include "ground.gdshaderinc"

uniform vec3 rubber : source_color = vec3(0.185, 0.182, 0.180);
uniform vec3 dust : source_color = vec3(0.58, 0.465, 0.36);
uniform float dusty : hint_range(0.0, 1.0) = 0.5;
uniform float radius = 0.42;

varying vec3 local;

void vertex() {
	local = VERTEX;
}

void fragment() {
	float around = atan(local.y, local.z) / TAU;
	float out_ = length(local.yz);
	vec2 at = vec2(around * 7.0, (out_ + local.x) * 2.7);
	vec4 soil = texture(ground_colour, vec3(at, float(SOIL)));
	vec2 tilt = texture(ground_normal, vec3(at, float(SOIL))).ag * 2.0 - 1.0;
	float open = COLOR.r;
	float rim = smoothstep(radius * 0.60, radius * 0.98, out_);
	float share = dusty * clamp(0.30 + 0.55 * rim + 0.9 * (0.62 - open) + (soil.a - 0.5) * 1.1, 0.0, 1.0);
	ALBEDO = mix(rubber * (0.8 + 0.4 * soil.a) * mix(0.6, 1.0, open), soil.rgb * 2.0 * dust, share);
	ROUGHNESS = mix(0.72, 0.96, share);
	SPECULAR = 0.35;
	AO = clamp(open * 1.1, 0.0, 1.0);
	AO_LIGHT_AFFECT = 0.4;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * MODEL_MATRIX * vec4(0.0, tilt.x, tilt.y, 0.0)).xyz * 0.25 * share);
}
