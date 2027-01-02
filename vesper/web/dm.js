import {$,esc} from './icons.js';
import {post,uid} from './net.js';
import {openAgents} from './agents.js';
import {Dictation} from './dictation.js';

const keyName='vesper-dm',hash=new URLSearchParams(location.hash.slice(1));
let token=hash.get('dm');
try{
  if(token)sessionStorage.setItem(keyName,token);
  else token=sessionStorage.getItem(keyName);
}catch{}
if(hash.has('dm'))history.replaceState(null,'',location.pathname);

const state={lines:[],queue:[],players:{}};
const editor=$('instruction'),confirm=$('confirm'),modal=$('modal');
const toolNames={vesper_adjudicate:'裁定与记录',vesper_resolve:'快捷操作',vesper_reply:'预备回复',
  vesper_engine:'委托引擎制作',vesper_read:'查阅资料',vesper_catalog:'查询工具',vesper_status:'查看状态',
  vesper_view:'查看玩家视角',vesper_world:'查阅现场',vesper_journal:'查阅团志',vesper_measure:'量取距离',
  vesper_preview:'查看路线',vesper_simulate:'在副本试演',vesper_recap:'回顾团志',vesper_frame:'渲染画面',
  engine_reference:'造型资料',engine_preview:'预览造型',engine_validate:'校验造型',engine_deliver:'交付造型'};
const reasons={network:'连接中断',login:'需要登录 Codex',limit:'额度不足',timeout:'生成超时',stale:'现场已变化',
  no_reply:'没有收到有效答复',invalid:'答复格式异常',protocol:'请检查 Codex 版本'};
const label=id=>esc(state.players[id]?.name||id);
const to=ids=>ids.map(label).join('、');
const code=obj=>'<pre>'+esc(JSON.stringify(obj,null,2))+'</pre>';
let connected=false,busy=false,epoch=0,timer;
let chatting=false,personal=false,retry=null,voiceNote='';
const direct=()=>state.manual||personal;
const inChat=()=>!direct()&&state.messages&&(chatting||(!state.active&&!state.proposal));
const isMessage=()=>!direct()&&state.messages&&!state.switching&&(!state.proposal||chatting);
const canReply=()=>state.manual||['start','tool','reply'].includes(state.proposal?.kind)||
  (!state.active&&!state.proposal&&!state.queue.length);
const audience=$('audience'),approval=$('approval');
const upcoming=$('upcoming'),phone=matchMedia('(max-width:680px)');
function placeQueue(){
  if(phone.matches)$('work').before(upcoming);
  else $('history').after(upcoming);
  upcoming.open=!phone.matches;
}
placeQueue();
phone.addEventListener('change',placeQueue);
const read=async(path,data={})=>(await post(path,data,token)).data;
function warn(text=''){
  $('notice').hidden=!text;
  $('notice').textContent=text;
}
// A single editor, with separate drafts for private chat, instructions and player text.
const drafts=new Map();
let draftKey='',rosterKey='';
function syncEditor(){
  const key=direct()?'reply:'+(state.active||''):isMessage()?'private':
    state.switching||state.proposal?.kind==='start'?'start:'+state.active:'note:'+state.proposal?.ticket;
  if(key!==draftKey){
    if(voice.active){
      voice.cancel();
      warn('发言对象已变化，已取消本次听写。');
    }
    if(editor.value)drafts.set(draftKey,{text:editor.value,to:audience.value});
    else drafts.delete(draftKey);
    draftKey=key;
    editor.value=drafts.get(key)?.text||'';
    editor.maxLength=direct()?3600:2000;
    rosterKey='';
  }
  for(const k of drafts.keys()){
    if(k.startsWith('note:')&&k!=='note:'+state.proposal?.ticket||
       (k.startsWith('start:')||k.startsWith('reply:'))&&k!=='reply:'&&
       !state.queue.some(q=>q.id===k.slice(6)))drafts.delete(k);
  }
  if(!direct())return;
  const q=state.queue.find(row=>row.id===state.active);
  const roster=JSON.stringify([q?.actor,Object.entries(state.players).map(([id,p])=>[id,p.name])]);
  if(rosterKey===roster)return;
  const selected=rosterKey?audience.value:drafts.get(key)?.to;
  rosterKey=roster;
  audience.replaceChildren();
  if(q)audience.add(new Option('仅 '+q.name+' · '+q.actor,q.actor));
  if(Object.keys(state.players).length)audience.add(new Option('全桌玩家','team'));
  if(!q)for(const [id,p] of Object.entries(state.players))audience.add(new Option('仅 '+p.name+' · '+id,id));
  if(selected){
    audience.value=selected;
    if(!audience.value)audience.selectedIndex=0;
  }
}
const voice=new Dictation({
  read,toast:warn,ready:()=>!editor.readOnly&&!modal.open&&!$('mic').disabled,
  status:note=>{voiceNote=note;controls();},
  accept:(text,send)=>{
    const prior=editor.value;
    const addition=(prior&&!prior.endsWith('\n')?'\n':'')+text;
    if(prior.length+addition.length>editor.maxLength)return warn('听写后超过字数上限，已保留原稿。');
    editor.focus({preventScroll:true});
    editor.setSelectionRange(prior.length,prior.length);
    if(!document.execCommand?.('insertText',false,addition)||editor.value!==prior+addition)editor.value=prior+addition;
    editor.scrollTop=editor.scrollHeight;
    controls();
    if(send&&!prior.trim())decide();
  }
});
function queueButton(q,action,text){
  const tip=action==='select'?'切换到这条宣告，原宣告继续排队':'不回复玩家，保留已执行的步骤和骰点';
  return '<button type="button" data-queue="'+action+'" data-qid="'+esc(q.id)+'" title="'+tip+'">'+text+'</button>';
}
function renderLog(){
  const history=$('history'),bottom=history.scrollHeight-history.clientHeight-history.scrollTop<60;
  history.innerHTML=state.lines.map(l=>'<section><span class="'+(l.speaker==='player'?'person':'gold')+'">'+
    (l.speaker==='player'?esc(l.name):'DM')+'</span>'+(l.speaker==='player'?'':' <small> · '+to(l.to)+'</small>')+
    '<p>'+esc(l.text)+'</p></section>').join('')||'<p class="muted">还没有发言。</p>';
  if(bottom)history.scrollTop=history.scrollHeight;
  const queued=state.queue.filter(q=>q.id!==state.active);
  upcoming.hidden=!queued.length;
  upcoming.querySelector('summary').textContent='排队中的宣告 · '+queued.length;
  const actions=state.selectable&&!state.auto_approve;
  const list=upcoming.querySelector('div');
  const html=queued.map(q=>'<section><header><span class="person">'+esc(q.name)+'</span>'+
    (actions?queueButton(q,'select','先处理')+queueButton(q,'cancel','取消'):'')+
    '</header><p>'+esc(q.text)+'</p></section>').join('');
  if(list.rendered!==html){list.innerHTML=html;list.rendered=html;}
}
function renderWork(){
  const p=state.proposal,kind=state.switching?'start':p?.kind,q=state.queue.find(row=>row.id===(p?.qid||state.active));
  const title={start:'玩家宣告',tool:'工具提议',engine:'引擎制作',reply:'回复草稿',private:'私聊工具提议'};
  const mode=$('mode');
  mode.hidden=direct()||!state.messages||(!state.active&&!p);
  mode.disabled=busy;
  mode.textContent=chatting?(p?'返回审批':'查看生成'):'私聊 Agent';
  const work=$('work');
  if(inChat()){
    $('stage-title').textContent='私聊 Agent';
    $('step').textContent=p?'待审批':'仅主持人可见';
    const bottom=work.scrollHeight-work.clientHeight-work.scrollTop<64;
    work.innerHTML=state.messages.map(m=>{
      const answer=m.status==='queued'?'已排队，等待主 Agent 空闲':m.status==='error'?
        '私聊中断 · '+(reasons[m.answer]||m.answer):m.answer||'正在回复…';
      const r=m.receipt,recipients=Object.entries(r?.sent||{}).map(([id,n])=>label(id)+' '+n+' 条');
      const receipt=r?'<div class="receipt">'+(r.writes?'已提交 '+r.writes+' 步 · ':'')+
        (r.rolls?'已记录 '+r.rolls+' 次实骰 · ':'')+
        (recipients.length?'团志已送达　'+recipients.join('、'):'未向玩家发言')+
        (r.unpublished?' · 有预备改动未提交':'')+'</div>':'';
      return '<section class="message"><span class="person">人类 DM</span><p>'+esc(m.text)+'</p></section>'+
        '<section class="message"><span class="gold">主 Agent</span><p>'+esc(answer)+'</p>'+receipt+'</section>';
    }).join('')||'<div class="empty"><img src="/mark.svg" alt=""><h2>和主 Agent 私聊</h2><p class="quiet">可私下讨论，也可直接推进剧情、指挥 NPC 或开启战斗。<br>私信和回执仅主持可见，发给玩家的叙述另行投递。<br>'+
      (state.auto_approve?'已开启自动批准，工具会直接执行，玩家发言后自动生成并发送回复。':'玩家发言后，按 Enter 开始拟稿。')+'</p></div>';
    if(bottom||work.lastKey!=='chat')work.scrollTop=work.scrollHeight;
    work.lastKey='chat';
    return;
  }
  $('stage-title').textContent=direct()?(q?'亲自回复':'主持人发言'):title[kind]||(state.active?'Agent 正在生成':'协作主持');
  $('step').textContent=direct()?'直接发送给玩家':p?(kind==='start'?'等你开始':'等待你的批准'):state.active?(state.auto_approve?'完成后自动发送':'仅主持人可见'):'等待玩家';
  let html='';
  if(q){
    const me=state.players[q.actor];
    const allowCancel=state.selectable&&!state.auto_approve&&!state.switching&&(state.manual||['start','tool','reply'].includes(kind));
    html='<section class="declaration">'+(allowCancel?queueButton(q,'cancel','取消宣告'):'')+
      '<span class="person">'+esc(q.name)+'</span><small>'+esc(q.actor)+' · '+esc(q.place)+
      ' · HP '+me.hp+' / '+me.maximum+'</small><p>'+esc(q.text)+'</p>';
    if(q.check)html+='<div class="stage">玩家检定</div>'+code(q.check);
    if(q.dm_rolls)html+='<div class="stage">已记录的主持骰</div>'+code(q.dm_rolls);
    if(q.steps?.length)html+='<details><summary>已执行的步骤 · '+q.steps.length+'</summary>'+code({steps:q.steps,facts:q.facts,dm_facts:q.dm_facts})+'</details>';
    if(allowCancel&&(q.steps?.length||q.check||q.dm_rolls))html+='<p class="quiet">取消后不再回复，已执行的步骤和骰点会保留。</p>';
    if(kind!=='engine'&&state.notes.length)html+='<p class="notes">你的指示　'+esc(state.notes.join('\n'))+'</p>';
    html+='</section>';
  }
  if(direct()){
    if(!q)html='<div class="empty"><img src="/mark.svg" alt=""><h2>等候玩家发言</h2><p class="quiet">也可以选择收信人，直接开始叙述。</p></div>';
    if(kind==='reply')html+='<div class="stage">Agent 草稿 · 仅供参考</div><p class="copy">'+esc(p.args.text)+'</p>';
    if(kind==='tool'||kind==='reply')html+='<p class="quiet">仅发送你写的正文。未批准的工具和预备改动会被舍弃，已执行的步骤保留。</p>';
  }else if(kind==='tool'||kind==='engine'||kind==='private'){
    if(kind==='private')html+='<section class="declaration"><span class="person">人类 DM · 私信</span><p>'+esc(p.message)+'</p></section>';
    const send=kind==='private'&&p.tool==='vesper_reply'&&p.args.text;
    html+='<div class="stage">'+(send?'将发给　'+to(p.recipients):esc(toolNames[p.tool]||'工具调用'))+'　·　'+esc(p.tool)+'</div>';
    if(kind==='engine')html+='<p class="quiet">'+esc(p.key)+' · '+esc(p.brief)+'</p>';
    if(send){
      html+='<p class="copy">'+esc(p.args.text)+'</p>';
      if(p.args.ops?.length||p.args.pages?.length)html+=code([...(p.args.ops||[]),...(p.args.pages||[])]);
    }else html+=code(p.tracks?{...p.args,tracks:p.tracks}:p.args);
    if(p.tool==='vesper_reply'&&!send)html+='<p class="quiet">仅预备改动，最后批准正文时一起写入。</p>';
  }else if(kind==='reply'){
    html+='<div class="stage">将发给　'+to(p.recipients)+'</div><p class="copy">'+esc(p.args.text)+'</p>';
    if(p.ops.length||p.pages.length)html+='<div class="stage">随回复一起写入</div>'+code([...p.ops,...p.pages]);
  }else if(kind==='start'){
    if(p?.error)html+='<p class="error">上次生成中断 · '+esc(reasons[p.error]||p.error)+'。已执行的步骤仍然保留。当前为手动审批。</p>';
    html+='<p class="quiet">可以先写下裁定、语气或要保密的线索。留空按 Enter，让 Agent 自行拟稿。</p>';
  }else if(state.active){
    html+='<p class="copy">'+esc(state.partial||'正在拟稿…')+'</p>';
  }else{
    html='<div class="empty"><img src="/mark.svg" alt=""><h2>等候玩家发言</h2><p class="quiet">收到宣告后，按 Enter 开始生成。<br>审阅草稿或工具参数，再按 Enter 批准。</p></div>';
  }
  const key=p?.ticket||state.active;
  const bottom=work.scrollHeight-work.clientHeight-work.scrollTop<64;
  work.innerHTML=html;
  if(work.lastKey!==key)work.scrollTop=0;
  else if(!p&&bottom)work.scrollTop=work.scrollHeight;
  work.lastKey=key;
}
function controls(){
  const recording=!!voice.active;
  document.querySelectorAll('[data-queue]').forEach(button=>{
    const select=button.dataset.queue==='select';
    const blocked=select&&!state.manual&&state.proposal?.kind!=='start';
    button.disabled=busy||recording||!connected||blocked;
    if(select)button.title=blocked?'请先处理当前提议':'切换到这条宣告，原宣告继续排队';
  });
  $('mic').disabled=!recording&&(busy||!connected||state.manual===undefined||direct()&&(!canReply()||!audience.value));
  voice.upload.disabled=recording||$('mic').disabled;
  $('mode').disabled=$('calls').disabled=busy||recording;
  approval.hidden=state.manual!==false||state.auto_approve===undefined;
  approval.disabled=busy||recording||!connected||!!state.switching;
  if(!busy)approval.value=state.auto_approve?'auto':'manual';
  $('direct').hidden=state.manual!==false;
  $('direct').disabled=busy||recording||(!direct()&&!canReply());
  $('direct').textContent=direct()?'返回协作':'亲自回复';
  audience.hidden=!direct();
  audience.disabled=busy||recording;
  $('dictation').querySelector('[value=codex]').disabled=!!state.manual;
  compose();
  if(recording){
    confirm.disabled=true;
    $('hint').textContent=voiceNote;
  }
  $('hint').className=recording?'waiting':'';
}
function compose(){
  const p=state.proposal,start=p?.kind==='start',revise=editor.value.trim().length>0;
  if(state.switching){
    confirm.disabled=editor.readOnly=true;
    confirm.textContent='切换中';
    $('hint').textContent='正在切换宣告';
    return;
  }
  if(direct()){
    $('purpose').textContent='发送给';
    editor.readOnly=busy||!connected||!canReply()||!audience.value;
    editor.placeholder=!audience.value?'等候玩家加入…':'输入 DM 正文，或按住 F8 说话';
    confirm.textContent=busy?'正在提交':state.active?'直接回复':'发送叙述';
    confirm.disabled=editor.readOnly||!revise;
    $('hint').textContent='Enter 发送 · Shift + Enter 换行';
    return;
  }
  $('purpose').textContent=isMessage()?'给主 Agent 发私信':'给 Agent 的私下指示';
  if(isMessage()){
    editor.readOnly=busy||!connected;
    editor.placeholder='私下讨论，或指挥现场。例如「让守卫拦路，向全队喊话」';
    confirm.textContent=busy?'正在提交':'发送私信';
    confirm.disabled=busy||!connected||!revise;
    $('hint').textContent=(p&&p.kind!=='start')||(state.active&&!p)?'私信将排队，不会批准当前提议':'Enter 发送 · Shift + Enter 换行';
    return;
  }
  confirm.disabled=!p||busy||!connected;
  confirm.textContent=busy?'正在提交':!p?(state.active?'生成中':'等待宣告'):
    start?(p.error?'重新生成':revise?'按指示生成':'开始生成'):revise?'退回修改':
    p.kind==='reply'||(p.kind==='private'&&p.tool==='vesper_reply'&&p.args.text)?'批准发送':'批准调用';
  editor.placeholder=start?'可选，说明你希望怎样处理这一回合':p?'填写修改意见后按 Enter 退回，留空则批准':'等待当前提议…';
  editor.readOnly=busy||!p||!connected;
  $('hint').textContent=!p?'旧版后端，请重启桌主程序以启用私聊':start?'Enter 生成 · Shift + Enter 换行':revise?'本次提议不会执行 · Shift + Enter 换行':'Enter 批准 · 输入指示后 Enter 修改';
}
async function refresh(){
  clearTimeout(timer);
  const id=++epoch;
  try{
    const response=await post('/dm/state',{rev:state.rev,serial:state.serial},token);
    if(id!==epoch)return;
    if(!connected)warn();
    connected=true;
    $('connection').className='';
    $('connection').textContent='主持在线';
    $('calls').hidden=!response.agents;
    const data=response.data;
    if(Object.keys(data).length){
      const old=state.proposal;
      const keepMessage=isMessage()&&(editor.value.length>0||voice.active);
      Object.assign(state,data);
      if(state.manual===undefined)warn('请重启桌主程序并重新进入主持台，以启用语音和亲自回复。');
      else if(!state.manual&&state.auto_approve===undefined)warn('请重启桌主程序并重新进入主持台，以启用自动批准。');
      if(state.auto_approve&&state.active)personal=false;
      if(old?.ticket!==state.proposal?.ticket){
        if(keepMessage)chatting=true;
        if(!keepMessage&&state.proposal?.kind==='private')chatting=false;
        if(['private','engine'].includes(state.proposal?.kind))personal=false;
      }
      if(!state.active&&!state.proposal)chatting=false;
      $('title').textContent=state.table===state.title?state.table:state.title+'　/　'+state.table;
      syncEditor();
      renderLog();renderWork();
      if(state.proposal&&!modal.open&&!old&&document.activeElement!==approval)editor.focus({preventScroll:true});
    }
  }catch(e){
    if(id!==epoch)return;
    connected=false;
    $('connection').textContent='未连接';
    $('connection').className='down';
    warn(e.message);
  }finally{
    if(id===epoch){
      controls();
      const streaming=state.active&&!state.proposal||state.messages?.some(m=>m.status==='writing');
      timer=setTimeout(refresh,!connected?2000:document.hidden?1700:streaming?175:470);
    }
  }
}
approval.onchange=async()=>{
  const auto_approve=approval.value==='auto';
  busy=true;epoch++;clearTimeout(timer);controls();
  try{
    await read('/dm/approval',{auto_approve});
    warn();
  }catch(e){warn(e.message);}
  finally{await refresh();busy=false;controls();editor.focus({preventScroll:true});}
};
document.addEventListener('click',async event=>{
  const button=event.target.closest('[data-queue]');
  if(!button||button.disabled||busy||voice.active||!connected)return;
  const {queue:action,qid}=button.dataset;
  const ticket=action==='select'||qid===state.active?state.proposal?.ticket||'':'';
  busy=true;epoch++;clearTimeout(timer);controls();
  try{
    await read('/dm/'+action,{qid,ticket});
    if(action==='select'){
      chatting=false;
      if(phone.matches)upcoming.open=false;
    }
    warn();
  }catch(e){warn(e.message);}
  finally{await refresh();busy=false;controls();}
});
async function decide(){
  if(confirm.disabled||modal.open)return;
  const ticket=state.proposal?.ticket,note=editor.value.trim();
  busy=true;epoch++;clearTimeout(timer);controls();
  try{
    if(direct()){
      const qid=state.active||'',to=audience.value;
      if(retry?.qid!==qid||retry?.text!==note||retry?.to!==to)retry={uid:uid(),qid,to,text:note};
      await read('/dm/reply',{...retry,ticket:ticket||'',rev:state.rev});
      retry=null;
      warn();
    }else if(isMessage()){
      if(retry?.text!==note||retry.qid!==undefined)retry={uid:uid(),text:note};
      await read('/dm/message',retry);
      retry=null;
      chatting=state.proposal?.kind==='start';
      if(state.active&&!chatting)warn('私信已排队，当前宣告处理完后主 Agent 会答复。');
    }else{
      await read('/dm/decide',{ticket,note});
      chatting=state.proposal.kind==='private';
      state.proposal=null;
      warn();
    }
    editor.value='';
    drafts.delete(draftKey);
  }catch(e){warn(e.message);}
  finally{await refresh();busy=false;controls();}
}
$('mode').onclick=()=>{
  chatting=!chatting;
  syncEditor();renderWork();controls();editor.focus();
};
$('direct').onclick=()=>{
  personal=!personal;
  chatting=false;
  syncEditor();
  renderWork();controls();editor.focus();
};
editor.oninput=controls;
confirm.onclick=decide;
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&voice.active){event.preventDefault();voice.cancel();return;}
  if(event.key==='F8'&&!modal.open){
    event.preventDefault();
    if(!event.repeat)voice.start('key');
    return;
  }
  if(event.key!=='Enter'||event.isComposing||event.keyCode===229||event.shiftKey||event.altKey||event.metaKey||event.ctrlKey||modal.open)return;
  if(event.target.closest('summary,button,select')&&event.target!==confirm)return;
  event.preventDefault();
  if(!event.repeat)decide();
});
$('calls').onclick=()=>{
  const section=document.createElement('section');
  section.id='agent-desk';
  $('inspection').replaceChildren(section);
  modal.showModal();
  openAgents({link:{read},toast:warn},section);
};
function closeCalls(){
  modal.close();
  $('inspection').replaceChildren();
  editor.focus({preventScroll:true});
}
$('close').onclick=closeCalls;
modal.oncancel=event=>{event.preventDefault();closeCalls();};
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!busy)refresh();});
if(token)refresh();
else{warn('请从桌主终端的专用链接或桌主页面的「主持台」加入。');controls();}
