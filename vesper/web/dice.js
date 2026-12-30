// Dice are a receipt. No roll is sampled in this renderer.
import * as T from './vendor/three.module.js';
import {$,esc} from './icons.js';
import {V} from './miniatures.js';
const TAU=2*Math.PI,front=V(0,0,1);
let view,renderer,scene,camera,frame,timeout;
function pentagonal(){
  const vertices=[],mid=[];
  const h=(1-Math.cos(Math.PI/5))/(1+Math.cos(Math.PI/5));
  for(let i=0;i<10;i++)mid.push([Math.cos(i*TAU/10)*.93,i%2?-h:h,Math.sin(i*TAU/10)*.93]);
  for(let i=0;i<10;i++){
    const p=[0,i%2?-1:1,0],a=mid[i],b=mid[(i+1)%10],c=mid[(i+2)%10];
    vertices.push(...p,...a,...b,...b,...c,...p);
  }
  const geo=new T.BufferGeometry();
  geo.setAttribute('position',new T.Float32BufferAttribute(vertices,3));
  geo.computeVertexNormals();
  return geo;
}
function build(n,value,dim,tens=false){
  const kind={4:T.TetrahedronGeometry,6:T.BoxGeometry,8:T.OctahedronGeometry,12:T.DodecahedronGeometry,20:T.IcosahedronGeometry}[n];
  const geo=n===10?pentagonal():n===6?new kind(1.19,1.19,1.19).toNonIndexed():new kind(1,0);
  const pos=geo.attributes.position;
  const faces=[];
  for(let i=0;i<pos.count;i+=3){
    const a=V().fromBufferAttribute(pos,i),b=V().fromBufferAttribute(pos,i+1),c=V().fromBufferAttribute(pos,i+2);
    const normal=V().crossVectors(b.clone().sub(a),c.clone().sub(a)).normalize();
    if(normal.dot(a)<0)normal.negate();
    if(!faces.some(f=>f.normal.dot(normal)>.999)){
      faces.push({normal,d:normal.dot(a)});
    }
  }
  const body=new T.Group();
  const material=new T.MeshPhongMaterial({color:dim?0x455259:0x126466,shininess:38,side:T.DoubleSide});
  body.add(new T.Mesh(geo,material),new T.LineSegments(new T.EdgesGeometry(geo,12),new T.LineBasicMaterial({color:dim?0xa49e90:0xeec480})));
  const canvas=document.createElement('canvas');
  canvas.width=5*128;canvas.height=4*128;
  const ctx=canvas.getContext('2d');
  ctx.font='bold 86px Georgia,serif';ctx.textAlign='center';ctx.textBaseline='middle';
  ctx.fillStyle=dim?'#c3c1b7':'#ffefcf';
  const texture=new T.CanvasTexture(canvas);
  texture.colorSpace=T.SRGBColorSpace;
  const ink=new T.MeshBasicMaterial({map:texture,transparent:true,depthWrite:false});
  faces.forEach(({normal,d},i)=>{
    const x=i%5,y=Math.floor(i/5);
    const label=n===10&&tens?String(i*10).padStart(2,'0'):String(i+(n===10&&value===0?0:1));
    ctx.fillText(label,x*128+64,y*128+66,108);
    const size=({4:.59,6:.78,8:.554,10:.524,12:.59,20:.415})[n];
    const panel=new T.PlaneGeometry(size,size);
    const uv=panel.attributes.uv;
    for(let j=0;j<4;j++)uv.setXY(j,(x+uv.getX(j))/5,1-(y+1-uv.getY(j))/4);
    const text=new T.Mesh(panel,ink);
    text.position.copy(normal).multiplyScalar(d+.009);
    text.quaternion.setFromUnitVectors(front,normal);
    body.add(text);
  });
  const index=tens?value:value===0?0:value-1;
  body.userData.goal=new T.Quaternion().setFromUnitVectors(faces[index].normal,front);
  return body;
}
function clear(){
  clearTimeout(timeout);cancelAnimationFrame(frame);
  scene?.traverse(obj=>{
    obj.geometry?.dispose();
    obj.material?.map?.dispose();obj.material?.dispose();
  });
  scene=null;
  $('dice').hidden=true;
}
export function clearDice(){clear();}
export function showDice(dice){
  clear();
  const tray=$('dice'),n=Number(dice.expr.match(/d(\d+)/i)?.[1]);
  const rolls=dice.faces||[];
  const faces=n===100?rolls.flatMap(x=>[Math.floor(x%100/10),x%10]):rolls;
  const canShow=[4,6,8,10,12,20,100].includes(n)&&faces.length>0&&faces.length<=6;
  const caption=(dice.mode===1?'优势　':dice.mode===-1?'劣势　':'')+dice.expr;
  const detail=rolls.join(' / ')+(dice.mode?'　取 '+dice.kept:'')+(dice.mod?'　'+(dice.mod>0?'+':'−')+' '+Math.abs(dice.mod):'');
  tray.hidden=false;
  tray.innerHTML='<div><small>'+esc(caption)+'</small><strong>'+esc(dice.total)+'</strong><span>'+esc(detail)+'</span></div>';
  timeout=setTimeout(clear,4300);
  if(!canShow)return;
  if(!renderer){
    view=document.createElement('canvas');
    renderer=new T.WebGLRenderer({canvas:view,alpha:true,antialias:true});
    renderer.setPixelRatio(Math.min(2,devicePixelRatio));
  }
  tray.prepend(view);
  const w=2.2*faces.length;
  renderer.setSize(faces.length*82,88);
  scene=new T.Scene();
  camera=new T.OrthographicCamera(-w/2,w/2,1.18,-1.18,.1,30);
  camera.position.z=9;
  scene.add(new T.HemisphereLight(0xfff6ea,0xb0c5ef,1.44));
  const light=new T.DirectionalLight(0xffddae,2.01);
  light.position.set(-4,5,6);scene.add(light);
  const diceNodes=faces.map((val,i)=>{
    const node=build(n===100?10:n,val,!!dice.mode&&dice.kept!==val,n===100&&i%2===0);
    node.position.x=(i-(faces.length-1)/2)*2.2;scene.add(node);
    return node;
  });
  const start=performance.now();
  function tick(now){
    const p=Math.max(0,Math.min(1,(now-start)/890)),t=(1-p)**2;
    diceNodes.forEach((node,i)=>{
      node.quaternion.setFromEuler(new T.Euler(t*8,t*(9+i),t*4)).multiply(node.userData.goal);
      node.position.y=.2*(1-p)*Math.abs(Math.sin(3*Math.PI*p));
    });
    renderer.render(scene,camera);
    if(p<1)frame=requestAnimationFrame(tick);
  }
  frame=requestAnimationFrame(tick);
}
