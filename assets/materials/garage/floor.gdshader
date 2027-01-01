shader_type spatial;
// The floor of the garage: worn concrete with joints, oil, the marks of tyres, and the turntable in the middle.
render_mode diffuse_burley;

uniform sampler2DArray prop_colour : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2DArray prop_normal : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D macro : repeat_enable, filter_linear_mipmap;
uniform float turntable = 3.15; // Its radius, metres.
uniform float turned = 0.0; // How far it has turned, radians.
uniform vec3 stripe : source_color = vec3(0.86, 0.42, 0.10);

const float CONCRETE = 8.0;
const float STEEL = 5.0;

varying vec2 spot;

void vertex() {
	spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}

float line(float away, float width) {
	float soft = fwidth(away);
	return 1.0 - smoothstep(width, width + soft, abs(away));
}

void fragment() {
	float radius = length(spot);
	vec4 cloud = texture(macro, spot * 0.093 + 0.31);
	vec4 patches = texture(macro, spot * 0.031);
	vec4 stone = texture(prop_colour, vec3(spot / 2.5, CONCRETE));
	vec2 tilt = texture(prop_normal, vec3(spot / 2.5, CONCRETE)).ag * 2.0 - 1.0;
	vec3 colour = stone.rgb * mix(vec3(0.37, 0.34, 0.30), vec3(0.55, 0.51, 0.45), smoothstep(0.2, 0.5, patches.g));
	float rough = 0.62 + (cloud.b - 0.5) * 0.4;
	// Joints between the slabs.
	vec2 slab = abs(fract((spot + vec2(0.0, 1.2)) / 3.6 + 0.5) - 0.5) * 3.6;
	float joint = max(line(slab.x, 0.008), line(slab.y, 0.008));
	colour *= 1.0 - 0.6 * joint;
	// Oil and water have dried here, and made the floor smooth.
	float stain = smoothstep(0.42, 0.58, cloud.r + 0.10 * patches.r);
	colour *= 1.0 - 0.45 * stain;
	rough = mix(rough, 0.36, stain);
	// Tyre marks from the door to the turntable.
	vec2 way = normalize(vec2(-4.9, -7.2));
	float along = dot(spot, way);
	float across = dot(spot, vec2(-way.y, way.x));
	float lane = max(smoothstep(0.17, 0.10, abs(abs(across) - 0.78)), 0.7 * smoothstep(0.17, 0.10, abs(abs(across + 0.35) - 0.80)));
	colour *= 1.0 - 0.38 * lane * smoothstep(turntable, turntable + 0.5, along) * smoothstep(0.25, 0.55, cloud.g + 0.2);
	// The turntable: chequered plate in a steel ring, with a painted edge.
	float plate = 1.0 - smoothstep(turntable, turntable + fwidth(radius), radius);
	if (plate > 0.0) {
		vec2 own = mat2(vec2(cos(turned), sin(turned)), vec2(-sin(turned), cos(turned))) * spot;
		vec3 iron = texture(prop_colour, vec3(own / 1.5, STEEL)).rgb * vec3(0.30, 0.31, 0.32);
		vec2 cell = own * mat2(vec2(0.7071, 0.7071), vec2(-0.7071, 0.7071)) / 0.075;
		vec2 id = floor(cell);
		vec2 in_cell = fract(cell) - 0.5;
		in_cell = mod(id.x + id.y, 2.0) < 1.0 ? in_cell : in_cell.yx;
		float bump = 1.0 - smoothstep(0.7, 1.0, length(in_cell * vec2(2.3, 7.5)));
		bump *= 1.0 - smoothstep(0.2, 0.55, fwidth(cell.x)); // From afar they melt together.
		iron *= 1.0 + 0.55 * bump;
		float worn = smoothstep(0.3, 0.6, cloud.g);
		float edge = smoothstep(turntable - 0.17, turntable - 0.165, radius);
		float sector = step(0.5, fract(atan(own.y, own.x) / TAU * 48.0));
		vec3 paint = mix(vec3(0.05), stripe, sector);
		iron = mix(iron, paint, edge * (0.55 + 0.45 * worn));
		float seam = max(line(own.x, 0.006), max(line(radius - turntable + 0.18, 0.006), line(radius - turntable + 0.012, 0.014)));
		iron *= 1.0 - 0.75 * seam;
		colour = mix(colour, iron, plate);
		rough = mix(rough, 0.44 - 0.12 * bump + 0.25 * (cloud.b - 0.4) + 0.15 * edge, plate);
		METALLIC = plate * (0.75 - 0.6 * edge);
		tilt *= 1.0 - plate * 0.7;
	}
	NORMAL = normalize(NORMAL + TANGENT * tilt.x * 0.6 - BINORMAL * tilt.y * 0.6);
	ALBEDO = colour;
	ROUGHNESS = clamp(rough, 0.12, 0.95);
	SPECULAR = 0.45;
}
