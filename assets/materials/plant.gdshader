shader_type spatial;
// All plants, from the grass to the spruce: cards with pictures of twigs on them, and bark. See tools/plant_kit.py.
// The detail picture holds: red = leaf (1) or wood (0), green and alpha = the way the surface faces.
// COLOR = darkness deep inside the plant, times the tint of this plant.
render_mode cull_disabled, diffuse_burley;

uniform sampler2D colours : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D details : repeat_enable, filter_linear_mipmap_anisotropic, hint_default_white;
uniform float sway = 0.012; // Metres of movement per metre of height.
uniform float flutter = 0.02; // Metres that leaves move by themselves.
uniform vec3 through : source_color = vec3(0.62, 0.70, 0.22); // Colour of the light that shines through the leaves.
uniform float translucency = 0.55;
uniform float gloss = 0.35; // Of the leaves: 0 = dull.
uniform float shrink_from = 100000.0; // Small plants shrink into the ground with distance, so that they never pop up.
uniform float shrink_to = 100001.0;
uniform float ground_light : hint_range(0.0, 1.0) = 0.0; // For grass: lit like the ground it stands on.
uniform bool ducks = true; // A plant right on top of the camera would fill the screen, so it ducks away.
uniform float saturation = 1.0;
uniform float view_width = 0.1875; // Of one of the two pictures of the whole plant, as a share of the sheet.
// Set by StageScenery for each group: up to this distance the full plant is drawn, from there on its picture.
instance uniform float near_until = 100000.0;
instance uniform float far_from = 0.0;

varying vec3 facing;
varying vec3 along;
varying vec3 upward;
varying float away;
varying float luck;
varying flat float for_sun; // 1 = drawn by the sun, as a shadow.

const float FADE = 5.0; // Metres over which one takes the place of the other.

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
	away = distance(root, eye);
	luck = fract(sin(dot(root.xz, vec2(12.9898, 78.233))) * 43758.5453);
	float phase = TIME * 1.3 + root.x * 0.11 + root.z * 0.07;
	float gust = 0.6 + 0.4 * sin(TIME * 0.37 + root.x * 0.021 + root.z * 0.017);
	for_sun = step(0.01, distance(INV_VIEW_MATRIX[3].xyz, eye));
#if CURRENT_RENDERER == RENDERER_MOBILE
	bool is_shadow = for_sun > 0.5; // On a phone the pictures cast the shadows of the full plants as well, see StageScenery.
#else
	bool is_shadow = false;
#endif
	if (far_from > 0.0) {
		// A picture of the plant, turned towards whoever looks: the camera, or the sun when it casts its shadow.
		if (away < far_from - FADE && !is_shadow) {
			VERTEX = vec3(0.0);
		} else {
			float size = length(MODEL_MATRIX[1].xyz);
			vec3 back = INV_VIEW_MATRIX[2].xyz * vec3(1.0, 0.0, 1.0);
			back = length(back) > 0.01 ? normalize(back) : vec3(0.0, 0.0, 1.0);
			vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), back));
			float mirrored = luck > 0.5 ? -1.0 : 1.0;
			vec3 place = root + (right * VERTEX.x * mirrored + vec3(0.0, VERTEX.y, 0.0)) * size;
			if (for_sun > 0.5) {
				// Seen by the sun. Moved along its light, or the card would cast its shadow on one half of itself.
				place -= INV_VIEW_MATRIX[2].xyz * abs(VERTEX.x) * size;
			}
			if (fract(luck * 7.0) > 0.5) {
				UV.x += view_width;
			}
			VERTEX = (inverse(MODEL_MATRIX) * vec4(place, 1.0)).xyz;
			NORMAL = normalize((inverse(MODEL_MATRIX) * vec4(back, 0.0)).xyz);
			TANGENT = normalize((inverse(MODEL_MATRIX) * vec4(right * mirrored, 0.0)).xyz);
			BINORMAL = normalize((inverse(MODEL_MATRIX) * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
		}
	} else if (away > near_until + FADE) {
		VERTEX = vec3(0.0);
	} else {
		if (ducks) {
			VERTEX *= smoothstep(1.4, 3.2, distance(root.xz, eye.xz));
		}
		VERTEX *= 1.0 - smoothstep(shrink_from, shrink_to, away);
		float height = max(VERTEX.y, 0.0);
		float swing = (sin(phase) + 0.5 * sin(phase * 2.3)) * gust;
		VERTEX.xz += vec2(0.9, 0.4) * swing * sway * height * min(height * 0.25 + 0.4, 1.6);
		VERTEX += NORMAL * sin(TIME * 4.3 + dot(VERTEX, vec3(3.1, 2.3, 4.7)) + root.x) * flutter * gust * step(0.126, UV.x);
	}
	facing = (MODEL_NORMAL_MATRIX * NORMAL);
	along = (MODEL_NORMAL_MATRIX * TANGENT);
	upward = (MODEL_NORMAL_MATRIX * BINORMAL);
	COLOR.rgb = pow(COLOR.rgb, vec3(2.2));
}

void fragment() {
	vec4 picture = texture(colours, UV);
	vec4 detail = texture(details, UV);
	// From afar the picture is blurred, and thin twigs would fade away: they are made stronger again.
	vec2 texels = UV * vec2(textureSize(colours, 0));
	float blur = max(0.0, 0.5 * log2(max(dot(dFdx(texels), dFdx(texels)), dot(dFdy(texels), dFdy(texels)))));
	ALPHA = clamp(picture.a * (1.0 + blur * 0.28), 0.0, 1.0);
	float threshold = 0.42;
#if CURRENT_RENDERER == RENDERER_MOBILE
	bool is_shadow = for_sun > 0.5;
#else
	bool is_shadow = false;
#endif
	if (!is_shadow && (near_until < 99999.0 || far_from > 0.0)) {
		float speck = fract(52.9829189 * fract(dot(FRAGCOORD.xy, vec2(0.06711056, 0.00583715))));
		float border = near_until < 99999.0 ? near_until : far_from;
		float gone = clamp((away - border) / FADE + 0.5, 0.0, 1.0);
		if (near_until < 99999.0 ? speck < gone : speck >= gone) {
			discard;
		}
	}
	ALPHA_SCISSOR_THRESHOLD = threshold;

	float leaf = detail.r;
	vec2 tilt = detail.ag * 2.0 - 1.0;
	if (far_from > 0.0) {
		tilt *= 0.7; // The leaves of a real crown look in all directions, so its shades are softer than those of a leaf.
	}
	vec3 n = normalize(facing);
	n = normalize(n * sqrt(max(1.0 - dot(tilt, tilt), 0.05)) + normalize(along) * tilt.x + normalize(upward) * tilt.y);
	n = normalize(mix(n, vec3(0.0, 1.0, 0.0), ground_light));
	vec3 colour = picture.rgb * COLOR.rgb * (far_from > 0.0 ? 0.85 : 1.0);
	ALBEDO = mix(vec3(dot(colour, vec3(0.3, 0.6, 0.1))), colour, saturation);
	BACKLIGHT = ALBEDO * through * translucency * leaf * 2.0;
	ROUGHNESS = mix(0.95, 1.0 - gloss, leaf);
	SPECULAR = mix(0.2, 0.15 + gloss * 0.6, leaf);
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
}
