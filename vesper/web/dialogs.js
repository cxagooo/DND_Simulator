import {$,btn,esc,face,icon,line,tool} from './icons.js';
import {actions} from './drafts.js';
import {plan,routes} from './map.js';
import {post} from './net.js';

function card(action,label,note,id='',arg=''){
  return '<button class="ability" data-act="'+esc(action)+'" data-id="'+esc(id)+'" data-arg="'+esc(arg)+'">'+icon(action,25)+
  '<span>'+esc(label)+'<small>'+esc(note)+'</small></span></button>';
}
function bag(v,id) {
  const chosen=v.bag.find(e=>e.id===id)||v.bag[0];
  if(!chosen)return '<p>行囊空空。</p>';
  const entries=v.bag.map(e=>'<button data-act="bag" data-id="'+esc(e.id)+'" class="'+(e.id===chosen.id?'active':'')+'">'+
    icon(e.model==='book'||e.model==='portrait'?'book':'star',17)+esc(e.name)+'<small>'+esc(e.held?'手持':e.worn?'已穿戴':e.count>1?'× '+e.count:'')+'</small></button>').join('');
  const buttons=[btn('detail','近看','teal',chosen.id)];
  for(const [key,label] of Object.entries(chosen.extra))buttons.push(btn('custom',label,'teal',chosen.id,key));
  for(const k of ['use','equip','unequip','give','drop']){
    if(chosen.actions.includes(k))buttons.push(btn(k,actions[k],'',chosen.id));
    if(k==='use'&&chosen.aid_ally&&v.party.length>1)buttons.push(btn('administer','给队友喂药','',chosen.id));
  }
  return '<div class="split inventory"><section class="place-list">'+entries+'</section><section class="inventory-detail"><h2>'+esc(chosen.name)+'</h2>'+
    '<small>'+esc(chosen.held?'右手持有':chosen.worn?'已穿戴':'存放在行囊中')+'</small><p>'+esc(chosen.detail||chosen.desc)+'</p>'+
    '<div class="options">'+buttons.join('')+'</div></section></div>';
}
function abilities(m) {
  const choices=['dodge','dash','disengage','aid','stand'];
  let html=choices.map(k=>{const [name,,cost,desc]=m.abilities[k];return card(k,name+' · '+cost,desc);}).join('');
  if('shield' in m)html+=card('shield',(m.shield?'卸下':'举起')+'盾牌 · 动作',m.shield?'护甲等级 −2，左手可用。':'护甲等级 +2，占用左手。');
  if(m.areas.includes('cloud'))html+=card('cloud','云雾术 · 动作 / 一环 / 专注','在地图上选择中心，预览半径 20 尺的范围。');
  if(m.focus)html+=card('dismiss','结束专注',m.focus);
  return '<div class="cards">'+html+'</div>';
}
const plus=n=>(n>=0?'+':'')+n;
function sheet(m) {
  const rows=[['生命',m.hp+' / '+m.maximum],['护甲等级',m.ac],['移动速度',m.speed+' 尺'],['先攻',plus(m.init)],
    ['法术位',m.slots+' / '+m.slot_max],['豁免难度',m.dc],['近战命中',plus(m.hit)],[m.weapon,m.damage]];
  return '<section class="bio">'+face(m.face)+'<div><h2>'+esc(m.name)+'</h2><small>'+esc(m.role+' · '+m.level+' 级 · '+(m.dead?'死亡':m.stable?'稳定':m.effects.unconscious?'昏迷':m.prone?'倒地':'在场'))+'</small></div></section>'+
    '<div class="figures">'+rows.map(([k,val])=>'<div><small>'+esc(k)+'</small>'+esc(val)+'</div>').join('')+'</div>'+
    '<p>'+esc(Object.entries(m.talents).map(([k,val])=>k+' '+plus(val)).join('　·　'))+'</p><p class="muted">'+
    esc('生命骰 '+m.hd_left+'d'+m.hd+'　体质豁免 '+plus(m.con)+'　死亡豁免 '+m.saves[0]+' 成功 '+m.saves[1]+' 失败')+'</p>'+
    Object.entries(m.resources||{}).map(([k,v])=>'<p>'+esc(k)+'　'+esc(v)+'</p>').join('')+
    (m.spells.some(k=>!Object.hasOwn(actions,k))?'<p>'+esc(m.spells.filter(k=>!Object.hasOwn(actions,k)).join(' · '))+'</p>':'')+
    Object.entries(m.notes||{}).map(([k,v])=>'<h3>'+esc(k)+'</h3><p style="white-space:pre-wrap">'+esc(v)+'</p>').join('')+
    '<footer>'+btn('bag','查看行囊','teal')+'</footer>';
}
function help(){
  const rows=[['点击地面','拟定行走路线。开门后可点相邻房间。'],['点击物件','选择并查看可用动作。重复点击切换重叠物件。'],
    ['Shift · Ctrl','按住 Shift 逐行追加。Ctrl 立即发送这次动作。'],['Enter','发送输入框中的整段文字。Shift + Enter 换行。'],
    ['拖动 · Q / E','旋转镜头。滚轮缩放，中键或 Alt 拖动平移。'],['触摸','单指旋转，双指缩放和平移。'],
    ['H · G · Tab','镜头复位、五尺网格、显示所有名称。'],['M · N · P','平面图、走过的路、标记位置。'],
    ['1 – 7 · 空格','选动作。战斗中空格拟定结束回合。'],['B · D · R · F','行囊、拟定骰式、休息、细看。'],
    ['J · F2 · Esc','完整团志、轮换席位、取消。'],['DM 检定','确认投骰会直接提交本次检定。报实体骰可手填点数。']];
  return '<div class="guide">'+rows.map(([k,text])=>'<span>'+esc(k)+'</span><span>'+esc(text)+'</span>').join('')+'</div>'+
    '<footer>'+btn('toggle-labels','显示名称')+btn('routes','走过的路')+btn('switch','同伴与席位','teal')+'</footer>';
}
function giver(ui,id,feed){
  const others=ui.v.party.filter(e=>e.id!==ui.v.me.id);
  if(!others.length)return '<p>没有其他队友。</p>';
  return '<div class="cards">'+others.map(e=>card(feed?'feed':'pass',e.name,e.hp+' / '+e.maximum+' 生命',id,e.id)).join('')+'</div>';
}
function switcher(ui){
  return '<div class="cards">'+ui.tokens.map((_,i)=>btn('seat','本地席位 '+(i+1)+(i===ui.seat?' · 当前':''),i===ui.seat?'active':'',String(i))).join('')+'</div>'+
    '<p class="muted">切换时收起各席草稿和行囊。不同设备请使用各自的席位码。</p>'+
    (ui.host?'<footer>'+btn('invite','生成独立席位码','teal')+'</footer><div id="invite"></div>':'<p>请向桌主索取独立席位码。</p>');
}
const titles={agents:'Agent · 推理与调用',sheet:'人物卡',map:'平面图',routes:'走过的路',more:'其他动作',bag:'行囊',give:'交给队友',administer:'给队友喂药',rest:'扎营休息',help:'桌面操作',journal:'完整团志',switch:'同伴与席位'};
export class Dialogs {
  kind='';
  sequence=0;
  constructor(ui){
    this.ui=ui;
    this.panel=$('modal');
    this.panel.addEventListener('cancel',event=>{event.preventDefault();this.close();});
    this.panel.addEventListener('click',event=>{
      const r=this.panel.getBoundingClientRect();
      if(event.target===this.panel&&(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom))this.close();
    });
  }
  close(){
    this.sequence++;
    if(this.ui.noticeNode){document.body.append(this.ui.noticeNode);this.ui.noticeNode.hidden=true;}
    if(this.panel.open)this.panel.close();
    this.panel.innerHTML='';
    this.kind='';this.id='';
    document.body.classList.remove('private','inspecting');
    $('detail').hidden=true;
    $('detail').innerHTML='';
    this.ui.world.clearDetail();
    this.ui.world.dirty();
  }
  show(k,id=''){
    if(!titles[k])return false;
    const ui=this.ui,v=ui.v;
    if(k==='switch'&&ui.link.pending){ui.toast('请等待上一次提交的回执。');return true;}
    const same=this.kind===k;
    const oldScroll=same?(this.panel.querySelector('.place-list,.itinerary')||{}):{};
    const top=oldScroll.scrollTop||0,left=oldScroll.scrollLeft||0;
    this.close();
    ui.hideHint();
    this.kind=k;this.id=id;
    if(k==='switch')document.body.classList.add('private');
    const content={
      map:()=>plan(v),routes:()=>routes(v,id),sheet:()=>sheet(v.me),bag:()=>bag(v,id),
      more:()=>abilities(v.me),give:()=>giver(ui,id,false),administer:()=>giver(ui,id,true),
      agents:()=>'<section id="agent-desk">正在读取…</section>',
      help,switch:()=>switcher(ui),
      rest:()=>'<p>选择休息方式起草宣告，可以补充地点、警戒和时长。</p><div class="cards">'+card('camp','短休 · 1 小时','可以说明要使用的生命骰。','','short')+card('camp','长休 · 8 小时','可以说明守夜和扎营安排。','','long')+'</div>',
      journal:()=>'<div id="book" aria-label="完整团志">正在翻阅…</div>',
    }[k]();
    this.panel.dataset.kind=k;
    this.panel.innerHTML='<header>'+icon(k,23)+'<h2>'+esc(titles[k])+'</h2>'+tool('exit','关闭')+'</header><section class="modal-body">'+content+'</section>';
    this.panel.showModal();
    this.panel.querySelector('.place-list,.itinerary')?.scrollTo(left,top);
    if(k==='agents'){
      const root=$('agent-desk');
      import('./agents.js').then(({openAgents})=>{if(root.isConnected)openAgents(ui,root);})
        .catch(()=>{root.textContent='无法加载 Agent 面板，请重启桌主程序并刷新页面。';});
    }
    if(k==='journal')this.history(this.sequence);
    return true;
  }
  async history(sequence){
    try{
      let after=0,done=false,html='';
      while(!done){
        const {events}=await this.ui.link.read('/journal',{after});
        if(sequence!==this.sequence)return;
        html+=events.map(line).join('');
        done=events.length<100||events.at(-1).n<=after;
        if(!done)after=events.at(-1).n;
      }
      $('book').innerHTML=html||'<p>团志还没有发言。</p>';
      const body=this.panel.querySelector('.modal-body');
      body.scrollTop=body.scrollHeight;
    }catch(error){if(sequence===this.sequence)$('book').textContent=error.message;}
  }
  async invite(){
    const seq=this.sequence;
    const button=this.panel.querySelector('[data-act=invite]');
    if(!button||button.disabled)return;
    button.disabled=true;
    try{
      const data=(await post('/desk/invite',{},this.ui.host)).data;
      if(seq!==this.sequence)return;
      $('invite').innerHTML='<p>仅交给一位玩家。让对方用桌主的局域网地址打开团桌，粘贴此码入座。</p><code>'+esc(data.seat)+'</code>';
    }catch(error){if(seq===this.sequence){$('invite').textContent=error.message;button.disabled=false;}}
  }
  async detail(id,through=false){
    const ui=this.ui,item=ui.find(id);
    if(!item||through&&!item.outlook)return;
    this.close();ui.hideHint();
    this.kind='detail';this.id=id;this.through=through;
    const seq=this.sequence;
    document.body.classList.add('inspecting');
    const panel=$('detail');
    panel.hidden=false;
    const description=through?(item.outlook.objects.map(p=>p.feet+' 尺 · '+p.name).join('\n')||'门后暂时看不清其他东西。'):item.detail||item.desc;
    panel.innerHTML='<header><h2>'+esc(item.name)+'</h2>'+tool('exit','回到桌面')+'</header><p>'+esc(description)+'</p>'+
      (item.focus==='rim'?btn('rim','放大木框细节','teal'):'')+'<small>拖动旋转 · 中键平移 · 滚轮缩放</small>'+
      '<footer>'+btn('smaller','−')+btn('larger','+')+btn('reset-detail','复位')+btn('exit','回到桌面','primary')+'</footer>';
    ui.world.detail(item,through);
    if(!through&&item.variant){
      try{
        const data=await ui.link.read('/relief',{target:id});
        if(seq===this.sequence&&ui.find(id)?.variant===item.variant)ui.world.detail(item,false,data.model);
      }catch(error){if(seq===this.sequence)ui.toast(error.message);}
    }
  }
}
