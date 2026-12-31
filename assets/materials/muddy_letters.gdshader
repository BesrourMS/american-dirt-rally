shader_type canvas_item;
// Letters that have been driven through mud: a film from below, drops all over.

uniform sampler2D spatter : filter_linear_mipmap, repeat_enable;
uniform vec4 mud : source_color = vec4(0.30, 0.17, 0.085, 1.0);
uniform vec2 area = vec2(900.0, 170.0); // Size of the label, pixels.
uniform float strength : hint_range(0.0, 1.0) = 0.9;

varying vec2 place;

void vertex() {
	place = VERTEX / area;
}

void fragment() {
	COLOR.rgb = mix(COLOR.rgb, mud.rgb, texture(spatter, place).r * strength);
}
