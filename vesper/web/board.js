// A section retains its own north-west origin. The board has no room transitions.
import * as T from './vendor/three.module.js';
import {V,up,rad,group,Batch,sculpt,release} from './miniatures.js';

const wallAngles={N:0,E:-Math.PI/2,S:Math.PI,W:Math.PI/2};
const planks=['835039','884c32','71412c','996246','754635','935b40','805137','774533'];
const stone=['56616b','484d54','465560','3d444d','515e66','616366','49535c'];
const depths={door:.42,arch:.42,window:.42,portrait:.42,shield:.42,mirror:.377,banner:.42,lantern:.42,cobweb:.42,cabinet:.15,desk:.15,fireplace:.19,stairs:.04,bed:0,house:0};
export const cell=([x,z],h=0)=>V(x,h,z);
export const angle=e=>(wallAngles[e.wall]||0)+(e.yaw||0)*rad;
export const center=r=>cell(r.origin).add(V((r.size[0]-1)/2,0,(r.size[1]-1)/2));
const sides=[-1,1];
function seeded(id) {
  let state=5381;
  for(const c of id)state=(Math.imul(33,state)+c.charCodeAt())>>>0;
  return ()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)/4294967296);
}
function hardwood(b,w,h,random,dust) {
  for(let i=0;i<h*4;i++){
    const z=-h/2+(i+.5)*.25;
    for(let x=-w/2;x<w/2-.01;) {
      const l=Math.min(w/2-x,x===-w/2?.61+i%3*.601:1.59+random()*1.13);
      let c=planks[Math.floor(random()*planks.length)];
      if(dust)c=new T.Color('#'+c).multiplyScalar(.68);
      b.box(x+l*.5,-.027,z,l-.008,.054,.244,c,'wood');
      if(l>.35)for(const s of sides)b.box(x+.038,.001,z+s*.062,.014,.004,.015,'442d25','metal');
      x+=l;
    }
  }
  for(const s of sides) {
    for(const d of [.139,.205]){
      b.box(s*(w/2-d),.003,0,.013,.003,h-.28,'be9762','metal');
      b.box(0,.003,s*(h/2-d),w-.28,.003,.013,'be9762','metal');
    }
    for(const t of sides)b.box(s*(w/2-.21),.005,t*(h/2-.21),.142,.004,.142,'c59449','metal',Math.PI/4);
    b.primitive('quad',V(0,.009,s*(h/2-.075)),V(w*1.75,.75,1),'ffffff','shadow',0,-Math.PI/2);
    b.primitive('quad',V(s*(w/2-.075),.009,0),V(.75,h*1.75,1),'ffffff','shadow',0,-Math.PI/2);
  }
}
function cobbles(b,w,h,random,style) {
  const outside=style==='street',step=outside?.25:.5;
  const shade=()=>new T.Color('#'+stone[Math.floor(random()*stone.length)]);
  for(let i=0;i<h/step;i++){
    const z=-h/2+(i+.5)*step;
    for(let x=-w/2;x<w/2-.003;){
      const l=Math.min(w/2-x,step*1.65*(.73+random()*.54)),c=shade();
      if(outside)c.lerp(new T.Color(0x242839),.15+Math.abs(x)*.042);
      if(style==='crypt')c.lerp(new T.Color(0x544b41),.3);
      b.box(x+l/2,-.066+random()*.012,z,Math.max(l-.016,.003),.112,step-.015,c);
      x+=l;
    }
  }
  if(!outside)return;
  for(const s of sides)for(let j=0;j<h*2;j++)b.box(2.57*s,.001,j*.5-h/2+.25,.21,.048,.49,shade());
  for(let i=0;i<175;i++){
    const x=(random()-.5)*4.96,z=(random()-.5)*h;
    if(Math.abs(x)>1.54||i%6===0)b.primitive('ball',V(x,.008,z),V(.035,.008,.062),['8e562d','976a35','b67734','623622'][i%4],'plain',random()*6);
  }
  for(let i=0;i<7;i++)
    b.primitive('ball',V((random()-.5)*4.8,.003,(random()-.5)*h),V(.38,.007,.18),'7daab34a','glass');
}
function grid(b,x,y,z,w,h) {
  for(let i=0;i<=w;i++)b.box(x+i-w*.5,y,z,.014,.005,h,'efdbb883','film');
  for(let i=0;i<=h;i++)b.box(x,y,z+i-h*.5,w,.005,.014,'efdbb883','film');
}

// The profile is sampled on shared row edges. Grid, picking and miniatures
// use the same linear interpolation on each strip of terrain.
function landscape(b,marks,land,w,h){
  const [west,east]=land.road||[0,0],line=land.profile;
  for(let j=0;j<h;j++){
    const z=j-(h-1)*.5,lo=line?.[j]??0,hi=line?.[j+1]??0;
    const y=(lo+hi)*.5,rx=Math.atan(lo-hi),length=Math.hypot(1,lo-hi);
    const base=Math.min(lo,hi);
    if(base>0)b.box(0,base*.5-.06,z,w,base+.06,1,'97603d');
    for(let i=0;i<w;i++){
      const colors=i>=west&&i<east?land.road_colors||land.colors:land.colors;
      const color=colors[(i*17+j*37+((i+j*13)*(i+5)%23))%colors.length];
      b.box(i-(w-1)*.5,y-.049*length,z,1.001,.1,length+.002,color,'plain',0,rx);
    }
    for(let i=0;i<=w;i++)marks.box(i-w*.5,y+.024,z,.012,.006,length,'62482f99','film',0,rx);
    marks.box(0,lo+.024,z-.5,w,.006,.012,'62482f99','film');
    if(j===h-1)marks.box(0,hi+.024,z+.5,w,.006,.012,'62482f99','film');
  }
}

class Section {
  constructor(board,room,doors,signature){
    this.info=room;
    this.sig=signature;
    const [w,h]=room.size, style=room.theme;
    this.w=w; this.h=h;
    this.stone=['stone','crypt','street','terrace'].includes(style);
    this.outside=style==='street';
    this.land=room.terrain?.land;
    this.platforms=room.terrain?.platforms||[];
    this.root=group(board,center(room));
    this.walls={}; this.decor=[]; this.interior=new Set();
    const b=new Batch(),random=seeded(room.id);
    for(const [y,d,size,color,metal] of [[-.3,.37,.18,'201c20'],[-.19,.065,.24,'956939',true],[-.098,.13,.18,'34262a'],[-.433,.066,.23,'553828']])
      b.box(0,y,0,w+size,d,h+size,color,metal?'metal':'wood');
    const marks=new Batch();
    if(this.land)landscape(b,marks,this.land,w,h);
    else if(this.stone)cobbles(b,w,h,random,style);
    else hardwood(b,w,h,random,['dust','attic'].includes(style));
    for(const i of sides)for(const j of sides){
      const x=i*(w/2-.045),z=j*(h/2-.045);
      b.box(x,-.258,z,.38,.39,.38,'85613d','metal');
      b.primitive('c_8_1_1',V(x,-.053,z),V(.16,.098,.16),'b38952','metal');
      b.primitive('c_8_1_0.68',V(x,-.537,z),V(.165,.14,.165),'6c4733','wood');
    }
    if(!this.land)grid(marks,0,.042,0,w,h);
    if(room.terrain?.water)b.primitive('quad',V(0,.032,0),V(w,h,1),'55827f','water',0,-Math.PI/2);
    for(const platform of this.platforms) {
      const [u,v]=platform.size,y=platform.height;
      const {x,z}=this.at(platform.at,platform.size).sub(this.root.position);
      if(platform.shape==='octagon'){
        for(let i=0;i<3;i++){
          const r=Math.min(u,v)*.46-.121*i;
          b.primitive('c_8_1_1',V(x,y*(i+.5)/3,z),V(r,y/3,r),i%2?'957854':platform.color||'625958');
        }
      }else{
        b.box(x,y/2,z,u,y,v,platform.color||'625958');
      }
      grid(marks,x,y+.025,z,u,v);
    }
    const mist=room.fog||0;
    if(this.outside||mist>0)for(let i=0;i<Math.ceil(5*mist)+(this.outside?2:0);i++)
      b.primitive('quad',V(0,.094+i*.173,0),V(w*1.34,h*1.61,1),'c2dddd42','fog',i*.089,-Math.PI/2);
    b.flush(this.root);
    this.grid=group(this.root);
    marks.flush(this.grid);
    if(!this.outside&&!this.land)for(const dir in wallAngles)this.wall(dir,doors,style);
    for(const d of room.decor||[]){
      const at=this.place(d).sub(this.root.position);
      const item=group(this.root,at,angle(d));
      item.scale.setScalar(d.scale||1);
      sculpt(item,d);
      if(this.outside&&d.model==='house'){
        // A low stone sill remains when a neighbouring roof is cut away.
        const plinth=group(this.root,at,angle(d)),base=new Batch();
        item.userData.sill=plinth;
        plinth.scale.copy(item.scale);
        base.box(0,.075,0,3.72,.18,2.88,'35363b');
        for(let i=0;i<11;i++)
          base.box(0,.16,(i-5)*.246,3.56,.048,.234,i%2?'5a4033':'4a3329','wood');
        for(const s of sides){
          base.box(s*1.78,.203,0,.151,.128,2.87,'69646a');
          base.box(0,.203,s*1.36,3.65,.128,.154,'69646a');
          for(const t of sides)base.box(s*1.78,.306,t*1.36,.195,.292,.195,'543325','wood');
        }
        base.flush(plinth);
      }
      if(d.cut||['house','window','tree','cobweb'].includes(d.model))this.decor.push([item,d]);
    }
  }
  at(xz,size=[1,1]){
    const pos=cell(this.info.origin).add(cell(xz)).add(V((size[0]-1)/2,0,(size[1]-1)/2));
    const profile=this.land?.profile,z=xz[1];
    if(profile)pos.y=(profile[z]+profile[z+1])*.5;
    if(this.info.terrain?.water)pos.y=.022;
    for(const p of this.platforms)if(xz.every((x,i)=>x>=p.at[i]&&x<p.at[i]+p.size[i]))pos.y=Math.max(pos.y,p.height);
    return pos;
  }
  place(e) {
    const p=this.at(e.at,e.size);
    if(e.wall)p.sub(V(0,0,depths[e.model]??.34).applyAxisAngle(up,wallAngles[e.wall]));
    if(e.offset)p.add(V(...e.offset).applyAxisAngle(up,angle(e)));
    return p;
  }
  wall(dir,doors,style) {
    const horizontal='NS'.includes(dir),len=horizontal?this.w:this.h,depth=horizontal?this.h:this.w;
    const yaw=wallAngles[dir],loc=V(0,0,-depth*.5-.05).applyAxisAngle(up,yaw);
    const base=group(this.root,loc,yaw),side=group(base);
    this.walls[dir]=side;
    const b=new Batch(),trim=new Batch();
    const edges=this.info.corners?.[dir]||[0,0],flip='SW'.includes(dir);
    const span=len-edges[0]-edges[1],mid=(edges[0]-edges[1])*(flip?-.5:.5);
    trim.box(0,.027,0,len+.18,.09,.17,this.stone?'444147':'42291d','wood');
    trim.box(0,.077,0,len+.18,.018,.096,this.stone?'756f64':'ad8951','metal');
    for(let j=0;j<len;j++){
      const index=flip?len-1-j:j,x=j-len/2+.5;
      if(doors.includes(dir+index))trim.box(x,.086,.02,.93,.02,.21,'856641','metal');
      else if(index<edges[0]||index>=len-edges[1]){
        trim.box(x,.16,0,1,.3,.145,'482b22','wood');
        trim.box(x,.32,0,1,.031,.16,'bc965a','metal');
      }
      else b.tile(this.stone&&style!=='terrace'?'stone':style,x);
    }
    if(style!=='terrace'){
      const tint=this.stone?'746352':'492c24';
      b.box(mid,2.45,0,span+.2,.123,.22,tint,'wood');
      b.box(mid,2.37,.078,span+.2,.039,.109,'b38755','metal');
      b.box(mid,2.518,.01,span+.25,.035,.27,this.stone?'4b4946':'775036','wood');
      for(const s of sides){
        b.box(mid+s*span*.5,1.22,.026,.144,2.43,.18,tint,'wood');
        for(const y of [.15,2.31])b.box(mid+s*span*.5,y,.066,.23,.184,.22,tint,'wood');
      }
    }
    b.flush(side);trim.flush(base);
  }
  cut(view) {
    for(const dir in this.walls) {
      const wall=this.walls[dir];
      wall.visible=V(0,0,1).applyAxisAngle(up,wallAngles[dir]).dot(view)>-.032;
      wall.scale.y=this.interior.has(dir)?.16:1;
    }
    for(const [node,d] of this.decor) {
      const wall=this.walls[d.wall];
      if(wall)node.visible=wall.visible&&!this.interior.has(d.wall);
      else if(d.model==='house') node.visible=!this.interior.has(d.wall)&&
        (V(0,0,1).applyAxisAngle(up,wallAngles[d.wall]||0).dot(view)>-.079 || d.at[1]<=2&&d.wall==='W');
      if(node.userData.sill)node.userData.sill.visible=this.interior.has(d.wall);
    }
  }
}

function passages(root,links) {
  const b=new Batch();
  for(const {cells} of links)for(let i=1;i<cells.length-1;i++){
    const p=cell(cells[i]);
    const a=cell(cells[i-1]).sub(p),c=cell(cells[i+1]).sub(p);
    b.box(p.x,-.158,p.z,1.002,.318,1.002,'332a25','wood');
    for(let j=0;j<4;j++) b.box(p.x,.008,p.z+(j-1.5)*.25,.992,.025,.244,j%2?'866046':'78523e','wood');
    for(const d of [V(1),V(-1),V(0,0,1),V(0,0,-1)]){
      if(d.equals(a)||d.equals(c))continue;
      const q=p.clone().addScaledVector(d,.483),w=d.x?.085:1.008,h=d.z?.085:1.008;
      b.box(q.x,.157,q.z,w,.311,h,'482b22','wood');
      b.box(q.x,.317,q.z,w+.014,.031,h+.014,'bc965a','metal');
    }
  }
  b.flush(root);
}

export class Board {
  sections=new Map();
  constructor(root){
    this.root=root;
    this.grid=false;
  }
  sync(view,items){
    const {room}=view;
    const plan=view.floorplan||{level:room.id,rooms:[{...room,origin:[0,0]}],links:[]};
    this.id=room.id;
    const links=plan.links,visible=new Set(plan.rooms.map(r=>r.id));
    const holes=new Map([...visible].map(id=>[id,[]]));
    const cut=(id,side,p)=>{if(side)holes.get(id)?.push(side+p['NS'.includes(side)?0:1]);};
    for(const e of items)if(e.kind==='door')cut(e.room||room.id,e.wall,e.at);
    for(const l of links)cut(l.b,l.reverse,l.far);
    const low=V(1e4,0,1e4),high=V(-1e4,0,-1e4);
    const keys=[];
    for(const r of plan.rooms){
      const doors=holes.get(r.id).sort();
      const key=JSON.stringify([r.id,r.size,r.theme,r.origin,r.decor,r.terrain,r.fog,r.void,doors,r.corners]);
      let part=this.sections.get(r.id);
      if(!part||part.sig!==key){
        if(part)release(part.root);
        part=new Section(this.root,r,doors,key);
        this.sections.set(r.id,part);
      }
      part.info=r;
      part.interior.clear();
      keys.push(key);
      part.grid.visible=this.grid;
      low.min(cell(r.origin).add(V(-.5,0,-.5)));
      high.max(cell(r.origin).add(cell(r.size)).add(V(-.5,0,-.5)));
    }
    for(const [name,old] of this.sections)if(!visible.has(name)){
      release(old.root);
      this.sections.delete(name);
    }
    for(const l of links){
      this.sections.get(l.a).interior.add(l.side);
      this.sections.get(l.b).interior.add(l.reverse);
      for(const xy of l.cells){low.min(cell(xy).sub(V(.5,0,.5)));high.max(cell(xy).add(V(.5,0,.5)));}
    }
    const linkKey=JSON.stringify(links);
    if(linkKey!==this.linkKey) {
      release(this.corridors);
      this.corridors=group(this.root);
      passages(this.corridors,links);
      this.linkKey=linkKey;
    }
    this.links=links;
    this.min=low;this.max=high;
    this.current=this.sections.get(room.id);
    this.outsideOpen=this.sections.size>1&&plan.rooms.some(r=>r.theme==='street');
    const key=keys.sort().join('|')+JSON.stringify(links.map(l=>[l.door,l.back].sort()).sort());
    const changed=key!==this.key;
    this.key=key;
    return changed;
  }
  of(e) {return this.sections.get(e.room)||this.current;}
  surface([x,z]){
    for(const sec of this.sections.values()){
      const [a,b]=sec.info.origin,u=x-a,v=z-b;
      if(u>=0&&u<sec.w&&v>=0&&v<sec.h&&!sec.info.void?.some(p=>p[0]===u&&p[1]===v))
        return sec.at([u,v]);
    }
    return V(x,0,z);
  }
  setGrid(visible) {
    this.grid=visible;
    for(const part of this.sections.values())part.grid.visible=visible;
  }
  cut(view) {for (const section of this.sections.values())section.cut(view);}
  pick(ray){
    const plane=new T.Plane(up,0),p=ray.intersectPlane(plane,V());
    if(!p)return null;
    let nearest=Infinity,hit=null;
    for(const [room,sec] of this.sections){
      let point=p;
      const profile=sec.land?.profile;
      if(profile){
        point=null;
        for(let j=0;j<sec.h;j++){
          const edge=sec.info.origin[1]+j-.5;
          const normal=V(0,1,profile[j]-profile[j+1]).normalize();
          const strip=new T.Plane().setFromNormalAndCoplanarPoint(normal,V(0,profile[j],edge));
          const hit=ray.intersectPlane(strip,V());
          if(hit&&hit.z>=edge&&hit.z<edge+1&&(!point||hit.y>point.y))point=hit;
        }
      }
      for(const zone of sec.platforms) {
        plane.constant=-zone.height;
        const elevated=ray.intersectPlane(plane,V()),at=sec.at(zone.at,zone.size);
        if(elevated&&Math.abs(elevated.x-at.x)<=zone.size[0]/2&&Math.abs(elevated.z-at.z)<=zone.size[1]/2)point=elevated;
      }
      if(!point)continue;
      const [x,z]=sec.info.origin,at=[Math.floor(point.x-x+.5),Math.floor(point.z-z+.5)];
      if(at.some((v,i)=>v<0||v>=sec.info.size[i]))continue;
      if(sec.info.void?.some(v=>v[0]===at[0]&&v[1]===at[1]))continue;
      const d=ray.origin.distanceTo(point);
      if(d<nearest){nearest=d;hit={room,at};}
    }
    if(!hit)for(const l of this.links)if(l.cells.some(([x,z])=>Math.abs(x-p.x)<.5&&Math.abs(z-p.z)<.5))
      return {room:l.a,id:l.door};
    return hit;
  }
}

// The special doorway view is built from the server's sight cone, not the map.
export function buildLookout(root,door){
  sculpt(group(root),door);
  const b=new Batch(),view=door.outlook;
  for(let i=0;i<=view.extent;i++){
    const w=1.53+Math.floor(i*.51)*1.6;
    b.box(0,-.105,-i,w,.19,.994,'302422','wood');
    b.box(0,-.133,-i,w+.026,.024,1.003,'c59449','metal');
    for(let j=0;j<5;j++)b.box(0,-.022,-i+(j-2)*.2,w,.042,.196,view.stone?'545966':planks[(i*2+j)%5],view.stone?'plain':'wood');
    for(const s of sides) b.box(s*(w/2-.025),.002,-i,.021,.02,.942,'c59449','metal');
  }
  b.flush(root);
  for(const p of view.objects){
    const item=sculpt(group(root,V(p.right,p.height,-p.depth),p.yaw*rad),p);
    item.scale.setScalar(p.scale||1);
  }
}
