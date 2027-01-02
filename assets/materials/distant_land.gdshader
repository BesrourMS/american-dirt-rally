shader_type spatial;
// The land beyond a stage: mountains, foothills, mesas. Its shape down to a few metres, the shadows its mountains cast and its
// forests come from a picture made by tools/generate_horizons.py; what it is made of from the ground surfaces.
render_mode diffuse_burley, specular_disabled;

#include "ground.gdshaderinc"

uniform sampler2D land : repeat_disable, filter_linear_mipmap_anisotropic; // Normal (red, green), sunlight, forest.
uniform float land_size = 6400.0;
uniform int plain_layer = 4;
uniform vec3 plain_tint : source_color = vec3(0.45, 0.44, 0.31);
uniform vec3 other_tint : source_color = vec3(0.52, 0.47, 0.35); // Patches of it have this colour.
uniform int rock_layer = 8;
uniform vec3 rock_tint : source_color = vec3(0.50, 0.48, 0.46);
uniform vec3 band_tint : source_color = vec3(0.50, 0.48, 0.46); // Every other layer of the rock.
uniform float band_height = 40.0; // Metres.
uniform vec3 scree_tint : source_color = vec3(0.48, 0.45, 0.41);
uniform vec3 forest_tint : source_color = vec3(0.17, 0.205, 0.145);
uniform vec2 rock_slope = vec2(0.55, 0.95); // Metres up per metre.
uniform vec2 snow = vec2(10000.0, 10100.0); // Heights between which it begins to stay.
uniform vec3 haze_tint : source_color = vec3(1.0);

varying vec3 spot;
varying float sunlit;

void vertex() {
	spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// The same surface at two sizes: as it is, near the border, and enlarged where that would only be noise.
Surface plain_at(int layer, vec3 tint, float coarse, float shuffle, vec2 dx, vec2 dy) {
	const float BIG = 11.0;
	Surface near;
	Surface far;
	if (coarse < 1.0) {
		near = lay_flat(layer, spot.xz, dx, dy, shuffle, tint);
	}
	if (coarse > 0.0) {
		far = lay_flat(layer, spot.xz / BIG, dx / BIG, dy / BIG, shuffle, tint);
	}
	// Browsers cannot choose between two Surfaces with "?".
	if (coarse <= 0.0) {
		return near;
	}
	if (coarse >= 1.0) {
		return far;
	}
	return blend(near, far, coarse, 0.4);
}

void fragment() {
	vec4 shape = texture(land, spot.xz / land_size + 0.5);
	vec3 n = vec3(shape.r * 2.0 - 1.0, 0.0, shape.g * 2.0 - 1.0);
	n.y = sqrt(max(1.0 - dot(n.xz, n.xz), 0.02));
	float slope = length(n.xz) / n.y;
	vec3 dx = dFdx(spot);
	vec3 dy = dFdy(spot);
	float away = distance(spot, CAMERA_POSITION_WORLD);
	float coarse = smoothstep(50.0, 280.0, away);
	vec4 cloud = texture(macro, spot.xz * 0.0021);
	vec4 patches = texture(macro, spot.xz * 0.013);
	float mixed = smoothstep(0.32, 0.46, cloud.r * 0.55 + patches.r * 0.45);
	Surface ground = plain_at(plain_layer, mix(plain_tint, other_tint, mixed), coarse, patches.b, dx.xz, dy.xz);
	ground.colour *= 0.80 + 0.55 * patches.g;
	float rocky = smoothstep(rock_slope.x, rock_slope.y, slope + (patches.r - 0.38) * 1.6);
	float stony = smoothstep(rock_slope.x * 0.62, rock_slope.x, slope + (patches.b - 0.5) * 0.3) * (1.0 - shape.a);
	if (stony > 0.01) {
		ground = blend(ground, plain_at(SCREE, scree_tint, coarse, patches.b, dx.xz, dy.xz), stony, 0.3);
	}
	if (rocky > 0.01) {
		float facing = pow(abs(n.x), 3.0) / max(pow(abs(n.x), 3.0) + pow(abs(n.z), 3.0), 0.0001);
		float layer = spot.y / band_height + (cloud.g - 0.4) * 1.2 + (patches.r - 0.38) * 0.8;
		vec3 tint = mix(rock_tint, band_tint, smoothstep(0.35, 0.65, abs(fract(layer) * 2.0 - 1.0)));
		Surface rock = lay_steep(rock_layer, spot, dx, dy, facing, patches.b, mix(1.6, 14.0, coarse), tint);
		ground = blend(ground, rock, rocky, 0.25);
	}
	// Forest: seen from above and afar it is a dark, rough skin.
	float crowns = texture(macro, spot.xz * 0.031).a;
	vec3 wood = forest_tint * (0.55 + 0.9 * crowns) * (0.85 + 0.5 * (cloud.b - 0.4));
	ground.colour = mix(ground.colour, wood, shape.a * smoothstep(20.0, 260.0, away) * 0.92);
	float white = smoothstep(snow.x, snow.y, spot.y + (patches.r - 0.38) * 260.0 + (cloud.g - 0.45) * 60.0) * smoothstep(1.15, 0.70, slope + (crowns - 0.5) * 0.5);
	ground.colour = mix(ground.colour, vec3(0.74, 0.78, 0.84), white);
	ALBEDO = ground.colour * haze_tint;
	ROUGHNESS = 1.0;
	AO = mix(ground.open, 1.0, 0.4 * coarse);
	sunlit = mix(1.0, shape.b, smoothstep(90.0, 240.0, away));
	NORMAL = normalize((VIEW_MATRIX * vec4(normalize(n + ground.bump * 0.7), 0.0)).xyz);
}

void light() {
	float share = clamp(dot(NORMAL, LIGHT), 0.0, 1.0) * ATTENUATION;
	DIFFUSE_LIGHT += share * (LIGHT_IS_DIRECTIONAL ? sunlit : 1.0) * LIGHT_COLOR / PI;
}
