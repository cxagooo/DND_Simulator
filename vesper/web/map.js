import {visible} from './drafts.js';
import {btn,esc} from './icons.js';
const colors=['#79d4c5','#a9cc8e','#c4aff8','#dc917a'];
const name=(x,y,text,size=12,color='#eee0c5')=>'<text x="'+x+'" y="'+y+'" font-size="'+size+'" fill="'+color+'" text-anchor="middle" dominant-baseline="central">'+esc(text)+'</text>';
function roomLabel(r,items,x,y,step,current){
  const [w,h]=r.size;
  const font=Math.min(15,step*.55,(w-.5)*step/(Array.from(r.name).length+1));
  if(font<8)return '';
  const width=(Array.from(r.name).length+1)*font/step;
  const rows=Array.from({length:h},(_,i)=>i).sort((a,b)=>Math.abs(2*a+1-h)-Math.abs(2*b+1-h));
  const row=rows.find(j=>!items.some(e=>{
    const [a,b]=e.at,[u,v]=e.size||[1,1];
    return b<=j&&b+v>j&&a<(w+width)/2&&a+u>(w-width)/2;
  }));
  if(row===undefined)return '';
  return '<g class="area-title">'+name(x+w*step/2,y+(row+.5)*step,r.name,font,current?'#f5d79f':'#b9cec6')+'</g>';
}
export function plan(v) {
  const {rooms,links}=v.floorplan||{rooms:[{...v.room,origin:[0,0]}],links:[]};
  const sources=new Map(rooms.map(r=>[r.id,r]));
  const lo=[0,1].map(i=>Math.min(...rooms.map(r=>r.origin[i])));
  const hi=[0,1].map(i=>Math.max(...rooms.map(r=>r.origin[i]+r.size[i])));
  const step=Math.min(590/(hi[0]-lo[0]),487/(hi[1]-lo[1]));
  const xy=(p,o=[0,0])=>p.map((a,i)=>22+(a+o[i]-lo[i])*step);
  const [w,h]=xy(hi).map(n=>n+22);
  const rect=(x,y,sx,sy,fill,stroke,rx=0)=>'<rect x="'+x+'" y="'+y+'" width="'+sx+'" height="'+sy+'" fill="'+fill+'" stroke="'+stroke+'" rx="'+rx+'"/>';
  const parts=[],items=visible(v);
  for(const r of rooms){
    const [x,y]=xy(r.origin),[u,z]=r.size;
    parts.push(rect(x,y,step*u,step*z,r.id===v.room.id?'#203234':'#162528','#bc985e'));
    const road=r.terrain?.land?.road;
    if(road)parts.push(rect(x+road[0]*step,y,(road[1]-road[0])*step,step*z,'#50402e','none'));
    if(r.terrain?.land)for(const p of r.terrain.platforms||[]){
      parts.push(rect(x+step*p.at[0],y+step*p.at[1],step*p.size[0],step*p.size[1],'#785039','none'));
    }
    for(let i=0;i<u;i++)for(let j=0;j<z;j++){
      const a=x+step*i,b=y+step*j;
      const blocked=r.void?.some(([p,q])=>p===i&&j===q);
      const tile=rect(a,b,step,step,blocked?'#0c181c':'transparent','#47514a');
      parts.push(blocked?tile:'<g data-act="square" data-id="'+esc(r.id)+'" data-arg="'+i+','+j+'"><title>'+esc(r.name)+' · 第 '+(i+1)+' 列第 '+(j+1)+' 行</title>'+tile+'</g>');
      if(rooms.length===1){
        if(i===0)parts.push(name(a-11,b+step/2,j+1));
        if(j===0)parts.push(name(a+step/2,b-11,i+1));
      }
    }
    if(rooms.length>1)
      parts.push(roomLabel(r,items.filter(e=>(e.room||v.room.id)===r.id),x,y,step,r.id===v.room.id));
  }
  for(const link of links) {
    const points=link.cells.map(q=>xy(q).map(t=>t+step/2).join(',')).join(' ');
    parts.push('<g data-act="passage" data-id="'+esc(link.door)+'"><polyline points="'+points+'" stroke="#517568" stroke-width="'+step*.6+'" fill="none"/><polyline points="'+points+'" stroke="#b2e9c5" stroke-width="2" fill="none"/></g>');
  }
  let list='';
  items.forEach((e,i)=>{
    const s=e.parent?.54:.85,room=sources.get(e.room||v.room.id);
    const [x,y]=xy(e.at,room.origin),[a,b]=(e.size||[1,1]).map(n=>n*step);
    const cx=x+a*(e.parent?.68:.5),cy=y+b*(e.parent?.68:.5),player=e.kind==='player',pawn=player||['foe','npc'].includes(e.kind);
    const c=player?colors[e.face]:e.kind==='foe'?'#e18974':e.kind==='npc'?'#ecc37c':e.kind==='door'?(e.open?'#426e60':'#825435'):e.block?'#655347':'#395352';
    const label=pawn?e.name.slice(0,1):i+1;
    parts.push('<g data-act="select" data-id="'+esc(e.id)+'"><title>'+esc(e.name)+'</title>'+
      (pawn?'<circle cx="'+cx+'" cy="'+cy+'" r="'+a*.41+'" stroke="'+(e.id===v.me.id?'#ffedb3':c)+'" stroke-width="2" fill="'+c+'"/>':
        rect(cx-a*s/2,cy-b*s/2,a*s,b*s,c,'#b7915d',2))+name(cx,cy,label,Math.min(16,step*.42),pawn?'#102125':'#f4e6cb')+'</g>');
    list+='<button data-act="select" data-id="'+esc(e.id)+'"><b>'+esc(label)+'</b><span>'+esc(e.name)+'<small>'+esc(room.name)+'</small></span><small>'+esc(e.feet)+' 尺</small></button>';
  });
  const up={N:'北',W:'西',S:'南',E:'东'}[v.room.terrain?.land?.up||'N'];
  return '<div class="split map"><section><small>'+up+' ↑　每格 5 尺　点空格拟稿，点标记选中</small><svg viewBox="0 0 '+w+' '+h+'">'+parts.join('')+
    '</svg></section><div class="place-list">'+list+'</div></div><footer>'+btn('routes','走过的路　N','teal')+'<small>已去过 '+v.places.length+' 处</small></footer>';
}

export function routes(v,id) {
  const places=v.routes,chosen=places[id]||places[v.room.id],path=chosen.path||[];
  const sorted=Object.values(places).sort((a,b)=>a.path.length-b.path.length);
  const columns=[];
  for(const p of sorted)(columns[Math.max(0,p.path.length-1)]??=[]).push(p);
  const x=182,y=83,positions=new Map(),width=columns.length*x,height=Math.max(...columns.map(c=>c.length))*y+10;
  columns.forEach((col,i)=>col.forEach((p,j)=>positions.set(p.id,[i*x+x/2,(height-(col.length-1)*y)/2+j*y])));
  const parts=[];
  for(const dest of sorted)for(const edge of dest.links){
    if(dest.id>=edge.place||!positions.has(edge.place))continue;
    const [a,b]=positions.get(dest.id),[c,d]=positions.get(edge.place);
    const active=path.includes(dest.id)&&path.includes(edge.place)&&Math.abs(path.indexOf(dest.id)-path.indexOf(edge.place))===1;
    parts.push('<path d="M '+a+' '+b+' L '+c+' '+d+'" stroke="'+(active?'#efc777':'#57635c')+'" stroke-width="2"/>');
  }
  for(const p of sorted) {
    const [cx,cy]=positions.get(p.id),focus=path.includes(p.id);
    const drawn='<rect x="'+(cx-73)+'" y="'+(cy-30)+'" width="146" height="60" rx="5" fill="'+(focus?'#25413f':'#192a30')+'" stroke="'+(focus?'#d9b579':'#656047')+'"/>';
    parts.push('<g data-act="routes" data-id="'+esc(p.id)+'">'+drawn+name(cx,cy-9,p.name,15)+name(cx,cy+13,p.team.join('、')||p.floor,12,'#8bcaba')+'</g>');
  }
  const first=visible(v).find(e=>e.id===chosen.first);
  return '<p>只标记你走过的门。点击地点查看从当前位置出发的路线。</p><div class="itinerary"><svg width="'+width+'" height="'+height+'">'+parts.join('')+'</svg></div>'+
    '<p class="gold">'+esc(path.map(p=>places[p].name).join('　→　')||'没有已记录的连通路线。')+'</p><footer>'+btn('map','平面图　M')+
    (first?btn('select','选中第一处出口 · '+first.name,'teal',first.id):'')+'</footer>';
}
