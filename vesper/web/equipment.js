import {esc,face,icon,itemGlyph as glyph} from './icons.js';

const slotIcon={head:'helm',neck:'neck',body:'armor',back:'cloak',hands:'glove',waist:'belt',
  feet:'boot',charm:'gem',ring1:'ring',ring2:'ring',main:'sword',off:'shield'};
const signed=n=>(n>=0?'+':'')+n;
const here=(slots,id)=>Object.keys(slots).find(slot=>slots[slot]===id);
const entry=(item,slot)=>item?glyph(item):slotIcon[slot];
const tab=(key,id,label,active)=>'<button data-act="'+key+'" data-id="'+esc(id)+'" aria-pressed="'+(active===id)+'">'+esc(label)+'</button>';
const tag=(text)=>'<small>'+esc(text)+'</small>';

function traits(me,group){
  const groups=[...new Set(me.bonuses.map(r=>r.group))];
  return '<section class="gear-traits"><h3>属性加值'+tag('当前生效')+'</h3>'+
    '<nav class="gear-tabs">'+groups.map(g=>tab('gear-group',g,g,group)).join('')+'</nav>'+
    '<div class="gear-rows">'+me.bonuses.filter(r=>r.group===group).map(r=>{
      const parts=Object.entries(r.parts);
      return '<div class="gear-trait"><div>'+esc(r.label)+'<b>'+esc(r.value)+'</b></div>'+
        (parts.length?'<div class="gear-parts">'+parts.map(([k,n])=>'<span>'+esc(k)+' <em>'+esc(signed(n))+'</em></span>').join('')+'</div>':'')+'</div>';
    }).join('')+'</div><small>'+(group==='属性'?'括号内为调整值。属性值减 10，除以 2 后向下取整。':'仅列出角色已知的来源')+'</small></section>';
}

export class Equipment {
  slot='main';
  group='战斗';
  pane='wear';
  constructor(ui,root,id){
    this.ui=ui;
    this.root=root;
    this.sync();
    const item=this.items.get(id);
    if(item){
      this.slot=here(this.base,id)||item.gear_slot||'main';
      this.pane='pick';
      this.highlight=id;
    }
    this.render();
  }
  sync(){
    const {me,bag}=this.ui.v;
    const items=new Map([...bag,...me.gear_options].map(e=>[e.id,e]));
    // Preserve a draft across unrelated revisions. Never silently retarget a
    // replacement if the original item moved while the dialog was open.
    if(this.base){
      const stale=this.changes().some(k=>[this.base[k],this.draft[k]].some(id=>
        id&&(!items.has(id)||items.get(id).name!==this.items.get(id)?.name))||
        me.loadout[k]!==this.base[k]||here(me.loadout,this.draft[k])!==here(this.base,this.draft[k]));
      if(stale){
        this.draft=null;
        this.ui.toast('穿戴或物品已变化，请重新选择。');
      }
    }
    const changes=this.draft?this.changes():[];
    const next={...me.loadout};
    for(const k of changes)next[k]=this.draft[k];
    this.base=me.loadout;
    this.draft=next;
    this.items=items;
    this.names=me.slot_names;
  }
  changes(){return Object.keys(this.names).filter(k=>this.base[k]!==this.draft[k]);}
  name(id){return this.items.get(id)?.name||'空';}
  choose(id){
    if(id&&!this.items.has(id))return;
    const other=id&&here(this.draft,id);
    if(other)delete this.draft[other];
    if(id)this.draft[this.slot]=id;
    else delete this.draft[this.slot];
    this.pane='wear';
  }
  confirm(){
    const ui=this.ui,changes=this.changes();
    if(!changes.length||ui.v.me.gear_pending)return;
    if(ui.link.pending||ui.link.busy)return ui.toast('正在核对上一次提交。');
    const describe=id=>id?this.name(id)+'〔'+id+'〕':'空';
    const header='【装备调整】'+ui.v.me.name+'想一起调整以下装备，请审核。\n';
    let text=header+changes.map(k=>
      this.names[k]+'（'+k+'） '+describe(this.base[k])+' → '+describe(this.draft[k])).join('\n');
    // Even with twelve pairs of maximum-length identifiers, send one declaration.
    if(Array.from(text).length>1500)text=header+changes.map(k=>
      this.names[k]+' '+(this.base[k]||'空')+' → '+(this.draft[k]||'空')).join('\n');
    ui.link.submit('/declare',{text});
    ui.dialog.close();
    ui.toast('正在提交装备调整，裁定结果请看团志。');
  }
  action(key,id){
    this.highlight='';
    switch(key){
      case 'gear-pane':this.pane=id;break;
      case 'gear-slot':this.slot=id;this.pane='pick';break;
      case 'gear-item':this.choose(id);break;
      case 'gear-reset':this.draft={...this.base};break;
      case 'gear-group':this.group=id;break;
      case 'gear-confirm':return this.confirm();
      default:return;
    }
    this.render(key);
  }
  wearer(m){
    const slots=Object.entries(this.names).map(([slot,label])=>{
      const item=this.items.get(this.draft[slot]),changed=this.draft[slot]!==this.base[slot];
      const title=label+' · '+this.name(this.draft[slot])+(item?.desc?'\n'+item.desc:'');
      return '<button class="gear-slot'+(item?' filled':'')+(changed?' altered':'')+'" data-act="gear-slot" data-id="'+slot+
        '" title="'+esc(title)+'" aria-pressed="'+(slot===this.slot)+'">'+icon(entry(item,slot),25)+
        '<span>'+tag(label+(changed?' · 待改':''))+'<strong>'+esc(item?.name||'未装备')+'</strong></span></button>';
    });
    return '<section class="gear-wear"><div class="gear-hero">'+
      '<div>'+icon('heart',17)+tag('生命')+'<b>'+m.hp+' / '+m.maximum+'</b></div>'+
      '<div class="gear-face">'+face(m.face,m.portrait)+'</div>'+
      '<div>'+icon('shield',17)+tag('护甲等级')+'<b>'+m.ac+'</b></div></div>'+
      '<h2>'+esc(m.name)+'</h2>'+tag(m.level+' 级 · '+m.role)+
      '<div class="gear-slots">'+slots.join('')+'</div></section>';
  }
  picker(){
    const slot=this.slot,active=this.draft[slot],current=this.base[slot];
    const rank=e=>{
      if(e.id===this.highlight)return 0;
      if(e.id===active)return 1;
      if(e.id===current||e.gear_slot===slot||slot==='ring2'&&e.gear_slot==='ring1')return 2;
      return 3;
    };
    const items=[...this.items.values()].filter(e=>e.id!=='@shield'||slot==='off').sort((a,b)=>rank(a)-rank(b));
    const split=items.findIndex(e=>rank(e)===3);
    const choices=items.map((e,i)=>{
      const equipped=here(this.draft,e.id);
      const badge=e.id===active?(active===current?'已装备':'已选'):equipped?'从'+this.names[equipped]+'移入':e.id===current?'原装备':'';
      const desc=e.detail||e.desc;
      const name=e.name+(e.count>1?' ×'+e.count:'');
      const section=i===split?'<small class="gear-other">其他随身物品</small>':'';
      return section+'<button data-act="gear-item" data-id="'+esc(e.id)+'" aria-pressed="'+(e.id===active)+'" title="'+esc(name+' · '+e.id+(desc?'\n'+desc:''))+'">'+
        '<i>'+icon(glyph(e),23)+'</i><span><strong>'+esc(name)+'</strong>'+(desc?tag(desc):'')+'</span>'+(badge?'<em>'+esc(badge)+'</em>':'')+'</button>';
    }).join('');
    return '<section class="gear-pick"><h3>选择'+esc(this.names[slot])+
      '<button data-act="gear-item" data-id="" class="bare" '+(active?'':'disabled')+'>卸下</button></h3>'+
      '<div class="gear-current">当前 · '+esc(this.name(current))+'</div>'+
      '<div class="gear-items">'+(choices||'<p>行囊空空。</p>')+'</div></section>';
  }
  render(key=''){
    const root=this.root,m=this.ui.v.me,changes=this.changes();
    const wearScroll=root.querySelector('.gear-wear')?.scrollTop||0;
    const oldList=root.querySelector('.gear-items')?.scrollTop||0;
    const oldRows=root.querySelector('.gear-rows')?.scrollTop||0;
    const focus=document.activeElement?.dataset;
    const summary=changes.map(k=>'<span>'+esc(this.names[k])+'　'+esc(this.name(this.base[k]))+' → <b>'+esc(this.name(this.draft[k]))+'</b></span>').join('');
    root.dataset.pane=this.pane;
    root.innerHTML='<nav class="gear-tabs gear-mobile">'+tab('gear-pane','wear','穿戴',this.pane)+tab('gear-pane','pick','行囊',this.pane)+
      tab('gear-pane','traits','加值',this.pane)+'</nav><div class="gear-columns">'+this.wearer(m)+this.picker()+traits(m,this.group)+'</div>'+
      '<footer aria-live="polite"><div class="gear-summary">'+(m.gear_pending?'上一批装备调整正在审核。'+summary:summary||'选择部位和物件，确认后一起交给主持审核。')+'</div>'+
      '<div><button data-act="gear-reset" class="bare" '+(!changes.length?'disabled':'')+'>重置</button>'+
      '<button class="primary" data-act="gear-confirm" '+(!changes.length||m.gear_pending?'disabled':'')+'>确认修改'+(changes.length?' · '+changes.length:'')+'</button></div></footer>';
    root.querySelector('.gear-wear').scrollTop=wearScroll;
    if(key!=='gear-slot')root.querySelector('.gear-items').scrollTop=oldList;
    if(key!=='gear-group')root.querySelector('.gear-rows').scrollTop=oldRows;
    if(focus?.act?.startsWith('gear-'))[...root.querySelectorAll('button')].find(e=>e.dataset.act===focus.act&&e.dataset.id===focus.id)?.focus({preventScroll:true});
  }
}
