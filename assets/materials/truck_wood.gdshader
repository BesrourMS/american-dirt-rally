shader_type spatial;
// Planks on a truck: weathered boards with the grain along the truck, dust in the grooves, mud where boots and wheels bring it.
// COLOR = how much sky a place sees, worked out by tools/truck_kit.py.
render_mode diffuse_burley;

uniform sampler2DArray prop_colour : source_color, repeat_enable, filter_linear_mipmap_anisotropic; // See tools/generate_prop_textures.py.
uniform sampler2DArray prop_normal : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D macro : repeat_enable, filter_linear_mipmap;
uniform float layer = 1.0; // The planks on the sheet.
uniform vec3 tint : source_color = vec3(0.62, 0.47, 0.32);
uniform vec3 dust : source_color = vec3(0.60, 0.52, 0.44);
uniform float dust_amount : hint_range(0.0, 1.0) = 0.5;
uniform float size = 1.3; // How often the picture fits into a metre.

varying vec3 local;
varying vec3 facing;

void vertex() {
	local = VERTEX;
	facing = NORMAL;
}

void fragment() {
	vec3 n = abs(normalize(facing));
	// The grain follows the board: along the truck, except on boards that lie across it.
	vec2 at = n.y > 0.6 ? vec2(local.x, local.z) : (n.x > 0.6 ? vec2(local.y, local.z) : vec2(local.y, local.x));
	at *= size;
	vec4 picture = texture(prop_colour, vec3(at, layer));
	vec2 tilt = texture(prop_normal, vec3(at, layer)).ag * 2.0 - 1.0;
	vec4 cloud = texture(macro, local.xz * 0.37 + local.y * 0.21);
	float open = COLOR.r;
	float board = dot(picture.rgb, vec3(0.333));
	vec3 colour = mix(vec3(board), picture.rgb, 0.4) * 2.1 * tint * mix(0.45, 1.0, open);
	float dirt = clamp(dust_amount * (0.25 + 1.6 * (cloud.r - 0.30) + 0.5 * smoothstep(0.8, 0.3, open)), 0.0, 0.85);
	ALBEDO = mix(colour, dust * (0.7 + 0.5 * board), dirt);
	ROUGHNESS = 0.84;
	SPECULAR = 0.3;
	AO = open;
	AO_LIGHT_AFFECT = 0.35;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * MODEL_MATRIX * vec4(n.y > 0.6 ? vec3(tilt.x, 0.0, tilt.y) : vec3(0.0, tilt.x, tilt.y), 0.0)).xyz * 0.6);
}
