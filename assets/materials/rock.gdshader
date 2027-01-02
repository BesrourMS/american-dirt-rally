shader_type spatial;
// Boulders, stones and hoodoos: the same rock as the cliffs of the land, laid on from three sides, so that no two of them look
// alike. COLOR = the rock's own shades (dark in its cracks), times the tint of this one.
render_mode diffuse_burley;

#include "ground.gdshaderinc"

uniform int rock_layer = 8; // One of the surfaces in ground.gdshaderinc.
uniform vec3 rock_tint : source_color = vec3(0.70, 0.68, 0.66);
uniform float picture_size = 0.45; // Of the rock's surface: 1 = as large as on the cliffs.
uniform int top_layer = 6; // What settles on it: sand, soil or moss.
uniform vec3 top_tint : source_color = vec3(0.50, 0.43, 0.35);
uniform float top_share : hint_range(0.0, 1.0) = 0.35;
uniform vec3 stain_tint : source_color = vec3(0.70, 0.62, 0.52); // Lichen, or iron.
uniform float stain_share : hint_range(0.0, 1.0) = 0.4;
uniform float relief = 1.0;

varying vec3 spot;
varying vec3 upright;

void vertex() {
	spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	upright = normalize(MODEL_NORMAL_MATRIX * NORMAL);
	COLOR.rgb = pow(COLOR.rgb, vec3(2.2));
}

void fragment() {
	vec3 n = normalize(upright);
	vec3 dx = dFdx(spot);
	vec3 dy = dFdy(spot);
	vec4 cloud = texture(macro, spot.xz * 0.05 + spot.y * 0.031);
	vec3 share = pow(abs(n), vec3(5.0));
	float facing = share.x / max(share.x + share.z, 0.0001);
	float level = smoothstep(0.50, 0.80, abs(n.y));
	Surface rock;
	if (level < 0.99) {
		rock = lay_steep(rock_layer, spot, dx, dy, facing, cloud.b, picture_size, rock_tint);
	}
	if (level > 0.01) {
		Surface over = lay_flat(rock_layer, spot.xz / picture_size, dx.xz / picture_size, dy.xz / picture_size, cloud.b, rock_tint);
		if (level > 0.99) { // Browsers cannot choose between two Surfaces with "?".
			rock = over;
		} else {
			rock = blend(rock, over, level, 0.25);
		}
	}
	rock.colour *= mix(vec3(1.0), stain_tint * 1.6, stain_share * smoothstep(0.34, 0.46, texture(macro, spot.xz * 0.23 + spot.y * 0.17).r));
	float dusty = top_share * smoothstep(0.45, 0.95, n.y + (cloud.g - 0.4) * 0.6);
	if (dusty > 0.01) {
		Surface top = lay_flat(top_layer, spot.xz, dx.xz, dy.xz, cloud.b, top_tint);
		rock = blend(rock, top, dusty, 0.12);
	}
	ALBEDO = rock.colour * COLOR.rgb;
	ROUGHNESS = rock.rough;
	SPECULAR = 0.4;
	AO = rock.open * clamp(COLOR.g * 1.25, 0.3, 1.0);
	AO_LIGHT_AFFECT = 0.25;
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(n + rock.bump * relief), 0.0)).xyz);
}
