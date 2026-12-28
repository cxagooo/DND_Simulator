shader_type spatial;
render_mode cull_disabled;
varying vec2 water;
void vertex() {
    water = VERTEX.xz;
    VERTEX.y += 0.04 * sin(VERTEX.z * 1.8 - TIME * 2.0 + VERTEX.x * 0.5);
}
float hash(vec2 u) {
    vec3 p = fract(vec3(u.xyx) * 0.1031);
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
}
float noise(vec2 u) {
    vec2 i = floor(u), f = fract(u);
    f = f*f*(3.0-2.0*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),
        mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x), f.y);
}
void fragment() {
    vec2 q = water - vec2(0., TIME*.58);
    float flow = noise(q * vec2(0.8,0.26));
    float n = noise(q * vec2(1.5,5.0)+vec2(0.,flow*2.+TIME*.23));
    float ripples = smoothstep(.83,.96,n) * smoothstep(.3,.72,flow);
    ALBEDO = mix(vec3(.004,.063,.081), vec3(.017,.215,.182),flow) + .016*n;
    ALBEDO += vec3(.46,.64,.55) * ripples;
    ROUGHNESS = .34;
    SPECULAR = .42;
    NORMAL = normalize(NORMAL + vec3(.065*(n-.5), .06*(flow-.5),0.0));
}
