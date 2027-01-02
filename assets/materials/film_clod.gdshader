shader_type spatial;
// Stones and lumps of earth from the tyres of the trucks in the intro. Like film_dust.gdshader, they fly by the clock.
// INSTANCE_CUSTOM = the speed one was thrown with (x, y, z) and the moment (w).
render_mode diffuse_burley;

uniform float clock = 0.0;
uniform float life = 1.1;

varying float shade;

mat3 tumble(vec3 axis, float angle) {
	float c = cos(angle);
	float s = sin(angle);
	vec3 t = axis * (1.0 - c);
	return mat3(
		vec3(t.x * axis.x + c, t.x * axis.y + s * axis.z, t.x * axis.z - s * axis.y),
		vec3(t.y * axis.x - s * axis.z, t.y * axis.y + c, t.y * axis.z + s * axis.x),
		vec3(t.z * axis.x + s * axis.y, t.z * axis.y - s * axis.x, t.z * axis.z + c));
}

void vertex() {
	float luck = fract(sin(float(INSTANCE_ID) * 78.233) * 43758.5453);
	float age = clock - INSTANCE_CUSTOM.w;
	vec3 flown = INSTANCE_CUSTOM.xyz * age + vec3(0.0, -4.9 * age * age, 0.0);
	float there = step(0.0, age) * step(age, life) * step(-0.25, flown.y); // It is gone once it has come down.
	vec3 axis = normalize(vec3(luck - 0.5, fract(luck * 5.0) - 0.5, fract(luck * 11.0) - 0.4));
	mat3 turned = tumble(axis, age * (6.0 + 26.0 * luck));
	VERTEX = turned * VERTEX * there * (0.35 + 1.3 * luck * luck);
	NORMAL = turned * NORMAL;
	VERTEX += flown; // The instances are not turned or scaled.
	shade = fract(luck * 3.0) * 0.5 + 0.7;
	COLOR.rgb = pow(COLOR.rgb, vec3(1.6));
}

void fragment() {
	ALBEDO = COLOR.rgb * shade;
	ROUGHNESS = 0.95;
	SPECULAR = 0.25;
}
