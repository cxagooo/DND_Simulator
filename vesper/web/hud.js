import {$,badge,btn,esc,face,icon,line,tool} from './icons.js';
import {actions,visible,targeting} from './drafts.js';
const interruptions={ruling:'旧宣告未处理',timeout:'Codex 超时',network:'Codex 连接中断',login:'Codex 需登录',limit:'Codex 用量受限',missing:'未找到 Codex',cli:'Codex 运行失败',format:'回复格式异常',invalid:'主持处理出错',stale:'现场已变化',manual:'等待桌主接手',legacy:'等待桌主接手',internal:'主持服务异常'};
Object.assign(interruptions,{protocol:'请核对 Codex 版本',no_reply:'尚未提交答复'});
const panel=(id,html='')=>{const e=$(id);e.hidden=!html;e.innerHTML=html;};
const light={dim:'微光',bright:'明亮',dark:'黑暗'};
const hint=(k,m)=>m.abilities[k]?m.abilities[k][2]+(m.abilities[k][1]?' · '+m.abilities[k][1]+' 尺':'')+'\n'+m.abilities[k][3]:actions[k];
export function status(link){
  const v=link.state;
  if(!v)return;
  const manual=link.bridge!=='codex',reason=v.interruption||{};
  $('dictation').querySelector('[value=codex]').disabled=manual;
  const pending=v.waiting>0;
  const retry=link.online&&!manual&&!link.legacyDM&&reason.retry&&!$('message').value.trim();
  $('agents').hidden=!link.agents&&!link.dm;
  $('agents').textContent=link.dm?'主持台':'Agent';
  $('agents').title=link.dm?'以人类 DM 身份加入 · 在新标签页打开':'推理等级与调用原文';
  const label=!link.online?'等待重连':manual?'本地主持':link.legacyDM?'旧版主持':v.handoff?'主持中断':link.dm?'协作':!link.agents?'Codex 主持':'Codex';
  $('status').textContent=label;
  $('status').className=!link.online||link.legacyDM||v.handoff&&!manual?'interrupted':'';
  $('send').textContent=link.pending?'核对中':retry?'重试':'发送';
  $('send').disabled=!!link.pending;
  $('send').title=retry?'让 Codex 继续原发言，保留已结算的结果':'Enter 发送';
  let note='Shift 追加 · Ctrl 直发';
  if(!pending&&link.activity==='designing')note='新外观制作中 · 可继续行动';
  if(pending)note=(v.handoff?'等待桌主接手':'等待 DM 回复')+' · '+v.waiting+' 条';
  if(pending&&!manual&&!v.handoff)note=({routing:'正在判断行动',roleplay:'角色正在回应',thinking:'DM 正在考虑你的行动',reading:'DM 正在查阅资料',ruling:'DM 正在裁定',designing:'引擎 Agent 正在制作效果',narrating:'DM 正在叙述结果'})[link.activity]||note;
  if(pending&&link.activity==='review')note='等待人类 DM 确认';
  if(!manual&&v.handoff){
    note=interruptions[reason.reason]||'等待桌主接手';
    if(reason.retry)note+=(reason.narration?' · 结果已存':'')+(retry?' · 点重试继续':' · 留空可重试');
  }
  if(link.legacyDM)note='请重启桌主程序 · 刷新网页不会更新主持';
  if(!link.online)note=link.pending?'连接中断，正在核对回执':'连接中断，正在重连';
  $('hint').textContent=link.voiceNote||note;
  $('hint').className=link.voiceNote||pending||!link.online?'waiting':'';
  return retry;
}
export function journal(v,initial=false,selection) {
  const dock=$('lines'),follow=initial||dock.scrollHeight-dock.clientHeight-dock.scrollTop<58;
  const last=v.dialogue.at(-1)?.n;
  if(!initial&&String(last)===dock.dataset.n)return;
  dock.dataset.n=last;
  dock.innerHTML=v.dialogue.map(line).join('');
  selection.sync();
  if(follow)dock.scrollTop=dock.scrollHeight;
}
export function preview(text){
  const dock=$('lines');
  let row=dock.querySelector('.streaming');
  if(!text){row?.remove();return;}
  const follow=dock.scrollHeight-dock.clientHeight-dock.scrollTop<58;
  if(!row){
    dock.insertAdjacentHTML('beforeend',line({speaker:'dm',text:'',n:-1}));
    row=dock.lastElementChild;
    row.classList.add('streaming');
  }
  const body=row.querySelector('p');
  if(body.textContent!==text)body.textContent=text;
  if(follow)dock.scrollTop=dock.scrollHeight;
}
function party(v,visitor) {
  return v.party.map(p=>{
    const me=p.id===v.me.id;
    return '<button data-act="player" data-id="'+esc(p.id)+'" class="member '+(me?'self':'')+'" title="'+esc(p.role+' · '+p.location)+'">'+face(p.face,p.portrait)+
    '<span class="cardinfo"><strong>'+esc(p.name)+(me?' <small>你</small>':'')+'<em>'+(me?icon('shield',14)+v.me.ac:'')+'</em></strong>'+
    '<span class="hp"><i style="width:'+Math.min(100,Math.max(0,p.hp/Math.max(1,p.maximum)*100))+'%"></i></span><small>'+esc(p.near?p.role:p.location)+'<em>'+p.hp+' / '+p.maximum+'</em></small></span></button>';
  }).join('')+'<button data-act="switch" class="seat-link">'+icon('party',16)+(visitor?'切换角色':v.party.length>1?'同伴与席位':'邀请同伴')+'</button>';
}
export function header(ui) {
  const v=ui.v,r=v.room;
  panel('location','<div class="heading">'+badge()+'<div><h1>'+esc(v.title)+'</h1><div class="sub">'+esc(r.floor)+' <i>／</i> '+esc(r.name)+'</div></div></div>'+
    '<div class="time"><span>'+icon('clock',16)+esc(v.time)+'</span><small>'+icon(v.me.bright?'sun':'moon',15)+esc(v.me.obscured?'雾中':v.me.bright?'明亮':light[r.light]||'微光')+'</small></div>');
  panel('party',party(v,ui.visitor));
  panel('order',(v.round||v.order.length)?'<div class="initiative"><strong>第 '+v.round+' 轮</strong>'+v.order.map(e=>'<button data-act="select" data-id="'+esc(e.id)+'" class="'+(e.active?'current':'')+'">'+(e.value==null?'':e.value+' ')+esc(e.name)+'</button>').join('')+'</div>':'');
  camera(ui);
}
export function camera(ui){
  const controls=[['pin','标记 · P',ui.mode==='pin'],['map','平面图 · M'],['grid','网格 · G',ui.world.board.grid],['home','镜头复位 · H'],['help','操作指南 · ?']];
  panel('camera','<div class="tools">'+controls.map(([key,title,active])=>tool(key,title,active?'active':'')).join('')+'</div>'+
  '<button class="compass" data-act="home" title="北方 · 复位"><span id="north">北<i></i></span></button>');
  ui.world.dirty();
}
function resources(v){
  const m=v.me,t=m.turn,stats=[];
  const stat=(i,txt,state='')=>stats.push('<span class="'+state+'">'+(i?icon(i,15):'<i></i>')+esc(txt)+'</span>');
  if(v.round){
    stat('boot',t.move==null?'速度 '+m.speed+' 尺':t.move+' 尺');
    for(const [key,label] of [['action','动作'],['bonus','附赠'],['react','反应'],['interact','交互']])if(key in t)stat('',label,t[key]?'ready':'spent');
  }else stat('boot','速度 '+m.speed+' 尺');
  if(m.slot_max)stat('star',(m.attributes?'一环 ':'法术位 ')+m.slots+'/'+m.slot_max,'sky');
  if(m.resources?.二环法术位!=null)stat('star','二环 '+m.resources.二环法术位,'sky');
  if(m.resources?.术法点!=null)stat('','术法点 '+m.resources.术法点,'gold');
  if(m.wrath_max)stat('bolt','风暴之怒 '+m.wrath+'/'+m.wrath_max,'gold');
  if(m.spells.includes('shoot')&&m.ammo_label!=='')stat('shoot',(m.ammo_label??'箭矢')+' '+m.arrows,'gold');
  if(!v.round)stat('roll','生命骰 '+m.hd_left+'d'+m.hd);
  if(m.focus)stat('cloud',m.focus,'sky');
  stat('',v.ended?'冒险落幕':m.dead?'阵亡':m.prone?'倒地':v.round?v.active===m.id?'你的回合':'回合中':'自由探索','state');
  return stats.join('');
}
export function toolbar(ui) {
  const v=ui.v,m=v.me;
  const quick=m.quickbar,entries=quick?.entries||{},page=ui.quickPage||'explore';
  const skills=quick?[...quick[page]]:['attack',...m.spells.filter(k=>Object.hasOwn(actions,k))];
  if(!quick&&m.cantrips?.includes('light'))skills.push('light');
  if(!quick&&m.prone)skills.push('stand');
  skills.push('more');
  ui.shortcuts=skills;
  const keys=[...skills,'bag','equipment','rest','roll',...(v.round?['end']:[])];
  const equipped=v.bag.find(item=>item.id===m.equip);
  const hand=equipped?'<div class="held"><span>手持 · '+esc(equipped.name)+'</span>'+btn('unequip','收好','bare',m.equip)+btn('drop','放下','bare',m.equip)+'</div>':'';
  const bar=keys.map((k,i)=>{
    const index=i<skills.length?i+1:{bag:'B',equipment:'I',rest:'R',roll:'D',end:'空格'}[k];
    const active=ui.mode===k||(k==='light'&&m.effects.light);
    const row=entries[k];
    const label=row?.label||(k==='shoot'?m.abilities.shoot[0]:k==='more'?'更多':actions[k]);
    const badge=row?.badge!=null?'<em>'+esc(row.badge)+'</em>':'';
    const title=row?row.label+' · '+row.hint:k==='more'?'全部动作、职业能力、法术和技能':hint(k,m);
    return '<button class="action '+(active?'active ':'')+(['end','roll'].includes(k)?'primary':'')+
      '" data-act="'+esc(k)+'" data-group="'+esc(row?.group)+'" title="'+esc(title)+'">'+
      '<kbd>'+index+'</kbd>'+badge+icon(row?.icon||k,25)+'<span>'+esc(label)+'</span></button>';
  });
  const tabs=quick?'<nav class="quick-pages" aria-label="快捷栏">'+[['explore','探索'],['combat','战斗']].map(([id,name])=>
    '<button data-act="quick-page" data-id="'+id+'" aria-pressed="'+(page===id)+'" title="切换快捷栏 · X">'+
    icon(id==='explore'?'eye':'sword',15)+name+'</button>').join('')+'</nav>':'';
  $('toolbar').classList.toggle('personal',!!quick);
  panel('toolbar',hand+'<div class="quick-top">'+tabs+'<div class="stats">'+resources(v)+'</div></div>'+
    '<div class="actions" style="--count:'+bar.length+'">'+bar.join('')+'</div>');
  const row=entries[ui.mode];
  const intent=row?.label||(ui.mode==='shoot'?m.abilities.shoot[0]:actions[ui.mode]);
  const help=ui.mode==='cloud'?'选择中心，半径 20 尺':ui.mode==='pin'?'点击要标记的地面':
    targeting(m,ui.mode)==='point'?'选择地图位置':row?.bag?'选目标或打开行囊':'选择目标';
  panel('intent',ui.mode?icon(row?.icon||ui.mode)+esc(intent)+' · '+help+tool('exit','取消 · Esc'):'');
}
export function ticket(v) {
  const t=v.ticket;
  const vote=!t.id&&v.vote?.voters?.includes(v.me.id);
  if((!t.id&&!vote)||t.kind==='review')return panel('ticket');
  let prompt=t.label;
  let choices={...t.choices};
  const roll=t.kind==='check'&&t.roll_now;
  if(roll)choices.roll='确认投骰';
  if(t.report_count)choices.report='报实体骰';
  if(vote){
    const yes=v.vote.yes.includes(v.me.id);
    choices=yes?{no:'撤回同意'}:{yes:'同意',no:'拒绝'};
    prompt=yes?'等待同伴确认休息 · '+v.vote.yes.length+' / '+v.vote.voters.length+' 已同意':'是否同意全队'+(v.vote.kind==='short'?'短休一小时？':'长休八小时？');
  }else if(t.kind==='check'){
    prompt+=' · '+t.expr+(t.mode===1?' 优势':t.mode===-1?' 劣势':'')+(t.dc==null?'':' 对 DC '+t.dc);
  }
  panel('ticket','<div>'+icon('dice',26)+'<strong>'+esc(prompt)+'</strong></div><footer>'+
    Object.entries(choices).map(([k,label])=>btn(k==='report'?'report':vote?'vote':roll&&k==='roll'?'roll-check':'answer',label,
      ['cancel','pass','no','report'].includes(k)?'':'primary',vote?v.vote.id:t.id,k)).join('')+'</footer>');
}
export function selection(ui){
  const v=ui.v,e=ui.find(ui.selected);
  ui.world.selected=e?.id||'';
  ui.world.dirty();
  if(!e||e.held!==undefined)return panel('selection');
  const tags=[e.room_name,'相距 '+e.feet+' 尺',e.wound,e.fire?'起火':'',e.obscured?'雾区':'',e.kind==='player'?e.hp+' / '+e.maximum+' 生命':''];
  if(['door','container'].includes(e.kind))tags.push(e.open?'敞开':'关闭');
  const choices=[];
  if(e.id===v.me.id)choices.push(btn('sheet','人物卡','teal'),btn('bag','行囊'));
  else{
    for(const k of e.actions){
      if(k==='enter'&&e.outlook)choices.push(btn('doorway','往里看','teal',e.id));
      if(k==='inspect'&&e.detail)choices.push(btn('detail','再看一眼','teal',e.id));
      let name=actions[k]||k;
      if(k==='enter'&&e.model==='stairs')name='走楼梯';
      if(k==='take'&&e.model==='portrait')name='拆下收好';
      if(k==='inspect'&&e.feet>5)name=v.round?'近身细看':'走近细看';
      choices.push(btn(k,name,['open','take','inspect','enter','douse','gaze'].includes(k)?'teal':['attack','ignite'].includes(k)?'danger':'',e.id));
    }
    for(const [key,label] of Object.entries(e.extra))choices.push(btn('custom',label,'',e.id,key));
  }
  const kids=visible(v).filter(p=>p.parent===e.id);
  panel('selection','<header><h2>'+esc(e.name)+'</h2>'+tool('exit','取消选择')+'</header>'+
    '<small>'+esc(tags.filter(Boolean).join(' · '))+'</small>'+(e.leads?'<p class="gold">通往 '+esc(e.leads)+'</p>':'')+
    (e.desc?'<p>'+esc(e.desc)+'</p>':'')+
    (kids.length?'<section class="contents">'+kids.map(p=>'<div>'+btn('select',p.name,'bare',p.id)+(p.actions.includes('take')?btn('take','拾取','teal',p.id):'')+'</div>').join('')+'</section>':'')+
    '<footer class="options">'+choices.join('')+'</footer>');
}
