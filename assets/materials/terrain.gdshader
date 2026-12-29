shader_type spatial;
// Paints the dirt road onto the terrain.
// UV2.x = metres past the road edge (negative on the road), UV2.y = metres from the centre line,
// UV.x = half the road's width.
uniform sampler2D grass_texture : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D dirt_texture : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D dirt_normal : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D grass_normal : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 grass_tint : source_color = vec3(1.0);
uniform vec3 dry_tint : source_color = vec3(1.0);
uniform vec3 dirt_tint : source_color = vec3(1.0);
uniform vec3 damp_tint : source_color = vec3(0.6, 0.5, 0.42);

varying vec2 ground;

void vertex() {
	ground = VERTEX.xz;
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

	vec3 fine = texture(dirt_texture, ground * 0.21).rgb;
	// The second, stretched layer breaks up the tiling. Reading it blurred (+3) keeps its pebbles from
	// showing up as boulders.
	vec3 dirt = mix(fine, texture(dirt_texture, ground * 0.037, 3.0).rgb, 0.45) * dirt_tint * 1.08;
	// Two packed wheel tracks that wander a little, with loose gravel thrown up beside them.
	float wander = (detail - 0.38) * 1.4;
	float tracks = 1.0 - smoothstep(0.22, 0.72, abs(side - 1.05 + wander * 0.5));
	float gravel = smoothstep(-1.9, -0.5, edge) + 0.55 * (1.0 - smoothstep(0.0, 0.45, side));
	dirt = mix(dirt, dirt * damp_tint, tracks * 0.42);
	dirt *= 1.0 + clamp(gravel, 0.0, 1.0) * (0.10 + 0.5 * (fine.g - 0.40));
	// Darker damp patches here and there.
	float damp = smoothstep(0.42, 0.50, patches * 0.6 + detail * 0.4);
	dirt = mix(dirt, dirt * damp_tint, 0.5 * damp);

	// Ragged border between road and grass, plus a grassy crown where the road is narrow.
	float on_grass = smoothstep(-0.35, 0.45, edge + ragged);
	float crown = (1.0 - smoothstep(3.2, 3.6, UV.x)) * (1.0 - smoothstep(0.05, 0.6, side + ragged * 0.5));
	on_grass = max(on_grass, crown * 0.6 * smoothstep(0.30, 0.46, detail));
	vec3 colour = mix(dirt, grass, on_grass);
	// Worn soil shadow right at the lip.
	colour *= 1.0 - 0.25 * (1.0 - smoothstep(0.0, 0.9, abs(edge + ragged - 0.4)));

	ALBEDO = colour;
	// Packed tracks and damp earth catch a little light; loose dirt and grass stay dull.
	ROUGHNESS = mix(0.96 - 0.10 * tracks - 0.10 * damp, 1.0, on_grass);
	SPECULAR = mix(0.10 + 0.12 * max(tracks, damp), 0.0, on_grass);
	NORMAL_MAP = mix(texture(dirt_normal, ground * 0.21).rgb, texture(grass_normal, ground * 0.24).rgb, on_grass);
	NORMAL_MAP_DEPTH = mix(0.8 + 0.5 * clamp(gravel, 0.0, 1.0), 0.6, on_grass);
}
