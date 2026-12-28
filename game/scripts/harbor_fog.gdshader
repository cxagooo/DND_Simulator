shader_type spatial;
render_mode unshaded, cull_back, depth_draw_never, fog_disabled;
uniform float radius = 6.1;
uniform float spread = 1.0;
uniform sampler2D field : repeat_enable, filter_linear;
uniform sampler2D scene_depth : hint_depth_texture, repeat_disable, filter_nearest;

varying vec3 front;
varying vec3 direction;

void vertex() {
	front = VERTEX + vec3(0.,1.8,0.);
	// Orthographic camera, unscaled model.
	direction = -vec3(MODELVIEW_MATRIX[0].z,MODELVIEW_MATRIX[1].z,MODELVIEW_MATRIX[2].z);
}

float cloud(vec3 p) {
	vec3 i = floor(p), f = fract(p);
	f = f * f * (3. - 2. * f);
	vec2 uv = i.xz + f.xz + vec2(37.,19.) * i.y + .5;
	float a = textureLod(field,uv/128.,0.).r;
	float b = textureLod(field,(uv + vec2(37.,19.))/128.,0.).r;
	return mix(a,b,f.y);
}

void fragment() {
	float z = textureLod(scene_depth,SCREEN_UV,0.).r;
	#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
		z = 2. * z - 1.;
	#endif
	vec4 depth = INV_PROJECTION_MATRIX * vec4(SCREEN_UV*2.-1.,z,1.);
	float visible_len = VERTEX.z - depth.z/depth.w;
	// Clip the ray to the horizontal spell disk and the quay or nearest solid.
	vec2 d = direction.xz;
	float b = dot(front.xz,d);
	float a = max(.0001,dot(d,d));
	float r = radius * spread;
	float disc = b*b - a*(dot(front.xz,front.xz) - r*r);
	if (disc <= 0.) { discard; }
	float start = max(0.,(-b-sqrt(disc))/a);
	float end = min(min(visible_len,front.y/-direction.y),(-b+sqrt(disc))/a);
	if (end <= start) { discard; }

	// Thin the foreground veil along player sightlines so the action remains legible.
	vec3 aim = front - vec3(0.,.65,0.);
	float offset = length(aim - dot(aim,direction)*direction);
	float veil = mix(.028,1.,smoothstep(1.21,3.38,offset));
	float step_len = (end - start)/10.;
	vec3 p = front + direction * (start + .5 * step_len);
	vec3 color = vec3(0.);
	float density = 0.;
	vec3 drift = vec3(-.16,-.046,.105)*TIME;
	for (int j=0; j<10; j++) {
		float dist = length(p.xz)/r;
		vec3 q = p*vec3(.85,1.22,.85) + drift;
		float n = cloud(q);
		float detail = cloud(q*2.68 + vec3(n*1.9) - drift*.88);
		float billow = n*.65 + detail*.35;
		float profile = 1. - smoothstep(.4,2.65,p.y + 2.15*(.5-billow));
		float fringe = 1. - smoothstep(.65,1.,dist + (.5-billow)*.32);
		float thickness = profile * fringe * (.26 + smoothstep(.23,.77,billow)*1.38);
		float weight = (1.-density)*(1.-exp(-step_len*thickness*veil*1.55));
		float lit = smoothstep(.05,.94,.24*p.y + .86*billow - .14);
		color += weight*mix(vec3(.114,.217,.36),vec3(.81,1.02,1.14),lit);
		density += weight;
		p += direction * step_len;
	}
	ALBEDO = color / max(.001,density);
	ALPHA = density;
}
