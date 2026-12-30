shader_type spatial;
render_mode cull_disabled, unshaded;
float hash(vec2 p){return fract(sin(dot(p,vec2(134.52,13.4)))*45345.3);}
void fragment(){
    vec2 uv=UV;
    float weather=hash(floor(uv*370.));
    vec3 reflex=reflect(-VIEW,NORMAL);
    vec2 pos=(uv-.5)+.095*reflex.xy;
    float l=pos.x-pos.y*.6;
    float silver=.36+.35*cos(l*5.)+.13*sin(24.*l)+.056*sin(83.*l);
    float pane=(1.-smoothstep(.13,.15,abs(pos.x+.13+pos.y*.07)))*(1.-smoothstep(.22,.285,abs(pos.y+.13)));
    float bar=step(.017,abs(pos.x+.13+pos.y*.07))*step(.011,abs(pos.y+.12));
    float patina=smoothstep(.29,.535,max(abs(uv.x-.5),abs(uv.y-.5))+.04*weather);
    vec3 c=mix(vec3(.075,.128,.145),vec3(.42,.54,.53),silver);
    c+=pane*bar*vec3(.13,.146,.16);
    c+=vec3(.16,.19,.2)*pow(max(0.,sin(13.*l+.8)),22.);
    c+=weather*.028;
    ALBEDO=mix(c,vec3(.114,.089,.062)+weather*.16,patina*.9);
}
