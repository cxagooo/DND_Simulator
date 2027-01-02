// All variable text comes from a campaign or a player and must stay plain text.
export const $=id=>document.getElementById(id);
export const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const face=(i,portrait)=>'<i class="face f'+Number(i)+'" data-portrait="'+esc(portrait)+'" aria-hidden="true"></i>';
export const roles=['风暴牧师','荒原游侠','星象法师','盾卫'];
export const badge=()=>'<img src="/mark.svg" alt="" class="crest">';
const paths={
 pistol:'M2 6h19v4H11l-3 9H3l3-8-4-1ZM10 14h4l1-4M5 6 4 3m13 3V4',
 charm:'M12 21C-10 7 7 0 12 7c5-7 22 0 0 14ZM12 8l1 3 3 1-3 1-1 3-1-3-3-1 3-1Z',
 blink:'M6 20a10 10 0 0 1 0-16m12 16a10 10 0 0 0 0-16M7 9l4 3-4 3m6-7 5 4-5 4',
 frost:'M12 2v20M3 7l18 10M3 17 21 7M9 4l3 3 3-3M9 20l3-3 3 3M3 11l4-2-1-4m12 14-1-4 4-2',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 7 7M7 10h6m-3-3v6',
 hand:'M7 20 2 12q1-3 5 1V5a1.5 1.5 0 0 1 3 0v5-7a1.5 1.5 0 0 1 3 0v7-6a1.5 1.5 0 0 1 3 0v7-4a1.5 1.5 0 0 1 3 0v8l-3 5v2H7Z',
 water:'M12 2Q-2 21 12 22 26 21 12 2ZM8 15l2 3',
 fist:'M4 13V7h4V4h4V3h4v3h4v10l-4 5H8l-4-4v-6h9v3H9m-1-3V7m4 4V4m4 7V6',
 smite:'M3 21l16-16m-9 13-4-4m5 2 10-9V3h-4l-9 10M4 2v7M1 6h7m10 9v7m-4-3h8',
 spear:'M2 22 15 9m-2-2 9-5-5 9-4-4ZM7 14l3 3',
 key:'M13 8a5 5 0 1 1 4 5l-9 9H2v-5l3-1 1-3 3-1Z M17 6h1',
 paw:'M6 17q6-13 12 0 2 5-6 3-8 2-6-3ZM5 6a2 3 0 1 1-.1 0M11 2a2 3 0 1 1-.1 0M18 5a2 3 0 1 1-.1 0',
 time:'M5 2h14M5 22h14M7 2v5l10 10v5M17 2v5L7 17v5',
 armor:'M4 4l4-2q4 7 8 0l4 2 2 6-4 1-1 9-5 2-5-2-1-9-4-1Zm2 7V7m12 4V7M7 15l5 2 5-2M8 8l4 3 4-3m-4 3v6',
 helm:'M4 12V9a8 8 0 0 1 16 0v3l-2 9-4-2v-6l5-3-7 2-7-2 5 3v6l-4 2Zm8-10v7',
 ring:'m7 5 2-3h6l2 3-5 5Zm2 3a7 7 0 1 0 6 0M7 5h10',
 gem:'m3 9 5-6h8l5 6-9 13Zm0 0h18M8 3l1 6 3 13 3-13 1-6M9 9l3-6 3 6',
 neck:'M3 3q0 10 9 12 9-2 9-12M12 13l4 4-4 5-4-5Z',
 cloak:'M8 8Q7 2 12 2t4 6l5 13q-5-2-9 0-4-2-9 0Zm0 0 4 4 4-4M9 20l3-8 3 8',
 glove:'M6 20v-4l-4-6q0-3 3-1l2 2V5q1-3 3-1v6-7q1-3 3 0v7-6q2-2 3 0v7-4q2-2 3 0v6l-2 4v4H6ZM6 17h11',
 belt:'M2 7h20v10H2ZM9 6h6v12H9Zm3 6h4M5 12h1m12 0h1',
 hammer:'m5 19 9-10 2 2-9 10H5Zm6-11 5-5 6 6-5 5ZM6 6l5-4 2 3-4 3Z',
 coin:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0Zm-5 0-4-5-4 5 4 5Z',
 potion:'M9 3h6M10 3v6a7 7 0 1 0 4 0V3M6 14q3-2 6 0t6 0',
 rope:'M8 20a9 9 0 1 1 9-1M8 16a6 6 0 1 1 9-1M5 16h14v3H5Zm6 3-1 3m4-3v3',

 upload:'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',
 mic:'M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0ZM5 10v1a7 7 0 0 0 14 0v-1M12 18v4m-4 0h8',
 sword:'M8 15 19 4l2-1-1 5-10 10m-5-6 8 8M8 16l-5 5m0-3 3 3M9 17 19 6',
 flame:'M13 2c1 5-8 6-5 12-2-1-3-3-3-4-5 14 17 16 14 2-1-3-3-4-3-6-1 2-2 3-3 3 2-3 1-6 0-7ZM11 21c-3-3 1-5 1-8 0 2 5 5 1 8',
 bolt:'m14 2-10 12h7l-1 8 10-13h-8Z',
 heart:'M12 21C-9 8 8-2 12 7c4-9 21 1 0 14ZM9 12h6m-3-3v6',
 sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
 star:'M12 1c-1 8-3 10-11 11 8 1 10 3 11 11 1-8 3-10 11-11-8-1-10-3-11-11ZM4 4l3 3m10 10 3 3M4 20l3-3M17 7l3-3',
 more:'M4 10 2 12l2 2 2-2Zm8 0-2 2 2 2 2-2Zm8 0-2 2 2 2 2-2Z',
 bag:'M9 6V3h6v3M5 9C4 5 20 5 19 9l2 10q0 2-2 2H5q-2 0-2-2ZM5 10q7 6 14 0M10 13h4v3h-4ZM6 15v4m12-4v4',
 camp:'m3 21 13-19M21 21 8 2M2 21h20m-13 0 3-7 3 7M4 4v4M2 6h4M18 8h4m-2-2v4',
 dice:'M12 1.5 22 7v10l-10 5.5L2 17V7ZM2 7l10-2 10 2-4 9-6 6.5L6 16ZM12 5 6 16h12ZM2 17l4-1m12 0 4 1M12 5V2',
 book:'M12 6q-4-4-10-2v15q6-2 10 2 4-4 10-2V4q-6-2-10 2v15M5 8l4 1M5 12l4 1m6-4 4-1m-4 5 4-1',
 chat:'M6 17H3V4h18v13H11l-5 4ZM7 10h.6m4 0h.6m4 0h.6',
 party:'M12 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M1 21v-2c0-7 14-7 14 0v2m0-17c5 0 5 8 0 8m2 2q6 0 6 7',
 exit:'M5 5l14 14M5 19 19 5',
 bow:'M20 21Q3 21 3 4L20 21ZM3 4Q21 3 20 21M4 20 21 3M16 4l5-1-1 5',
 boot:'M5 3h9l-1 9 7 4 1 4H3l2-8ZM5 7h8m-8 5h8M3 18h17',
 shield:'M12 2q4 3 9 3c0 11-3 13-9 17C6 18 3 16 3 5q5 0 9-3ZM12 6v11',
 map:'M2 6l7-3 6 3 7-3v15l-7 3-6-3-7 3Zm7-3v15m6-12v15',
 pin:'M12 22 5 12a8 8 0 1 1 14 0ZM15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 grid:'M3 3h18v18H3ZM9 3v18m6-18v18M3 9h18M3 15h18',
 home:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 1v6m0 10v6M1 12h6m10 0h6m-11-1 1 1-1 1-1-1Z',
 clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 3',
 eye:'M2 12q10-15 20 0-10 15-20 0ZM16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
 door:'M4 21h16M6 21V3h12v18M7 4l8 3v14m-3-8h.5',
 next:'M4 4l11 8-11 8ZM19 4v16',
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2l-2 2v1m0 3v.4',
 cloud:'M7 18C0 18 1 9 6 9c0-7 11-7 12 1 6 0 5 8 0 8ZM6 21h12',
 moon:'M13 3a9 9 0 1 0 8 12 8 8 0 0 1-8-12Z',
 route:'M7 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0M21 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M7 18h10a3 3 0 0 0 0-6H7a3 3 0 0 1 0-6h10',
};
const itemIcon={book:'book',scroll:'book',portrait:'book',lantern:'flame',brazier:'flame',crossbow:'bow',
  sword:'sword',hammer:'hammer',shield:'shield',armor:'armor',helm:'helm',coin:'coin',bottle:'potion',pack:'bag',rope:'rope',relic:'gem'};
export const itemGlyph=item=>item.gear_slot?.startsWith('ring')?'ring':itemIcon[item.model]||'star';
const aliases={transfer:'party',equipment:'armor',attack:'sword',spark:'flame',heal:'heart',light:'sun',shoot:'bow',missile:'star',rest:'camp',roll:'dice',end:'next',sheet:'book',stand:'boot',dodge:'shield',aid:'heart',dash:'boot',disengage:'boot',second:'heart',open:'door',enter:'door',look:'eye',detail:'eye',inspect:'eye',approach:'boot',journal:'book',notebook:'book',share:'party',switch:'party',routes:'route'};
export function icon(name,size=20){
  return '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"><path d="'+(paths[aliases[name]||name]||paths.star)+'"/></svg>';
}
export function btn(key,label,cls='',id='',arg='',title=''){
  return '<button class="'+cls+'" data-act="'+esc(key)+'" data-id="'+esc(id)+'" data-arg="'+esc(arg)+'" title="'+esc(title)+'">'+esc(label)+'</button>';
}
export function tool(key,label,cls='',id=''){
  return '<button class="tool '+cls+'" data-act="'+esc(key)+'" data-id="'+esc(id)+'" aria-label="'+esc(label)+'" title="'+esc(label)+'">'+icon(key)+'</button>';
}
export function line(entry){
  const player=entry.speaker==='player';
  const n=Number(entry.n);
  const pick=n>0?'<label class="pick"><input type="checkbox" data-pick="'+n+'" aria-label="选择第 '+n+' 条消息"></label>':'';
  const shared=entry.shared_name?'<small>'+esc(entry.shared_name)+' 共享</small>':'';
  return '<article class="voice '+(player?'player':'dm')+'" data-n="'+n+'"><h3>'+(player?icon('chat',17)+'玩家 · '+esc(entry.name):badge()+'DM')+shared+pick+'</h3><p>'+esc(entry.text)+'</p></article>';
}
