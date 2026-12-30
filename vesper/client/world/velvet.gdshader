shader_type canvas_item;
uniform float centre = .42;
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
    vec2 p=SCREEN_UV-vec2(centre,.466);
    p.x*=SCREEN_PIXEL_SIZE.y/SCREEN_PIXEL_SIZE.x;
    float d=length(p);
    vec3 back=mix(vec3(.134,.19,.20),vec3(.024,.035,.054),smoothstep(.06,.75,d));
    float f=noise(p*4.6)+.43*noise(p*16.)+.15*noise(p*37.);
    float grain=hash(floor(FRAGCOORD.xy));
    back+=(f-.94)*vec3(.021,.025,.03)+grain*.012;
    float rim=0.;
    float r=length(p*vec2(.81,1.));
    for (int j=0;j<3;j++){
        rim+=1.-smoothstep(.0003,.0013,abs(r-.432-.008*float(j)));
    }
    float a=atan(p.y,.81*p.x);
    rim+=(1.-smoothstep(.0005,.002,abs(sin(a*78.)/78.)))*step(.434,r)*step(r,.442);
    back+=vec3(.16,.125,.069)*rim*.39;
    vec2 stars=floor(p*39.);
    float light=hash(stars);
    back+=vec3(.7,.59,.37)*step(.955,light)*pow(max(0.,1.-length(fract(p*39.)-hash(stars-4.))*21.),1.4)*(.55+.286*sin(6.28*light+TIME));
    COLOR=vec4(back,1.);
}
