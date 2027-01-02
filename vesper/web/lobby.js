import {$,badge,esc,face,icon,roles} from './icons.js';
import {post} from './net.js';

const storage='vesper-entry-v1';
function remember(value){
  try {sessionStorage.setItem(storage,JSON.stringify(value));}catch{ /* storage is optional */ }
}
function credentials(){
  const hash=new URLSearchParams(location.hash.slice(1));
  const local=['127.0.0.1','localhost','[::1]'].includes(location.hostname);
  let saved={};
  try {saved=JSON.parse(sessionStorage.getItem(storage))||{};}catch{ /* storage is optional */ }
  // Older tabs may still have a host link saved under a LAN or Tailscale address.
  if(!local&&(saved.host||saved.tokens)){
    saved=saved.session?{session:saved.session}:{};
    remember(saved);
  }
  if(hash.has('host')||hash.has('seat')){
    history.replaceState(null,'',location.pathname);
    if(!local)return saved;
    const access={host:hash.get('host'),tokens:hash.getAll('seat'),role:+hash.get('role')||0,name:hash.get('name')||''};
    remember(access);
    return access;
  }
  return saved;
}
const roleOptions=(role,choices)=>'<div class="roles">'+choices.map((card,i)=>
  '<button data-menu="role" data-index="'+i+'" class="'+(i===role?'active':'')+'">'+face(card.index??i,card.portrait)+
  '<span>'+esc(card.name||card.role)+'</span>'+(card.name?'<small>'+esc(card.role+' · '+card.level+' 级')+'</small>':'')+'</button>').join('')+'</div>';
const menuButton=(key,label,index='',active=false)=>'<button data-menu="'+key+'" data-index="'+esc(index)+'" class="'+(active?'active':'')+'">'+esc(label)+'</button>';
const heading='<div class="brand">'+badge()+'暮影桌 <i></i><small>VESPER</small></div>';
export class Lobby {
  constructor(ui) {
    this.ui=ui;
    this.roles=roles.map(role=>({role}));
    this.area=$('entrance');
    this.area.addEventListener('click',e=>{
      const b=e.target.closest('[data-menu]');
      if(b&&!this.busy)this.choose(b.dataset.menu,b.dataset.index);
    });
  }
  async begin(){
    this.access=credentials();
    const {host,tokens,role,name,session}=this.access;
    this.role=role??0;
    try{
      if(host){
        this.ui.host=host;
        const result=await post('/desk',{},host);
        if(result.data.menu)return this.menu(result.data.menu);
        await this.enter(result.data);
      }else if(session){
        this.ui.visitor=true;
        await this.enter({seats:[session]});
      }else if(tokens?.length){
        await this.enter({seats:tokens},role,name);
      }else await this.guest();
    }catch(error){
      if(error.temporary)return this.guest();
      remember({});
      this.ui.host=null;
      await this.guest();
    }
  }
  menu(data) {
    this.data=data;
    this.roles=data.roles||this.roles;
    this.pick=data.starts.findIndex(card=>card.id===data.chosen);
    if(this.pick<0)this.pick=0;
    this.previous=0;
    this.mode='new';
    this.local=data.local;this.role=data.role;
    this.physical=data.physical;this.codex=data.codex&&data.connected;
    this.coDM=data.co_dm;
    this.render();
  }
  render(){
    document.body.dataset.phase='lobby';
    this.area.hidden=false;
    $('journal').hidden=true;
    const d=this.data,s=d.starts[this.pick],older=d.prior[this.previous],resume=this.mode==='resume';
    const tabs=menuButton('mode','新团','new',!resume)+menuButton('mode','续团','resume',resume);
    const starts=d.starts.map((card,i)=>menuButton('start',card.name,i,i===this.pick)).join('');
    const saved=d.prior.map((card,i)=>'<button data-menu="previous" data-index="'+i+'" class="'+(this.previous===i?'active':'')+'">'+esc(card.name)+' <small>'+esc(card.title+' · '+card.seats+' 席 · '+card.time+(card.ended?' · 已结束':''))+'</small></button>').join('');
    const newGame='<section class="starts">'+starts+'</section><p class="intro">'+esc(s.intro)+'</p>'+
      '<h3>首席角色</h3>'+roleOptions(this.role,this.roles)+'<div class="setting"><span>同屏席位</span><div>'+[1,2,3,4].map(n=>menuButton('local',n,n,n===this.local)).join('')+'</div></div>';
    const savedList='<section class="saved">'+(saved||'<p>还没有可续跑的本地团桌。</p>')+'</section>';
    const physical=this.physical||resume&&older?.physical;
    const coDM=this.codex&&(this.coDM??(resume&&older?.co_dm));
    const startBtn=resume&&!older?'':'<button class="primary start" data-menu="enter">'+(resume?'继续冒险':'进入团桌')+'　'+icon('next',18)+'</button>';
    this.area.innerHTML='<section class="panel menu">'+heading+'<h1>'+esc(d.title)+'</h1><nav>'+tabs+'</nav>'+
      (resume?savedList:newGame)+'<div class="setting"><span>主持</span><div>'+menuButton('codex','本地','0',!this.codex)+(d.connected?menuButton('codex','Codex','1',this.codex&&!coDM)+menuButton('codex','人类 DM + Codex','2',coDM):'')+'</div></div>'+
      '<div class="setting"><span>实体骰报点</span><div>'+menuButton('physical',physical?'已开启':'已关闭','',physical)+'</div></div>'+
      '<small class="summary">'+(coDM?'在「主持台」切换手动审批和自动批准，也可亲自回复。生成使用账号额度。':this.codex?'Codex 读取模组、团志、人物卡与技能。主持和引擎调整使用账号额度。':'入桌后点「主持台」亲自回复，也可用本地收件箱。全程不启动 Agent。')+'</small>'+startBtn+'</section>'+
      '<div class="caption"><small>场景预览　·　拖动旋转</small><strong>'+esc(s.scene.room.name)+'</strong></div>';
    const previewKey=[s.id,this.role,this.local].join('/');
    if(this.rendered!==previewKey){
      const party=s.lineups?.[this.role].slice(0,this.local).flat()||[];
      this.ui.world.sync({...s.scene,here:s.scene.here.concat(party)},{reset:this.start!==s.id});
      this.start=s.id;
      this.rendered=previewKey;
    }
    this.ui.world.resize();
  }
  async choose(k,i){
    switch(k) {
      case 'role':this.role=Number(i);break;
      case 'local':this.local=Number(i);break;
      case 'mode':this.mode=i;break;
      case 'previous':this.previous=Number(i);break;
      case 'start':this.pick=Number(i);break;
      case 'codex':this.codex=i!=='0';this.coDM=i==='2';break;
      case 'physical':this.physical=!this.physical;break;
      case 'enter':{
        const d=this.data,card=d.starts[this.pick],resume=this.mode==='resume',saved=d.prior[this.previous];
        this.busy=true;
        const button=this.area.querySelector('.start');
        button.disabled=true;
        try{
          const spec={mode:this.mode,table:resume?saved.name:card.table,start:card.id,role:this.role,local:this.local,
            physical:this.physical||!!(resume&&saved.physical),codex:this.codex,
            co_dm:!!(this.codex&&(this.coDM??(resume&&saved.co_dm)))};
          const result=await post('/desk/start',spec,this.ui.host);
          return await this.enter(result.data);
        }catch(error){this.ui.toast(error.message);}
        finally{this.busy=false;button.disabled=false;}
        return;
      }
    }
    $('message').value='';
    this.render();
  }
  async guest(){
    document.body.dataset.phase='guest';
    this.ui.visitor=true;
    this.area.hidden=false;
    $('journal').hidden=true;
    this.area.innerHTML='<section class="panel menu">'+heading+'<div id="characters"></div></section>';
    await this.picker($('characters'));
  }
  async picker(panel){
    panel.textContent='正在连接团桌…';
    let data;
    try{
      data=(await post('/roles',{},'')).data;
    }catch(error){
      if(!panel.isConnected)return;
      panel.textContent=error.message+'　正在重试…';
      setTimeout(()=>{if(panel.isConnected)this.picker(panel);},2500);
      return;
    }
    if(!panel.isConnected)return;
    if(!data.roles?.length||data.roles[0].index==null){
      panel.textContent='请桌主重启旧版服务以启用直接选角。';
      return;
    }
    const ui=this.ui;
    const current=data.roles.findIndex(c=>c.player&&c.player===ui.v?.me.id);
    panel.innerHTML='<h1>选择角色</h1><p class="table-name">'+esc(data.title)+'</p>'+
      roleOptions(current,data.roles)+'<p class="pick-note" role="status">点击角色进入团桌</p>';
    const note=panel.querySelector('.pick-note');
    const buttons=panel.querySelectorAll('[data-menu=role]');
    buttons.forEach((button,i)=>button.onclick=async event=>{
      event.stopPropagation();
      if(this.busy||ui.link.pending)return;
      this.busy=true;
      buttons.forEach(b=>b.disabled=true);
      note.classList.remove('error');
      note.textContent='正在确认角色…';
      const card=data.roles[i];
      try{
        const {session}=(await post('/choose',{role:card.index,player:card.player},'')).data;
        if(!panel.isConnected)return;
        note.textContent='正在同步场景…';
        if(!ui.v)await this.enter({seats:[session]});
        else{
          if(!ui.tokens.includes(session))ui.tokens.push(session);
          await ui.changeSeat(ui.tokens.indexOf(session));
        }
        remember({session});
      }catch(error){
        note.textContent=error.message;
        note.classList.add('error');
      }finally{
        this.busy=false;
        buttons.forEach(b=>b.disabled=false);
      }
    });
  }
  async enter(data,role=0,name=''){
    this.ui.tokens=data.seats;
    this.ui.table=data.table;
    this.ui.link.dm=data.dm;
    await this.ui.changeSeat(0,role,name);
    this.data=null;
    this.access={};
  }
}
