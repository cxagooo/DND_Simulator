import {$,badge,btn,esc,face,icon,roles} from './icons.js';
import {post} from './net.js';

const storage='vesper-entry-v1';
function remember(value){
  try {sessionStorage.setItem(storage,JSON.stringify(value));}catch{ /* storage is optional */ }
}
function credentials(){
  const hash=new URLSearchParams(location.hash.slice(1));
  if(hash.has('host')||hash.has('seat')){
    const access={host:hash.get('host'),tokens:hash.getAll('seat'),role:+hash.get('role')||0,name:hash.get('name')||''};
    history.replaceState(null,'',location.pathname);
    remember(access);
    return access;
  }
  try{return JSON.parse(sessionStorage.getItem(storage))||{};}catch{return {};}
}
const roleOptions=role=>'<div class="roles">'+roles.map((label,i)=>'<button data-menu="role" data-index="'+i+'" class="'+(i===role?'active':'')+'">'+face(i)+'<span>'+label+'</span></button>').join('')+'</div>';
const menuButton=(key,label,index='',active=false)=>'<button data-menu="'+key+'" data-index="'+esc(index)+'" class="'+(active?'active':'')+'">'+esc(label)+'</button>';
const heading='<div class="brand">'+badge()+'暮影桌 <i></i><small>VESPER</small></div>';
export class Lobby {
  constructor(ui) {
    this.ui=ui;
    this.area=$('entrance');
    this.area.addEventListener('click',e=>{
      const b=e.target.closest('[data-menu]');
      if(b&&!this.busy)this.choose(b.dataset.menu,b.dataset.index);
    });
  }
  async begin(){
    this.access=credentials();
    const {host,tokens,role,name}=this.access;
    this.role=role??0;
    try{
      if(host){
        this.ui.host=host;
        const result=await post('/desk',{},host);
        if(result.data.menu)return this.menu(result.data.menu);
        await this.enter(result.data);
      }else if(tokens?.length){
        await this.enter({seats:tokens},role,name);
      }else this.guest();
    }catch(error){
      this.guest(error.message);
    }
  }
  menu(data) {
    this.data=data;
    this.pick=data.starts.findIndex(card=>card.id===data.chosen);
    if(this.pick<0)this.pick=0;
    this.previous=0;
    this.mode='new';
    this.local=data.local;this.role=data.role;
    this.physical=data.physical;this.codex=data.codex&&data.connected;
    this.render();
  }
  render(){
    document.body.dataset.phase='lobby';
    this.area.hidden=false;
    $('journal').hidden=true;
    const d=this.data,s=d.starts[this.pick],older=d.prior[this.previous],resume=this.mode==='resume';
    const tabs=menuButton('mode','新团','new',!resume)+menuButton('mode','续团','resume',resume)+menuButton('guest','加入团桌');
    const starts=d.starts.map((card,i)=>menuButton('start',card.name,i,i===this.pick)).join('');
    const saved=d.prior.map((card,i)=>'<button data-menu="previous" data-index="'+i+'" class="'+(this.previous===i?'active':'')+'">'+esc(card.name)+' <small>'+esc(card.title+' · '+card.seats+' 席 · '+card.time+(card.ended?' · 已结束':''))+'</small></button>').join('');
    const newGame='<section class="starts">'+starts+'</section><p class="intro">'+esc(s.intro)+'</p>'+
      '<h3>首席角色</h3>'+roleOptions(this.role)+'<div class="setting"><span>同屏席位</span><div>'+[1,2,3,4].map(n=>menuButton('local',n,n,n===this.local)).join('')+'</div></div>';
    const savedList='<section class="saved">'+(saved||'<p>还没有可续跑的本地团桌。</p>')+'</section>';
    const physical=this.physical||resume&&older?.physical;
    const startBtn=resume&&!older?'':'<button class="primary start" data-menu="enter">'+(resume?'继续冒险':'进入团桌')+'　'+icon('next',18)+'</button>';
    this.area.innerHTML='<section class="panel menu">'+heading+'<h1>'+esc(d.title)+'</h1><nav>'+tabs+'</nav>'+
      (resume?savedList:newGame)+'<div class="setting"><span>主持</span><div>'+menuButton('codex','本地','0',!this.codex)+(d.connected?menuButton('codex','Codex','1',this.codex):'')+'</div></div>'+
      '<div class="setting"><span>实体骰报点</span><div>'+menuButton('physical',physical?'已开启':'已关闭','',physical)+'</div></div>'+
      '<small class="summary">'+(this.codex?'Codex 读取模组、团志、人物卡与技能。主持和引擎调整使用账号额度。':'桌主通过本地收件箱接管宣告。')+'</small>'+startBtn+'</section>'+
      '<div class="caption"><small>场景预览　·　拖动旋转</small><strong>'+esc(s.scene.room.name)+'</strong></div>';
    if(this.rendered!==s.id){
      this.ui.world.sync(s.scene,{reset:true});
      this.rendered=s.id;
    }
    this.ui.world.resize();
  }
  async choose(k,i){
    switch(k) {
      case 'role':this.role=Number(i);if(document.body.dataset.phase==='guest')return this.guest();break;
      case 'local':this.local=Number(i);break;
      case 'mode':this.mode=i;break;
      case 'previous':this.previous=Number(i);break;
      case 'start':this.pick=Number(i);break;
      case 'codex':this.codex=i==='1';break;
      case 'physical':this.physical=!this.physical;break;
      case 'guest':return this.guest();
      case 'retry':return this.begin();
      case 'enter':{
        const d=this.data,card=d.starts[this.pick],resume=this.mode==='resume',saved=d.prior[this.previous];
        this.busy=true;
        const button=this.area.querySelector('.start');
        button.disabled=true;
        try{
          const spec={mode:this.mode,table:resume?saved.name:card.table,start:card.id,role:this.role,local:this.local,
            physical:this.physical||!!(resume&&saved.physical),codex:this.codex};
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
  guest(error=''){
    document.body.dataset.phase='guest';
    this.area.hidden=false;
    this.area.innerHTML='<section class="panel menu">'+heading+'<h1>加入团桌</h1>'+
      '<p>选择角色，在发言框里粘贴桌主给你的席位码。已有席位会恢复原角色。</p>'+roleOptions(this.role)+
      (error?'<p class="error">'+esc(error)+'</p>':'')+
      '<footer>'+(this.data?menuButton('mode','返回选桌','new'):'')+(this.access.host||this.access.tokens?.length?menuButton('retry','重新连接'):'')+'</footer></section>';
    $('status').textContent='入桌';
    $('hint').textContent='Enter 加入';
    $('journal').hidden=false;
    $('message').placeholder='粘贴席位码，或团桌地址和席位码';
    $('send').textContent='加入';
    $('message').focus();
  }
  async join(raw){
    if(!raw||this.busy)return;
    let [token,second]=raw.split(/\s+/);
    if(/^https?:\/\//i.test(token)){
      const url=new URL(token);
      if(!['http:','https:'].includes(url.protocol)||!url.hostname||url.username||url.password)throw new Error('请检查团桌地址。');
      const hash=new URLSearchParams(url.hash.slice(1));
      token=second||hash.get('seat');
      if(!token)throw new Error('还需要席位码。');
      if(url.origin!==location.origin){
        location.assign(url.origin+'/#'+new URLSearchParams({seat:token,role:this.role}));
        return;
      }
    }
    if(!/^[a-zA-Z0-9_-]{8,120}$/.test(token))throw new Error('请检查席位码。');
    this.busy=true;
    try{
      this.ui.host=null;
      await this.enter({seats:[token]},this.role);
      remember({tokens:[token],role:this.role});
    }finally{this.busy=false;}
  }
  async enter(data,role=0,name=''){
    this.ui.tokens=data.seats;
    this.ui.table=data.table;
    await this.ui.changeSeat(0,role,name);
    this.data=null;
    this.access={};
  }
}
