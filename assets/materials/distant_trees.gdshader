shader_type spatial;
// The forests beyond a stage: thousands of standing cards with pictures of whole trees, in one mesh. They face the stage.
render_mode cull_disabled, specular_disabled;

uniform sampler2D colours : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D details : repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D land : repeat_disable, filter_linear_mipmap; // Blue: sunlight between the shadows of the mountains.
uniform float land_size = 6400.0;
uniform vec3 tint : source_color = vec3(1.0);

varying float sunlit;
varying vec3 facing;
varying vec3 along;

void vertex() {
	vec3 spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	sunlit = textureLod(land, spot.xz / land_size + 0.5, 1.0).b;
	facing = normalize(vec3(0.0, spot.y, 0.0) * 0.0 - vec3(spot.x, 0.0, spot.z));
	along = cross(vec3(0.0, 1.0, 0.0), facing);
	COLOR.rgb *= 1.3;
}

void fragment() {
	vec4 picture = texture(colours, UV);
	vec4 detail = texture(details, UV);
	vec2 texels = UV * vec2(textureSize(colours, 0));
	float blur = max(0.0, 0.5 * log2(max(dot(dFdx(texels), dFdx(texels)), dot(dFdy(texels), dFdy(texels)))));
	ALPHA = clamp(picture.a * (1.0 + blur * 0.25), 0.0, 1.0);
	ALPHA_SCISSOR_THRESHOLD = 0.42;
	vec2 tilt = detail.ag * 2.0 - 1.0;
	vec3 n = normalize(facing * 0.6 + along * tilt.x * 0.8 + vec3(0.0, 1.0, 0.0) * (0.35 + tilt.y * 0.8));
	ALBEDO = picture.rgb * COLOR.rgb * tint * 0.9;
	ROUGHNESS = 1.0;
	NORMAL = normalize((VIEW_MATRIX * vec4(n, 0.0)).xyz);
}

void light() {
	float share = clamp(dot(NORMAL, LIGHT) * 0.75 + 0.25, 0.0, 1.0) * ATTENUATION;
	DIFFUSE_LIGHT += share * (LIGHT_IS_DIRECTIONAL ? sunlit : 1.0) * LIGHT_COLOR / PI;
}
