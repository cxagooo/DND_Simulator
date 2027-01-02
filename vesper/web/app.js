import {World} from './world.js';
import {library,clamp,picturesReady} from './miniatures.js';
import {Link,post} from './net.js';
import {words,combine,all,targeting,visible} from './drafts.js';
import {Lobby} from './lobby.js';
import {Dialogs} from './dialogs.js';
import {showDice,clearDice} from './dice.js';
import * as hud from './hud.js';
import {$,icon} from './icons.js';

const editor=$('message'),placeholder=editor.placeholder;
const textLength=s=>Array.from(s).length;
class Tabletop {
  link=new Link();
  tokens=[];
  drafts=new Map();
  selected='';mode='';generated='';
  seat=0;
  hoverCache=new Map();
  labels=new Map();
  constructor(Journal){
    this.world=new World($('scene'));
    this.dialog=new Dialogs(this);
    // A running older host can serve app.js before journal.js is allowlisted.
    this.journal=Journal?new Journal(this):{
      clear(){},
      sync(){document.querySelectorAll('.pick').forEach(label=>label.hidden=true);},
      open(root){root.textContent='请重启桌主程序，再刷新页面使用共享和笔记。';},
    };
    this.lobby=new Lobby(this);
    this.world.padding=()=>{
      const mobile=matchMedia('(max-width: 800px)').matches;
      switch(document.body.dataset.phase){
        case 'lobby':return mobile?[5,0,5,20]:[16,10,16,96];
        case 'guest':return [0,0,0,0];
      }
      if(this.world.inspection)return mobile?[10,10,10,$('detail').offsetHeight+14]:[$('detail').offsetWidth+32,32,16,32];
      const height=$('toolbar').offsetHeight;
      return mobile?[5,55,5,height+8]:[68,37,12,height+21];
    };
    this.world.onPick=(hit,event)=>this.pick(hit,event);
    this.world.onHover=(hit,x,y)=>this.hover(hit,x,y);
    this.world.onFrame=()=>this.positionLabels();
    this.world.onCamera=yaw=>{
      const north=$('north'),up=this.v?.room.terrain?.land?.up||'N';
      if(north)north.style.transform='rotate('+(yaw+'NWSE'.indexOf(up)*Math.PI/2)+'rad)';
    };
    this.link.update=v=>this.update(v);
    this.link.preview=hud.preview;
    this.link.status=()=>hud.status(this.link);
    this.link.error=msg=>this.toast(msg);
    this.link.received=previous=>{
      if(previous!=null&&previous===editor.value){
        editor.value=this.generated='';
        editor.blur();
      }
      $('lines').scrollTop=$('lines').scrollHeight;
      hud.status(this.link);
    };
    $('open-book').insertAdjacentHTML('afterbegin',icon('book',21));
    // An already-running older host can serve this file but not the new module.
    import('./dictation.js').then(({Dictation})=>{
      this.dictation=new Dictation({
        ready:()=>this.v&&!this.dialog.kind,
        read:(path,pcm)=>this.link.read(path,pcm),
        status:note=>{this.link.voiceNote=note;this.link.status();},
        toast:message=>this.toast(message),
        accept:(text,direct)=>{
          if(direct&&!this.link.pending&&!this.link.busy&&!this.dialog.kind)this.link.submit('/declare',{text});
          else this.prefill(text,true,true);
        }
      });
    }).catch(()=>{
      $('dictation').disabled=true;
      $('mic').innerHTML=icon('mic',20);
      $('mic').onclick=()=>this.toast('语音输入尚未加载，请重启桌主程序再刷新页面。');
    });
    document.addEventListener('click',event=>{
      const button=event.target.closest('[data-act]');
      if(!button||button.disabled)return;
      const {act,id,arg}=button.dataset;
      this.action(act,event,id,arg);
    });
    document.addEventListener('keydown',e=>this.keys(e));
    editor.addEventListener('input',()=>hud.status(this.link));
    document.addEventListener('visibilitychange',()=>{if(!document.hidden&&this.link.state)this.link.schedule(10);});
    window.addEventListener('resize',()=>this.hideHint());
    $('scene').addEventListener('webglcontextlost',event=>{
      event.preventDefault();
      this.toast('三维画面已暂停，等待显卡恢复。');
    });
    $('scene').addEventListener('webglcontextrestored',()=>this.world.dirty(true));
    $('dice').addEventListener('click',clearDice);
  }
  toast(text) {
    const elem=this.noticeNode??=$("toast");
    if($('modal').open)$('modal').append(elem);
    else document.body.append(elem);
    elem.textContent=text;elem.hidden=false;
    clearTimeout(this.notice);
    this.notice=setTimeout(()=>{elem.hidden=true;document.body.append(elem);},3600);
  }
  find(id){return this.v&&this.items.get(id);}
  async changeSeat(index,role=0,name=''){
    const old=this.seat;
    if(this.v&&index===old){this.dialog.close();return;}
    this.dictation?.cancel();
    if(this.v)this.drafts.set(old,{text:editor.value,generated:this.generated});
    this.seat=index;
    try{await this.link.join(this.tokens[index],role,name);}
    catch(error){this.seat=old;throw error;}
  }
  update(v) {
    const fresh=!this.v||this.v.me.id!==v.me.id;
    const moved=fresh||v.room.id!==this.v.room.id;
    const last=this.v;
    this.v=v;
    if(fresh||!!last.round!==!!v.round)this.quickPage=v.round?'combat':'explore';
    if(last?.me.quickbar?.entries[this.mode]&&!v.me.quickbar?.entries[this.mode])this.mode='';
    if(this.dialog.kind==='more'&&!moved&&JSON.stringify(last.me.quickbar)!==JSON.stringify(v.me.quickbar))
      this.dialog.show('more');
    this.items=new Map(all(v).map(e=>[e.id,e]));
    if(fresh){
      this.journal.clear();
      document.body.dataset.phase='play';
      document.title=v.title+' · 暮影桌';
      $('entrance').hidden=true;$('entrance').innerHTML='';
      $('journal').hidden=$('hud').hidden=false;
      editor.placeholder=placeholder;
      editor.value=this.drafts.get(this.seat)?.text||'';
      this.generated=this.drafts.get(this.seat)?.generated||'';
      editor.blur();
      this.showNames=false;
      clearDice();
      this.world.resize();
    }
    if(moved){
      this.mode=this.selected='';
      this.dialog.close();
    }
    this.hideHint();this.hoverCache.clear();
    const events=this.world.sync(v,{reset:fresh});
    if(!this.world.pieces.has(this.selected))this.selected='';
    if(v.ticket.id&&v.ticket.id!==last?.ticket.id)this.mode=this.selected='';
    hud.header(this);hud.toolbar(this);hud.ticket(v);hud.selection(this);
    hud.status(this.link);hud.journal(v,fresh,this.journal);
    this.makeLabels();
    this.dialog.transfer?.sync();
    if(this.dialog.equipment){
      this.dialog.equipment.sync();
      this.dialog.equipment.render();
    }
    if(['map','bag','routes','sheet','give','administer'].includes(this.dialog.kind))
      this.dialog.show(this.dialog.kind,this.dialog.id);
    if(this.dialog.kind==='detail'){
      const old=all(last).find(e=>e.id===this.dialog.id);
      const next=this.find(this.dialog.id);
      if(!next||!old||this.dialog.through&&!next.outlook)this.dialog.close();
      else if(JSON.stringify(next)!==JSON.stringify(old))this.dialog.detail(next.id,this.dialog.through);
    }
    const rolls=events.filter(e=>e.dice);
    const roll=rolls.filter(e=>e.kind==='roll'||e.actor===v.me.id).at(-1)||rolls.at(-1);
    if(roll)showDice(roll.dice);
  }
  makeLabels(){
    const layer=$('labels');
    layer.replaceChildren();this.labels.clear();
    if(!this.v)return;
    for(const e of visible(this.v)){
      if(!this.showNames&&(e.quiet||!['player','foe','npc'].includes(e.kind)))continue;
      const label=document.createElement('span');
      label.className='tag '+(e.kind==='foe'?'enemy':e.kind==='player'?'hero':'');
      label.textContent=e.name+(e.id===this.v.me.id?' · 你':'');
      layer.append(label);this.labels.set(e.id,label);
    }
    this.world.dirty();
  }
  positionLabels(){
    if(!this.labels.size||this.world.inspection)return;
    const placed=[];
    for(const key of ['location','party','camera','order','toolbar','ticket','selection']){
      const elem=$(key);
      if(elem.hidden)continue;
      const {x,y,width:w,height:h}=elem.getBoundingClientRect();
      if(w&&h)placed.push({x,y,w,h});
    }
    const rows=[];
    for(const [id,label] of this.labels){
      const at=this.world.label(id);
      label.hidden=!at||id===this.world.highlighted;
      if(label.hidden)continue;
      const rank=id===this.v.me.id?0:({player:1,foe:1,npc:2}[this.find(id).kind]||3);
      rows.push({label,at,rank});
    }
    for(const row of rows){
      row.w=row.label.offsetWidth;
      row.h=row.label.offsetHeight;
    }
    for(const {label,at:[a,b],w,h} of rows.sort((a,b)=>a.rank-b.rank||b.at[1]-a.at[1])){
      const centre=a-w/2,sign=a>this.world.w/2?1:-1;
      const fits=({x,y})=>x>1&&x+w<this.world.w-1&&y>2&&y+h<this.world.h-5&&
        !placed.some(t=>x+w>t.x-2&&x<t.x+t.w+2&&y+h>t.y-2&&y<t.y+t.h+2);
      let pos;
      for(let n=0;n<3&&!pos;n++){
        const y=b-h-n*(h+4);
        pos=[0,.65,-.65,1.12,-1.12].map(s=>({x:centre+s*w*sign,y})).find(fits);
      }
      if(!pos){label.hidden=true;continue;}
      const {x,y}=pos,lx=clamp(a-x,6,w-6),ly=h-2;
      const dx=a-x-lx,dy=b-y-ly;
      label.style.transform='translate('+Math.round(x)+'px,'+Math.round(y)+'px)';
      label.style.setProperty('--distance',(Math.hypot(dx,dy)>4?Math.hypot(dx,dy):0)+'px');
      label.style.setProperty('--angle',Math.atan2(dy,dx)+'rad');
      label.style.setProperty('--lx',lx+'px');
      label.style.setProperty('--ly',ly+'px');
      placed.push({x,y,w,h});
    }
  }
  hideHint(){
    clearTimeout(this.delay);
    this.hoverKey='';
    $('hover').hidden=true;
    this.world.highlighted='';
    if(this.world.path)this.world.preview(null);
    this.world.dirty();
  }
  hover(hit,x,y){
    if(!hit||!this.v||this.dialog.kind)return this.hideHint();
    const key=JSON.stringify([hit.room,hit.at,hit.id,this.mode]);
    const tip=$('hover');
    const position=()=>{
      tip.style.left=clamp(x+14,4,this.world.w-tip.offsetWidth-6)+'px';
      tip.style.top=Math.max(4,y-tip.offsetHeight-12)+'px';
    };
    const show=text=>{tip.hidden=false;tip.textContent=text;position();};
    if(key===this.hoverKey){position();return;}
    this.hideHint();this.hoverKey=key;
    const e=this.find(hit.id);
    if(targeting(this.v.me,this.mode)==='point'){
      if(!hit.at)return show('请选择地图上的位置。');
      this.world.preview(hit,null,this.mode==='cloud');
      return show(this.mode==='cloud'?'云雾术 · 半径 20 尺':this.mode==='pin'?'标记此处':this.v.me.quickbar.entries[this.mode].label+' · 选择位置');
    }
    if(e){
      this.world.highlighted=e.id;this.world.dirty();
      return show((e.room_name?e.room_name+' · ':'')+e.name+'　'+e.feet+' 尺'+(hit.stack.length>1?' · '+hit.stack.length+' 件':''));
    }
    if(!hit.at||this.mode)return;
    const label=(this.world.board.sections.get(hit.room)?.info.name||'')+' · '+(hit.at[0]+1)+' 列 '+(hit.at[1]+1)+' 行';
    show(label);
    this.world.preview(hit);
    const apply=r=>{
      if(this.hoverKey!==key)return;
      this.world.preview(hit,r);
      const line='直线 '+r.straight_ft+' 尺';
      show(r.error||label+'　'+line+(r.cost==null?'':' · 路线 '+r.cost+' 尺'));
    };
    if(this.hoverCache.has(key))return apply(this.hoverCache.get(key));
    const rev=this.v.rev;
    this.delay=setTimeout(async()=>{
      let r;
      try{r=await this.link.read('/preview',{room:hit.room,at:hit.at});}
      catch(error){if(error.temporary)return;r={error:error.message};}
      if(this.v.rev!==rev)return;
      this.hoverCache.set(key,r);apply(r);
    },115);
  }
  select(id){
    this.selected=id;
    this.mode='';
    this.hideHint();
    hud.selection(this);hud.toolbar(this);hud.camera(this);
  }
  pick(hit,ev){
    if(!this.v||this.dialog.kind)return;
    editor.blur();
    this.hideHint();
    if(!hit)return this.select('');
    if(targeting(this.v.me,this.mode)==='point'){
      if(!hit.at)return this.toast('请选择地图上的位置。');
      return this.draft({verb:this.mode,at:hit.at,room:hit.room},ev);
    }
    if(hit.id){
      if(this.mode)return this.draft({verb:this.mode,target:hit.id},ev);
      const i=hit.stack.indexOf(this.selected);
      return this.select(hit.stack[(i+1)%hit.stack.length]);
    }
    if(this.mode)return this.toast('请选择人物或物件。');
    this.select('');
    if(hit.at)this.draft({verb:'move',at:hit.at,room:hit.room},ev);
  }
  draft(cmd,ev={}){
    this.dialog.close();
    this.mode='';
    this.hideHint();
    hud.toolbar(this);hud.camera(this);
    const text=words(this.v,cmd);
    if(!text)return this.toast('现场已变化，请重新选择。');
    if(ev.ctrlKey&&!ev.shiftKey&&cmd.verb!=='report'){
      this.link.submit('/declare',{text});
      return;
    }
    this.prefill(text,ev.shiftKey);
  }
  prefill(text,append,spoken=false){
    const next=combine(editor.value,this.generated,text,append);
    if(textLength(next.text)>1500)return this.toast('一次最多 1500 字，原草稿已保留。');
    editor.focus({preventScroll:true});
    // Native edit transaction preserves undo for one appended action at a time.
    editor.setSelectionRange(next.replace?0:editor.value.length,editor.value.length);
    const insert=next.replace?next.text:next.text.slice(editor.value.length);
    if(!document.execCommand?.('insertText',false,insert)||editor.value!==next.text)editor.value=next.text;
    editor.setSelectionRange(editor.value.length,editor.value.length);
    editor.scrollTop=editor.scrollHeight;
    this.generated=spoken?'':next.generated;
    hud.status(this.link);
  }
  send(){
    const text=editor.value.trim();
    if(!this.v)return;
    if(!text){
      if(hud.status(this.link))this.link.submit('/retry',{});
      else editor.focus();
      return;
    }
    if(textLength(text)>1500)return this.toast('一次最多 1500 字。');
    this.link.submit('/declare',{text},editor.value);
  }
  action(k,ev={},id='',arg=''){
    if(k==='send')return this.send();
    if(!this.v)return;
    if(k==='agents'&&this.link.dm){
      window.open('/dm.html#dm='+encodeURIComponent(this.link.dm),'_blank','noopener,noreferrer');
      return;
    }
    const v=this.v,d=this.dialog;
    if(k==='quick-page'&&v.me.quickbar){
      const page=id||(this.quickPage==='explore'?'combat':'explore');
      if(page!==this.quickPage){
        this.quickPage=page;
        this.select('');
      }
      return;
    }
    if(k==='exit'){
      if(d.kind)d.close();else this.select('');
      return;
    }
    if(k.startsWith('transfer-'))return d.transfer?.action(k,id);
    if(k.startsWith('gear-'))return d.equipment?.action(k,id);
    if(k==='note-clear')return this.journal.clear();
    if(k==='note-add')return d.show('notebook','append');
    if(k==='note-team'||k==='note-chosen')return this.journal.share(k==='note-team');
    if(d.show(k,id))return;
    const target=id||this.selected;
    switch(k){
      case 'square':
        d.close();
        return this.pick({room:id,at:arg.split(',').map(Number)},ev);
      case 'seat':return this.changeSeat(Number(id)).catch(error=>this.toast(error.message));
      case 'player':
        if(targeting(v.me,this.mode)==='target')return this.draft({verb:this.mode,target:id},ev);
        if(!this.find(id))return this.toast(v.party.find(p=>p.id===id)?.location||'远处');
        if(!this.mode&&id===v.me.id)return d.show('sheet');
        // Fall through for a targetable party member.
      case 'passage':case 'select':
        if(!this.find(id))return;
        d.close();
        if(targeting(v.me,this.mode)==='target')return this.draft({verb:this.mode,target:id},ev);
        if(this.mode!=='pin'&&targeting(v.me,this.mode)==='point'){
          const obj=this.find(id);
          if(obj.at)return this.draft({verb:this.mode,at:obj.at,room:obj.room||v.room.id},ev);
        }
        return this.select(id);
      case 'grid':this.world.board.setGrid(!this.world.board.grid);hud.camera(this);return;
      case 'home':return this.world.home();
      case 'detail':case 'doorway':return d.detail(target,k==='doorway');
      case 'rim':return this.world.refocus(true);
      case 'reset-detail':return this.world.refocus();
      case 'larger':return this.world.magnify(1.25);
      case 'smaller':return this.world.magnify(.8);
      case 'toggle-labels':d.close();this.showNames=!this.showNames;return this.makeLabels();
      case 'pass':case 'feed':return this.draft({verb:k==='feed'?'use':'give',target,to:arg},ev);
      case 'camp':return this.draft({verb:'rest',kind:arg},ev);
      case 'custom':return this.draft({verb:'custom',target,key:arg},ev);
      case 'vote':return this.draft({verb:'vote',yes:arg==='yes'},ev);
      case 'answer':return this.draft({verb:'answer',choice:arg},ev);
      case 'roll-check':
        if(v.ticket.kind==='check'&&v.ticket.roll_now&&v.ticket.id===id)
          this.link.submit('/roll-check',{ticket:id});
        return;
      case 'roll':return this.draft(v.ticket.choices?.roll?{verb:'answer',choice:'roll'}:{verb:'roll'},ev);
      case 'stand':case 'dodge':case 'dash':case 'disengage':case 'light':case 'second':
      case 'shield':case 'dismiss':case 'end':case 'report':case 'wait':
        return this.draft({verb:k},ev);
    }
    if(v.me.quickbar?.entries[k]?.words&&targeting(v.me,k)==='direct')return this.draft({verb:k},ev);
    if(targeting(v.me,k)!=='direct'&&!id){
      d.close();editor.blur();
      this.mode=this.mode===k?'':k;
      this.selected='';
      this.hideHint();
      hud.selection(this);hud.camera(this);hud.toolbar(this);
      return;
    }
    if(target)return this.draft({verb:k,target},ev);
    this.toast('请先选择物件。');
  }
  keys(ev){
    if(ev.isComposing||ev.keyCode===229||ev.repeat)return;
    const key=ev.key;
    if(key==='Escape'&&this.dictation?.active){ev.preventDefault();this.dictation.cancel();return;}
    if(key==='F8'&&this.v&&!this.dialog.kind){ev.preventDefault();this.dictation?.start('key');return;}
    if(ev.target.tagName==='SELECT'||(ev.target.type==='checkbox'&&key===' '))return;
    if(ev.target===editor){
      if(key==='Enter'&&!ev.shiftKey){ev.preventDefault();this.send();return;}
      if(key==='Escape'){ev.preventDefault();editor.blur();return;}
      if(key!=='F2')return;
    }
    if(!this.v)return;
    if(key==='Escape'){
      ev.preventDefault();return this.action('exit');
    }
    if(this.dialog.kind&&this.dialog.kind!=='detail')return;
    if(key==='Enter'){
      if(ev.target.tagName!=='BUTTON'&&!this.dialog.kind){ev.preventDefault();editor.focus();}
      return;
    }
    if(ev.metaKey||ev.altKey)return;
    const letter=key.toLowerCase();
    if(['q','e'].includes(letter)){ev.preventDefault();this.world.turn(letter==='q'?-1:1);return;}
    if(this.dialog.kind==='detail')return;
    const cmd={x:'quick-page',m:'map',n:'routes',p:'pin',g:'grid',h:'home',b:'bag',i:'equipment',d:'roll',r:'rest',f:'inspect',j:'journal',f2:'switch',tab:'toggle-labels',' ':'end','/':'help','?':'help'}[letter]||this.shortcuts?.[Number(ev.code.match(/^Digit([1-9])$/)?.[1]||letter)-1];
    if(!cmd||cmd==='end'&&!this.v.round)return;
    ev.preventDefault();
    this.action(cmd,ev);
  }
}
// Only the ephemeral, read-only frame server serves /snapshot. It has no seats.
async function still(ui){
  const secret=new URLSearchParams(location.hash.slice(1)).get('still');
  const {view,options:o,detail}=(await post('/still',{},secret)).data;
  ui.link.read=async()=>detail;
  ui.link.online=true;
  ui.link.state=view;
  ui.update(view);
  if(o.grid)ui.action('grid');
  if(o.labels)ui.action('toggle-labels');
  if(o.mode==='board'){
    if(o.target)ui.select(o.target);
  }else if(o.mode==='inspect'||o.mode==='doorway'){
    await ui.dialog.detail(o.target,o.mode==='doorway');
  }else ui.dialog.show(o.mode,o.target);
  if(o.mode==='equipment')await ui.dialog.gearReady;
  const m=ui.world.inspection||ui.world.mode;
  if(o.yaw!==undefined)m.yaw=m.aim.yaw=o.yaw*Math.PI/180;
  $('loading').remove();
  await picturesReady();
  await document.fonts.ready;
  await Promise.all(Array.from(document.images).map(i=>i.decode()));
  ui.world.resize();
  // Freeze the final pose. An animated room would keep redrawing behind
  // the dialog throughout Chromium's virtual-time capture window.
  cancelAnimationFrame(ui.world.next);
  ui.world.frame(performance.now());
  cancelAnimationFrame(ui.world.next);
  // The headless capture process may take a screenshot as soon as we signal it.
  ui.world.renderer.getContext().finish();
  await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  await post('/painted',{},secret);
}
async function run(){
  try{
    const [{Journal}]=await Promise.all([import('./journal.js').catch(()=>({})),library(()=>app.world.dirty())]);
    const app=new Tabletop(Journal);
    if(location.pathname==='/snapshot')return await still(app);
    await app.lobby.begin();
    $('loading').remove();
  }catch(error){
    console.error(error);
    const loading=$('loading');
    if(!loading)return;
    const message=error?.message||'团桌资源下载中断，请检查网络连接。';
    loading.querySelector('span').textContent=message.includes('WebGL')?'三维场景需要 WebGL 2。请在浏览器中启用硬件加速后重试。':message;
    loading.classList.add('failed');
  }
}
run();
