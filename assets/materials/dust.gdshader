shader_type spatial;
// Clouds of dust, and spray, as particles: INSTANCE_CUSTOM.x is the angle a puff is turned by.
render_mode depth_draw_never, cull_disabled, specular_disabled;

#include "puff.gdshaderinc"

void vertex() {
	float s = sin(INSTANCE_CUSTOM.x);
	float c = cos(INSTANCE_CUSTOM.x);
	mat4 turned = mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
	turned = turned * mat4(vec4(c, -s, 0.0, 0.0), vec4(s, c, 0.0, 0.0), vec4(0.0, 0.0, 1.0, 0.0), vec4(0.0, 0.0, 0.0, 1.0));
	float size = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * turned * mat4(vec4(size, 0.0, 0.0, 0.0), vec4(0.0, size, 0.0, 0.0), vec4(0.0, 0.0, size, 0.0), vec4(0.0, 0.0, 0.0, 1.0));
	turn = vec2(c, s);
	UV = picture_of(INSTANCE_ID, UV);
}
