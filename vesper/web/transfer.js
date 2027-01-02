import {esc,face,icon,itemGlyph} from './icons.js';

const amount=e=>Math.max(0,e.count??1);
const byId=list=>new Map(list.map(e=>[e.id,e]));
const named=e=>e.name+'〔'+e.id+'〕';
const describe=e=>e.feet!=null?e.feet+' 尺':e.location||'同场';

// Only the seat projection is used here. The DM checks possession again at handoff.
export class Transfer {
  quantities=new Map();
  target='';
  constructor(ui,root,id){
    this.ui=ui;
    this.root=root;
    this.first=id;
    const item=ui.v.bag.find(e=>e.id===id);
    if(item&&amount(item))this.quantities.set(id,1);
    root.addEventListener('input',event=>{
      const input=event.target;
      if(input.type!=='number')return;
      const key=input.dataset.id;
      if(input.validity.badInput||!input.validity.valid)this.quantities.set(key,NaN);
      else this.set(key,Number(input.value));
      this.update();
    });
    root.addEventListener('focusin',event=>{
      if(event.target.type==='number')event.target.select();
    });
    this.sync();
  }
  sync(){
    const {me,bag,party,here}=this.ui.v;
    const local=byId(here);
    const players=party.filter(e=>e.id!==me.id).map(e=>({...e,feet:local.get(e.id)?.feet}));
    const npcs=here.filter(e=>e.kind==='npc'||e.kind==='foe').sort((a,b)=>a.feet-b.feet);
    const people=byId([...players,...npcs]),items=byId(bag);
    if(this.items){
      let stale=false;
      for(const id of this.quantities.keys()){
        const old=this.items.get(id),fresh=items.get(id);
        if(!fresh||fresh.name!==old.name||amount(fresh)!==amount(old)||fresh.equipped_slot!==old.equipped_slot){
          this.quantities.delete(id);
          stale=true;
        }
      }
      if(this.target&&people.get(this.target)?.name!==this.people.get(this.target).name){
        this.target='';
        stale=true;
      }
      if(stale)this.ui.toast('现场有变化，已撤下失效的选择，请重新核对。');
    }
    this.items=items;
    this.people=people;
    const signature=JSON.stringify([bag,players,npcs]);
    if(signature!==this.signature){
      this.signature=signature;
      this.render();
    }
    this.update();
  }
  set(id,n){
    if(n)this.quantities.set(id,n);
    else this.quantities.delete(id);
  }
  action(key,id){
    const item=this.items.get(id),n=this.quantities.get(id)||0;
    switch(key){
      case 'transfer-person':this.target=id;break;
      case 'transfer-reset':this.quantities.clear();this.target='';break;
      case 'transfer-less':this.set(id,Math.max(0,n-1));break;
      case 'transfer-more':this.set(id,Math.min(amount(item),n+1));break;
      case 'transfer-all':this.set(id,n===amount(item)?0:amount(item));break;
      case 'transfer-confirm':return this.confirm();
      default:return;
    }
    this.update(true);
  }
  confirm(){
    const {ui}=this;
    if(!this.text||ui.v.me.transfer_pending)return;
    if(ui.link.pending||ui.link.busy)return ui.toast('正在核对上一次提交。');
    ui.link.submit('/declare',{text:this.text});
    ui.dialog.close();
    ui.toast('已提交转移请求，裁定结果请看团志。');
  }
  update(resetInputs=false){
    const {root,items,quantities}=this,me=this.ui.v.me;
    const person=this.people.get(this.target),lines=[],display=[];
    let invalid=false;
    for(const row of root.querySelectorAll('.transfer-item')){
      const id=row.dataset.id,item=items.get(id),stock=amount(item);
      const n=quantities.get(id)??0,valid=Number.isInteger(n)&&n>=0&&n<=stock;
      if(!valid)invalid=true;
      row.classList.toggle('selected',valid&&n>0);
      row.classList.toggle('invalid',!valid);
      const slot=me.slot_names[item.equipped_slot];
      row.querySelector('small').textContent=(slot?slot+' · ':'')+(valid?
        '持有 '+stock+(n?'  →  剩 '+(stock-n):''):'请输入 0 至 '+stock+' 的整数');
      const input=row.querySelector('input');
      if(input){
        if(valid&&(resetInputs||input!==document.activeElement))input.value=n;
        input.setAttribute('aria-invalid',String(!valid));
        row.querySelector('[data-act=transfer-less]').disabled=!n;
        row.querySelector('[data-act=transfer-more]').disabled=n>=stock;
      }
      const all=row.querySelector('[data-act=transfer-all]');
      all.textContent=!stock?'已用完':n===stock?'取消':stock===1?'选取':'全部';
      all.disabled=!stock;
      if(valid&&n){
        lines.push(named(item)+' ×'+n);
        display.push(item.name+' ×'+n);
      }
    }
    for(const b of root.querySelectorAll('[data-act=transfer-person]'))b.setAttribute('aria-pressed',String(b.dataset.id===this.target));
    const text=person?'【物品转移】'+me.name+'想把以下物品交给'+named(person)+'，请审核。\n'+lines.join('、'):'';
    const warning=me.transfer_pending?'上一批转移正在审核。':invalid?'请检查标红的数量。':
      !lines.length?'请选择要转移的物品和数量。':!person?'请选择接收人。':
      Array.from(text).length>1500?'消息超过 1500 字，请减少物品种类。':'';
    this.text=warning?'':text;
    root.querySelector('.transfer-summary').textContent=warning||'交给 '+person.name+'　·　'+display.join('、');
    root.querySelector('[data-act=transfer-confirm]').disabled=!!warning;
    root.querySelector('[data-act=transfer-reset]').disabled=!quantities.size&&!person;
    root.querySelector('.transfer-count').textContent='已选 '+lines.length+' 种';
  }
  render(){
    const root=this.root;
    const offsets=[...root.querySelectorAll('.transfer-list')].map(el=>el.scrollTop);
    const rank=e=>e.id===this.first?0:amount(e)>1?1:2;
    const stock=[...this.items.values()].sort((a,b)=>rank(a)-rank(b));
    const rows=stock.map(e=>{
      const id=esc(e.id),name=esc(e.name),max=amount(e);
      const step=(op,text,label)=>'<button data-act="transfer-'+op+'" data-id="'+id+'" aria-label="'+label+name+'">'+text+'</button>';
      return '<div class="transfer-item" data-id="'+id+'"><i>'+icon(itemGlyph(e),22)+'</i>'+
        '<div title="'+esc(named(e)+' · '+(e.detail||e.desc))+'"><strong>'+name+'</strong><small></small></div>'+
        (max>1?'<div class="transfer-step">'+step('less','−','减少')+
        '<input type="number" min="0" max="'+max+'" step="1" inputmode="numeric" data-id="'+id+'" aria-label="'+name+'转移数量">'+
        step('more','+','增加')+'</div>':'')+step('all','','选择或取消全部')+'</div>';
    });
    const people=[...this.people.values()].map(e=>{
      const player=!e.kind;
      return '<button data-act="transfer-person" data-id="'+esc(e.id)+'" title="'+esc(named(e))+'">'+
        (player?face(e.face,e.portrait):'<i>'+icon(e.kind==='foe'?'sword':'party',20)+'</i>')+
        '<span><strong>'+esc(e.name)+'</strong><small>'+esc((player?'队友':e.kind==='foe'?'敌方':'在场角色')+' · '+describe(e))+'</small></span></button>';
    });
    root.innerHTML='<div class="transfer-columns"><section><h3>物品与数量<small class="transfer-count"></small></h3>'+
      '<div class="transfer-list">'+(rows.join('')||'<p>行囊空空。</p>')+'</div></section>'+
      '<section><h3>交给谁<small>选择一人</small></h3><div class="transfer-list">'+
      (people.join('')||'<p>暂时没有可选的接收人。</p>')+'</div></section></div>'+
      '<footer><div><small>确认后发给主持审核</small><p aria-live="polite" class="transfer-summary"></p></div>'+
      '<button class="bare" data-act="transfer-reset">重置</button>'+
      '<button class="primary" data-act="transfer-confirm" disabled>确认转移</button></footer>';
    root.querySelectorAll('.transfer-list').forEach((el,i)=>el.scrollTop=offsets[i]||0);
  }
}
