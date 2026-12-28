shader_type spatial;
// Paints the dirt road onto the terrain.
// UV2.x = metres past the road edge (negative on the road), UV2.y = metres from the centre line.
render_mode specular_disabled;

uniform sampler2D grass_texture : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D dirt_texture : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 grass_tint : source_color = vec3(1.0);
uniform vec3 dry_tint : source_color = vec3(1.0);
uniform vec3 dirt_tint : source_color = vec3(1.0);

varying vec2 ground;

void vertex() {
	ground = VERTEX.xz;
}

void fragment() {
	float edge = UV2.x;
	float side = abs(UV2.y);

	float patches = texture(grass_texture, ground * 0.006).g;
	float detail = texture(grass_texture, ground * 0.045).g;
	vec3 grass = mix(texture(grass_texture, ground * 0.24).rgb, texture(grass_texture, ground * 0.062).rgb, 0.4);
	grass *= mix(grass_tint, dry_tint, smoothstep(0.30, 0.48, patches * 0.7 + detail * 0.3)) * 1.25;

	vec3 dirt = mix(texture(dirt_texture, ground * 0.21).rgb, texture(dirt_texture, ground * 0.037).rgb, 0.45);
	dirt *= dirt_tint * 1.08;
	// Two packed wheel tracks with looser, paler dirt between and beside them.
	float tracks = 1.0 - smoothstep(0.25, 0.75, abs(side - 1.05));
	float loose = smoothstep(-1.6, -0.3, edge);
	dirt *= 1.0 - tracks * 0.20 + loose * 0.14;

	// Ragged border between road and grass.
	float ragged = (texture(grass_texture, ground * 0.11).g - 0.38) * 2.6;
	float on_grass = smoothstep(-0.35, 0.45, edge + ragged);
	vec3 colour = mix(dirt, grass, on_grass);
	// Worn soil shadow right at the lip.
	colour *= 1.0 - 0.22 * (1.0 - smoothstep(0.0, 0.9, abs(edge + ragged - 0.4)));

	ALBEDO = colour;
	ROUGHNESS = 1.0;
}
