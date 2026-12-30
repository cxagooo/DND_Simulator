// All variable text comes from a campaign or a player and must stay plain text.
export const $=id=>document.getElementById(id);
export const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const face=i=>'<i class="face f'+Number(i)+'" aria-hidden="true"></i>';
export const roles=['风暴牧师','荒原游侠','星象法师','盾卫'];
export const badge=()=>'<img src="/mark.svg" alt="" class="crest">';
const paths={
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
const aliases={attack:'sword',spark:'flame',heal:'heart',light:'sun',shoot:'bow',missile:'star',rest:'camp',roll:'dice',end:'next',sheet:'book',stand:'boot',dodge:'shield',aid:'heart',dash:'boot',disengage:'boot',second:'heart',open:'door',enter:'door',look:'eye',detail:'eye',inspect:'eye',approach:'boot',journal:'book',switch:'party',routes:'route'};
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
  return '<article class="voice '+(player?'player':'dm')+'" data-n="'+Number(entry.n)+'"><h3>'+(player?icon('chat',17)+'玩家 · '+esc(entry.name):badge()+'DM')+'</h3><p>'+esc(entry.text)+'</p></article>';
}
