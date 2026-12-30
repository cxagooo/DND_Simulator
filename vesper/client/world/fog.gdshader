shader_type spatial;
render_mode unshaded, depth_draw_never, cull_disabled, shadows_disabled;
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
    vec2 x=UV*vec2(9.,5.);
    float f=noise(x-TIME*.046)+.49*noise(1.9*x+TIME*.08)+.213*noise(x*4.-TIME*.101);
    float g=1.-smoothstep(.122,.5,length(UV-.5));
    ALPHA=clamp(f-.33,0.,.82)*g*.56;
    ALBEDO=mix(vec3(.221,.282,.341),vec3(.611,.72,.81),f*.6);
}
