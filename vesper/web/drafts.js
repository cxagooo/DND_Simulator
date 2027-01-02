// Every shortcut produces the same editable sentence as its Godot counterpart.
export const actions={
  gaze:'原地观察', cloud:'云雾术',dismiss:'结束专注',shield:'盾牌',wait:'等待苏醒',move:'行走',approach:'靠近',inspect:'细看',
  look:'查看',open:'打开',close:'关上',enter:'通过',take:'拾取',drop:'放下',give:'交给队友',use:'使用',equip:'拿在手里',unequip:'收好',
  ignite:'点燃',douse:'泼水',attack:'近战',flame:'圣火术',bolt:'曳光弹',heal:'治愈真言',shoot:'长弓',spark:'火焰箭',missile:'魔法飞弹',
  second:'回气',stand:'起身',dash:'疾走',dodge:'闪避',disengage:'撤离',aid:'急救',end:'结束回合',light:'光亮术',
  more:'动作',bag:'行囊',equipment:'装备',rest:'休息',roll:'投骰',detail:'近看',map:'地图',journal:'团志',doorway:'往里看',sheet:'人物卡',pin:'标记',report:'报实体骰',
};
export const targets=new Set(['attack','flame','bolt','heal','shoot','spark','missile','aid']);
export const targeting=(me,key)=>me.quickbar?.entries[key]?.mode||
  (key==='cloud'||key==='pin'?'point':targets.has(key)?'target':'direct');
export const visible=v=>[...v.here,...(v.floorplan?.others||[])];
export const all=v=>[...visible(v),...v.bag];
const coords=([x,z])=>'第 '+(x+1)+' 列第 '+(z+1)+' 行';
export function nameAt(v,id){
  const items=all(v),item=items.find(e=>e.id===id);
  if(!item)return v.party?.find(member=>member.id===id)?.name||'';
  let name=(item.room_name?item.room_name+'的':'')+item.name;
  if(item.at&&items.some(e=>e.id!==id&&e.name===item.name))name+='（'+coords(item.at)+'）';
  return name;
}
export function words(v,cmd) {
  const m=v.me,k=cmd.verb,id=cmd.target,who=nameAt(v,cmd.to),what=nameAt(v,id),actor=m.name;
  if(id&&!what||cmd.to&&!who)return '';
  let here=cmd.at?coords(cmd.at):'';
  if(cmd.room&&cmd.room!==v.room.id) {
    const dest=v.floorplan?.rooms.find(r=>r.id===cmd.room);
    if(!dest)return '';
    here=dest.name+'的'+here;
  }
  const row=m.quickbar?.entries[k];
  if(row?.words){
    const value=row.mode==='point'?here:what;
    if(row.mode!=='direct'&&!value)return '';
    return actor+row.words.replace('{target}',()=>value);
  }
  switch(k){
    case 'attack':return actor+'用'+(m.equip?nameAt(v,m.equip):m.weapon).replace(' · 双手','')+'近战攻击'+what+'。';
    case 'shoot':return actor+'用'+m.abilities.shoot[0]+'射击'+what+'。';
    case 'bolt':case 'flame':case 'spark':case 'missile':case 'heal':return actor+'对'+what+'施放'+actions[k]+'。';
    case 'aid':return actor+'尝试急救'+what+'。';
    case 'move':return actor+'走到'+here+'。';
    case 'cloud':return actor+'以'+here+'为中心施放云雾术。';
    case 'pin':return actor+'向队友指出'+here+'的位置。';
    case 'roll':return actor+'投掷 1d20。';
    case 'report':return actor+(v.ticket.report_count===2?'的两颗实体骰点数为 ':'的实体骰点数为 ');
    case 'answer': {
      const ticket=v.ticket,choice=ticket.choices?.[cmd.choice];
      if(!choice)return '';
      if(cmd.choice==='roll'){
        const name={initiative:'先攻',death:'死亡豁免',drain:'体质豁免',concentration:'专注豁免'}[ticket.kind]||ticket.label;
        return actor+'为'+name+'投骰。';
      }
      return actor+'选择'+choice+'。';
    }
    case 'vote':return actor+(cmd.yes?'同意':'不同意')+'休息。';
    case 'rest':return actor+'提议全队'+(cmd.kind==='short'?'短休':'长休')+'。';
    case 'custom':{
      const task=all(v).find(e=>e.id===id)?.extra?.[cmd.key];
      return task?actor+'尝试'+task+'（'+what+'）。':'';
    }
    case 'light':return actor+(m.effects.light?'熄灭光亮术。':'施放光亮术。');
    case 'shield':return actor+(m.shield?'卸下盾牌。':'举起盾牌。');
    case 'equip':return actor+'从行囊里拿出'+what+'，拿在手中。';
    case 'unequip':return actor+'把'+nameAt(v,m.equip)+'收回行囊。';
    case 'give':return actor+'把'+what+'交给'+who+'。';
    case 'use':{
      const item=v.bag.find(e=>e.id===id);
      if(item?.armor_ac!=null)return actor+(item.worn?'脱下':'穿上')+what+'。';
      if(who)return actor+'给'+who+'使用'+what+'。';
      break;
    }
    case 'douse':return actor+'向'+what+'泼水灭火。';
    case 'gaze':return actor+'站在原地观察'+what+'。';
    case 'inspect':return actor+'走近并仔细查看'+what+'。';
    case 'enter':return actor+'穿过'+what+'。';
    case 'end':return actor+'结束回合。';
    case 'second':return actor+'使用回气。';
    case 'wait':return actor+'等待苏醒。';
  }
  return actor+(actions[k]||k)+what+'。';
}
export function combine(current,generated,text,append){
  const empty=!current.trim(),pristine=empty||current===generated||generated.startsWith(current+'\n');
  const replace=empty||pristine&&!append;
  const next=replace?text:current+(current.endsWith('\n')?'':'\n')+text;
  return {text:next,generated:pristine?next:'',replace};
}
