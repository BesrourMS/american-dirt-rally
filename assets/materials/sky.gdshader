shader_type sky;
// The sky that tools/generate_skies.py has worked out: air that is brightest at the horizon, clouds in front of it, and the
// disc of the sun behind them. Both pictures are stretched towards the horizon, where most of what one sees is.
uniform sampler2D air : filter_linear, repeat_enable;
uniform sampler2D clouds : filter_linear, repeat_enable;
uniform float energy = 3.0; // Of a sun above the air. The Sun of the stage has what is left of it at the ground.
uniform float sun_size = 0.0055; // Half its width, radians. A little larger than life.

void sky() {
	float around = atan(EYEDIR.x, -EYEDIR.z) / TAU;
	float rise = asin(clamp(EYEDIR.y, -1.0, 1.0)) / (PI * 0.5);
	vec3 colour = textureLod(air, vec2(around, clamp(0.5 - 0.5 * sign(rise) * sqrt(abs(rise)), 0.005, 0.995)), 0.0).rgb;
	vec4 cloud = textureLod(clouds, vec2(around, clamp(1.0 - pow(max(rise, 0.0), 0.6), 0.001, 0.999)), 0.0);
	cloud = mix(cloud, vec4(0.0), smoothstep(0.004, -0.004, rise));
	cloud.rgb *= cloud.rgb * 4.0;
	if (LIGHT0_ENABLED && !AT_CUBEMAP_PASS) {
		float off = acos(clamp(dot(EYEDIR, LIGHT0_DIRECTION), -1.0, 1.0));
		float glare = 0.10 * exp(-off * 26.0) + 0.55 * exp(-off * 90.0);
		colour += LIGHT0_COLOR * (smoothstep(sun_size, sun_size * 0.86, off) * 40.0 + glare);
	}
	COLOR = (colour * (1.0 - cloud.a) + cloud.rgb) * energy;
}
