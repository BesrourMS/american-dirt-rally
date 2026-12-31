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
uniform sampler2D grass_texture : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D dirt_texture : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D dirt_normal : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D grass_normal : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 grass_tint : source_color = vec3(1.0);
uniform vec3 dry_tint : source_color = vec3(1.0);
uniform vec3 dirt_tint : source_color = vec3(1.0);
uniform vec3 damp_tint : source_color = vec3(0.6, 0.5, 0.42);
uniform sampler2D patterns : repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 asphalt_tint : source_color = vec3(0.36, 0.35, 0.34);
uniform vec3 line_tint : source_color = vec3(0.78, 0.60, 0.18);
#ifdef MOUNTAINS
uniform vec2 cliff_slope = vec2(0.55, 0.80); // Slopes, in metres up per metre, where rock shows and takes over.
uniform vec3 cliff_tint : source_color = vec3(0.345, 0.315, 0.29);
uniform vec3 scree_tint : source_color = vec3(0.42, 0.365, 0.31);
uniform vec3 stain_tint : source_color = vec3(0.50, 0.265, 0.165); // Iron in the rock.
uniform vec2 treeline = vec2(80.0, 104.0); // Heights between which meadow turns into tundra.
uniform vec3 tundra_tint : source_color = vec3(0.93, 0.74, 0.46);
uniform float snow_line = 128.0;
#endif
#ifdef STEPPE
uniform vec2 cliff_slope = vec2(0.50, 0.80);
uniform sampler2D land_map : filter_linear, repeat_disable; // Red: red beds. Green: meadow. Blue: granite.
uniform vec2 land_size = vec2(1024.0, 704.0); // The stage's size, in metres.
uniform vec3 soil_tint : source_color = vec3(0.49, 0.41, 0.315);
uniform vec3 straw_tint : source_color = vec3(0.45, 0.445, 0.275);
uniform vec3 sage_tint : source_color = vec3(0.39, 0.44, 0.34);
uniform vec3 meadow_tint : source_color = vec3(0.285, 0.36, 0.165);
uniform vec3 red_tint : source_color = vec3(0.52, 0.235, 0.15);
uniform vec3 cap_tint : source_color = vec3(0.60, 0.40, 0.295); // The rim above the red beds.
uniform float cap_from = 44.0; // Its height above zero.
uniform vec3 granite_tint : source_color = vec3(0.47, 0.455, 0.45);
uniform float snow_line = 118.0;
#endif
#ifdef CANYON
uniform vec2 cliff_slope = vec2(0.50, 0.78);
uniform sampler2D land_map : filter_linear, repeat_disable; // Red: ploughed. Green: cotton. Blue: sorghum.
uniform vec2 land_size = vec2(1024.0, 704.0);
uniform vec2 canyon_edge = vec2(53.0, 58.5); // Heights between which the canyon turns into the plain.
uniform vec3 plain_soil : source_color = vec3(0.44, 0.285, 0.19);
uniform vec3 short_grass : source_color = vec3(0.56, 0.475, 0.27);
uniform vec3 green_grass : source_color = vec3(0.44, 0.405, 0.215);
uniform vec3 caliche_tint : source_color = vec3(0.80, 0.735, 0.62); // The chalky crust under the plain, and its roads.
uniform vec3 sandstone_tint : source_color = vec3(0.64, 0.415, 0.265);
uniform vec3 shale_tint : source_color = vec3(0.665, 0.42, 0.27);
uniform vec3 lavender_tint : source_color = vec3(0.485, 0.385, 0.375);
uniform vec3 red_tint : source_color = vec3(0.53, 0.262, 0.172);
uniform vec3 gypsum_tint : source_color = vec3(0.90, 0.82, 0.74);
#endif
#ifdef DESERT
uniform vec2 cliff_slope = vec2(0.62, 0.95);
uniform sampler2D land_map : filter_linear, repeat_disable; // Red: the dry lake. Green: badlands. Blue: granite.
uniform vec2 land_size = vec2(1024.0, 704.0);
uniform vec3 gravel_tint : source_color = vec3(0.72, 0.585, 0.43);
uniform vec3 varnish_tint : source_color = vec3(0.56, 0.425, 0.315); // Pebbles that have lain in the sun for ages.
uniform vec3 brush_tint : source_color = vec3(0.40, 0.385, 0.215);
uniform vec3 lake_tint : source_color = vec3(0.775, 0.685, 0.575);
uniform vec3 buff_tint : source_color = vec3(0.78, 0.655, 0.50); // The layers of the badlands ...
uniform vec3 pink_tint : source_color = vec3(0.70, 0.50, 0.40);
uniform vec3 green_tint : source_color = vec3(0.60, 0.565, 0.44);
uniform vec3 brown_tint : source_color = vec3(0.565, 0.375, 0.285);
uniform vec3 granite_tint : source_color = vec3(0.47, 0.355, 0.275);
uniform vec3 verbena_tint : source_color = vec3(0.72, 0.46, 0.62);
uniform vec3 sunflower_tint : source_color = vec3(0.86, 0.68, 0.22);
uniform vec2 layer_tilt = vec2(0.10, -0.07); // The layers are not level: metres up per metre east and south.
#endif
#ifdef SWAMP
uniform sampler2D land_map : filter_linear, repeat_disable; // Red: pines. Green: hammock. Blue: cypress.
uniform vec2 land_size = vec2(1024.0, 704.0);
uniform float water_level = 2.1; // Keep in step with the stage's Floodwater.
uniform vec3 sedge_tint : source_color = vec3(0.515, 0.485, 0.265); // Sawgrass, straw and green.
uniform vec3 green_tint : source_color = vec3(0.385, 0.43, 0.20);
uniform vec3 marl_tint : source_color = vec3(0.60, 0.565, 0.45); // Grey mud that settles out of the hard water ...
uniform vec3 algae_tint : source_color = vec3(0.52, 0.43, 0.25); // ... and the brown mats that grow over it.
uniform vec3 pine_tint : source_color = vec3(0.39, 0.34, 0.235);
uniform vec3 palmetto_tint : source_color = vec3(0.33, 0.40, 0.19);
uniform vec3 litter_tint : source_color = vec3(0.265, 0.222, 0.168);
uniform vec3 peat_tint : source_color = vec3(0.17, 0.135, 0.10);
uniform vec3 lime_tint : source_color = vec3(0.70, 0.672, 0.585); // Crushed limestone, of which all roads are made here.
#endif
#ifdef TRAIL
uniform vec3 mud_dark : source_color = vec3(0.17, 0.11, 0.07);
uniform vec3 mud_light : source_color = vec3(0.36, 0.25, 0.165);
uniform vec3 sand_tint : source_color = vec3(0.72, 0.58, 0.385);
uniform vec3 rock_tint : source_color = vec3(0.60, 0.53, 0.44);
#endif

varying vec2 ground;
varying vec3 normal_up;
varying float height;

void vertex() {
	ground = VERTEX.xz;
	normal_up = NORMAL;
	height = VERTEX.y;
	// The textures are laid flat over the land: their columns run along world X, their rows along Z.
	TANGENT = normalize(vec3(NORMAL.y, -NORMAL.x, 0.0));
	BINORMAL = normalize(vec3(0.0, -NORMAL.z, NORMAL.y));
}

void fragment() {
	float edge = UV2.x;
	float side = abs(UV2.y);

	// Three slow noises, read from the grass texture so no extra image is needed.
	float patches = texture(grass_texture, ground * 0.006).g;
	float detail = texture(grass_texture, ground * 0.045).g;
	float ragged = (texture(grass_texture, ground * 0.11).g - 0.38) * 2.6;

	vec3 grass = mix(texture(grass_texture, ground * 0.24).rgb, texture(grass_texture, ground * 0.062).rgb, 0.4);
	grass *= mix(grass_tint, dry_tint, smoothstep(0.30, 0.48, patches * 0.7 + detail * 0.3)) * 1.25;

#ifdef MOUNTAINS
	// Above the trees the grass turns short and russet, steep ground is bare rock in layers, and
	// snow stays where the land is high and not too steep.
	vec3 up = normalize(normal_up);
	float slope = sqrt(max(1.0 - up.y * up.y, 0.0)) / max(up.y, 0.1);
	grass = mix(vec3(dot(grass, vec3(0.35, 0.58, 0.07))), grass, 0.70); // Late summer: pale and dry.
	float alpine = smoothstep(treeline.x, treeline.y, height + (detail - 0.38) * 60.0);
	grass = mix(grass, vec3(dot(grass, vec3(0.4, 0.5, 0.1))) * tundra_tint * 1.35, alpine * 0.85);
	vec4 crag = texture(patterns, ground * 0.055);
	// From above the pattern would be drawn out on a cliff, so there it is laid on from the side.
	float facing = smoothstep(0.35, 0.65, abs(up.x) / max(abs(up.x) + abs(up.z), 0.001));
	vec4 wall = mix(texture(patterns, vec2(ground.x, height) * 0.055), texture(patterns, vec2(ground.y, height) * 0.055), facing);
	crag = mix(crag, wall, smoothstep(0.7, 1.1, slope));
	// Beds of lava and ash, of uneven thickness and not quite level.
	float bed = height * 0.16 + patches * 3.2 + detail * 0.5;
	float layers = texture(patterns, vec2(0.37, bed * 0.11)).b * 0.6 + texture(grass_texture, vec2(0.61, bed * 0.045)).g * 0.4;
	layers = smoothstep(0.30, 0.62, layers);
	float bare = smoothstep(cliff_slope.x, cliff_slope.y, slope + ragged * 0.22);
	// Dark gullies and pale buttresses, much larger than the cracks.
	float gully = mix(texture(patterns, vec2(ground.x * 0.011, height * 0.0035)).b, texture(patterns, vec2(ground.y * 0.011, height * 0.0035)).b, facing);
	float relief = mix(1.0, 0.55 + 0.80 * smoothstep(0.30, 0.75, gully), smoothstep(0.6, 1.0, slope));
	float cracks = mix(0.75, crag.b, 0.6);
	vec3 stone = mix(scree_tint * (0.62 + 0.55 * detail + 0.35 * crag.b), cliff_tint * (0.45 + 0.72 * cracks), smoothstep(0.75, 1.15, slope));
	stone = mix(stone * (0.80 + 0.32 * layers), stain_tint * (0.50 + 0.60 * cracks), 0.62 * smoothstep(0.40, 0.56, patches + 0.10 * layers));
	stone *= relief;
	grass = mix(grass, stone, bare);
	float snow = smoothstep(snow_line, snow_line + 14.0, height + (texture(grass_texture, ground * 0.0019).g - 0.38) * 260.0 + (detail - 0.38) * 26.0) * (1.0 - smoothstep(0.75, 1.15, slope));
	grass = mix(grass, vec3(0.86, 0.90, 0.96), snow);
#endif

#ifdef STEPPE
	vec3 up = normalize(normal_up);
	float slope = sqrt(max(1.0 - up.y * up.y, 0.0)) / max(up.y, 0.1);
	vec3 region = texture(land_map, (ground + (vec2(detail, patches) - 0.38) * 46.0) / land_size + 0.5).rgb;
	float shade = 0.55 + 1.15 * dot(grass, vec3(0.35, 0.58, 0.07));
	float straw = smoothstep(0.32, 0.46, patches * 0.6 + detail * 0.4);
	vec3 soil = mix(soil_tint, red_tint * 1.12, region.r * 0.85);
	vec3 steppe = mix(soil, mix(straw_tint, soil, region.r * 0.35), straw * 0.75);
	// Sagebrush that is too far away to be drawn as bushes still dots the land.
	float tufts = smoothstep(0.40, 0.52, texture(grass_texture, ground * 0.155).g * 0.55 + texture(grass_texture, ground * 0.083).g * 0.45);
	steppe = mix(steppe, sage_tint, tufts * mix(0.25, 0.85, smoothstep(50.0, 190.0, length(VERTEX))) * (1.0 - 0.35 * region.r));
	steppe = mix(steppe, meadow_tint * (0.75 + 0.5 * detail), region.g);
	grass = steppe * shade;
	// Rock, laid on from the side where it is steep, as in the mountains.
	float facing = smoothstep(0.35, 0.65, abs(up.x) / max(abs(up.x) + abs(up.z), 0.001));
	vec4 crag = texture(patterns, ground * 0.055);
	crag = mix(crag, mix(texture(patterns, vec2(ground.x, height) * 0.055), texture(patterns, vec2(ground.y, height) * 0.055), facing), smoothstep(0.7, 1.1, slope));
	float cracks = mix(0.78, crag.b, 0.55);
	float bed = height * 0.30 + detail * 0.8;
	float layers = smoothstep(0.30, 0.62, texture(patterns, vec2(0.37, bed * 0.11)).b * 0.6 + texture(grass_texture, vec2(0.61, bed * 0.045)).g * 0.4);
	float gully = mix(texture(patterns, vec2(ground.x * 0.024, height * 0.006)).b, texture(patterns, vec2(ground.y * 0.024, height * 0.006)).b, facing);
	float relief = mix(1.0, 0.62 + 0.62 * smoothstep(0.30, 0.75, gully), smoothstep(0.6, 1.0, slope));
	vec3 red_rock = mix(red_tint, red_tint * vec3(1.25, 1.45, 1.55), smoothstep(0.55, 0.9, layers)) * (0.62 + 0.42 * layers);
	red_rock = mix(red_rock, cap_tint * (0.72 + 0.38 * layers), smoothstep(-1.5, 1.5, height - cap_from + (detail - 0.38) * 8.0));
	vec3 pale_rock = soil_tint * (0.72 + 0.40 * layers);
	vec3 granite = granite_tint * (0.60 + 0.42 * gully + 0.25 * detail);
	vec3 stone = mix(mix(pale_rock, red_rock, smoothstep(0.15, 0.5, region.r)), granite, smoothstep(0.25, 0.6, region.b)) * (0.55 + 0.62 * cracks) * relief;
	grass = mix(grass, stone, smoothstep(cliff_slope.x, cliff_slope.y, slope + ragged * 0.20));
	float snow = region.b * smoothstep(snow_line, snow_line + 16.0, height + (texture(grass_texture, ground * 0.0024).g - 0.38) * 230.0) * (1.0 - smoothstep(0.9, 1.3, slope));
	grass = mix(grass, vec3(0.88, 0.91, 0.96), snow);
#endif

#ifdef CANYON
	vec3 up = normalize(normal_up);
	float slope = sqrt(max(1.0 - up.y * up.y, 0.0)) / max(up.y, 0.1);
	float in_canyon = 1.0 - smoothstep(canyon_edge.x, canyon_edge.y, height + (detail - 0.38) * 9.0);
	float shade = 0.55 + 1.15 * dot(grass, vec3(0.35, 0.58, 0.07));
	float straw = smoothstep(0.32, 0.46, patches * 0.6 + detail * 0.4);
	// The layers of the wall by height, not quite level: chalky crust, sandstone, coloured shale, and
	// red clay with white veins of gypsum.
	float bed = height + (patches - 0.38) * 9.0 + (detail - 0.38) * 2.4;
	float fine_bed = 0.5 + 0.5 * sin(bed * 2.7 + 1.7 * sin(bed * 0.9));
	vec3 clay = red_tint * (0.80 + 0.30 * fine_bed);
	clay = mix(clay, gypsum_tint, 0.85 * smoothstep(1.40, 1.72, sin(bed * 1.9) + sin(bed * 3.3 + 1.3)) * smoothstep(0.22, 0.55, slope));
	vec3 shale = mix(shale_tint, lavender_tint, smoothstep(-0.3, 0.5, sin(bed * 0.85 + 0.6))) * (0.86 + 0.24 * fine_bed);
	shale = mix(shale, gypsum_tint * vec3(0.86, 0.84, 0.82), 0.7 * smoothstep(0.80, 0.97, sin(bed * 0.85 + 2.9)));
	vec3 layered = mix(clay, shale, smoothstep(33.4, 34.8, bed));
	layered = mix(layered, sandstone_tint * (0.74 + 0.38 * fine_bed), smoothstep(46.6, 47.8, bed));
	layered = mix(layered, caliche_tint * (0.88 + 0.16 * fine_bed), smoothstep(57.2, 58.4, bed));
	// The plain and its fields. The furrows run along X, two metres apart, like the crops that grow in them.
	vec3 table = mix(plain_soil, mix(green_grass, short_grass, straw), 0.55 + 0.40 * smoothstep(0.30, 0.42, detail));
	vec3 field = texture(land_map, ground / land_size + 0.5).rgb * (1.0 - in_canyon);
	float rows_ = mix(0.5 - 0.5 * cos(ground.y * PI), 0.55, smoothstep(0.12, 0.55, fwidth(ground.y)));
	float specks = smoothstep(0.36, 0.60, mix(texture(patterns, ground * 0.42).r, 0.52, smoothstep(0.04, 0.3, fwidth(ground.x) + fwidth(ground.y))));
	table = mix(table, plain_soil * (0.72 + 0.34 * rows_), field.r);
	table = mix(table, mix(plain_soil * 0.9, mix(vec3(0.30, 0.25, 0.14), vec3(0.88, 0.845, 0.77), 0.15 + 0.65 * specks), smoothstep(0.25, 0.7, rows_)), field.g);
	table = mix(table, mix(vec3(0.26, 0.24, 0.10), vec3(0.445, 0.26, 0.155), smoothstep(0.2, 0.7, rows_ * 0.7 + specks * 0.4)), field.b);
	// Canyon floor: soil from the walls, and grass where it is level.
	vec3 floor_ = mix(layered * vec3(0.98, 0.98, 1.0), mix(green_grass, short_grass, straw) * vec3(1.02, 0.90, 0.85), (0.20 + 0.55 * smoothstep(0.30, 0.46, detail)) * (1.0 - smoothstep(0.16, 0.45, slope)));
	grass = mix(table, floor_, in_canyon) * shade;
	float facing = smoothstep(0.35, 0.65, abs(up.x) / max(abs(up.x) + abs(up.z), 0.001));
	vec4 crag = texture(patterns, ground * 0.055);
	crag = mix(crag, mix(texture(patterns, vec2(ground.x, height) * 0.055), texture(patterns, vec2(ground.y, height) * 0.055), facing), smoothstep(0.7, 1.1, slope));
	float cracks = mix(0.80, crag.b, 0.5);
	float gully = mix(texture(patterns, vec2(ground.x * 0.024, height * 0.006)).b, texture(patterns, vec2(ground.y * 0.024, height * 0.006)).b, facing);
	float relief = mix(1.0, 0.66 + 0.55 * smoothstep(0.30, 0.75, gully), smoothstep(0.6, 1.0, slope));
	grass = mix(grass, layered * (0.60 + 0.55 * cracks) * relief, smoothstep(cliff_slope.x, cliff_slope.y, slope + ragged * 0.18));
#endif

#ifdef DESERT
	vec3 up = normalize(normal_up);
	float slope = sqrt(max(1.0 - up.y * up.y, 0.0)) / max(up.y, 0.1);
	vec3 region = texture(land_map, (ground + (vec2(detail, patches) - 0.38) * 40.0) / land_size + 0.5).rgb;
	float speck = texture(patterns, ground * 0.31).r;
	float lit = dot(grass, vec3(0.35, 0.58, 0.07));
	// Sand and gravel, with a dark pavement of old pebbles in places, and brush and flowers from afar.
	float pavement = smoothstep(0.31, 0.52, patches * 0.65 + detail * 0.35);
	vec3 open_land = mix(gravel_tint, varnish_tint, pavement * (0.35 + 0.45 * speck)) * (0.80 + 0.34 * speck + 0.25 * lit);
	float distant = smoothstep(55.0, 200.0, length(VERTEX));
	float tufts = smoothstep(0.42, 0.52, texture(grass_texture, ground * 0.155).g * 0.55 + texture(grass_texture, ground * 0.083).g * 0.45);
	open_land = mix(open_land, brush_tint, tufts * mix(0.10, 0.62, distant) * (1.0 - smoothstep(0.5, 0.9, slope)));
	float bloom = smoothstep(0.40, 0.50, texture(grass_texture, ground * 0.0072 + 0.3).g) * (1.0 - pavement) * (1.0 - smoothstep(0.12, 0.35, slope));
	vec3 petals = mix(verbena_tint, sunflower_tint, smoothstep(0.36, 0.42, texture(grass_texture, ground * 0.0125 + 0.7).g));
	open_land = mix(open_land, petals, bloom * (0.20 + 0.30 * smoothstep(0.34, 0.46, texture(grass_texture, ground * 0.13).g)) * mix(0.55, 1.0, distant));
	// The bed of the lake, cracked into plates.
	vec4 plates = texture(patterns, ground * 0.115);
	vec3 lake = lake_tint * (0.88 + 0.16 * plates.b + 0.14 * patches) * mix(1.0, 0.74, (1.0 - smoothstep(0.16, 0.46, plates.b)) * (1.0 - distant));
	// Clay in thin tilted layers, bare on every slope.
	float bed = height + dot(ground, layer_tilt) + (patches - 0.38) * 7.0 + (detail - 0.38) * 1.6;
	float fine_bed = 0.5 + 0.5 * sin(bed * 2.9 + 1.6 * sin(bed * 0.8));
	vec3 clay = mix(buff_tint, pink_tint, smoothstep(-0.2, 0.6, sin(bed * 0.62)));
	clay = mix(clay, green_tint, smoothstep(0.45, 0.85, sin(bed * 0.41 + 1.9)));
	clay = mix(clay, brown_tint, 0.80 * smoothstep(0.72, 0.95, sin(bed * 0.93 + 0.4)));
	float rills = texture(patterns, vec2(ground.x + ground.y * 0.3, ground.y - ground.x * 0.3) * vec2(0.09, 0.05)).b;
	clay *= (0.80 + 0.22 * fine_bed) * mix(1.0, 0.72 + 0.42 * rills, smoothstep(0.25, 0.7, slope));
	// Granite under a brown varnish, paler where blocks have broken off.
	float facing = smoothstep(0.35, 0.65, abs(up.x) / max(abs(up.x) + abs(up.z), 0.001));
	vec4 crag = texture(patterns, ground * 0.055);
	crag = mix(crag, mix(texture(patterns, vec2(ground.x, height) * 0.055), texture(patterns, vec2(ground.y, height) * 0.055), facing), smoothstep(0.7, 1.1, slope));
	float cracks = mix(0.80, crag.b, 0.55);
	float blocks = texture(patterns, ground * 0.047).r * 0.6 + texture(patterns, ground * 0.13).r * 0.4;
	vec3 granite = granite_tint * mix(vec3(0.74), vec3(1.30, 1.28, 1.26), smoothstep(0.36, 0.64, blocks)) * (0.84 + 0.20 * crag.b);
	granite = mix(open_land * vec3(0.98, 0.96, 0.95), granite, smoothstep(0.18, 0.50, slope + ragged * 0.12));
	// Where clay or sandstone is a cliff, the wall is streaked and darker.
	float gully = mix(texture(patterns, vec2(ground.x * 0.024, height * 0.006)).b, texture(patterns, vec2(ground.y * 0.024, height * 0.006)).b, facing);
	clay = mix(clay, clay * vec3(0.95, 0.86, 0.78) * (0.60 + 0.50 * cracks) * (0.72 + 0.50 * smoothstep(0.30, 0.75, gully)), smoothstep(cliff_slope.x, cliff_slope.y, slope));
	grass = mix(mix(open_land, clay, smoothstep(0.30, 0.62, region.g)), granite, smoothstep(0.3, 0.7, region.b));
	grass = mix(grass, lake, smoothstep(0.35, 0.65, region.r));
#endif

#ifdef SWAMP
	vec3 region = texture(land_map, (ground + (vec2(detail, patches) - 0.38) * 34.0) / land_size + 0.5).rgb;
	float light_and_shade = 0.55 + 1.15 * dot(grass, vec3(0.35, 0.58, 0.07));
	float distant = smoothstep(16.0, 70.0, length(VERTEX)); // From here on no blades are drawn, only their colour.
	float blades = smoothstep(0.34, 0.52, texture(grass_texture, ground * 0.155).g * 0.55 + texture(grass_texture, ground * 0.083).g * 0.45);
	float above_water = height - water_level;
	vec3 sedge = mix(green_tint, sedge_tint, smoothstep(0.30, 0.48, patches * 0.6 + detail * 0.4)) * (0.86 + 0.26 * blades);
	vec3 wet_floor = mix(marl_tint, algae_tint, smoothstep(0.06, -0.08, above_water + (detail - 0.38) * 0.5));
	grass = mix(wet_floor, sedge, mix(0.30 + 0.45 * blades, 0.96, distant));
	grass = mix(grass, green_tint * (0.74 + 0.42 * blades), 0.85 * smoothstep(0.05, 0.28, above_water + (detail - 0.38) * 0.4)); // Short grass on the shoulders of the road.
	grass = mix(grass, mix(pine_tint, palmetto_tint, mix(0.45 * blades, 0.70, distant)), smoothstep(0.3, 0.7, region.r));
	grass = mix(grass, green_tint * (0.74 + 0.42 * blades), 0.7 * region.r * smoothstep(6.5, 3.0, edge + ragged));
	grass = mix(grass, mix(litter_tint, palmetto_tint * 0.8, 0.35 * blades), smoothstep(0.3, 0.7, region.g));
	grass = mix(grass, peat_tint * (0.8 + 0.5 * blades), smoothstep(0.3, 0.7, region.b));
	grass *= light_and_shade * mix(0.68, 1.0, smoothstep(-0.02, 0.22, above_water)); // Wet earth is darker.
#endif

	float pebbles = 1.0;
	vec3 fine = texture(dirt_texture, ground * 0.21).rgb;
	// The second, stretched layer breaks up the tiling. Reading it blurred (+3) keeps its pebbles from
	// showing up as boulders.
	vec3 dirt = mix(fine, texture(dirt_texture, ground * 0.037, 3.0).rgb, 0.45) * dirt_tint * 1.08;
#ifdef STEPPE
	dirt = mix(dirt, dot(dirt, vec3(0.4, 0.5, 0.1)) * red_tint * 2.3, region.r * 0.85); // Roads are made of the land they cross.
#endif
#ifdef CANYON
	dirt = dot(dirt, vec3(0.4, 0.5, 0.1)) * mix(caliche_tint * 1.75, red_tint * 2.0, in_canyon); // White roads above, red ones below.
#endif
#ifdef DESERT
	vec3 earth = mix(mix(gravel_tint * 1.06, clay, 0.38 * smoothstep(0.30, 0.62, region.g)), granite_tint * 1.30, 0.7 * smoothstep(0.3, 0.7, region.b));
	dirt = dot(dirt, vec3(0.4, 0.5, 0.1)) * earth * 2.05;
	pebbles = 1.0 - smoothstep(0.35, 0.65, region.r); // The clay of the lake is as smooth as a floor.
	dirt = mix(lake * vec3(0.93, 0.92, 0.91), dirt, pebbles);
#endif
#ifdef SWAMP
	vec3 earth = lime_tint * 1.05;
#ifdef TRAIL
	// Nobody has brought stone for the trail: it is made of the land it crosses.
	earth = mix(mix(marl_tint * 1.10, pine_tint, region.r), litter_tint * 1.2, smoothstep(0.3, 0.7, region.g));
	earth = mix(earth, peat_tint * 1.3, smoothstep(0.3, 0.7, region.b));
	earth = mix(earth, lime_tint * 1.05, smoothstep(0.0, -1.0, UV.y));
#endif
	dirt = dot(dirt, vec3(0.4, 0.5, 0.1)) * earth * 2.05 * mix(0.80, 1.0, smoothstep(-0.02, 0.25, above_water));
#endif
	// Two packed wheel tracks that wander a little, with loose gravel thrown up beside them.
	float wander = (detail - 0.38) * 1.4;
	float tracks = 1.0 - smoothstep(0.22, 0.72, abs(side - 1.05 + wander * 0.5));
	float gravel = smoothstep(-1.9, -0.5, edge) + 0.55 * (1.0 - smoothstep(0.0, 0.45, side));
	dirt = mix(dirt, dirt * damp_tint, tracks * 0.42);
	dirt *= 1.0 + clamp(gravel, 0.0, 1.0) * (0.10 + 0.5 * (fine.g - 0.40)) * pebbles;
	// Darker damp patches here and there.
	float damp = smoothstep(0.42, 0.50, patches * 0.6 + detail * 0.4);
	dirt = mix(dirt, dirt * damp_tint, 0.5 * damp);

	// Other kinds of ground, with ragged borders.
	vec4 pattern = texture(patterns, ground * 0.19);
	float shine = 0.0;
	float plain = 1.0;
#ifdef SWAMP
#ifndef TRAIL
	// Puddles left by the last shower, where the wheels have pressed the road down.
	float pool = smoothstep(0.43, 0.47, patches * 0.45 + detail * 0.50 + tracks * 0.035) * smoothstep(0.9994, 0.99985, normalize(normal_up).y) * smoothstep(-0.4, -1.4, edge + ragged * 0.4);
	dirt = mix(dirt, dirt * 0.45 + vec3(0.17, 0.18, 0.18), pool);
	shine = pool * 0.95;
#endif
#endif
	float asphalt = smoothstep(0.35, 0.65, COLOR.a + ragged * 0.22 * (1.0 - abs(COLOR.a * 2.0 - 1.0)));
	if (asphalt > 0.0) {
		vec3 tar = asphalt_tint * (0.45 + pattern.a) * (0.86 + 0.5 * patches);
		// A worn double line down the middle, and earth washed in from the sides.
		float line = smoothstep(0.025, 0.045, side) * (1.0 - smoothstep(0.13, 0.15, side));
		tar = mix(tar, line_tint * (0.6 + 0.6 * pattern.a), line * smoothstep(0.30, 0.42, detail) * 0.85);
		dirt = mix(dirt, mix(tar, dirt, 0.75 * smoothstep(-1.6, -0.2, edge + ragged * 0.8)), asphalt);
		plain *= 1.0 - asphalt;
	}
#ifdef TRAIL
	// Where a weight is neither 0 nor 1, noise turns the border into tongues and patches.
	vec3 undecided = 4.0 * COLOR.rgb * (1.0 - COLOR.rgb);
	vec3 kind = smoothstep(vec3(0.42), vec3(0.58), COLOR.rgb + undecided * (ragged * 0.75 + (pattern.r - 0.5) * 0.45));
	float mud = kind.r;
	float sand = kind.g;
	float rock = kind.b;
	dirt = mix(dirt, sand_tint * (0.72 + 0.42 * pattern.g) * (0.90 + 0.25 * detail), sand);
	dirt = mix(dirt, rock_tint * (0.35 + 0.95 * pattern.b) * (0.80 + 0.5 * detail), rock * 0.62);
	// Loose soil is only a little muddy: darker, with crumbs.
	dirt *= mix(vec3(1.0), vec3(0.66, 0.60, 0.56) * (0.7 + 0.7 * pattern.r), smoothstep(0.02, 0.2, COLOR.r) * (1.0 - mud));
	// Water stands in the soupy spots, where the ground is level. Those are the ones to avoid.
	float level_ground = smoothstep(0.988, 0.9995, normalize(normal_up).y);
	float puddle = mud * smoothstep(0.52, 0.86, UV.y + ragged * 0.22 + (pattern.r - 0.5) * 0.2) * level_ground;
	vec3 slop = mix(mud_dark, mud_light, pattern.r) * mix(1.2, 0.95, COLOR.r);
#ifdef SWAMP
	slop *= mix(vec3(1.0), vec3(0.34, 0.29, 0.25), smoothstep(0.3, 0.7, max(region.b, region.g))); // Black peat under trees.
#endif
	dirt = mix(dirt, mix(slop, mud_dark * 0.8, puddle), mud);
	shine = max(mud * mix(0.40, 0.15, pattern.r), puddle * 0.85);
	plain *= (1.0 - sand) * (1.0 - rock) * (1.0 - mud);
#endif

	// Ragged border between road and grass, plus a grassy crown where the road is narrow.
	float on_grass = smoothstep(-0.35, 0.45, edge + ragged);
	float crown = plain * (1.0 - smoothstep(3.2, 3.6, UV.x)) * (1.0 - smoothstep(0.05, 0.6, side + ragged * 0.5));
	on_grass = max(on_grass, crown * 0.6 * smoothstep(0.30, 0.46, detail));
	vec3 colour = mix(dirt, grass, on_grass);
	// Worn soil shadow right at the lip.
	colour *= 1.0 - 0.25 * (1.0 - smoothstep(0.0, 0.9, abs(edge + ragged - 0.4)));

	ALBEDO = colour;
	// Packed tracks and damp earth catch a little light; loose dirt and grass stay dull; mud shines.
	ROUGHNESS = mix(mix(0.96 - 0.10 * (tracks + damp) * plain, 0.12, shine), 1.0, on_grass);
	SPECULAR = mix(mix(0.10 + 0.12 * max(tracks, damp) * plain, 0.32, shine), 0.0, on_grass);
	NORMAL_MAP = mix(texture(dirt_normal, ground * 0.21).rgb, texture(grass_normal, ground * 0.24).rgb, on_grass);
	NORMAL_MAP_DEPTH = mix((0.8 + 0.5 * clamp(gravel, 0.0, 1.0)) * mix(0.35, 1.0, plain) * (1.0 - shine) * mix(0.25, 1.0, pebbles), mix(0.25, 0.6, pebbles), on_grass);
}
