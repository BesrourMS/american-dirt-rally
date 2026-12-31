// Paints roads and trails onto the terrain. Included by terrain.gdshader and, with TRAIL
// defined, by trail.gdshader, which adds the kinds of ground found only on trails. The
// _mountain versions define MOUNTAINS: tundra, bare rock and snow by height and slope. The
// _steppe versions define STEPPE: sagebrush, red beds, hay meadow and granite, from a map. The
// _canyon versions define CANYON: a farmed tableland, and below its edge canyon walls in layers.
// The _desert versions define DESERT: gravel plains, a dry lake, clay badlands and granite, from a map.
// The _swamp versions define SWAMP: flooded sawgrass prairie, pine islands, hammocks and cypress, from a map.
// UV2.x = metres past the road edge (negative on the road), UV2.y = metres from the centre line,
// UV.x = half the road's width, UV.y = how soupy soft ground is, or -1 on a road. COLOR = the kind of ground, see Ground.paint:
// red mud, green sand, blue rock, alpha asphalt.
// All tints are the average colour of what they paint; the pictures in ground.gdshaderinc bring the variation.
#include "res://assets/materials/ground.gdshaderinc"

uniform vec3 asphalt_tint : source_color = vec3(0.34, 0.335, 0.33);
uniform vec3 line_tint : source_color = vec3(0.72, 0.56, 0.20);
uniform vec3 road_tint : source_color = vec3(0.49, 0.42, 0.35);
uniform vec3 damp_tint : source_color = vec3(0.72, 0.68, 0.64); // Times the dry colour.
uniform vec3 turf_tint : source_color = vec3(0.37, 0.36, 0.28);
uniform vec3 straw_tint : source_color = vec3(0.57, 0.54, 0.44);
uniform vec3 soil_tint : source_color = vec3(0.42, 0.355, 0.29);
uniform vec3 litter_tint : source_color = vec3(0.32, 0.27, 0.22);
uniform float dryness = 0.0; // Moves the balance from green to straw.
#ifdef MOUNTAINS
uniform vec2 cliff_slope = vec2(0.55, 0.80); // Slopes, in metres up per metre, where rock shows and takes over.
uniform vec3 cliff_tint : source_color = vec3(0.44, 0.42, 0.405);
uniform vec3 scree_tint : source_color = vec3(0.46, 0.43, 0.40);
uniform vec3 stain_tint : source_color = vec3(0.50, 0.36, 0.28); // Iron in the rock.
uniform vec2 treeline = vec2(80.0, 104.0); // Heights between which meadow turns into tundra.
uniform vec3 tundra_tint : source_color = vec3(0.49, 0.40, 0.28);
uniform float snow_line = 128.0;
#endif
#ifdef STEPPE
uniform vec2 cliff_slope = vec2(0.50, 0.80);
uniform sampler2D land_map : filter_linear, repeat_disable; // Red: red beds. Green: meadow. Blue: granite.
uniform vec2 land_size = vec2(1024.0, 704.0); // The stage's size, in metres.
uniform vec3 sage_tint : source_color = vec3(0.40, 0.42, 0.35);
uniform vec3 red_tint : source_color = vec3(0.485, 0.315, 0.245);
uniform vec3 cap_tint : source_color = vec3(0.565, 0.45, 0.36); // The rim above the red beds.
uniform float cap_from = 44.0; // Its height above zero.
uniform vec3 granite_tint : source_color = vec3(0.47, 0.455, 0.445);
uniform float snow_line = 118.0;
#endif
#ifdef CANYON
uniform vec2 cliff_slope = vec2(0.50, 0.78);
uniform sampler2D land_map : filter_linear, repeat_disable; // Red: ploughed. Green: cotton. Blue: sorghum.
uniform vec2 land_size = vec2(1024.0, 704.0);
uniform vec2 canyon_edge = vec2(53.0, 58.5); // Heights between which the canyon turns into the plain.
uniform vec3 plain_soil : source_color = vec3(0.42, 0.29, 0.205);
uniform vec3 caliche_tint : source_color = vec3(0.70, 0.655, 0.575); // The chalky crust under the plain, and its roads.
uniform vec3 sandstone_tint : source_color = vec3(0.595, 0.45, 0.335);
uniform vec3 shale_tint : source_color = vec3(0.595, 0.445, 0.34);
uniform vec3 lavender_tint : source_color = vec3(0.47, 0.395, 0.38);
uniform vec3 red_tint : source_color = vec3(0.485, 0.32, 0.25);
uniform vec3 gypsum_tint : source_color = vec3(0.80, 0.74, 0.68);
#endif
#ifdef DESERT
uniform vec2 cliff_slope = vec2(0.62, 0.95);
uniform sampler2D land_map : filter_linear, repeat_disable; // Red: the dry lake. Green: badlands. Blue: granite.
uniform vec2 land_size = vec2(1024.0, 704.0);
uniform vec3 gravel_tint : source_color = vec3(0.62, 0.525, 0.42);
uniform vec3 varnish_tint : source_color = vec3(0.50, 0.405, 0.325); // Pebbles that have lain in the sun for ages.
uniform vec3 brush_tint : source_color = vec3(0.385, 0.375, 0.26);
uniform vec3 lake_tint : source_color = vec3(0.69, 0.625, 0.545);
uniform vec3 buff_tint : source_color = vec3(0.68, 0.59, 0.475); // The layers of the badlands ...
uniform vec3 pink_tint : source_color = vec3(0.61, 0.465, 0.385);
uniform vec3 green_tint : source_color = vec3(0.54, 0.51, 0.42);
uniform vec3 brown_tint : source_color = vec3(0.49, 0.36, 0.29);
uniform vec3 granite_tint : source_color = vec3(0.49, 0.405, 0.335);
uniform vec3 verbena_tint : source_color = vec3(0.58, 0.42, 0.50);
uniform vec3 sunflower_tint : source_color = vec3(0.70, 0.59, 0.30);
uniform vec2 layer_tilt = vec2(0.10, -0.07); // The layers are not level: metres up per metre east and south.
#endif
#ifdef SWAMP
uniform sampler2D land_map : filter_linear, repeat_disable; // Red: pines. Green: hammock. Blue: cypress.
uniform vec2 land_size = vec2(1024.0, 704.0);
uniform float water_level = 2.1; // Keep in step with the stage's Floodwater.
uniform vec3 sedge_tint : source_color = vec3(0.46, 0.44, 0.31); // Sawgrass, straw and green.
uniform vec3 marl_tint : source_color = vec3(0.50, 0.475, 0.40); // Grey mud that settles out of the hard water ...
uniform vec3 algae_tint : source_color = vec3(0.42, 0.365, 0.25); // ... and the brown mats that grow over it.
uniform vec3 pine_tint : source_color = vec3(0.38, 0.33, 0.255);
uniform vec3 palmetto_tint : source_color = vec3(0.31, 0.35, 0.21);
uniform vec3 peat_tint : source_color = vec3(0.21, 0.175, 0.14);
uniform vec3 lime_tint : source_color = vec3(0.63, 0.61, 0.555); // Crushed limestone, of which all roads are made here.
#endif
#ifdef TRAIL
uniform vec3 mud_dark : source_color = vec3(0.17, 0.125, 0.09);
uniform vec3 mud_light : source_color = vec3(0.33, 0.25, 0.185);
uniform vec3 sand_tint : source_color = vec3(0.64, 0.55, 0.42);
uniform vec3 rock_tint : source_color = vec3(0.52, 0.475, 0.42);
#endif

varying vec3 land_normal;
varying vec3 place;

void vertex() {
	place = VERTEX;
	land_normal = NORMAL;
}

void fragment() {
	vec2 ground = place.xz;
	float height = place.y;
	float edge = UV2.x;
	float side = abs(UV2.y);
	float away = length(VERTEX);
	vec3 px = dFdx(place);
	vec3 py = dFdy(place);
	vec2 gx = px.xz;
	vec2 gy = py.xz;

	// Slow clouds of several sizes. All borders and mixtures hang on them.
	vec4 wide = texture(macro, ground * 0.0061);
	vec4 fine_cloud = texture(macro, ground * 0.047);
	float patches = wide.r;
	float detail = fine_cloud.r;
	float ragged = (texture(macro, ground * 0.13).r - 0.38) * 5.0;
	float shuffle = texture(macro, ground * 0.0113 + 0.37).b;
	// Broad patches of lighter and darker, warmer and cooler ground, which carry the eye into the distance.
	float broad = texture(macro, ground * 0.0023 + 0.11).b;
	vec3 mood = mix(vec3(0.86, 0.88, 0.90), vec3(1.13, 1.09, 1.03), clamp(broad * 0.65 + wide.b * 0.35, 0.0, 1.0));

	vec3 up = normalize(land_normal);
	float slope = sqrt(max(1.0 - up.y * up.y, 0.0)) / max(up.y, 0.1);
	float facing = smoothstep(0.35, 0.65, abs(up.x) / max(abs(up.x) + abs(up.z), 0.001));

	// ---------------------------------------------------------------- the land
	float straw_share = smoothstep(0.30, 0.46, patches * 0.6 + detail * 0.4 + dryness);
	Surface land;

#if !defined(MOUNTAINS) && !defined(STEPPE) && !defined(CANYON) && !defined(DESERT) && !defined(SWAMP)
	land = lay_flat(TURF, ground, gx, gy, shuffle, turf_tint * mood);
	if (straw_share > 0.01) {
		land = blend(land, lay_flat(STRAW, ground, gx, gy, shuffle, straw_tint * mood), straw_share * 0.85, 0.35);
	}
	float worn = smoothstep(0.30, 0.90, slope + ragged * 0.12) + smoothstep(1.4, 0.2, edge + ragged * 0.9) * 0.75;
	if (worn > 0.01) {
		land = blend(land, lay_flat(SOIL, ground, gx, gy, shuffle, soil_tint * mood), clamp(worn, 0.0, 1.0), 0.25);
	}
#endif

#ifdef MOUNTAINS
	// Meadow with straw in it, and needles where the trees stand close. Above the trees the grass turns short and
	// russet, steep ground is rubble and bare rock, and snow stays where the land is high and not too steep.
	float alpine = smoothstep(treeline.x, treeline.y, height + (detail - 0.38) * 90.0);
	land = lay_flat(TURF, ground, gx, gy, shuffle, mix(turf_tint, tundra_tint * 0.8, alpine) * mood);
	if (straw_share > 0.01) {
		land = blend(land, lay_flat(STRAW, ground, gx, gy, shuffle, mix(straw_tint, tundra_tint, alpine * 0.8) * mood), straw_share, 0.35);
	}
	float needles = smoothstep(0.52, 0.72, fine_cloud.b * 0.55 + wide.b * 0.45) * (1.0 - alpine) * smoothstep(1.5, 5.0, edge);
	if (needles > 0.01) {
		land = blend(land, lay_flat(FOREST, ground, gx, gy, shuffle, litter_tint * mood), needles * 0.85, 0.3);
	}
	float loose = max(smoothstep(0.34, 0.62, slope + ragged * 0.12), 0.75 * smoothstep(1.4, 0.2, edge + ragged * 0.9));
	float bare = smoothstep(cliff_slope.x, cliff_slope.y, slope + ragged * 0.12);
	if (loose > 0.01 && bare < 0.99) {
		vec3 rubble = mix(soil_tint, scree_tint, smoothstep(0.3, 0.7, slope));
		int kind = slope > 0.42 ? SCREE : SOIL;
		land = blend(land, lay_flat(kind, ground, gx, gy, shuffle, rubble * mood), loose, 0.25);
	}
	if (bare > 0.01) {
		// Beds of lava and ash, of uneven thickness and not quite level, stained by iron.
		float bed = height * 0.16 + patches * 6.0 + detail * 1.2;
		float layers = texture(macro, vec2(0.37, bed * 0.019)).b;
		vec3 stone = mix(cliff_tint, stain_tint, 0.75 * smoothstep(0.42, 0.62, wide.b * 0.6 + layers * 0.4)) * mix(0.78, 1.22, layers);
		Surface wall = lay_steep(GRANITE, place, px, py, facing, shuffle, 1.0, stone);
		Surface crag = lay_steep(GRANITE, place + 7.0, px, py, facing, shuffle, 7.0, vec3(0.5)); // The same rock, seven times as large.
		wall.colour *= mix(0.60, 1.45, dot(crag.colour, vec3(0.333)));
		wall.bump = wall.bump * 0.8 + crag.bump * 0.9;
		wall.open *= mix(0.65, 1.0, crag.open);
		land = blend(land, wall, bare, 0.2);
	}
	float snow = smoothstep(snow_line, snow_line + 14.0, height + (wide.b - 0.5) * 95.0 + (detail - 0.38) * 60.0) * (1.0 - smoothstep(0.75, 1.15, slope));
	if (snow > 0.01) {
		land = blend(land, lay_flat(SNOW, ground, gx, gy, shuffle, vec3(0.74, 0.78, 0.84)), snow, 0.12);
	}
#endif

#ifdef STEPPE
	vec3 region = texture(land_map, (ground + (vec2(detail, patches) - 0.38) * 60.0) / land_size + 0.5).rgb;
	vec3 earth_tint = mix(soil_tint, red_tint, region.r * 0.9);
	land = lay_flat(SOIL, ground, gx, gy, shuffle, earth_tint * mood);
	land = blend(land, lay_flat(STRAW, ground, gx, gy, shuffle, mix(straw_tint, red_tint * 1.2, region.r * 0.35) * mood), straw_share * (0.95 - 0.35 * region.r) * (1.0 - smoothstep(0.35, 0.7, slope)), 0.35);
	if (region.g > 0.01) {
		land = blend(land, lay_flat(TURF, ground, gx, gy, shuffle, turf_tint * mood), region.g, 0.3);
	}
	// Sagebrush that is too far away to be drawn as bushes still dots the land.
	float tufts = smoothstep(0.38, 0.50, texture(macro, ground * 0.155).r * 0.55 + texture(macro, ground * 0.083).r * 0.45);
	land.colour = mix(land.colour, sage_tint * mood, tufts * 0.75 * smoothstep(60.0, 220.0, away) * (1.0 - 0.35 * region.r) * (1.0 - region.g));
	float worn = 0.8 * smoothstep(1.4, 0.2, edge + ragged * 0.9);
	if (worn > 0.01) {
		land = blend(land, lay_flat(GRAVEL, ground, gx, gy, shuffle, earth_tint * mood), worn, 0.25);
	}
	float bare = smoothstep(cliff_slope.x, cliff_slope.y, slope + ragged * 0.12);
	if (bare > 0.01) {
		float bed = height * 0.30 + detail * 1.4;
		float layers = texture(macro, vec2(0.37, bed * 0.021)).b;
		vec3 red_rock = mix(red_tint, red_tint * vec3(1.35, 1.6, 1.75), smoothstep(0.55, 0.75, layers)) * mix(0.80, 1.18, layers);
		red_rock = mix(red_rock, cap_tint * mix(0.85, 1.15, layers), smoothstep(-1.5, 1.5, height - cap_from + (detail - 0.38) * 14.0));
		vec3 stone = mix(soil_tint * mix(0.9, 1.25, layers), red_rock, smoothstep(0.15, 0.5, region.r));
		float is_granite = smoothstep(0.25, 0.6, region.b);
		stone = mix(stone, granite_tint * mix(0.85, 1.15, wide.b), is_granite);
		int kind = is_granite > 0.5 ? GRANITE : LAYERED;
		Surface wall = lay_steep(kind, place, px, py, facing, shuffle, 1.0, stone);
		Surface crag = lay_steep(kind, place + 7.0, px, py, facing, shuffle, 6.0, vec3(0.5));
		wall.colour *= mix(0.62, 1.40, dot(crag.colour, vec3(0.333)));
		wall.bump = wall.bump * 0.8 + crag.bump * 0.9;
		wall.open *= mix(0.65, 1.0, crag.open);
		land = blend(land, wall, bare, 0.2);
	}
	float snow = region.b * smoothstep(snow_line, snow_line + 16.0, height + (wide.b - 0.5) * 90.0 + (detail - 0.38) * 60.0) * (1.0 - smoothstep(0.9, 1.3, slope));
	if (snow > 0.01) {
		land = blend(land, lay_flat(SNOW, ground, gx, gy, shuffle, vec3(0.74, 0.78, 0.84)), snow, 0.12);
	}
#endif

#ifdef CANYON
	float in_canyon = 1.0 - smoothstep(canyon_edge.x, canyon_edge.y, height + (detail - 0.38) * 14.0);
	// The layers of the wall by height, not quite level: chalky crust, sandstone, coloured shale, and
	// red clay with white veins of gypsum.
	float bed = height + (patches - 0.38) * 14.0 + (detail - 0.38) * 3.5;
	float fine_bed = 0.5 + 0.5 * sin(bed * 2.7 + 1.7 * sin(bed * 0.9));
	vec3 clay = red_tint * (0.86 + 0.24 * fine_bed);
	float veins = smoothstep(1.40, 1.72, sin(bed * 1.9) + sin(bed * 3.3 + 1.3)) * smoothstep(0.22, 0.55, slope) * smoothstep(0.30, 0.42, detail);
	clay = mix(clay, gypsum_tint, 0.62 * veins);
	vec3 shale = mix(shale_tint, lavender_tint, smoothstep(-0.3, 0.5, sin(bed * 0.85 + 0.6))) * (0.88 + 0.20 * fine_bed);
	shale = mix(shale, gypsum_tint * 0.85, 0.55 * smoothstep(0.80, 0.97, sin(bed * 0.85 + 2.9)));
	vec3 layered = mix(clay, shale, smoothstep(33.4, 34.8, bed));
	layered = mix(layered, sandstone_tint * (0.80 + 0.30 * fine_bed), smoothstep(46.6, 47.8, bed));
	layered = mix(layered, caliche_tint * (0.88 + 0.16 * fine_bed), smoothstep(57.2, 58.4, bed));
	// Soil and straw, on the plain and on the floor of the canyon.
	vec3 earth_tint = mix(plain_soil, layered, in_canyon);
	land = lay_flat(SOIL, ground, gx, gy, shuffle, earth_tint * mood);
	float grown = mix(0.55 + 0.40 * smoothstep(0.32, 0.42, detail), 0.10 + 0.62 * smoothstep(0.34, 0.44, detail), in_canyon) * (1.0 - smoothstep(0.16, 0.45, slope));
	if (grown > 0.01) {
		vec3 pasture = mix(turf_tint, straw_tint, straw_share) * mix(vec3(1.0), vec3(1.05, 0.90, 0.80), in_canyon);
		land = blend(land, lay_flat(STRAW, ground, gx, gy, shuffle, pasture * mood), grown, 0.35);
	}
	// The fields of the plain. The furrows run along X, two metres apart, like the crops that grow in them.
	vec3 field = texture(land_map, ground / land_size + 0.5).rgb * (1.0 - in_canyon);
	float farmed = max(field.r, max(field.g, field.b));
	if (farmed > 0.01) {
		float blur = smoothstep(0.12, 0.55, fwidth(ground.y));
		float rows_ = mix(0.5 - 0.5 * cos(ground.y * PI), 0.55, blur);
		float specks = smoothstep(0.42, 0.60, mix(texture(macro, ground * 0.42).a, 0.52, smoothstep(0.04, 0.3, fwidth(ground.x) + fwidth(ground.y))));
		Surface tilled = lay_flat(SOIL, ground, gx, gy, shuffle, plain_soil * (0.74 + 0.32 * rows_));
		tilled.bump.z -= sin(ground.y * PI) * 0.38 * (1.0 - blur);
		tilled.open *= 0.72 + 0.28 * rows_;
		tilled.colour = mix(tilled.colour, mix(vec3(0.075, 0.055, 0.025), vec3(0.64, 0.60, 0.52), 0.12 + 0.60 * specks), field.g * smoothstep(0.25, 0.7, rows_));
		tilled.colour = mix(tilled.colour, mix(vec3(0.055, 0.050, 0.018), vec3(0.155, 0.068, 0.030), smoothstep(0.2, 0.7, rows_ * 0.7 + specks * 0.4)), field.b);
		land = blend(land, tilled, farmed, 0.2);
	}
	float worn = 0.8 * smoothstep(1.4, 0.2, edge + ragged * 0.9);
	if (worn > 0.01) {
		land = blend(land, lay_flat(GRAVEL, ground, gx, gy, shuffle, mix(caliche_tint, red_tint * 1.15, in_canyon) * mood), worn, 0.25);
	}
	float rubble = smoothstep(0.30, 0.52, slope + ragged * 0.10);
	float bare = smoothstep(cliff_slope.x, cliff_slope.y, slope + ragged * 0.10);
	if (rubble > 0.01 && bare < 0.99) {
		land = blend(land, lay_flat(SCREE, ground, gx, gy, shuffle, layered * mood), rubble * 0.85, 0.25);
	}
	if (bare > 0.01) {
		Surface wall = lay_steep(LAYERED, place, px, py, facing, shuffle, 1.0, layered * mix(0.92, 1.08, wide.b));
		Surface crag = lay_steep(LAYERED, place + 7.0, px, py, facing, shuffle, 4.0, vec3(0.5));
		wall.colour *= mix(0.66, 1.34, dot(crag.colour, vec3(0.333)));
		wall.bump = wall.bump * 0.8 + crag.bump * 0.9;
		wall.open *= mix(0.65, 1.0, crag.open);
		land = blend(land, wall, bare, 0.2);
	}
#endif

#ifdef DESERT
	vec3 region = texture(land_map, (ground + (vec2(detail, patches) - 0.38) * 55.0) / land_size + 0.5).rgb;
	// Sand and gravel, with a dark pavement of old pebbles in places, and brush and flowers from afar.
	float pavement = smoothstep(0.33, 0.47, patches * 0.65 + detail * 0.35);
	land = lay_flat(SOIL, ground, gx, gy, shuffle, gravel_tint * mood);
	land = blend(land, lay_flat(PAVEMENT, ground, gx, gy, shuffle, mix(gravel_tint, varnish_tint, pavement) * mood), 0.30 + 0.65 * pavement, 0.3);
	float distant = smoothstep(55.0, 220.0, away);
	float tufts = smoothstep(0.39, 0.50, texture(macro, ground * 0.155).r * 0.55 + texture(macro, ground * 0.083).r * 0.45);
	land.colour = mix(land.colour, brush_tint * mood, tufts * 0.55 * distant * (1.0 - smoothstep(0.5, 0.9, slope)));
	float bloom = smoothstep(0.41, 0.50, texture(macro, ground * 0.0072 + 0.3).r) * (1.0 - pavement) * (1.0 - smoothstep(0.12, 0.35, slope));
	vec3 petals = mix(verbena_tint, sunflower_tint, smoothstep(0.36, 0.42, texture(macro, ground * 0.0125 + 0.7).r));
	land.colour = mix(land.colour, petals, bloom * 0.32 * smoothstep(0.36, 0.48, texture(macro, ground * 0.13).r) * distant);
	vec3 earth_tint = gravel_tint;
	// Clay in thin tilted layers, bare on every slope.
	if (region.g > 0.01) {
		float bed = height + dot(ground, layer_tilt) + (patches - 0.38) * 11.0 + (detail - 0.38) * 2.4;
		float fine_bed = 0.5 + 0.5 * sin(bed * 2.9 + 1.6 * sin(bed * 0.8));
		vec3 clay = mix(buff_tint, pink_tint, smoothstep(-0.2, 0.6, sin(bed * 0.62)));
		clay = mix(clay, green_tint, smoothstep(0.45, 0.85, sin(bed * 0.41 + 1.9)));
		clay = mix(clay, brown_tint, 0.80 * smoothstep(0.72, 0.95, sin(bed * 0.93 + 0.4)));
		clay *= 0.86 + 0.20 * fine_bed;
		earth_tint = mix(earth_tint, clay, 0.38 * smoothstep(0.30, 0.62, region.g));
		Surface soft_clay = lay_flat(SOIL, ground, gx, gy, shuffle, clay * mood);
		float steep = smoothstep(0.35, 0.75, slope);
		if (steep > 0.01) {
			Surface wall = lay_steep(LAYERED, place, px, py, facing, shuffle, 1.4, clay);
			Surface crag = lay_steep(LAYERED, place + 7.0, px, py, facing, shuffle, 5.0, vec3(0.5));
			wall.colour *= mix(0.70, 1.30, dot(crag.colour, vec3(0.333)));
			wall.bump = wall.bump * 0.7 + crag.bump * 0.8;
			wall.open *= mix(0.7, 1.0, crag.open);
			soft_clay = blend(soft_clay, wall, steep, 0.3);
		}
		land = blend(land, soft_clay, smoothstep(0.30, 0.62, region.g), 0.25);
	}
	// Granite under a brown varnish, in blocks.
	float is_granite = smoothstep(0.3, 0.7, region.b);
	if (is_granite > 0.01) {
		earth_tint = mix(earth_tint, granite_tint * 1.15, 0.7 * is_granite);
		float rocky = smoothstep(0.18, 0.50, slope + ragged * 0.10) * is_granite;
		if (rocky > 0.01) {
			Surface blocks = lay_flat(SCREE, ground, gx, gy, shuffle, granite_tint * mood);
			float steep = smoothstep(0.55, 0.95, slope);
			if (steep > 0.01) {
				Surface wall = lay_steep(GRANITE, place, px, py, facing, shuffle, 1.0, granite_tint * mix(0.85, 1.15, wide.b));
				Surface crag = lay_steep(GRANITE, place + 7.0, px, py, facing, shuffle, 6.0, vec3(0.5));
				wall.colour *= mix(0.62, 1.40, dot(crag.colour, vec3(0.333)));
				wall.bump = wall.bump * 0.8 + crag.bump * 0.9;
				wall.open *= mix(0.65, 1.0, crag.open);
				blocks = blend(blocks, wall, steep, 0.2);
			}
			land = blend(land, blocks, rocky, 0.25);
		}
	}
	float worn = 0.7 * smoothstep(1.4, 0.2, edge + ragged * 0.9) * (1.0 - region.r);
	if (worn > 0.01) {
		land = blend(land, lay_flat(GRAVEL, ground, gx, gy, shuffle, earth_tint * mood), worn, 0.25);
	}
	// The bed of the lake, cracked into plates.
	float is_lake = smoothstep(0.35, 0.65, region.r);
	if (is_lake > 0.01) {
		land = blend(land, lay_flat(CLAY, ground, gx, gy, shuffle, lake_tint * mix(0.94, 1.05, wide.b)), is_lake, 0.2);
	}
#endif

#ifdef SWAMP
	vec3 region = texture(land_map, (ground + (vec2(detail, patches) - 0.38) * 50.0) / land_size + 0.5).rgb;
	float distant = smoothstep(16.0, 70.0, away); // From here on no blades are drawn, only their colour.
	float above_water = height - water_level;
	vec3 wet_floor = mix(marl_tint, algae_tint, smoothstep(0.06, -0.08, above_water + (detail - 0.38) * 0.8));
	land = lay_flat(SOIL, ground, gx, gy, shuffle, wet_floor * mood);
	float sedges = 0.35 + 0.45 * smoothstep(0.32, 0.46, detail);
	float shoulder = 0.85 * smoothstep(0.05, 0.28, above_water + (detail - 0.38) * 0.6); // Short grass on the shoulders of the road.
	land = blend(land, lay_flat(TURF, ground, gx, gy, shuffle, mix(mix(turf_tint, sedge_tint, straw_share), turf_tint, shoulder) * mood), max(max(sedges, shoulder), distant * 0.96), 0.3);
	float wood = max(region.r, max(region.g, region.b));
	if (wood > 0.01) {
		vec3 under = mix(mix(pine_tint, litter_tint, smoothstep(0.3, 0.7, region.g)), peat_tint, smoothstep(0.3, 0.7, region.b));
		land = blend(land, lay_flat(FOREST, ground, gx, gy, shuffle, under * mood), smoothstep(0.3, 0.7, wood), 0.3);
		land.colour = mix(land.colour, palmetto_tint * mood, 0.55 * distant * smoothstep(0.3, 0.7, max(region.r, region.g)));
	}
	// Wet earth is darker, and shines.
	float soaked = smoothstep(0.24, -0.02, above_water + (detail - 0.38) * 0.4);
	land.colour *= mix(1.0, 0.58, soaked);
	land.rough = mix(land.rough, 0.42, soaked * 0.8);
#endif

	// ---------------------------------------------------------------- the road
	int road_kind = ROAD;
	vec3 earth = road_tint;
#ifdef STEPPE
	earth = mix(road_tint, red_tint * 1.08, region.r * 0.85); // Roads are made of the land they cross.
#endif
#ifdef CANYON
	earth = mix(caliche_tint, red_tint * 1.08, in_canyon); // White roads above, red ones below.
	road_kind = in_canyon > 0.5 ? ROAD : LIMEROCK;
#endif
#ifdef DESERT
	earth = earth_tint * 1.03;
	if (region.r > 0.5) { // The clay of the lake is as smooth as a floor.
		road_kind = CLAY;
		earth = lake_tint * 0.95;
	}
#endif
#ifdef SWAMP
	earth = lime_tint;
	road_kind = LIMEROCK;
#ifdef TRAIL
	// Nobody has brought stone for the trail: it is made of the land it crosses.
	if (UV.y > -0.5) {
		earth = mix(mix(mix(marl_tint * 1.05, pine_tint, region.r), litter_tint * 1.1, smoothstep(0.3, 0.7, region.g)), peat_tint * 1.2, smoothstep(0.3, 0.7, region.b));
		road_kind = SOIL;
	}
#endif
#endif
	Surface road = land;
	float shine = 0.0;
	float plain = 1.0;
	float on_land = smoothstep(-0.55, 0.45, edge + ragged * 0.8);
	vec3 across = vec3(0.0); // The direction in which the distance from the middle grows.
	if (on_land < 0.995) {
		float broken = smoothstep(0.35, 0.65, fine_cloud.b);
		road = lay_flat(road_kind, ground, gx, gy, shuffle, earth * mix(0.92, 1.08, wide.b));
		// Two packed wheel tracks that wander a little, with loose gravel thrown up beside them.
		float wander = (detail - 0.38) * 2.0;
		float lane = side - 1.05 + wander * 0.4;
		float tracks = exp(-lane * lane * 7.0);
		float loose = clamp(smoothstep(-1.9, -0.4, edge + ragged * 0.35) + 0.50 * exp(-side * side * 9.0), 0.0, 1.0);
#ifdef DESERT
		loose *= 1.0 - region.r;
#endif
		if (loose > 0.01) {
			road = blend(road, lay_flat(GRAVEL, ground, gx, gy, shuffle, earth * 1.04), loose * (0.55 + 0.40 * broken), 0.22);
		}
		// The tracks are pressed in: their flanks catch the light.
		float d = side * 2.0;
		vec2 slope_side = vec2(dFdx(UV2.y), dFdy(UV2.y));
		float area = gx.x * gy.y - gx.y * gy.x;
		if (abs(area) > 1e-9) {
			vec2 way = vec2(slope_side.x * gy.y - slope_side.y * gx.y, slope_side.y * gx.x - slope_side.x * gy.x) / area;
			across = vec3(way.x, 0.0, way.y) / max(length(way), 0.5) * sign(UV2.y);
		}
		float rut = 0.5 + 0.5 * broken;
		road.bump -= across * (lane * 14.0 * tracks) * 0.055 * rut;
		road.open *= 1.0 - 0.18 * tracks * rut;
		road.colour *= mix(vec3(1.0), damp_tint, tracks * 0.45);
		road.rough -= 0.07 * tracks;
		// Darker damp patches here and there.
		float damp = smoothstep(0.40, 0.48, patches * 0.6 + detail * 0.4);
		road.colour *= mix(vec3(1.0), damp_tint, 0.7 * damp);
		road.rough -= 0.16 * damp * (1.0 - road.height);

#ifdef SWAMP
#ifndef TRAIL
		// Puddles left by the last shower, where the wheels have pressed the road down.
		float pool = smoothstep(0.415, 0.450, patches * 0.45 + detail * 0.50 + tracks * 0.035 + (0.5 - road.height) * 0.02) * smoothstep(0.9994, 0.99985, up.y) * smoothstep(-0.4, -1.4, edge + ragged * 0.4);
		road.colour *= mix(1.0, 0.36, pool);
		shine = pool;
#endif
#endif
		float asphalt = smoothstep(0.35, 0.65, COLOR.a + ragged * 0.12 * (1.0 - abs(COLOR.a * 2.0 - 1.0)));
		if (asphalt > 0.01) {
			Surface tar = lay_flat(ASPHALT, ground, gx, gy, shuffle, asphalt_tint * mix(0.85, 1.15, wide.b));
			// A worn double line down the middle, and earth washed in from the sides.
			float line = smoothstep(0.025, 0.045, side) * (1.0 - smoothstep(0.13, 0.15, side));
			tar.colour = mix(tar.colour, line_tint * (0.6 + 0.7 * tar.height), line * smoothstep(0.30, 0.42, detail) * 0.85 * smoothstep(0.2, 0.5, tar.height + broken * 0.4));
			tar.colour *= 1.0 - 0.16 * tracks;
			road = blend(tar, road, 1.0 - asphalt * (1.0 - 0.85 * smoothstep(-1.4, -0.1, edge + ragged * 0.8)), 0.25);
			plain *= 1.0 - asphalt;
		}
#ifdef TRAIL
		// Where a weight is neither 0 nor 1, noise turns the border into tongues and patches.
		vec3 undecided = 4.0 * COLOR.rgb * (1.0 - COLOR.rgb);
		vec3 kind = smoothstep(vec3(0.38), vec3(0.62), COLOR.rgb + undecided * ragged * 0.55);
		float is_mud = kind.r;
		float is_sand = kind.g;
		float is_rock = kind.b;
		if (is_sand > 0.01) {
			road = blend(road, lay_flat(SAND, ground, gx, gy, shuffle, sand_tint * mix(0.92, 1.08, wide.b)), is_sand, 0.2);
		}
		if (is_rock > 0.01) {
			road = blend(road, lay_flat(slope > 0.25 ? GRANITE : SCREE, ground, gx, gy, shuffle, rock_tint * mix(0.90, 1.10, wide.b)), is_rock * 0.85, 0.25);
		}
		// Loose soil is only a little muddy: darker, with crumbs.
		float crumbs = smoothstep(0.02, 0.2, COLOR.r) * (1.0 - is_mud);
		road.colour *= mix(vec3(1.0), vec3(0.72, 0.67, 0.63), crumbs);
		if (is_mud > 0.01) {
			// Water stands in the soupy spots, where the ground is level. Those are the ones to avoid.
			Surface slop = lay_flat(MUD, ground, gx, gy, shuffle, vec3(1.0));
			float level_ground = smoothstep(0.988, 0.9995, up.y);
			float puddle = smoothstep(0.52, 0.80, UV.y + ragged * 0.10 + (0.55 - slop.height) * 0.42) * level_ground;
			vec3 thick = mix(mud_dark, mud_light, smoothstep(0.25, 0.85, slop.height)) * mix(1.15, 0.95, COLOR.r);
#ifdef SWAMP
			thick *= mix(vec3(1.0), vec3(0.42, 0.37, 0.33), smoothstep(0.3, 0.7, max(region.b, region.g))); // Black peat under trees.
#endif
			slop.colour *= thick;
			slop.colour = mix(slop.colour, mud_dark * 0.55, puddle);
			road = blend(road, slop, is_mud, 0.2);
			shine = puddle * is_mud;
		}
		plain *= (1.0 - is_sand) * (1.0 - is_rock) * (1.0 - is_mud);
#endif
	}

	// Ragged border between road and grass, plus a grassy crown where the road is narrow.
	float crown = plain * (1.0 - smoothstep(3.2, 3.6, UV.x)) * (1.0 - smoothstep(0.05, 0.6, side + ragged * 0.35));
	on_land = max(on_land, crown * 0.6 * smoothstep(0.30, 0.44, detail));
	Surface top = blend(road, land, on_land, 0.22);

	vec3 normal = normalize(up + top.bump * (1.0 - shine));
	ALBEDO = clamp(top.colour, vec3(0.0), vec3(0.95));
	ROUGHNESS = clamp(mix(top.rough, 0.045, shine), 0.03, 1.0);
	SPECULAR = 0.42;
	AO = mix(top.open, 1.0, shine);
	AO_LIGHT_AFFECT = 0.35;
	NORMAL = normalize((VIEW_MATRIX * vec4(normal, 0.0)).xyz);
}
