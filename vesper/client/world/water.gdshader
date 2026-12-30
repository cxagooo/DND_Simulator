shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never;
varying vec3 p;
void vertex(){
    p=(MODEL_MATRIX*vec4(VERTEX,1.)).xyz;
}
void fragment(){
    float a=sin(10.21*p.z+2.*cos(2.98*p.x+TIME*.731)+TIME*.913);
    float b=cos(22.981*p.z+4.*sin(p.x*2.678-a*.863)+TIME);
    float f=pow(abs((a+b)*.5),11.);
    float r=sin(p.z*49.+2.6*sin(p.x*4.2+TIME)*sin(p.z*12.6-TIME));
    float d=length(p.xz);
    vec3 c=vec3(.042,.114,.124)+.084*vec3(.3,.65,.7)*a*b;
    c+=vec3(.62,.81,.942)*f*(.343+.09*r)*smoothstep(0.,2.,d);
    float gold=pow(abs(cos(p.x*1.61+sin(p.z)*.616)),15.)*(.12+.4*f);
    c+=vec3(.923,.64,.31)*gold*smoothstep(.0,4.,p.z);
    ALBEDO=c;
    ALPHA=.79;
}
