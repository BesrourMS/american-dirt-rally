shader_type canvas_item;
// Letters that have been driven through mud: a film from below, drops all over. The wind can bring them and blow them away
// again, grain by grain, and light can run over them. See GameLogo.

uniform sampler2D spatter : filter_linear_mipmap, repeat_enable;
uniform vec4 mud : source_color = vec4(0.30, 0.17, 0.085, 1.0);
uniform vec2 area = vec2(900.0, 170.0); // Size of the label, pixels.
uniform float strength : hint_range(0.0, 1.0) = 0.9;
uniform vec4 logo = vec4(0.0, 0.0, 900.0, 320.0); // Where the whole logo is on the screen: place and size in pixels.
uniform float gone : hint_range(0.0, 1.0) = 0.0; // How much of it the wind has taken, from the left to the right,
uniform bool comes = false; // or not brought yet: then the left is there first.
uniform float glint = -1.0; // Where a streak of light is, from 0 = left to 1 = right.
uniform vec3 ember : source_color = vec3(1.0, 0.72, 0.38); // The colour of the grains that fly.

varying vec2 place;
varying vec2 across; // The same for all letters: 0 to 1 over the logo.

void vertex() {
	place = VERTEX / area;
	across = ((MODEL_MATRIX * vec4(VERTEX, 0.0, 1.0)).xy - logo.xy) / logo.zw;
}

void fragment() {
	COLOR.rgb = mix(COLOR.rgb, mud.rgb, texture(spatter, place).r * strength);
	float streak = across.x - across.y * 0.18 - glint * 1.3 + 0.1;
	COLOR.rgb += vec3(1.0, 0.93, 0.80) * 0.75 * exp(-streak * streak * 260.0);
	if (gone > 0.0) {
		float grain = texture(spatter, across * vec2(5.0, 1.6)).r * 0.5 + texture(spatter, across * vec2(1.7, 0.7) + 0.37).r * 0.5;
		float edge = (comes ? 1.0 - across.x : across.x) * 0.55 + grain * 0.45 - (gone * 1.25 - 0.14);
		COLOR.rgb = mix(ember, COLOR.rgb, smoothstep(0.0, 0.14, edge));
		COLOR.a *= smoothstep(-0.02, 0.05, edge);
	}
}
