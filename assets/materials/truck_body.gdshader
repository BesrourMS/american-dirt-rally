shader_type spatial;
// Everything on the trucks that is painted, chromed or made of steel, with the dirt of the road on it: thick along the sills and
// behind the wheels, a film of dust higher up, more of it where things meet and water never comes. COLOR = how much sky a place
// sees, worked out by tools/truck_kit.py.
render_mode diffuse_burley, specular_schlick_ggx;

#include "ground.gdshaderinc"

uniform vec3 paint : source_color = vec3(0.5);
uniform float metallic : hint_range(0.0, 1.0) = 0.1;
uniform float roughness : hint_range(0.0, 1.0) = 0.3;
uniform float lacquer : hint_range(0.0, 1.0) = 0.0; // Glossy clear coat over the paint.
uniform float flakes : hint_range(0.0, 1.0) = 0.0; // Metal flakes in the paint.
uniform float grain_depth : hint_range(0.0, 1.0) = 0.0; // Of moulded plastic and cast parts.
uniform vec3 mud : source_color = vec3(0.60, 0.52, 0.44); // Dry dirt of the road.
uniform float mud_amount : hint_range(0.0, 1.0) = 1.0;
uniform float wet_mud : hint_range(0.0, 1.0) = 0.0; // Fresh mud from the trail, set by TruckMud.
uniform vec3 wet_mud_colour : source_color = vec3(0.34, 0.265, 0.20);
uniform float raised = 0.0; // Metres to add to its height, for parts whose own height says nothing: the wheels.
uniform float front_wheel = -1.66; // Where the wheels sit along the body, metres.
uniform float rear_wheel = 1.62;

varying vec3 local;
varying vec3 facing;

void vertex() {
	local = VERTEX;
	facing = NORMAL;
}

// A ground surface laid on the body from three sides. `size` = metres of the picture for each metre of the truck.
vec4 laid_on(int layer, float size, vec3 share, out vec3 bump) {
	vec3 at = local * size * FINENESS[layer];
	vec4 colour = vec4(0.0);
	bump = vec3(0.0);
	if (share.x > 0.02) {
		colour += texture(ground_colour, vec3(at.z, -at.y, float(layer))) * share.x;
		vec2 t = texture(ground_normal, vec3(at.z, -at.y, float(layer))).ag * 2.0 - 1.0;
		bump += vec3(0.0, -t.y, t.x) * share.x;
	}
	if (share.y > 0.02) {
		colour += texture(ground_colour, vec3(at.xz, float(layer))) * share.y;
		vec2 t = texture(ground_normal, vec3(at.xz, float(layer))).ag * 2.0 - 1.0;
		bump += vec3(t.x, 0.0, t.y) * share.y;
	}
	if (share.z > 0.02) {
		colour += texture(ground_colour, vec3(at.x, -at.y, float(layer))) * share.z;
		vec2 t = texture(ground_normal, vec3(at.x, -at.y, float(layer))).ag * 2.0 - 1.0;
		bump += vec3(t.x, -t.y, 0.0) * share.z;
	}
	return colour;
}

void fragment() {
	vec3 n = normalize(facing);
	vec3 share = pow(abs(n), vec3(4.0));
	share /= share.x + share.y + share.z;
	vec2 wall = vec2(local.z + local.x, local.y - local.x * 0.2);
	vec4 cloud = texture(macro, wall * 0.23);
	vec4 fine = texture(macro, wall * 1.7);
	float open = COLOR.r;
	vec3 dust_bump;
	vec4 dust = laid_on(SOIL, 2.4, share, dust_bump);

	float noise = (cloud.r - 0.38) * 3.0 + (fine.r - 0.38) * 1.2;
	float height = local.y + raised + noise * 0.30;
	float sill = 1.0 - smoothstep(0.46, 0.98, height);
	// Spray fans out behind each wheel arch.
	float behind_front = smoothstep(0.36, 0.66, local.z - front_wheel) * (1.0 - smoothstep(0.76, 1.76, local.z - front_wheel));
	float behind_rear = smoothstep(0.33, 0.63, local.z - rear_wheel);
	float spray = max(behind_front, behind_rear) * (1.0 - smoothstep(0.74, 1.22, height));
	float thick = clamp(max(sill * 0.85, spray * 0.95), 0.0, 1.0);
	// The specks of dry mud become fewer and smaller upwards.
	float specks = smoothstep(0.40, 0.62, dust.a * 0.6 + fine.a * 0.55 - 0.32 + thick * 0.72);
	float film = 0.05 + 0.13 * max(n.y, 0.0) + 0.38 * smoothstep(0.80, 0.30, open) + 0.30 * thick + (cloud.b - 0.5) * 0.25;
	float dirt = clamp(max(specks * smoothstep(0.05, 0.4, thick), film * (0.65 + 0.7 * dust.a)), 0.0, 1.0) * mud_amount;

	// Fresh mud climbs from the sills upwards, thickest behind the wheels, in splashes.
	float splashes = 0.0;
	vec3 mud_bump = vec3(0.0);
	vec3 wet_colour = wet_mud_colour;
	if (wet_mud > 0.001) {
		vec4 clay = laid_on(MUD, 1.7, share, mud_bump);
		float climbed = wet_mud * (1.45 + 0.40 * max(behind_front, behind_rear)) - (height - 0.45) * 0.66;
		splashes = smoothstep(0.0, 0.10, climbed - (1.0 - clay.a) * 0.55 - (0.62 - fine.a) * 0.6);
		wet_colour = clay.rgb * 2.0 * wet_mud_colour;
	}

	vec3 coat = paint * mix(0.62, 1.0, open);
	ALBEDO = mix(mix(coat, dust.rgb * 2.0 * mud, dirt), wet_colour, splashes);
	float covered = max(dirt, splashes);
	METALLIC = metallic * (1.0 - covered);
	ROUGHNESS = mix(mix(roughness + (fine.b - 0.5) * 0.10, 0.94, smoothstep(0.0, 0.55, dirt)), 0.34 + 0.4 * fine.a, splashes);
	SPECULAR = mix(0.5, 0.3, covered);
	CLEARCOAT = lacquer * (1.0 - smoothstep(0.0, 0.5, covered));
	CLEARCOAT_ROUGHNESS = 0.05 + 0.10 * fine.b;
	AO = clamp(open * 1.15, 0.0, 1.0);
	AO_LIGHT_AFFECT = 0.35;
	vec3 bump = dust_bump * (dirt * specks * 0.55 + grain_depth * 0.25) + mud_bump * splashes * 1.1;
	vec3 sparkle = (texture(macro, wall * 21.0).rgb - vec3(0.38, 0.45, 0.5)) * flakes * 0.035 * (1.0 - covered);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * MODEL_MATRIX * vec4(bump + sparkle, 0.0)).xyz);
}
