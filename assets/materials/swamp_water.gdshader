shader_type spatial;
// Dark, still water over low ground: one level sheet that mirrors what stands around it. The land
// shows through where the water is shallow, however it is shaped, so the sheet itself can be flat.
//
// The mirror image is looked up on the screen: from every point of the water a ray is followed until
// it passes behind something that has been drawn already. Rays that leave the screen find the sky.
render_mode unshaded, shadows_disabled, fog_disabled, depth_draw_never;

uniform sampler2D ripples : hint_normal, repeat_enable, filter_linear_mipmap;
uniform sampler2D air : repeat_enable, filter_linear; // The two pictures of the sky, see sky.gdshader.
uniform sampler2D clouds : repeat_enable, filter_linear;
uniform sampler2D screen : hint_screen_texture, repeat_disable, filter_linear;
uniform sampler2D depths : hint_depth_texture, repeat_disable, filter_nearest;
uniform vec3 tea : source_color = vec3(0.088, 0.066, 0.036); // Coloured by the leaves that rot in it.
uniform float clearness = 0.55; // Metres one can look into it.
uniform float roughness = 0.05; // How much the ripples tilt it.
uniform float overgrown = 0.34; // Seen from afar, sedges hide water that is shallower than this.
uniform float screen_scale = 1.0; // Set by Floodwater: older versions of Godot store the picture darker.
uniform float sky_energy = 3.0;
uniform vec3 sun_way = vec3(0.5, 0.5, 0.5);
uniform vec3 sun_colour : source_color = vec3(1.0, 0.85, 0.65);

#if CURRENT_RENDERER == RENDERER_MOBILE
const int STEPS = 9; // Longer ones, for phones.
const float STRIDE = 1.95;
#else
const int STEPS = 16;
const float STRIDE = 1.48;
#endif
const float LONGEST = 160.0; // Metres a ray is followed.
const float SKY = 4000.0; // What is farther away than this is the sky.

varying vec2 place;

void vertex() {
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}

// Where the thing that is drawn at a spot of the screen stands, as seen from the camera.
vec3 seen_at(vec2 uv, float depth, mat4 from_screen) {
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	vec4 spot = from_screen * vec4(vec3(uv, depth) * 2.0 - 1.0, 1.0);
#else
	vec4 spot = from_screen * vec4(uv * 2.0 - 1.0, depth, 1.0);
#endif
	return spot.xyz / spot.w;
}

vec3 sky_at(vec3 way) {
	float around = atan(way.x, -way.z) / TAU;
	float rise = asin(clamp(abs(way.y), 0.0, 1.0)) / (PI * 0.5);
	vec4 cloud = textureLod(clouds, vec2(around, clamp(1.0 - pow(rise, 0.6), 0.001, 0.999)), 0.0);
	return (textureLod(air, vec2(around, 0.5 - 0.5 * sqrt(rise)), 0.0).rgb * (1.0 - cloud.a) + cloud.rgb * cloud.rgb * 4.0) * sky_energy;
}

vec2 on_screen(vec3 spot, mat4 to_screen) {
	vec4 clip = to_screen * vec4(spot, 1.0);
	return clip.xy / clip.w * 0.5 + 0.5;
}

void fragment() {
	float away = length(VERTEX);
	vec3 look = VERTEX / away;
	// Calm, with patches of small ripples where a breath of wind touches it.
	vec2 a = texture(ripples, place * 0.11 + TIME * vec2(0.013, 0.008)).rg - 0.5;
	vec2 b = texture(ripples, place * 0.27 - TIME * vec2(0.011, 0.017)).rg - 0.5;
	float gust = 0.25 + smoothstep(0.35, 0.75, texture(ripples, place * 0.006 + TIME * 0.002).r);
	vec2 tilt = (a + b) * roughness * gust / (1.0 + away * 0.012);
	vec3 up = normalize((VIEW_MATRIX * vec4(tilt.x, 1.0, tilt.y, 0.0)).xyz);
	vec3 way = reflect(look, up);
	float shine = 0.02 + 0.98 * pow(1.0 - clamp(-dot(look, up), 0.0, 1.0), 5.0);

	// How much water lies between the surface and what is seen through it.
	float through = length(seen_at(SCREEN_UV, textureLod(depths, SCREEN_UV, 0.0).r, INV_PROJECTION_MATRIX)) - away;
	float murk = 1.0 - exp(-max(through, 0.0) / clearness);

	// The mirror image.
	vec3 world_way = (INV_VIEW_MATRIX * vec4(way, 0.0)).xyz;
	vec3 mirror = sky_at(world_way);
	mirror += sun_colour * 14.0 * pow(max(dot(world_way, normalize(sun_way)), 0.0), 900.0);
	float before = 0.0;
	float reach = 0.35 + away * 0.012;
	vec2 found = vec2(-1.0);
	vec2 hidden = vec2(-1.0);
	for (int i = 0; i < STEPS; i++) {
		vec3 spot = VERTEX + way * reach;
		vec2 uv = on_screen(spot, PROJECTION_MATRIX);
		if (spot.z > -0.05 || uv.x < 0.0 || uv.x > 1.0 || uv.y > 1.0 || uv.y < 0.0) {
			break;
		}
		float behind = seen_at(uv, textureLod(depths, uv, 0.0).r, INV_PROJECTION_MATRIX).z - spot.z;
		if (behind > 0.0 && behind < (reach - before) * 1.4 + 0.8) {
			float near = before;
			float far = reach;
			for (int k = 0; k < 5; k++) {
				float middle = (near + far) * 0.5;
				vec3 half_way = VERTEX + way * middle;
				vec2 there = on_screen(half_way, PROJECTION_MATRIX);
				if (seen_at(there, textureLod(depths, there, 0.0).r, INV_PROJECTION_MATRIX).z > half_way.z) {
					far = middle;
				} else {
					near = middle;
				}
			}
			found = on_screen(VERTEX + way * far, PROJECTION_MATRIX);
			break;
		}
		if (behind > 0.0) {
			hidden = uv; // Something nearer stands in the way of what would be mirrored here.
		}
		before = reach;
		reach *= STRIDE;
	}
	if (found.x < 0.0) {
		found = hidden;
	}
	if (found.x < 0.0 && way.z < -0.02) {
		// Nothing near: what is far away stands in the ray's own direction.
		vec2 uv = on_screen(way * 4000.0, PROJECTION_MATRIX);
		if (uv.x > 0.0 && uv.x < 1.0 && uv.y > 0.0 && uv.y < 1.0 && -seen_at(uv, textureLod(depths, uv, 0.0).r, INV_PROJECTION_MATRIX).z > LONGEST) {
			found = uv;
		}
	}
	// The sky itself is not on this picture yet: it is looked up in its own.
	if (found.x >= 0.0 && -seen_at(found, textureLod(depths, found, 0.0).r, INV_PROJECTION_MATRIX).z < SKY) {
		vec2 rim = smoothstep(vec2(0.0), vec2(0.07), found) * smoothstep(vec2(0.0), vec2(0.07), 1.0 - found);
		mirror = mix(mirror, textureLod(screen, found, 0.0).rgb * screen_scale, rim.x * rim.y);
	}
	float veil = 1.0 - (1.0 - shine) * (1.0 - murk);
	ALBEDO = (mirror * shine + tea * (1.0 - shine) * murk) / max(veil, 0.001);
	// Open sheets and overgrown stretches take turns where the water is shallow.
	float depth = max(through, 0.0) * abs((INV_VIEW_MATRIX * vec4(look, 0.0)).y);
	float open = smoothstep(overgrown - 0.16, overgrown, depth + (texture(ripples, place * 0.013).g - 0.5) * 0.35);
	ALPHA = veil * mix(1.0, open, smoothstep(22.0, 75.0, away));
}
