shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
varying vec3 local_position;
varying vec3 world_position;
varying vec3 tint;
void vertex(){
    local_position=VERTEX;
    world_position=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
    tint=COLOR.rgb;
}
float hash(vec2 p){
    vec3 p3=fract(vec3(p.xyx)*.1031);
    p3+=dot(p3,p3.yzx+33.33);
    return fract((p3.x+p3.y)*p3.z);
}
float noise(vec2 p){
    vec2 i=floor(p), f=fract(p);
    f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1)),f.x),f.y);
}
void fragment(){
    vec3 p=world_position;
    vec2 uv=vec2(p.x+p.z*.11,p.z+p.y*1.3);
    float n=noise(uv*vec2(2.2,18.));
    float f=noise(uv*vec2(5.,85.)+vec2(0.,n*3.));
    vec3 d=abs(local_position);
    float edge=1.-smoothstep(.004,.021,.5-min(max(d.x,d.z),max(d.y,min(d.x,d.z))));
    ALBEDO=tint*(.843+.182*n+.18*f+edge*.076);
    ROUGHNESS=.74+.13*n;
    SPECULAR=.28;
}
