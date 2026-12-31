shader_type spatial;
// Everything that people have built. UV.x tells what a face is made of (64 for each kind) and where it is on the picture, see
// tools/refine_props.py; the pictures come from tools/generate_prop_textures.py. COLOR = the paint, darker where little sky
// reaches it, times the tint of this one.
render_mode diffuse_burley;

uniform sampler2DArray prop_colour : source_color, repeat_enable, filter_linear_mipmap_anisotropic; // Alpha = how much paint is left.
uniform sampler2DArray prop_normal : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D macro : repeat_enable, filter_linear_mipmap;
uniform vec3 ground_colour : source_color = vec3(0.46, 0.39, 0.32); // Rain throws it against the feet of things.
uniform float ground_height = 0.55; // Metres.
uniform float ground_share : hint_range(0.0, 1.0) = 0.6;

const int RUBBER = 12;
const int GLASS = 13;
const int DARK = 14;
// Roughness of the paint and of what is below it, how metallic it is, strength of the relief.
const vec4 KIND[16] = vec4[](vec4(0.50, 0.90, 0.0, 0.9), vec4(0.86, 0.86, 0.0, 1.0), vec4(0.88, 0.88, 0.0, 1.0), vec4(0.62, 0.88, 0.0, 1.0),
	vec4(0.60, 0.88, 0.0, 1.0), vec4(0.46, 0.90, 0.75, 0.9), vec4(0.88, 0.88, 0.15, 1.1), vec4(0.50, 0.90, 0.55, 1.0),
	vec4(0.90, 0.90, 0.0, 1.0), vec4(0.92, 0.92, 0.0, 0.8), vec4(0.92, 0.92, 0.0, 1.0), vec4(0.95, 0.88, 0.0, 1.0),
	vec4(0.80, 0.80, 0.0, 0.0), vec4(0.10, 0.10, 0.0, 0.0), vec4(0.95, 0.95, 0.0, 0.0), vec4(0.78, 0.78, 0.0, 0.0));

varying flat int kind;
varying float height;
varying vec3 spot;

void vertex() {
	kind = clamp(int(floor((UV.x + 32.0) / 64.0)), 0, 15);
	UV.x -= float(kind) * 64.0;
	height = VERTEX.y;
	spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	COLOR.rgb = pow(COLOR.rgb, vec3(2.2));
}

void fragment() {
	vec4 own = KIND[kind];
	vec4 picture = vec4(0.5, 0.5, 0.5, 1.0);
	vec4 cloud = texture(macro, spot.xz * 0.11 + spot.y * 0.083);
	if (kind < RUBBER) {
		picture = texture(prop_colour, vec3(UV, float(kind)));
		vec2 tilt = (texture(prop_normal, vec3(UV, float(kind))).ag * 2.0 - 1.0) * own.w;
		NORMAL = normalize(NORMAL + TANGENT * tilt.x - BINORMAL * tilt.y);
	}
	vec3 shade = COLOR.rgb;
	vec3 colour = mix(picture.rgb * (0.25 + 0.75 * clamp(dot(shade, vec3(1.2)), 0.0, 1.0)), picture.rgb * 2.0 * shade, picture.a);
	colour *= 0.86 + 0.75 * (cloud.r - 0.30);
	float rough = mix(own.y, own.x, picture.a) + (cloud.b - 0.5) * 0.25;
	float metal = own.z * picture.a;
	// Dust on top, mud thrown against the feet.
	vec3 up = (vec4(NORMAL, 0.0) * VIEW_MATRIX).xyz;
	float dirt = ground_share * smoothstep(ground_height, 0.0, height - (cloud.g - 0.4) * 0.5) * 0.85;
	dirt = max(dirt, ground_share * 0.45 * smoothstep(0.55, 1.0, up.y) * smoothstep(0.30, 0.46, cloud.r));
	if (kind > GLASS) {
		dirt = 0.0;
	} else if (kind == GLASS) {
		dirt *= 0.4;
	}
	ALBEDO = mix(colour, ground_colour * (0.75 + 0.5 * picture.g), dirt);
	ROUGHNESS = clamp(mix(rough, 0.93, dirt), 0.05, 1.0);
	METALLIC = metal * (1.0 - dirt);
	SPECULAR = kind == DARK ? 0.05 : 0.45;
}
