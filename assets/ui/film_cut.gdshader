shader_type canvas_item;
// What covers the picture while one shot of the intro gives way to the next: dust that the wind drives across it, or a flash.

uniform sampler2D puffs : repeat_disable, filter_linear_mipmap; // assets/textures/dust.webp, 4 x 4 clouds.
uniform float cover : hint_range(0.0, 1.0) = 0.0; // How much of the picture is hidden.
uniform float travel = 0.0; // How far the dust has been driven, in widths of the screen.
uniform float ratio = 1.78; // Width by height of the screen.
uniform vec3 dark : source_color = vec3(0.47, 0.29, 0.165);
uniform vec3 bright : source_color = vec3(0.98, 0.76, 0.50);

// One layer of clouds that overlap each other.
vec2 layer(vec2 p, float seed) {
	vec2 cell = floor(p);
	float thick = 0.0;
	float light = 0.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 c = cell + vec2(float(x), float(y));
			float luck = fract(sin(dot(c, vec2(12.9898, 78.233)) + seed) * 43758.5453);
			vec2 middle = c + 0.5 + (vec2(luck, fract(luck * 7.0)) - 0.5) * 0.8;
			vec2 q = (p - middle) / 1.9 + 0.5;
			if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0) {
				float which = floor(fract(luck * 13.0) * 16.0);
				vec4 puff = textureLod(puffs, (q + vec2(mod(which, 4.0), floor(which / 4.0))) * 0.25, 1.5);
				thick += puff.a * (1.0 - thick);
				light += puff.b * puff.a * 0.5;
			}
		}
	}
	return vec2(thick, light);
}

void fragment() {
	vec2 p = (UV - 0.5) * vec2(ratio, 1.0);
	vec2 near = layer(p * 1.5 - vec2(travel * 2.4, travel * 0.2), 1.0);
	vec2 far = layer(p * 2.6 - vec2(travel * 3.0, -travel * 0.15), 9.0);
	float thick = clamp(near.x * 0.75 + far.x * 0.5, 0.0, 1.0);
	float light = clamp(near.y * 0.8 + far.y * 0.5, 0.0, 1.0);
	// The dust closes in from the edges of its clouds, until there is nothing between them.
	float shown = smoothstep(1.0 - cover * 1.25, 1.35 - cover * 1.05, thick) * smoothstep(0.0, 0.25, cover);
	shown = mix(shown, 1.0, smoothstep(0.72, 1.0, cover));
	COLOR = vec4(mix(dark, bright, clamp(light * 1.1 + (0.5 - UV.y) * 0.25, 0.0, 1.0)), shown);
}
