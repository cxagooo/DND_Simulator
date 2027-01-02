// A miniature consists of colored primitive instances and a few movable pivots.
// Coordinates use +Y up, +Z facing the viewer, one world unit per grid square.
import * as T from './vendor/three.module.js';

export const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z);
export const up=V(0,1,0), rad=Math.PI/180, clamp=T.MathUtils.clamp;
export function group(parent,position,yaw=0) {
  const g=new T.Group();
  if (position) g.position.copy(position);
  g.rotation.y=yaw;
  parent?.add(g);
  return g;
}
const assets={}, models=new Map(), surfaces=new Map(), colors=new Map();
const texLoader=new T.TextureLoader(),pictures=new Map();
let redraw;
export async function library(onTexture) {
  redraw=onTexture;
  const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),25000);
  try{
    const response=await fetch('/library.json',{signal:abort.signal});
    if(!response.ok)throw new Error();
    Object.assign(assets,await response.json());
    return Object.keys(assets).length;
  }catch{
    throw new Error('模型库下载中断，请检查连接后重新加载。');
  }finally{clearTimeout(timer);}
}

// Only a visible picture needs a texture. Seat selection and play never wait for it.
function picture(material,name){
  if(!['rug','ancestor','family'].includes(name))return;
  if(!pictures.has(name)){
    const load=()=>texLoader.loadAsync('/art/'+name+'.png');
    pictures.set(name,load().catch(load).then(tex=>{
      tex.anisotropy=4;
      tex.colorSpace=T.SRGBColorSpace;
      return tex;
    }).catch(()=>null));
  }
  pictures.get(name).then(tex=>{
    if(!tex)return;
    material.map=tex;
    material.needsUpdate=true;
    redraw?.();
  });
}
export function picturesReady(){
  return Promise.all(pictures.values());
}
const colorOf=value=>{
  if (value.isColor) return value;
  const key=value.slice(0,6);
  if (!colors.has(key)) colors.set(key,new T.Color(parseInt(key,16)));
  return colors.get(key);
};
export function geometry(kind) {
  if (!models.has(kind)) {
    const [,n,a,b]=kind.split('_');
    const geo=kind==='box'?new T.BoxGeometry(1,1,1):kind==='ball'?new T.SphereGeometry(1,12,8):
      kind==='quad'?new T.PlaneGeometry(1,1):new T.CylinderGeometry(+a,+b,1,+n);
    models.set(kind,geo);
  }
  return models.get(kind);
}

function gradient(name) {
  const canvas=document.createElement('canvas');
  canvas.width=canvas.height=128;
  const ctx=canvas.getContext('2d');
  const fill=ctx.createRadialGradient(64,64,3,64,64,64);
  const tint=name==='shadow'?'12,7,5':'255,255,255';
  for(const [stop,a] of [[0,1],[.4,.64],[.78,.14],[1,0]])
    fill.addColorStop(stop,'rgba('+tint+','+a+')');
  ctx.fillStyle=fill;
  ctx.fillRect(0,0,128,128);
  const tex=new T.CanvasTexture(canvas);
  tex.colorSpace=T.SRGBColorSpace;
  return tex;
}

function lookingGlass(){
  // Frosted glass reflects the window as the inspection camera moves.
  return new T.ShaderMaterial({
    vertexShader:`varying vec2 p; varying vec3 view;
      void main() {
        p=uv;
        vec4 q=modelViewMatrix * instanceMatrix * vec4(position,1.);
        view = normalize((vec4(-q.xyz,0.) * modelViewMatrix).xyz);
        gl_Position=projectionMatrix*q;
      }`,
    fragmentShader:`varying vec2 p; varying vec3 view;
      float h(vec2 c){return fract(sin(dot(c,vec2(41.73,79.54)))*14713.3);}
      void main() {
        vec2 q=p + vec2(view.x*.17,view.y*.06);
        float beam=q.x+.66*q.y;
        float shine=smoothstep(.32,.40,beam)*(1.-smoothstep(.59,.66,beam))
                    + .55*smoothstep(.695,.73,beam)*(1.-smoothstep(.765,.805,beam));
        float dust=h(floor(p*vec2(263.,581.)));
        float edge=pow(max(abs(p.x-.5),abs(p.y-.5))*2.,8.);
        vec3 tint=mix(vec3(.045,.091,.099),vec3(.29,.381,.366),p.y);
        tint+=vec3(.166,.23,.25)*shine+dust*.032;
        tint*=1.-edge*.67*dust;
        gl_FragColor=vec4(tint,1.);
        #include <colorspace_fragment>
      }`
  });
}
function surface(mt,opacity=1) {
  const key=mt+'|'+opacity;
  if (surfaces.has(key)) return surfaces.get(key);
  const unlit=['glow','film','mist','shadow','fog','water'].includes(mt);
  const soft=['shadow','mist','fog'].includes(mt);
  let m;
  if (mt==='mirror') m=lookingGlass();
  else if (unlit) m=new T.MeshBasicMaterial({map:soft?gradient(mt):null});
  else {
    m=new T.MeshPhongMaterial({shininess:mt==='metal'?32:6,
      specular:mt==='metal'?0x92815c:mt==='wood'?0x17100b:0x0e0c09});
    if (mt.startsWith('art:')) {
      picture(m,mt.slice(4));
      m.side=T.DoubleSide;
    }
    if (mt==='wood') {
      m.defines={USE_UV:1};
      m.onBeforeCompile=shader=>{
        shader.fragmentShader=shader.fragmentShader.replace('#include <color_fragment>',`
          #include <color_fragment>
          vec2 uvw=vUv*vec2(3.2,31.);
          float k=uvw.y+.48*sin(uvw.x+sin(uvw.y*.58))+.085*sin(uvw.x*3.4);
          float grain=sin(k*6.28)*.052+sin(k*12.75)*.043+.036*cos(k*20.14+sin(uvw.x));
          diffuseColor.rgb*=1.+grain/(1.+fwidth(k)*1.6);
        `);
      };
    }
  }
  if (opacity<.999 || soft || ['film','glass','water'].includes(mt)) {
    m.transparent=true;
    m.opacity=opacity*({shadow:.52,water:.44,fog:.32}[mt]||1);
    m.depthWrite=false;
    m.side=T.DoubleSide;
    m.forceSinglePass=true;
  }
  surfaces.set(key,m);
  return m;
}

const euler=new T.Euler(0,0,0,'YXZ'), rot=new T.Quaternion(), mat=new T.Matrix4();
const affine=row=>new T.Matrix4().fromArray([row[0],row[1],row[2],0,row[3],row[4],row[5],0,
  row[6],row[7],row[8],0,row[9],row[10],row[11],1]);
export class Batch {
  groups=new Map();
  add(kind,mt,transform,color) {
    const a=typeof color==='string' && color.length===8?parseInt(color.slice(6),16)/255:1;
    const key=kind+'|'+mt+'|'+a;
    if (!this.groups.has(key)) this.groups.set(key,{kind,mt,a,entries:[]});
    this.groups.get(key).entries.push([transform.clone(),colorOf(color)]);
  }
  primitive(kind,position,size,color,mt='plain',ry=0,rx=0,rz=0) {
    rot.setFromEuler(euler.set(rx,ry,rz,'YXZ'));
    this.add(kind,mt,mat.compose(position,rot,size),color);
  }
  box(x,y,z,w,h,d,color,mt='plain',ry=0,rx=0,rz=0){
    this.primitive('box',V(x,y,z),V(w,h,d),color,mt,ry,rx,rz);
  }
  rod(a,b,r,color,mt='plain'){
    const d=b.clone().sub(a);
    if(d.lengthSq()<1e-7)return;
    const h=d.length();
    this.add('c_8_1_1',mt,mat.compose(a.clone().lerp(b,.5),rot.setFromUnitVectors(up,d.normalize()),V(r,h,r)),color);
  }
  tile(style,x) {
    const block=assets['wall.'+style]||assets['wall.manor'];
    this.read(block.b,new T.Matrix4().makeTranslation(x,0,0));
  }
  read(blocks,matrix,tints) {
    for (const [kind,mt,rows] of blocks||[]) for (const row of rows) {
      const t=affine(row);
      if(matrix)t.premultiply(matrix);
      const color=row[12];
      this.add(kind,mt,t,tints?.get(color.slice(0,6))||color);
    }
  }
  flush(parent){
    for(const {kind,mt,a,entries} of this.groups.values()) {
      const material=surface(mt,a);
      const mesh=new T.InstancedMesh(geometry(kind),material,entries.length);
      mesh.castShadow=kind!=='quad'&&!material.transparent&&mt!=='glow';
      mesh.receiveShadow=!material.transparent;
      mesh.userData.ignoreBounds=mt==='shadow'||mt==='fog';
      mesh.renderOrder=mt==='shadow'?1:mt==='film'?3:0;
      for(let i=0;i<entries.length;i++){
        mesh.setMatrixAt(i,entries[i][0]);
        mesh.setColorAt(i,entries[i][1]);
      }
      parent.add(mesh);
    }
    this.groups.clear();
  }
}
export function release(root) {
  if(!root)return;
  root.removeFromParent();
  root.traverse(node=>{
    if(node.isInstancedMesh) node.dispose();
    if(node.userData.ownedGeometry) node.geometry.dispose();
    if(node.userData.ownedMaterial) node.material.dispose();
  });
}
export function bounds(root,travel=false,withFallback=true) {
  root.updateWorldMatrix(true,true);
  const base=root.matrixWorld.clone().invert(), box=new T.Box3();
  root.traverse(child=>{
    if(child.userData.ignoreBounds)return;
    if(travel&&child.userData.track?.frames.length>1&&child!==root){
      const local=bounds(child,false,false),parent=new T.Matrix4().multiplyMatrices(base,child.parent.matrixWorld);
      if(local.isEmpty())return;
      for(const {at,r,scale} of child.userData.track.frames){
        const rot=new T.Quaternion().setFromEuler(new T.Euler(r.x,r.y,r.z,'YXZ'));
        const frame=new T.Matrix4().compose(at,rot,V(scale,scale,scale));
        box.union(local.clone().applyMatrix4(frame.premultiply(parent)));
      }
    }
    const shape=child.isInstancedMesh?child:child.userData.ownedGeometry?child.geometry:null;
    if(!shape)return;
    if(!shape.boundingBox)shape.computeBoundingBox();
    box.union(shape.boundingBox.clone().applyMatrix4(new T.Matrix4().multiplyMatrices(base,child.matrixWorld)));
  });
  if(withFallback&&box.isEmpty())box.set(V(-.15,0,-.15),V(.15,.3,.15));
  return box;
}
function decode(parent,node,tints) {
  if(!node)return;
  const root=node.t||node.light||node.hinge?group(parent):parent;
  if(node.t) root.applyMatrix4(affine(node.t));
  if(node.light) root.userData.lamp=node.light;
  if(node.hinge) root.userData.hinge=node.hinge;
  if(node.b) {
    const batch=new Batch();
    batch.read(node.b,null,tints);
    batch.flush(root);
  }
  for(const child of node.c||[])decode(root,child,tints);
}
export function keyFor(e,close=false) {
  let key=e.model;
  const use=suffix=>{
    if(suffix && Object.hasOwn(assets,key+'.'+suffix))key+='.'+suffix;
  };
  if(key==='table')use(['gaming','prep','feast'].includes(e.skin)?e.skin:String(e.size?.[0]||1));
  else if(key==='portrait'){
    use(e.id==='family'?'family':close&&e.skin==='canvas'?'':e.skin);
    use(e.ruined?'ruined':!close&&e.offset?'low':'');
  } else if(key==='stairs' && e.name?.startsWith('向下'))use('down');
  else if(['knight','guard','mage','scout'].includes(key)){
    if(e.hand)use('held');
    if(e.shield===false)use('bare');
  } else {
    use(e.skin);
    if(e.size)use('wide');
    if(e.open)use('open');
    if(e.lit)use('lit');
  }
  return key;
}
const figures=new Set(['knight','guard','mage','scout','villager','armor','shade','ghoul','wolf','statue','tendril','ooze']);
const fabrics={knight:'1e6669',guard:'912f28',mage:'684d8b',scout:'4e7244',villager:'374875',armor:'353843',statue:'716a64',ghoul:'4f5450',shade:'88c5c9',helm:'87939e'};

function compose(root,parts,close) {
  const b=new Batch();
  for(const p of parts||[]) {
    const at=V(...p.at),size=V(...(p.size||[1,1,1])),c=p.color||'ffffff',mt=p.material||'plain';
    const [rx,ry,rz]=(p.rotate||[0,0,0]).map(a=>a*rad);
    if(p.shape==='rod') b.rod(at,V(...p.end),p.radius,c,mt);
    if(p.shape==='mesh'){
      const geom=new T.BufferGeometry();
      geom.setAttribute('position',new T.Float32BufferAttribute(p.vertices.flat(),3));
      geom.computeVertexNormals();
      const mat=new T.MeshStandardMaterial({color:'#'+c,side:T.DoubleSide,metalness:mt==='metal'?.68:0,
        roughness:mt==='metal'?.31:.83,emissive:mt==='glow'?'#'+c:0});
      const piece=new T.Mesh(geom,mat);
      piece.position.copy(at);
      piece.rotation.set(rx,ry,rz,'YXZ');
      piece.userData.ownedMaterial=piece.userData.ownedGeometry=true;
      piece.castShadow=piece.receiveShadow=true;
      root.add(piece);
    }
    if(p.shape==='light') group(root,at).userData.lamp=[c,p.energy,p.radius];
    if(p.shape==='model'){
      const child=group(root,at);
      child.rotation.set(rx,ry,rz,'YXZ');
      child.scale.setScalar(p.scale||1);
      sculpt(child,p,close);
    }
    if(p.shape==='picture') b.primitive('quad',at,V(size.x,size.y,1),c,'art:'+p.image,ry,rx,rz);
    if(p.shape==='box') b.primitive('box',at,size,c,mt,ry,rx,rz);
    if(p.shape==='ball') b.primitive('ball',at,size.multiplyScalar(.5),c,mt,ry,rx,rz);
    if(p.shape==='cylinder') b.primitive('c_18_'+(p.taper??1)+'_1',at,size.multiply(V(.5,1,.5)),c,mt,ry,rx,rz);
  }
  b.flush(root);
}
export function sampleTrack(node,seconds){
  const {frames,period,phase}=node.userData.track;
  const u=((seconds/period+phase)%1)*(frames.length-1),i=Math.floor(u);
  const a=frames[i],b=frames[i+1]||a,t=u-i;
  node.position.lerpVectors(a.at,b.at,t);
  node.rotation.set(T.MathUtils.lerp(a.r.x,b.r.x,t),T.MathUtils.lerp(a.r.y,b.r.y,t),T.MathUtils.lerp(a.r.z,b.r.z,t),'YXZ');
  node.scale.setScalar(T.MathUtils.lerp(a.scale,b.scale,t));
}
export function sculpt(root,e,close=false,relief=null) {
  let base=root;
  if(figures.has(e.model)&&e.skin!=='ivory'){
    if(!close && ['player','foe','npc'].includes(e.kind)){
      const i=e.kind==='player'?e.face||0:e.kind==='foe'?4:5;
      decode(root,assets['token.'+i]);
    }
    base=group(root,V(0,close?0:.097,0));
    if(e.prone&&!close){
      base.rotation.z=1.36;
      base.position.set(.47,.197,0);
      base.scale.setScalar(.715);
    }
    if(e.hand){
      const grip=group(base,V(.414,.927,.346));
      const hand=group(grip);
      sculpt(hand,e.hand,true);
      const box=bounds(hand);
      hand.position.copy(box.getCenter(V()).negate());
      grip.scale.setScalar(clamp(.761/Math.max(.079,box.getSize(V()).length()*.726),.078,1.11));
      grip.rotation.set(-.23,.167,-.068,'YXZ');
    }
    if(e.effects?.light) group(root,V(0,1.38,0)).userData.lamp=['ffde9e',1.64,4.41];
  }
  const cloth=e.effects?.cloak||e.hue;
  const colors=cloth&&fabrics[e.model]?new Map([[fabrics[e.model],cloth]]):null;
  decode(base,relief||assets[keyFor(e)],colors);
  compose(root,e.parts,close);
  if(close)compose(root,e.close_parts,true);
  for(const track of e.visuals||[]){
    const layer=group(base);
    const frames=(track.poses||[{}]).map(p=>({at:V(...(p.at||[])),r:V(...(p.rotate||[])).multiplyScalar(rad),scale:p.scale??1}));
    if(frames.length>1){
      // Close paths that omit a final pose without unwinding full revolutions.
      const a=frames[0],z=frames[frames.length-1],tau=Math.PI*2;
      const r=z.r.clone().sub(a.r).divideScalar(tau).round().multiplyScalar(tau).add(a.r);
      if(a.at.distanceToSquared(z.at)>1e-10||r.distanceToSquared(z.r)>1e-10||Math.abs(a.scale-z.scale)>1e-5)
        frames.push({at:a.at,r,scale:a.scale});
    }
    layer.userData.track={frames,period:track.period??2,phase:track.phase??0};
    sampleTrack(layer,0);
    compose(layer,track.parts,close);
  }
  return root;
}
export function shelf(container,item) {
  const i=item.shelf_index||0,n=item.shelf_count||1;
  const cabinet=container.model==='cabinet';
  let at;
  if(cabinet)at=V((container.size?1.35:.84)*((Math.floor(i/4)+.5)/Math.ceil(n/4)-.5),.233+i%4*.381,.095);
  else if(container.model==='desk')at=V(((i+.5)/n-.5)*.684,.595,.47);
  else at=V(((i+.5)/n-.5)*.76,.239,.028);
  return {at,scale:(cabinet?.793:clamp(1.3/n,.32,.773))*(item.scale||1)};
}
