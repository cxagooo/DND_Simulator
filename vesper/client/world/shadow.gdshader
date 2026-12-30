shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
void fragment(){
    float x=length((UV-.5)*2.);
    ALBEDO=vec3(.026,.012,.009);
    ALPHA=pow(1.-smoothstep(.08,1.,x),1.15)*.64;
}
