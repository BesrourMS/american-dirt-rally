shader_type canvas_item;
// The picture behind a menu, out of focus and darkened.

uniform sampler2D screen : hint_screen_texture, repeat_disable, filter_linear_mipmap;
uniform vec4 tint : source_color = vec4(0.035, 0.045, 0.055, 0.52);
uniform float softness : hint_range(0.0, 6.0) = 3.2; // Which of the smaller copies of the picture is used.
uniform float greyness : hint_range(0.0, 1.0) = 0.35;

void fragment() {
	// A few taps around the point hide the squares of the small copy.
	vec2 reach = SCREEN_PIXEL_SIZE * exp2(softness) * 0.75;
	vec3 seen = textureLod(screen, SCREEN_UV, softness).rgb * 0.28;
	for (int i = 0; i < 8; i++) {
		float angle = float(i) * 0.785398;
		seen += textureLod(screen, SCREEN_UV + vec2(cos(angle), sin(angle)) * reach * (i % 2 == 0 ? 1.0 : 1.6), softness).rgb * 0.09;
	}
	seen = mix(seen, vec3(dot(seen, vec3(0.299, 0.587, 0.114))), greyness);
	float edge = length((SCREEN_UV - 0.5) * vec2(1.1, 1.0));
	COLOR = vec4(mix(seen, tint.rgb, clamp(tint.a + edge * edge * 0.5, 0.0, 1.0)), COLOR.a);
}
