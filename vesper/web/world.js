// Three.js player projection. All positions and effects come from seat snapshots.
import * as T from './vendor/three.module.js';
import {V,up,rad,group,sculpt,release,shelf,bounds,Batch,clamp,sampleTrack} from './miniatures.js';
import {Board,angle,buildLookout} from './board.js';
const pawn=e=>['player','npc','foe'].includes(e.kind);
const signature=e=>JSON.stringify(['kind','model','face','wall','size','scale','open','skin','prone','dead','hue','fire','lit','ruined','effects','parent','socket','shelf_index','shelf_count','offset','parts','hand','shield','visuals'].map(k=>e[k]));
function animations(root){
  const tracks=[];
  root.traverse(n=>{if(n.userData.track?.frames.length>1)tracks.push(n);});
  return tracks;
}
const look=(yaw,pitch)=>V(Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),Math.cos(yaw)*Math.cos(pitch));
const smooth=t=>t*t*(3-2*t);
function mesh(parent,g,color,opacity=1) {
  const m=new T.Mesh(g,new T.MeshBasicMaterial({color,transparent:opacity!==1,opacity,depthWrite:opacity===1,side:T.DoubleSide}));
  m.userData.ownedMaterial=m.userData.ownedGeometry=true;
  parent.add(m);
  return m;
}
function band(parent,r,c,y=.051,width=.023,opacity=1,arc=Math.PI*2) {
  const node=mesh(parent,new T.RingGeometry(r-width,r,56,1,0,arc),c,opacity);
  node.rotation.x=-Math.PI/2;
  node.position.y=y;
  return node;
}
function marker(root,color=0xfad78f) {
  const ring=group(root);
  for(let i=0;i<4;i++){
    const seg=band(ring,.498,color,.069,.029,1,1.18);
    seg.rotation.z=i*Math.PI/2+.195;
    const corner=mesh(ring,new T.OctahedronGeometry(.048),color);
    corner.position.set(Math.cos(i*Math.PI/2)*.484,.064,Math.sin(i*Math.PI/2)*.484);
  }
  return ring;
}
function flames(root,e){
  const fire=group(root,V(0,e.model==='portrait'?1.16:.53,0));
  fire.userData.lamp=['ff8738',1.8+e.fire*.4,3.7];
  const b=new Batch();
  for(let i=0;i<8+e.fire*4;i++) {
    const h=.16+.115*e.fire+.095*Math.sin(i*2.01);
    b.primitive('ball',V(.297*Math.sin(1.76*i),h*.54,.124*Math.cos(i*2)),V(.042,h,.066),i%3?'fe9a31':'fff8ab','glow',0,0,.22*Math.sin(i));
  }
  b.flush(fire);
  return fire;
}
export class World {
  pieces=new Map();
  lights=[];
  events=[];
  camera=new T.OrthographicCamera(-1,1,1,-1,.05,230);
  scene=new T.Scene();
  ray=new T.Raycaster();
  padding=()=>[0,0,0,0]; // left, top, right, bottom
  constructor(canvas){
    this.canvas=canvas;
    this.renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true,powerPreference:'high-performance'});
    this.renderer.setClearColor(0x000000,0);
    this.renderer.setPixelRatio(Math.min(devicePixelRatio,1.8));
    this.renderer.shadowMap.enabled=true;
    this.renderer.shadowMap.type=T.PCFSoftShadowMap;
    this.renderer.shadowMap.autoUpdate=false;
    this.sky=new T.HemisphereLight(0xe7eeee,0xdbc3b2,1.42);
    this.key=new T.DirectionalLight(0xffecd5,2.03);
    this.key.castShadow=true;
    this.key.shadow.mapSize.set(1536,1536);
    this.key.shadow.bias=-.00044;
    this.key.shadow.normalBias=.026;
    const rim=new T.DirectionalLight(0x9cbbef,1.33);
    rim.position.set(-4,5,-4);
    this.scene.add(this.sky,this.key,this.key.target,rim);
    for(let i=0;i<4;i++){
      const light=new T.PointLight(0xffca83,0,5,1.5);
      this.scene.add(light);
      this.lights.push(light);
    }
    this.floor=group(this.scene);
    this.board=new Board(this.floor);
    this.selection=marker(this.floor);
    this.hover=marker(this.floor,0x8bf3d9);
    this.selected='';this.highlighted='';
    this.frame=this.frame.bind(this);
    this.observer=new ResizeObserver(()=>this.resize());
    this.observer.observe(canvas);
    this.input();
    this.resize();
  }
  resize(){
    const {clientWidth:w,clientHeight:h}=this.canvas;
    if(!w||!h)return;
    this.w=w;this.h=h;
    this.renderer.setSize(w,h,false);
    this.dirty(true);
  }
  dirty(shadows=false){
    if(shadows)this.renderer.shadowMap.needsUpdate=true;
    if(!this.next)this.next=requestAnimationFrame(this.frame);
  }
  piece(e,old) {
    const changed=old&&e.open!==old.e.open;
    const root=group(this.floor),art=sculpt(group(root),e);
    const box=bounds(art).expandByScalar(.041);
    const scale=e.scale||1;
    art.scale.setScalar(scale);
    if(['portrait','banner','shield'].includes(e.model)&&!e.wall){
      art.rotation.x=-Math.PI/2;
      art.position.set(0,.095,box.getCenter(V()).y*.435);
      art.scale.setScalar(.435);
    }
    const hinges=[];
    if(changed)art.traverse(child=>{
      const hinge=child.userData.hinge;
      if(!hinge)return;
      const axis=hinge==='Lid'?'x':'y';
      const end=child.rotation[axis],start=e.open?0:hinge==='LeafR'?1.26:-1.26;
      hinges.push({child,axis,start,end,time:performance.now()});
      child.rotation[axis]=start;
    });
    if(old){root.position.copy(old.root.position);release(old.root);}
    return {e,root,art,box,key:signature(e),hinges,fire:e.fire?flames(root,e):null};
  }
  pose(item,force=false){
    const {root,e,art}=item,section=this.board.of(e);
    if(force||!item.motion){
      root.position.copy(section.place(e));
      root.rotation.y=pawn(e)&&e.yaw===undefined?(section.info.angle??25)*rad-.36:angle(e);
    }
    item.base=section;
    const parent=this.pieces.get(e.parent);
    if(parent){
      let v=V(0,.85,0);
      if(e.socket==='shelf'){
        const placed=shelf(parent.e,e);
        v=placed.at.multiplyScalar(parent.e.scale||1);
        art.scale.setScalar(placed.scale*(parent.e.scale||1));
        root.rotation.y=parent.root.rotation.y;
      }else if(e.socket==='table'){
        root.position.copy(section.at(e.at)).add(V(0,.817,0));
        return;
      }else{
        const offsets={hand:[.369,.961,.292],head:[0,1.483,0],nostril:[.036,1.228,.159],muzzle:[0,.604,.705],back:[0,.922,-.227]};
        if(offsets[e.socket])v=V(...offsets[e.socket]);
      }
      root.position.copy(parent.root.position).add(v.applyQuaternion(parent.root.quaternion));
    }
    root.visible=!(e.model==='house'&&e.skin==='high'&&this.board.outsideOpen);
  }
  sync(view,{reset=false}={}){
    const plan=view.floorplan||{},entities=[...view.here,...(plan.others||[])],level=plan.level||view.room.id;
    const initial=reset||this.level!==level||this.view?.me.id!==view.me.id;
    const crossed=!initial&&view.room.id!==this.view.room.id;
    const prev=this.view?.events?.at(-1)?.n||0;
    const fresh=initial?[]:view.events.filter(e=>e.n>prev);
    this.view=view;
    this.level=level;
    if(initial){
      this.clearDetail();
      for(const item of this.pieces.values())release(item.root);
      this.pieces.clear();
      for(const effect of this.events)release(effect.node);
      this.events=[];
      this.selected=this.highlighted='';
    }
    this.preview(null);
    const modified=this.board.sync(view,entities);
    if(initial)this.home(true);
    else if(modified||crossed&&this.board.sections.size>4)this.recenter();
    const routes=new Map();
    for(const ev of fresh){
      const path=ev.level===level?ev.map_path?.map(x=>this.board.surface(x)):!crossed&&!ev.level?ev.path?.map(at=>this.board.current.at(at)):null;
      if(!ev.actor||!path?.length)continue;
      if(!routes.has(ev.actor))routes.set(ev.actor,[]);
      routes.get(ev.actor).push(...path);
    }
    const mounts=new Map((plan.links||[]).map(l=>[l.door,l.fixture]));
    const shapes=entities.map(e=>{
      const mount=mounts.get(e.id);
      if(!mount)return e;
      return {...e,skin:undefined,offset:undefined,size:undefined,scale:undefined,yaw:undefined,...mount};
    });
    const keep=new Set(entities.map(e=>e.id));
    for(const [id,old] of this.pieces)if(!keep.has(id)){
      release(old.root);this.pieces.delete(id);
    }
    for(const attached of [false,true])for(const e of shapes) {
      if(!!e.parent!==attached)continue;
      const old=this.pieces.get(e.id);
      const item=old?.key===signature(e)?old:this.piece(e,old);
      const moved=!old||old.e.room!==e.room||String(old.e.at)!==String(e.at);
      item.e=e;
      this.pieces.set(e.id,item);
      const route=routes.get(e.id);
      if(old&&route?.length&&!initial){
        const start=item.root.position.clone();
        this.pose(item,true);
        // Paths use the first occupied cell. Centre wide models on every step.
        if(e.size){
          const delta=V((e.size[0]-1)*.5,0,(e.size[1]-1)*.5);
          for(const step of route)step.add(delta);
        }
        route[route.length-1]=item.root.position.clone();
        item.root.position.copy(start);
        item.motion={path:[start,...route],time:performance.now(),step:Math.min(160,1750/route.length)};
      }else{
        if(moved)item.motion=null;
        this.pose(item,moved);
      }
    }
    this.zones([...(view.zones||[]),...(plan.zones||[])]);
    for(const ev of fresh)this.event(ev);
    this.lamps=[];
    this.tracks=animations(this.floor);
    this.floor.traverse(node=>{if(node.userData.lamp)this.lamps.push(node);});
    this.dirty(true);
    return fresh;
  }
  home(snap=false){
    if(!this.view)return;
    const r=this.view.room;
    const start={yaw:(r.angle??29)*rad,pitch:r.terrain?.land?.pitch?r.terrain.land.pitch*rad:r.theme==='street'?.56:.654,zoom:1};
    if(snap||!this.mode)this.mode={...start,focus:centerOf(this.board)};
    const mode=this.mode;
    mode.aim={...start,focus:centerOf(this.board)};
    this.dirty(true);
  }
  recenter(){
    const m=this.mode;
    m.aim.focus=centerOf(this.board);
    m.smoothing=true;
    this.dirty(true);
  }
  orbit(dx,dy){
    const m=this.inspection||this.mode;
    if(!m)return;
    m.aim.yaw=m.yaw-=dx*.007;
    m.aim.pitch=m.pitch=clamp(m.pitch+dy*.006,this.inspection?-.68:.23,1.5);
    this.dirty(true);
  }
  turn(sign){(this.inspection||this.mode).aim.yaw+=sign*Math.PI/4;this.dirty(true);}
  magnify(ratio){
    const m=this.inspection||this.mode;
    if(!m)return;
    m.aim.zoom=clamp(m.aim.zoom*ratio,this.inspection?.58:.27,this.inspection?10:5);
    this.dirty();
  }
  pan(dx,dy){
    const m=this.inspection||this.mode;
    if(!m)return;
    const dir=V(-dx,dy,0).applyQuaternion(this.camera.quaternion).multiplyScalar(this.viewSize/this.h);
    if(!this.inspection){
      dir.addScaledVector(look(m.yaw,m.pitch),-dir.y/Math.sin(m.pitch));
      dir.y=0;
    }
    m.focus.add(dir);
    if(!this.inspection) {
      const {min,max}=this.board;
      m.focus.x=clamp(m.focus.x,min.x,max.x);m.focus.z=clamp(m.focus.z,min.z,max.z);
    }
    m.aim.focus=m.focus.clone();
    this.dirty(true);
  }
  fit(direction,w,h) {
    const {current,sections}=this.board;
    const right=V().crossVectors(up,direction).normalize(),vert=V().crossVectors(direction,right);
    let span=.1;
    const wide=sections.size>1;
    // Fit an oriented footprint once. Panning does not change the zoom scale.
    const center=centerOf(this.board);
    for(const part of sections.values()){
      let x=part.w*.5,z=part.h*.5;
      if(part.outside&&!wide){x=6.18;z=6.18;}
      const d=part.root.position.clone().sub(center);
      const halfWidth=Math.abs(d.dot(right))+Math.abs(x*right.x)+Math.abs(z*right.z);
      const height=part.land?.skyline??(part.outside?5.72:2.71);
      d.y+=height/2;
      const halfHeight=Math.abs(d.dot(vert))+Math.abs(x*vert.x)+Math.abs(z*vert.z)+height*.5*vert.y;
      span=Math.max(span,(halfWidth*2+.44)*this.h/w,(halfHeight*2+.38)*this.h/h);
    }
    const maxSpan=sections.size<=4?Infinity:Math.max(current.w,current.h)*Math.max(2.65,2.65*this.h/w);
    return Math.min(span*1.02,maxSpan);
  }
  aim(dt){
    const m=this.inspection||this.mode;
    const a=m.aim;
    const ease=1-Math.exp(-dt*.0071);
    let moving=false;
    for(const prop of ['zoom','pitch','yaw']){
      if(Math.abs(m[prop]-a[prop])<.0006)m[prop]=a[prop];
      else{m[prop]+=(a[prop]-m[prop])*ease;moving=true;}
    }
    if(m.focus.distanceToSquared(a.focus)<.00002)m.focus.copy(a.focus);
    else{m.focus.lerp(a.focus,ease);moving=true;}
    const dir=look(m.yaw,m.pitch),cam=this.camera;
    const [l,t,r,b]=this.padding(),w=Math.max(90,this.w-l-r),h=Math.max(90,this.h-b-t);
    let span=this.inspection?m.span*Math.max(this.h/w,this.h/h):this.fit(dir,w,h);
    span/=m.zoom;
    if(m!==this.inspection&&m.smoothing){
      const delta=Math.abs(this.viewSize-span);
      if(delta>.008){span=T.MathUtils.lerp(this.viewSize,span,ease);moving=true;}
      else m.smoothing=false;
    }
    this.viewSize=span;
    const k=span/this.h;
    cam.left=-(w/2+l)*k;cam.right=(w/2+r)*k;
    cam.top=(h/2+t)*k;cam.bottom=-(h/2+b)*k;
    cam.position.copy(m.focus).addScaledVector(dir,108);
    cam.lookAt(m.focus);
    cam.updateProjectionMatrix();cam.updateMatrixWorld();
    const outside=!this.inspection&&this.board.current.outside;
    this.key.color.set(this.inspection?0xffebd9:this.view.room.tint?'#'+this.view.room.tint:outside?0xb9ceff:0xffebce);
    this.key.intensity=this.inspection?2:2.15*(this.view.room.energy??1);
    this.sky.intensity=this.inspection?1.65:(outside?1.13:1.28)*(this.view.room.energy??1);
    this.key.position.copy(m.focus).addScaledVector(look(m.yaw-.78,1.03),26);
    this.key.target.position.copy(m.focus);
    const shadow=this.key.shadow.camera,d=this.inspection?m.span*.91:clamp(span*.88,8,26);
    shadow.left=shadow.bottom=-d;
    shadow.right=shadow.top=d;
    shadow.updateProjectionMatrix();
    if(moving)this.renderer.shadowMap.needsUpdate=true;
    if(!this.inspection) {
      this.board.cut(dir);
      for(const {art,e,base} of this.pieces.values()){
        const wall=base.walls[e.wall];
        if(wall&&['door','arch','stairs'].includes(e.model)){
          art.scale.y=(e.scale||1)*(wall.visible?1:.35);
          art.rotation.y=wall.visible?0:Math.PI;
        }
      }
    }
    this.onCamera?.(m.yaw,m.zoom);
    return moving;
  }
  frame(time){
    this.next=null;
    if(!this.mode||!this.h||!this.w)return;
    const dt=clamp(time-(this.last??time-16),1,73);
    this.last=time;
    let moving=this.aim(dt);
    for(const node of (this.inspection?.tracks??this.tracks??[])){
      sampleTrack(node,time/1000);
      this.renderer.shadowMap.needsUpdate=moving=true;
    }
    if(!this.inspection){
      for(const item of this.pieces.values()){
        const {root,art,motion,fire}=item;
        if(motion) {
          const progress=clamp((time-motion.time)/motion.step,0,motion.path.length-1);
          const step=Math.min(motion.path.length-2,Math.floor(progress)),u=progress-step;
          const a=motion.path[step],b=motion.path[step+1];
          root.position.copy(a).lerp(b,u);
          if(!b.equals(a))root.rotation.y=Math.atan2(b.x-a.x,b.z-a.z);
          art.position.y=.044*Math.sin(u*Math.PI);
          if(progress>=motion.path.length-1)item.motion=null;
          this.renderer.shadowMap.needsUpdate=moving=true;
        }
        item.hinges=item.hinges.filter(({child,axis,start,end,time:t})=>{
          const u=clamp((time-t)/290,0,1);
          child.rotation[axis]=T.MathUtils.lerp(start,end,smooth(u));
          this.renderer.shadowMap.needsUpdate=moving=true;
          return u<1;
        });
        if(fire){fire.scale.y=.93+Math.sin(time*.019)*.14;moving=true;}
      }
      for(const item of this.pieces.values())if(item.e.parent)this.pose(item);
      for(const [node,id] of [[this.selection,this.selected],[this.hover,this.highlighted]]) {
        const target=this.pieces.get(id);
        node.visible=!!target&&target.root.visible;
        if(target)node.position.copy(target.root.position);
      }
      this.events=this.events.filter(fx=>{
        const u=clamp((time-fx.time)/fx.duration,0,1);
        if(u>=1){release(fx.node);return false;}
        fx.tick(u);moving=true;
        return true;
      });
    }
    this.illuminate();
    this.renderer.render(this.scene,this.camera);
    this.onFrame?.();
    if(moving)this.dirty();
  }
  illuminate(){
    const focus=this.inspection||this.mode;
    const lamps=(this.inspection?.lamps??this.lamps).map(n=>[n.getWorldPosition(V()),n.userData.lamp])
      .sort((a,b)=>a[0].distanceToSquared(focus.focus)-b[0].distanceToSquared(focus.focus));
    if(!this.inspection){
      const part=this.board.current,mid=part.root.position;
      if(part.outside){
        lamps.push([mid.clone().add(V(2,1.73,-1.5)),['ffb565',3.5,5.34]],
          [mid.clone().add(V(-2.1,1.64,2.7)),['fda45f',2.94,5.1]],
          [mid.clone().add(V(-1.7,3,-3.2)),['80b8e0',2,6.3]]);
      }else{
        lamps.push([mid.clone().add(V(-part.w*.22,2.16,part.h*.21)),['ffb469',1.73,4.73]],
          [mid.clone().add(V(part.w*.21,2.3,-part.h*.28)),['92c0d9',1.13,4.63]]);
      }
    }
    if(this.inspection)lamps.push([V(.5,.3,1.6),['ffe4c6',.45,3]]);
    for(let i=0;i<this.lights.length;i++) {
      const light=this.lights[i];
      const lamp=lamps[i];
      if(lamp){
        const [where,[color,power,radius]]=lamp;
        light.position.copy(where);
        light.color.set('#'+color);
        light.intensity=power*1.57;
        light.distance=radius;
      }else light.intensity=0;
    }
  }
  project(pos){
    const v=pos.clone().project(this.camera);
    return [(v.x+1)*this.w*.5,(1-v.y)*this.h*.5];
  }
  label(id) {
    const item=this.pieces.get(id);
    if(!item?.root.visible||this.inspection)return null;
    const at=item.box.getCenter(V());
    at.y=item.box.max.y+.16;
    return this.project(item.art.localToWorld(at));
  }
  pick(x,y) {
    if(!this.mode||this.inspection)return null;
    this.ray.setFromCamera(new T.Vector2(x*2/this.w-1,1-y*2/this.h),this.camera);
    const ray=this.ray.ray,ground=this.board.pick(ray),hits=[];
    for(const [id,item] of this.pieces) {
      if(!item.root.visible)continue;
      const matrix=item.art.matrixWorld;
      const local=ray.clone().applyMatrix4(matrix.clone().invert());
      const region=item.e.pick_box;
      const box=region?new T.Box3().setFromCenterAndSize(V(...region.at),V(...region.size)):item.box;
      const pos=local.intersectBox(box,V());
      if(!pos)continue;
      const depth=pos.applyMatrix4(matrix).distanceTo(ray.origin)-(item.e.parent ? .59 : 0);
      hits.push([id,depth]);
    }
    hits.sort((a,b)=>a[1]-b[1]);
    const stack=hits.map(row=>row[0]);
    if(ground?.id&&!stack.includes(ground.id))stack.push(ground.id);
    if(!stack.length&&!ground)return null;
    return {...ground,stack,id:stack[0]};
  }
  preview(hit,result=null,cloud=false){
    release(this.path);
    this.path=null;
    this.dirty();
    if(!hit?.at)return;
    const part=this.board.sections.get(hit.room);
    if(!part)return;
    const p=part.at(hit.at),b=new Batch();
    const c=cloud?'9bc6e7':result?.error?'ee8170':'8de6cd';
    this.path=group(this.floor);
    b.box(p.x,p.y+.047,p.z,.91,.012,.91,c+'35','film');
    for(const x of [-1,1])for(const z of [-1,1]){
      b.box(p.x+x*.334,p.y+.063,p.z+z*.451,.244,.018,.025,c,'glow');
      b.box(p.x+x*.451,p.y+.063,p.z+z*.334,.025,.018,.244,c,'glow');
    }
    if(cloud)band(group(this.path,p),4,0x94cbe7,.08,.045,.85);
    const route=result?.map_path?.map(x=>this.board.surface(x))||result?.path?.map(x=>part.at(x))||[];
    let prev=this.pieces.get(this.view.me.id)?.root.position;
    for(const end of route){
      if(prev)for(let i=1;i<=4;i++)b.primitive('c_7_1_1',prev.clone().lerp(end,i/4).add(V(0,.065,0)),V(.034,.012,.034),c,'glow');
      prev=end;
    }
    b.flush(this.path);
  }
  zones(list){
    release(this.zonemap);
    this.zonemap=group(this.floor);
    for(const z of list){
      const loc=this.board.of(z).at(z.at),r=z.radius/5,root=group(this.zonemap,loc);
      const color=z.color||'88c7c1';
      band(root,r,'#'+color,.068,.034,.74);
      const b=new Batch();
      if(z.kind==='fog'){
        for(let i=0;i<6;i++)b.primitive('quad',V(0,.14+.23*i,0),V(r*2.64,r*2.67,1),color,'fog',.75*i,-Math.PI/2);
      }else{
        b.primitive('c_48_1_1',V(0,.05,0),V(r,.016,r),color+'32','film');
        if(z.kind==='light')root.userData.lamp=[color,1.93,r];
      }
      b.flush(root);
    }
  }
  event(ev) {
    if(ev.kind==='camera'&&ev.camera){
      const lens=ev.camera,a=this.mode.aim;
      if(lens.at)a.focus=this.board.current.at(lens.at).add(V(0,.68,0));
      if(lens.yaw!=null)a.yaw=lens.yaw*rad;
      if(lens.pitch!=null)a.pitch=lens.pitch*rad;
      a.zoom=lens.zoom??1.47;
      this.board.setGrid(lens.grid??this.board.grid);
    }
    if(ev.kind==='pin'&&ev.at)this.wave(this.board.current.at(ev.at),0xffca7b,2410);
    const actor=this.pieces.get(ev.actor),target=this.pieces.get(ev.target),fx=ev.fx;
    if(fx==='heal'&&actor)this.wave((target||actor).root.position,0x8be79f);
    if(!target)return;
    if(fx==='water')this.wave(target.root.position,0x8fdcff);
    if(!actor||!['flame','bolt','shoot','attack','spark','missile','miss','slash'].includes(fx))return;
    const start=actor.root.position.clone().add(V(0,.91,0)),end=target.root.position.clone().add(V(0,.75,0));
    const color={flame:0xffe79c,miss:0xaaa18c,spark:0xfc692e,missile:0xb6a5ff,bolt:0xb1f7ff}[fx]||0xfcad8a;
    actor.root.rotation.y=Math.atan2(end.x-start.x,end.z-start.z);
    if(fx==='flame')start.copy(end).add(V(0,2.9,0));
    const node=group(this.floor);
    mesh(node,new T.SphereGeometry(.11,10,8),color);
    mesh(node,new T.SphereGeometry(.24,10,8),color,.32);
    this.events.push({node,time:performance.now(),duration:638,tick(u){
      node.position.copy(start).lerp(end,Math.min(1,u*2.4));
      node.scale.setScalar(1.81*Math.sin(u*Math.PI));
    }});
    this.wave(target.root.position,color);
  }
  wave(pos,color,duration=1100) {
    const node=group(this.floor,pos);
    for(let i=0;i<3;i++)band(node,.448-.117*i,color,.07+i*.054,.021,.8-.18*i);
    this.events.push({node,time:performance.now(),duration,tick(u){node.scale.setScalar(Math.abs(Math.sin(2*Math.PI*u))*2+.074);}});
  }
  detail(e,through=false,relief=null){
    this.clearDetail();
    this.floor.visible=false;
    const root=group(this.scene);
    if(through)buildLookout(root,e);
    else sculpt(root,e,true,relief);
    if(e.open&&e.kind==='container')for(const {e:item} of this.pieces.values()){
      if(item.parent!==e.id||item.socket!=='shelf') continue;
      const {at,scale}=shelf(e,item);
      sculpt(group(root,at),item).scale.setScalar(scale);
    }
    const box=bounds(root,true),size=box.getSize(V()),mid=box.getCenter(V());
    root.position.copy(mid).negate();
    const pose={focus:V(),yaw:through?.98:0,pitch:through?.49:['portrait','mirror','banner','shield'].includes(e.model)?.056:.31,zoom:1};
    const span=Math.max(size.x,size.y,size.z)*1.27;
    const lamps=[];
    root.traverse(node=>{if(node.userData.lamp)lamps.push(node);});
    this.inspection={root,mid,span,lamps,tracks:animations(root),...pose,aim:{...pose,focus:V()},home:pose};
    this.dirty(true);
  }
  refocus(rim=false){
    const m=this.inspection;
    if(!m)return;
    m.aim=rim&&m.aim.zoom<2?{focus:V(.37,1.301,.046).sub(m.mid),yaw:0,pitch:.01,zoom:3.85}:{...m.home,focus:V()};
    this.dirty(true);
  }
  clearDetail(){
    if(!this.inspection)return;
    release(this.inspection.root);
    this.inspection=null;
    this.floor.visible=true;
    this.dirty(true);
  }
  input(){
    const c=this.canvas,touches=new Map();
    let last=null,pinch=0;
    const local=e=>{const rect=c.getBoundingClientRect();return [e.clientX-rect.left,e.clientY-rect.top];};
    const separation=()=>{const [a,b]=[...touches.values()];return Math.hypot(a[0]-b[0],a[1]-b[1]);};
    c.addEventListener('contextmenu',e=>e.preventDefault());
    c.addEventListener('wheel',e=>{
      e.preventDefault();
      this.magnify(Math.exp(-clamp(e.deltaY*(e.deltaMode?18:1),-250,250)*.00155));
      this.onHover?.(null);
    },{passive:false});
    c.addEventListener('pointerdown',e=>{
      if(!this.mode)return;
      const [x,y]=local(e);
      c.setPointerCapture(e.pointerId);
      touches.set(e.pointerId,[x,y]);
      if(touches.size===2)pinch=separation();
      last={x,y,start:[x,y],button:e.button,drag:touches.size>1||!!e.button};
      this.onHover?.(null);
    });
    c.addEventListener('pointermove',e=>{
      const [x,y]=local(e);
      if(!touches.has(e.pointerId)){
        if(e.pointerType!=='touch')this.onHover?.(this.pick(x,y),x,y);
        return;
      }
      const prev=touches.get(e.pointerId);
      touches.set(e.pointerId,[x,y]);
      const dx=x-prev[0],dy=y-prev[1];
      if(touches.size>1){
        const curr=separation();
        if(pinch>1&&curr>1)this.magnify(curr/pinch);
        pinch=curr;
        this.pan(dx/2,dy/2);
        return;
      }
      if(!last)return;
      if(Math.hypot(x-last.start[0],y-last.start[1])>5)last.drag=true;
      if(last.drag) {
        if(last.button===1||e.altKey)this.pan(dx,dy);
        else this.orbit(dx,dy);
      }
    });
    const upEvent=e=>{
      touches.delete(e.pointerId);
      if(touches.size)return;
      if(last&&!last.drag&&last.button===0&&e.type==='pointerup'&&!this.inspection){
        const [x,y]=local(e);
        this.onPick?.(this.pick(x,y),e);
      }
      last=null;
    };
    c.addEventListener('pointerup',upEvent);
    c.addEventListener('pointercancel',upEvent);
    c.addEventListener('lostpointercapture',upEvent);
    c.addEventListener('pointerleave',()=>this.onHover?.(null));
  }
}

function centerOf(board){
  const current=board.current,origin=current.root.position.clone();
  const delta=board.max.clone().lerp(board.min,.5).sub(origin);
  if(board.sections.size>4)delta.clampLength(0,Math.max(current.w,current.h)*.58);
  origin.add(delta);
  origin.y=current.land?.skyline?current.land.skyline/2:current.outside&&!board.outsideOpen?2.56:1.13;
  return origin;
}
