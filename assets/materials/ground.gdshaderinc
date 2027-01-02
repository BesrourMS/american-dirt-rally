// Reads the sixteen ground surfaces made by tools/generate_ground_textures.py, and blends them by their heights: stones stick
// out of the sand that runs in between them, and grass grows out of the cracks. Included by terrain.gdshaderinc and rock.gdshader.
uniform sampler2DArray ground_colour : source_color, repeat_enable, filter_linear_mipmap_anisotropic; // Alpha = height.
uniform sampler2DArray ground_normal : repeat_enable, filter_linear_mipmap_anisotropic; // Alpha = towards +U, green = towards +V.
uniform sampler2D macro : repeat_enable, filter_linear_mipmap; // Slow clouds: red 0.38 +- 0.06, green ridges, blue another cloud.

const int ROAD = 0;
const int GRAVEL = 1;
const int MUD = 2;
const int SAND = 3;
const int TURF = 4;
const int STRAW = 5;
const int SOIL = 6;
const int PAVEMENT = 7;
const int GRANITE = 8;
const int LAYERED = 9;
const int SCREE = 10;
const int FOREST = 11;
const int CLAY = 12;
const int SNOW = 13;
const int ASPHALT = 14;
const int LIMEROCK = 15;

// Tiles per metre.
const float FINENESS[16] = float[](0.333, 0.455, 0.333, 0.333, 0.50, 0.50, 0.417, 0.385, 0.20, 0.1667, 0.222, 0.50, 0.3125, 0.25, 0.385, 0.357);
// Roughness in the hollows and on the heights, occlusion in the hollows, strength of the relief.
const vec4 SURFACE[16] = vec4[](vec4(0.92, 0.84, 0.72, 1.0), vec4(0.92, 0.80, 0.45, 1.0), vec4(0.26, 0.55, 0.70, 0.9), vec4(0.94, 0.94, 0.80, 0.9),
	vec4(0.95, 0.86, 0.30, 0.8), vec4(0.95, 0.88, 0.35, 0.8), vec4(0.97, 0.93, 0.55, 1.0), vec4(0.92, 0.78, 0.60, 1.0),
	vec4(0.92, 0.76, 0.35, 1.0), vec4(0.94, 0.84, 0.40, 1.0), vec4(0.94, 0.82, 0.40, 1.0), vec4(0.96, 0.90, 0.50, 0.8),
	vec4(0.95, 0.82, 0.55, 1.0), vec4(0.75, 0.55, 0.80, 0.8), vec4(0.92, 0.78, 0.75, 0.8), vec4(0.93, 0.85, 0.72, 1.0));

struct Surface {
	vec3 colour;
	float height; // 0 to 1
	vec3 bump; // Added to the normal of the land, in the directions of the world.
	float rough;
	float open; // How much sky it sees.
};

// One surface, tinted. The picture is laid down twice, at places that change slowly with `shuffle`, and whichever stands higher
// covers the other: that way it never repeats. Phones mostly read only one, and both where they meet.
void read_surface(int layer, vec2 spot, vec2 dx, vec2 dy, float shuffle, out vec4 colour, out vec2 tilt) {
	float k = shuffle * 9.0;
	float first = floor(k);
	vec2 here = spot + sin(vec2(3.0, 7.0) * first);
	vec2 there = spot + sin(vec2(3.0, 7.0) * (first + 1.0));
#if CURRENT_RENDERER == RENDERER_MOBILE
	float turn = smoothstep(0.38, 0.62, k - first);
	if (turn <= 0.0 || turn >= 1.0) {
		vec2 only = turn <= 0.0 ? here : there;
		colour = textureGrad(ground_colour, vec3(only, float(layer)), dx, dy);
		tilt = textureGrad(ground_normal, vec3(only, float(layer)), dx, dy).ag * 2.0 - 1.0;
		return;
	}
#endif
	vec4 a = textureGrad(ground_colour, vec3(here, float(layer)), dx, dy);
	vec4 b = textureGrad(ground_colour, vec3(there, float(layer)), dx, dy);
#if CURRENT_RENDERER == RENDERER_MOBILE
	float t = turn;
#else
	float t = smoothstep(0.25, 0.75, k - first + (b.a - a.a) * 0.45);
#endif
	colour = mix(a, b, t);
	tilt = mix(textureGrad(ground_normal, vec3(here, float(layer)), dx, dy).ag, textureGrad(ground_normal, vec3(there, float(layer)), dx, dy).ag, t) * 2.0 - 1.0;
}

Surface finish_surface(int layer, vec4 colour, vec3 bump, vec3 tint) {
	vec4 s = SURFACE[layer];
	Surface y;
	y.colour = colour.rgb * tint * 2.0;
	y.height = colour.a;
	y.bump = bump * s.w;
	y.rough = mix(s.x, s.y, colour.a);
	y.open = mix(s.z, 1.0, smoothstep(0.0, 0.6, colour.a));
	return y;
}

// Seen from above, on level land.
Surface lay_flat(int layer, vec2 metres, vec2 dx, vec2 dy, float shuffle, vec3 tint) {
	float f = FINENESS[layer];
	vec4 colour;
	vec2 tilt;
	read_surface(layer, metres * f, dx * f, dy * f, shuffle, colour, tilt);
	return finish_surface(layer, colour, vec3(tilt.x, 0.0, tilt.y), tint);
}

// Laid on from the sides, where the land is steep. `size` > 1 enlarges the picture.
Surface lay_steep(int layer, vec3 metres, vec3 dx, vec3 dy, float facing, float shuffle, float size, vec3 tint) {
	float f = FINENESS[layer] / size;
	vec4 colour = vec4(0.0);
	vec3 bump = vec3(0.0);
	if (facing < 0.98) {
		vec4 c;
		vec2 t;
		read_surface(layer, vec2(metres.x, -metres.y) * f, vec2(dx.x, -dx.y) * f, vec2(dy.x, -dy.y) * f, shuffle, c, t);
		colour += c * (1.0 - facing);
		bump += vec3(t.x, -t.y, 0.0) * (1.0 - facing);
	}
	if (facing > 0.02) {
		vec4 c;
		vec2 t;
		read_surface(layer, vec2(metres.z, -metres.y) * f, vec2(dx.z, -dx.y) * f, vec2(dy.z, -dy.y) * f, shuffle, c, t);
		colour += c * facing;
		bump += vec3(0.0, -t.y, t.x) * facing;
	}
	return finish_surface(layer, colour, bump, tint);
}

// `share` = how much of `b` there should be. Its stones show first, its hollows last. A small `soft` makes a hard edge.
Surface blend(Surface a, Surface b, float share, float soft) {
	float ha = a.height + (1.0 - share) * (1.0 + soft);
	float hb = b.height + share * (1.0 + soft);
	float t = clamp((hb - ha) / (2.0 * soft) + 0.5, 0.0, 1.0);
	t = mix(t, share, step(share, 0.001) + step(0.999, share));
	return Surface(mix(a.colour, b.colour, t), mix(a.height, b.height, t), mix(a.bump, b.bump, t), mix(a.rough, b.rough, t), mix(a.open, b.open, t));
}
