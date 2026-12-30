shader_type spatial;
// Painted or chromed bodywork with road dirt: thick along the sills and behind the
// wheels, a thin film higher up.

uniform vec3 paint : source_color = vec3(0.5);
uniform float metallic : hint_range(0.0, 1.0) = 0.1;
uniform float roughness : hint_range(0.0, 1.0) = 0.3;
uniform float lacquer : hint_range(0.0, 1.0) = 0.0; // Glossy clear coat over the paint.
uniform vec3 mud : source_color = vec3(0.42, 0.29, 0.19);
uniform float mud_amount : hint_range(0.0, 1.0) = 1.0;
uniform float wet_mud : hint_range(0.0, 1.0) = 0.0; // Fresh mud from the trail, set by TruckMud.
uniform vec3 wet_mud_colour : source_color = vec3(0.17, 0.11, 0.07);
uniform float front_wheel = -1.66; // Where the wheels sit along the body, metres.
uniform float rear_wheel = 1.62;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;

varying vec3 local;

void vertex() {
	local = VERTEX;
}

void fragment() {
	float noise = texture(grain, vec2(local.z + local.x, local.y - local.x * 0.2) * 0.42).g;
	float specks = texture(grain, vec2(local.z + local.x, local.y - local.x * 0.2) * 1.3).g;
	float height = local.y + (noise - 0.5) * 0.55;
	float sill = 1.0 - smoothstep(0.50, 0.92, height);
	// Spray fans out behind each wheel arch.
	float behind_front = smoothstep(0.36, 0.66, local.z - front_wheel) * (1.0 - smoothstep(0.76, 1.76, local.z - front_wheel));
	float behind_rear = smoothstep(0.33, 0.63, local.z - rear_wheel);
	float spray = max(behind_front, behind_rear) * (1.0 - smoothstep(0.7, 1.15, height));
	float dirt = clamp(max(sill, spray * 0.9) + smoothstep(0.52, 0.70, specks) * 0.18 + 0.05, 0.0, 1.0) * mud_amount;

	// Fresh mud climbs from the sills upwards, thickest behind the wheels, in splashes.
	float climbed = wet_mud * (1.35 + 0.35 * max(behind_front, behind_rear)) - (height - 0.45) * 0.62;
	float splashes = smoothstep(0.02, 0.16, climbed - (0.62 - specks) * 0.9) * step(0.001, wet_mud);

	ALBEDO = mix(mix(paint, mud * (0.7 + 0.6 * specks), dirt), wet_mud_colour * (0.7 + 0.7 * specks), splashes);
	dirt = max(dirt, splashes);
	METALLIC = metallic * (1.0 - dirt);
	ROUGHNESS = mix(mix(roughness, 1.0, dirt), 0.55, splashes);
	SPECULAR = mix(mix(0.4, 0.05, dirt), 0.35, splashes);
	CLEARCOAT = lacquer * (1.0 - dirt);
	CLEARCOAT_ROUGHNESS = 0.08;
}
