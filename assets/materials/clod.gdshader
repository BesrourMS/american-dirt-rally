shader_type spatial;
// Lumps of earth that the tyres throw. COLOR = the ground they come from, times the shades of the lump.
render_mode diffuse_burley;

varying float shade;

void vertex() {
	shade = fract(sin(float(INSTANCE_ID) * 78.233) * 43758.5453) * 0.5 + 0.7;
	COLOR.rgb = pow(COLOR.rgb, vec3(1.6)); // The colours of the ground's own file are written for a plain material.
}

void fragment() {
	ALBEDO = COLOR.rgb * shade;
	ROUGHNESS = 0.95;
	SPECULAR = 0.25;
}
