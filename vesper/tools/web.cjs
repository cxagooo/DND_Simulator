// Browser smoke and integration. Use the installed Playwright driver, no external requests.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=(()=>{try{return require('playwright')}catch{
  return require(path.join(require('node:os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
}})();
const spec=JSON.parse(fs.readFileSync(0,'utf8'));
const errors=[];
const log=(...xs)=>console.log('ok ·',...xs);
const selector=(key,id)=>'[data-act="'+key+'"]'+(id?'[data-id="'+id+'"]':'');
const screen=async(p,key)=>p.screenshot({path:path.join(spec.out,'web-'+key+'.png')});
const shown=(p,css)=>p.locator(css).first().waitFor({state:'visible'});
const play=(p,key,id,opts={})=>p.locator(selector(key,id)).first().click(opts);
const text=(p,css,needle)=>p.waitForFunction(([s,t])=>document.querySelector(s)?.textContent.includes(t),[css,needle]);
const draft=p=>p.locator('#message').inputValue();
const type=(p,line)=>p.locator('#message').fill(line);
const untilUpdated=(p,expected)=>p.waitForFunction(label=>document.querySelector('#hint').textContent.includes(label)&&!document.querySelector('#send').disabled,expected);
const send=async(p,line)=>{
  if(line!==undefined)await type(p,line);
  await p.locator('#message').press('Enter');
  await p.waitForFunction(()=>document.querySelector('#message').value==='');
};
async function snapOnFailure(p,key){
  await screen(p,key).catch(()=>{});
  console.error('Page', (await p.locator('body').innerText().catch(()=>'' )).slice(-420));
}
async function boot(browser,url,mobile=false) {
  const p=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:864},hasTouch:mobile});
  p.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,560));});
  p.on('pageerror',e=>{errors.push(e.stack);console.error(e.stack);});
  p.setDefaultTimeout(11000);
  await p.goto(url);
  await p.locator('#loading').waitFor({state:'detached'});
  return p;
}
async function equipment(browser){
  const p=await boot(browser,spec.equipment);
  const sent=[];
  p.on('request',r=>{if(r.url().endsWith('/declare'))sent.push(r.postDataJSON());});
  try{
    await shown(p,selector('equipment'));
    await type(p,'先留着这句。');
    await play(p,'equipment');
    await text(p,'.gear-traits','防御风格');
    assert.equal(await p.locator('#modal input,#modal textarea,#modal [contenteditable=true]').count(),0);
    await text(p,selector('gear-slot','body'),'锁子甲');
    assert(await p.locator(selector('gear-confirm')).isDisabled());
    await screen(p,'equipment');
    await play(p,'gear-item','p1_g2');
    await play(p,'gear-slot','off');
    await play(p,'gear-item','p1_g2');
    await text(p,selector('gear-slot','main'),'未装备');
    await play(p,'gear-reset');
    assert(await p.locator(selector('gear-confirm')).isDisabled());
    await play(p,'gear-item');
    await play(p,'gear-slot','main');
    await play(p,'gear-item','p1_g2');
    await text(p,'.gear-summary','提灯圣徽盾 → 空');
    await screen(p,'proposal');
    assert.equal(sent.length,0);
    await play(p,'gear-confirm');
    await text(p,'#lines','拔出了长剑');
    assert.equal(await draft(p),'先留着这句。');
    assert.equal(sent.length,1);
    assert.deepEqual(Object.keys(sent[0]).sort(),['rev','text','uid']);
    await play(p,'equipment');
    await text(p,selector('gear-slot','main'),'长剑');
    await text(p,selector('gear-slot','off'),'未装备');
    await play(p,'gear-group','技能');
    await text(p,'.gear-rows','游说');
    await p.keyboard.press('Escape');
    await p.setViewportSize({width:390,height:844});
    await play(p,'bag');
    await p.locator('#modal [data-act=equipment]').click();
    await play(p,'gear-pane','wear');
    await screen(p,'equipment-small');
    await play(p,'gear-slot','off');
    await play(p,'gear-item','p1_g1');
    await text(p,'.gear-summary','空 → 提灯圣徽盾');
    await play(p,'gear-pane','traits');
    assert(await p.locator('.gear-traits').isVisible());
    assert(await p.locator('#modal').evaluate(n=>n.scrollWidth<=n.clientWidth&&n.scrollHeight<=n.clientHeight));
    await p.keyboard.press('Escape');
    assert.equal(sent.length,1);
    log('equipment · draft · reset · atomic declaration · receipt · small screen · sources');
  }catch(e){await snapOnFailure(p,'equipment-failure');throw e;}finally{await p.close();}
}
async function shortcuts(browser){
  const p=await boot(browser,spec.shortcuts);
  const sent=[];
  p.on('request',r=>{if(r.url().endsWith('/declare'))sent.push(r.postDataJSON());});
  const seat=async i=>{await play(p,'switch');await play(p,'seat',String(i));};
  try{
    await shown(p,selector('q-神圣感知'));
    await text(p,'.actions','圣疗');
    await screen(p,'paladin');
    await p.keyboard.press('3');
    await text(p,'#intent','圣疗');
    await play(p,'player','p2');
    assert.equal(await draft(p),'伊莲·渡灯触碰米欧，尝试用圣疗恢复生命。');
    await play(p,'skill-察觉',null,{modifiers:['Shift']});
    assert((await draft(p)).includes('\n伊莲·渡灯留意周围的动静'));
    const old=await draft(p);
    await play(p,'q-神圣感知',null,{modifiers:['Control']});
    await text(p,'#lines','进入测试战斗。');
    await shown(p,selector('q-至圣斩'));
    assert.equal(await draft(p),old);
    await screen(p,'smite');
    await play(p,'quick-page','explore');
    await seat(1);
    await shown(p,selector('q-魅惑人类'));
    await play(p,'quick-page','explore');
    await screen(p,'sorcerer');
    await play(p,'q-魅惑人类');
    await play(p,'map');
    await p.locator('#modal button[data-id=azam]').click();
    assert.equal(await draft(p),'米欧对阿扎姆施放魅惑人类。');
    await p.locator('#message').blur();
    await p.keyboard.press('x');
    await shown(p,selector('q-冷冻射线'));
    await play(p,'q-迷踪步');
    await play(p,'map');
    const cell=p.locator('g[data-act=square]').first();
    await cell.dispatchEvent('click');
    assert.match(await draft(p),/米欧施放迷踪步，尝试传送到.*第 .* 列第 .* 行。/);
    await play(p,'more');
    await text(p,'#modal','微妙法术');
    await screen(p,'spells');
    await p.locator('#modal [data-act="q-微妙法术"]').click();
    assert.match(await draft(p),/微妙法术/);
    await seat(2);
    await shown(p,selector('q-指挥卫士'));
    await play(p,'quick-page','combat');
    await screen(p,'artificer');
    await play(p,'q-力场撕咬');
    await play(p,'player','p1');
    assert.equal(await draft(p),'快乐的河马指挥钢铁卫士gpt对伊莲·渡灯使用力场撕咬。');
    await p.setViewportSize({width:390,height:844});
    await play(p,'quick-page','explore');
    await screen(p,'quick-small');
    await play(p,'q-鉴定术');
    await play(p,'bag');
    await play(p,'bag','p3_g1');
    await p.locator('#modal [data-act="q-鉴定术"]').click();
    assert.equal(await draft(p),'快乐的河马对盾牌施放鉴定术。');
    assert(await p.locator('.actions button').evaluateAll(buttons=>buttons.every(e=>{
      const r=e.getBoundingClientRect();
      return r.left>=0&&r.right<=innerWidth&&e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));
    })));
    assert.equal(sent.length,1);
    assert.deepEqual(Object.keys(sent[0]).sort(),['rev','text','uid']);
    log('shortcuts · target, square, bag, keyboard, role and automatic combat switch');
  }catch(e){await snapOnFailure(p,'quick-failure');throw e;}finally{await p.close();}
}
async function transfer(browser){
  const p=await boot(browser,spec.transfer);
  const sent=[];
  p.on('request',r=>{if(r.url().endsWith('/declare'))sent.push(r.postDataJSON());});
  const num=id=>p.locator('.transfer-step input[data-id="'+id+'"]');
  const confirm=p.locator(selector('transfer-confirm'));
  try{
    await shown(p,selector('bag'));
    await type(p,'行囊外的草稿。');
    await play(p,'bag');
    await play(p,'bag','p1_g3');
    await play(p,'transfer');
    await shown(p,selector('transfer-person','p2'));
    assert.equal(await p.locator(selector('transfer-person','p1')).count(),0);
    assert(await confirm.isDisabled());
    assert.equal(await num('p1_g3').inputValue(),'1');
    await play(p,'transfer-person','azam');
    await play(p,'transfer-all','p1_g3');
    assert.equal(await num('p1_g3').inputValue(),'5');
    await play(p,'transfer-less','p1_g3');
    await text(p,'.transfer-summary','标枪 ×4');
    await play(p,'transfer-all','p1_g2');
    await text(p,'.transfer-summary','长剑 ×1');
    await play(p,'transfer-reset');
    assert(await confirm.isDisabled());
    await play(p,'transfer-person','p2');
    for(const bad of ['-1','6','2.5']){
      await num('p1_g3').fill(bad);
      assert(await confirm.isDisabled());
    }
    await num('p1_g3').fill('2');
    await play(p,'transfer-more','p1_g3');
    await num('p1_g6').fill('4');
    await text(p,'.transfer-summary','标枪 ×3、口粮 ×4');
    await play(p,'transfer-person','p2');
    await p.locator('.transfer-item').first().scrollIntoViewIfNeeded();
    await screen(p,'transfer');
    assert.equal(sent.length,0);
    await p.setViewportSize({width:390,height:844});
    await screen(p,'transfer-small');
    for(const css of ['#modal','.transfer-list']){
      assert(await p.locator(css).evaluateAll(ns=>ns.every(n=>n.scrollWidth<=n.clientWidth)));
    }
    assert(await confirm.isVisible());
    await confirm.click();
    await text(p,'#lines','好。');
    assert.equal(await draft(p),'行囊外的草稿。');
    assert.equal(sent.length,1);
    assert.deepEqual(Object.keys(sent[0]).sort(),['rev','text','uid']);
    await play(p,'bag');
    await text(p,selector('bag','p1_g3'),'× 2');
    await play(p,'transfer');
    await shown(p,selector('transfer-person','p2'));
    await play(p,'transfer-person','p2');
    await p.keyboard.press('Escape');
    assert.equal(sent.length,1);
    log('transfer · quantities · NPC and party · one declaration · approval · phone · cancel');
  }catch(e){await snapOnFailure(p,'transfer-failure');throw e;}finally{await p.close();}
}
async function crowd(browser){
  const p=await boot(browser,spec.party);
  try{
    await shown(p,'#party .member[data-id=p10]');
    const list=p.locator('#party');
    assert.equal(await list.locator('.member').count(),10);
    const scroll=async()=>list.evaluate(e=>{e.scrollTop=e.scrollHeight;return e.scrollTop>0;});
    assert(await scroll());
    await play(p,'bag');
    await play(p,'give');
    await shown(p,'[data-act="pass"][data-arg="p10"]');
    await p.locator('[data-act="pass"][data-arg="p10"]').click();
    assert((await draft(p)).includes('琥珀·10'));
    log('10 independent seats · party scroll and giving a held item to the tenth seat');
  }catch(e){await snapOnFailure(p,'failed-party');throw e;}finally{await p.close();}
}
async function mixed(browser){
  const p=await boot(browser,spec.foyer.authed);
  try{
    const ctrl={modifiers:['Control']};
    await text(p,'#party','琥珀');
    await play(p,'map');await play(p,'select','foyer_hall');
    await play(p,'open','foyer_hall',ctrl);
    await shown(p,selector('enter','foyer_hall'));
    await play(p,'map');
    await p.locator('g[data-act=square][data-id=hall][data-arg="4,5"]').click(ctrl);
    await text(p,'#location','红石大厅');
    await text(p,'[data-act=player][data-id=p2]','纹章前厅');
    await text(p,'[data-act=player][data-id=p2]','荒原游侠');
    await p.waitForTimeout(920);
    await screen(p,'mixed');
    await play(p,'map');await play(p,'select','hall_foyer');
    await play(p,'close','hall_foyer',ctrl);
    await shown(p,selector('open','hall_foyer'));
    await untilUpdated(p,'Shift');
    log('Three.js saw Godot follow into the hall · closed the door together');
  }catch(e){await snapOnFailure(p,'failed-mixed');throw e;}finally{await p.close();}
}
async function hall(browser){
  const p=await boot(browser,spec.foyer.authed);
  try{
    const requests=[];
    p.on('request',r=>{if(r.method()==='POST')requests.push([new URL(r.url()).pathname,r.headers()['content-type']==='application/json'?r.postDataJSON():null]);});
    const b=p.locator('#message');
    assert.equal(await p.locator('input:not([type=checkbox]):not([type=file]),textarea,[contenteditable=true]').count(),1);
    const rect=await b.boundingBox();
    // Drop two replies while the board revision is unchanged. The first
    // failure must not flash offline or erase the local draft.
    await b.fill('保留我的草稿');
    let attemptsSeen=0,releasePoll,secondPoll;
    const holdPoll=new Promise(resolve=>{releasePoll=resolve;});
    const retrying=new Promise(resolve=>{secondPoll=resolve;});
    await p.route('**/view',async route=>{
      if(++attemptsSeen===2){secondPoll();await holdPoll;}
      await route.fulfill({status:200,contentType:'application/json',body:'{"ok":'});
    },{times:2});
    try{
      await Promise.race([retrying,p.waitForTimeout(5000)]);
      assert.equal(attemptsSeen,2);
      assert.notEqual(await p.locator('#status').textContent(),'等待重连');
    }finally{releasePoll();}
    await text(p,'#status','等待重连');
    await text(p,'#status','Codex');
    assert.equal(await draft(p),'保留我的草稿');
    await b.fill('');
    log('brief poll failure stays online · repeated failures reconnect · draft survives');
    assert.equal(await p.locator('#effort').count(),0);
    const effort=p.locator('#agent-desk [data-role="dm"]');
    await play(p,'agents');
    assert.equal(await effort.inputValue(),'xhigh');
    assert.equal(await p.locator('#agent-desk [data-role="route"]').inputValue(),'low');
    assert.equal(await p.locator('#agent-desk [data-role]').count(),5);
    await effort.selectOption('medium');
    await p.waitForFunction(()=>document.querySelector('[data-role="dm"]:enabled')?.value==='medium');
    assert.deepEqual(requests.find(([path])=>path==='/effort')[1],{role:'dm',effort:'medium'});
    await text(p,'#agent-desk article','隐藏的调用原文 <raw>');
    await text(p,'#agent-desk .agent-stream','进行中的原始输出');
    assert.equal(await p.locator('#lines').getByText('进行中的原始输出').count(),0);
    assert.equal(await p.locator('#agent-desk article raw').count(),0);
    await screen(p,'agents');
    await p.locator('#agent-desk [data-raw]').click();
    assert.equal(JSON.parse(await p.locator('#agent-desk article').innerText()).events[0].data.input[0].text,'隐藏的调用原文 <raw>');
    await play(p,'exit');
    const voice=p.locator('#dictation');
    assert.equal(await voice.inputValue(),'whisper');
    await p.keyboard.down('F8');
    await shown(p,'#mic[data-state=recording]');
    await p.waitForTimeout(650);
    await p.keyboard.up('F8');
    await p.waitForFunction(()=>document.querySelector('#message').value==='我听一听。');
    await p.keyboard.down('F8');
    await shown(p,'#mic[data-state=recording]');
    await p.keyboard.press('Escape');
    await p.keyboard.up('F8');
    assert.equal(requests.filter(([path])=>path.startsWith('/transcribe/')).length,1);
    assert.equal(await draft(p),'我听一听。');
    // A file upload on a non-secure guest origin uses the same authenticated
    // endpoint, with neither a local model nor a browser microphone grant.
    const remote=new URL(spec.foyer.url);
    remote.hostname='vesper.test';
    const guest=await boot(browser,remote.href,true);
    try{
      await guest.locator('[data-menu=role][data-index="0"]').click();
      await shown(guest,'#audio-upload');
      assert(await guest.locator('#mic').isHidden());
      await type(guest,'保留草稿');
      const wav=Buffer.alloc(16044);
      wav.write('RIFF');wav.writeUInt32LE(wav.length-8,4);wav.write('WAVEfmt ',8);
      wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);
      wav.writeUInt32LE(16000,24);wav.writeUInt32LE(32000,28);wav.writeUInt16LE(2,32);
      wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(16000,40);
      wav.fill(4,44);
      const file=guest.waitForEvent('filechooser');
      await guest.locator('#audio-upload').click();
      const sent=guest.waitForRequest('**/transcribe/whisper');
      await (await file).setFiles({name:'test.wav',mimeType:'audio/wav',buffer:wav});
      assert.equal((await sent).postDataBuffer().length,16000);
      await guest.waitForFunction(()=>document.querySelector('#message').value==='保留草稿\n我听一听。');
      log('remote HTTP client · uploaded recording appended to existing draft');
    }finally{await guest.close();}
    await type(p,'');
    await play(p,'roll');
    assert.equal(await draft(p),'岚舟投掷 1d20。');
    await play(p,'light',null,{modifiers:['Shift','Control']});
    assert.equal(await draft(p),'岚舟投掷 1d20。\n岚舟施放光亮术。');
    await b.press('Control+z');
    assert.equal(await draft(p),'岚舟投掷 1d20。');
    await type(p,'先听听动静。');
    await play(p,'roll');
    assert.equal(await draft(p),'先听听动静。\n岚舟投掷 1d20。');
    assert.equal(requests.filter(([path])=>path==='/declare').length,0);
    log('one editor · Shift takes priority · undo and handwritten protection');
    await type(p,'留给自己的草稿');
    await voice.selectOption('codex');
    await p.locator('#mic').hover();
    await p.mouse.down();
    await shown(p,'#mic[data-state=recording]');
    await p.waitForTimeout(650);
    await p.keyboard.down('Control');
    await p.mouse.up();
    await p.keyboard.up('Control');
    await text(p,'#lines','没什么动静。');
    assert.equal(await draft(p),'留给自己的草稿');
    assert.equal(requests.find(([path])=>path==='/declare')[1].text,'我只是在试试。');
    await play(p,'agents');
    assert.equal(await effort.inputValue(),'medium');
    await play(p,'exit');
    log('fake microphone · Whisper draft · Esc cancel · Codex direct send · effort unchanged');
    await play(p,'roll',null,{modifiers:['Control']});
    await shown(p,'#dice');
    await untilUpdated(p,'Shift');
    assert.equal(await draft(p),'留给自己的草稿');
    assert.deepEqual(Object.keys(requests.find(([path])=>path==='/declare')[1]).sort(),['rev','text','uid']);
    let release;
    const delayed=new Promise(resolve=>{release=resolve;});
    await p.route('**/transcribe/codex',async r=>{
      await delayed;
      await r.fulfill({json:{ok:true,data:{text:'之前席位的语音'}}});
    });
    await p.keyboard.down('F8');
    await shown(p,'#mic[data-state=recording]');
    await p.waitForTimeout(500);
    const submitted=p.waitForRequest('**/transcribe/codex');
    await p.keyboard.up('F8');
    await submitted;
    await p.keyboard.press('F2');
    await shown(p,'body.private #modal');
    await play(p,'seat','1');
    await text(p,'.self','琥珀');
    const returned=p.waitForResponse('**/transcribe/codex');
    release();
    await returned;
    await p.unroute('**/transcribe/codex');
    await p.waitForTimeout(80);
    await play(p,'agents');
    assert.equal(await effort.inputValue(),'medium');
    await play(p,'exit');
    assert.equal(await draft(p),'');
    await p.keyboard.press('F2');
    await play(p,'seat','0');
    await text(p,'.self','岚舟');
    assert.equal(await draft(p),'留给自己的草稿');
    log('Ctrl declares only the shortcut · real die receipt · private hotseat drafts');
    await type(p,'');
    await p.mouse.click(419,242);
    await text(p,'#selection','彩玻璃双开门');
    await play(p,'open','foyer_hall');
    assert.equal(await draft(p),'岚舟打开彩玻璃双开门。');
    await send(p);
    await shown(p,selector('enter','foyer_hall'));
    await untilUpdated(p,'Shift');
    await play(p,'doorway','foyer_hall');
    await shown(p,'#detail');
    await p.keyboard.press('Escape');
    await p.keyboard.press('Escape');
    await p.waitForTimeout(880);
    await screen(p,'open');
    await play(p,'map');
    await screen(p,'open-map');
    await p.locator('g[data-act=square][data-id=hall][data-arg="4,5"]').click();
    assert.equal(await draft(p),'岚舟走到红石大厅的第 5 列第 6 行。');
    await type(p,'');
    log('picked a 3D door · edited declaration · doorway view and continuous map');
    let found=false;
    for(const [x,y] of [[430,316],[457,336],[378,351],[404,302],[351,310],[500,305],[415,357]]){
      await p.mouse.move(x,y);
      await p.waitForTimeout(240);
      if((await p.locator('#hover').innerText()).includes('红石大厅 · ')&&(await p.locator('#hover').innerText()).includes('列')){
        found=true;
        await p.mouse.click(x,y);
        break;
      }
    }
    assert.ok(found,'pickable floor beyond doorway');
    assert.match(await draft(p),/走到红石大厅的第 \d+ 列第 \d+ 行。/);
    assert.ok(requests.some(([k,data])=>k==='/preview'&&data.room==='hall'));
    assert.equal(await p.locator('#location .sub').innerText().then(x=>x.includes('纹章前厅')),true);
    await send(p);
    await text(p,'#location','红石大厅');
    await untilUpdated(p,'Shift');
    await p.waitForTimeout(1060);
    await screen(p,'hall');
    await play(p,'map');
    await play(p,'select','hall_foyer');
    await play(p,'close','hall_foyer',{modifiers:['Control']});
    await shown(p,selector('open','hall_foyer'));
    await play(p,'map');
    assert.equal(await p.locator('#modal [data-id=elder]').count(),0);
    await play(p,'routes');
    await text(p,'#modal','纹章前厅');
    await p.keyboard.press('Escape');
    await play(p,'map');
    await play(p,'select','hall_kitchen');
    await play(p,'open','hall_kitchen',{modifiers:['Control']});
    await shown(p,selector('enter','hall_kitchen'));
    await p.keyboard.press('Escape');
    await p.waitForTimeout(970);
    await screen(p,'passage');
    log('clicked through to the hall · closed the door · opened the kitchen passage');
    await send(p,'我原地等一等。');
    await text(p,'#send','重试');
    await text(p,'#hint','点重试继续');
    // Old Python processes can serve updated frontend files from disk.
    // Emulate one without changing the saved request or its revision.
    let oldHost=true;
    await p.route('**/view',async r=>{
      if(!oldHost)return r.continue();
      const response=await r.fetch(),packet=await response.json();
      delete packet.dm_api;
      delete packet.watch;
      await r.fulfill({response,json:packet});
    });
    await text(p,'#status','旧版主持');
    await text(p,'#hint','请重启桌主程序');
    await play(p,'send');
    assert.equal(requests.filter(([k])=>k==='/retry').length,0);
    oldHost=false;
    await text(p,'#send','重试');
    await play(p,'send');
    await text(p,'#lines .streaming p','屋里');
    assert.equal(await p.locator('.streaming [data-pick]').count(),0);
    await text(p,'#lines .streaming p','屋里静了');
    await text(p,'#lines','屋里静了下来');
    assert.equal(await p.locator('#lines .streaming').count(),0);
    assert.equal(await p.locator('#lines .dm').filter({hasText:'屋里静了下来'}).count(),1);
    log('live DM text · same-revision deltas · one final reply');
    await send(p,'翻个跟头');
    await shown(p,selector('roll-check'));
    await type(p,'检定后再说。');
    let lost=false;
    await p.route('**/roll-check',async r=>{
      if(lost)return r.continue();
      lost=true;
      await r.fetch();
      await r.fulfill({status:200,contentType:'application/json',body:'{"ok":'});
    });
    await play(p,'roll-check');
    await p.waitForFunction(()=>!document.querySelector('#send').disabled);
    await text(p,'#lines','站稳了');
    assert.equal(await draft(p),'检定后再说。');
    const attempts=requests.filter(([k])=>k==='/roll-check');
    assert.equal(attempts.length,2);
    assert.deepEqual(attempts[0],attempts[1]);
    assert.deepEqual(Object.keys(attempts[0][1]).sort(),['rev','ticket','uid']);
    assert.deepEqual(await b.boundingBox(),rect);
    log('legacy host detected · same-revision reconnect · handoff retry · lost confirmation receipt retried with same uid and no second roll');
    await play(p,'journal');
    await text(p,'#book','翻个跟头');
    assert.equal(await p.locator('#book .voice:not(.player):not(.dm)').count(),0);
    const count=requests.filter(([k])=>k==='/declare').length;
    await p.locator('#book .voice').filter({hasText:'翻个跟头'}).first().locator('input').check();
    await p.locator('#book .voice').filter({hasText:'站稳了'}).last().locator('input').check();
    await p.keyboard.press('Escape');
    assert.equal(await p.locator('#lines input:checked').count(),2);
    await screen(p,'journal');
    await play(p,'note-add');
    const notes=p.locator('#note-editor');
    assert.match(await notes.inputValue(),/翻个跟头[\s\S]+站稳了/);
    await notes.fill('下一步\n查阁楼。');
    await play(p,'note-save');
    await text(p,'#journal-panel small','已保存');
    await p.keyboard.press('Escape');
    await p.locator('#lines .voice').filter({hasText:'站稳了'}).last().locator('input').check();
    await play(p,'share');
    await p.locator('[name=recipient][value=p2]').check();
    await play(p,'note-chosen');
    await text(p,'#toast','共享 1 条');
    await p.locator('#lines input').last().check();
    await play(p,'share');
    await play(p,'note-team');
    await p.locator('#modal').waitFor({state:'hidden'});
    assert.equal(requests.filter(([k])=>k==='/declare').length,count);
    assert.equal(await draft(p),'检定后再说。');
    await play(p,'notebook');
    assert.equal(await notes.inputValue(),'下一步\n查阁楼。');
    await p.keyboard.press('Escape');
    await p.locator('#lines input').last().check();
    await p.keyboard.press('F2');
    await play(p,'seat','1');
    await text(p,'#lines','岚舟 共享');
    assert.equal(await p.locator('#lines [data-pick]:checked').count(),0);
    assert.equal(await p.locator('#lines .voice small').filter({hasText:'岚舟 共享'}).count(),2);
    await p.setViewportSize({width:390,height:844});
    await play(p,'notebook');
    assert.equal(await notes.inputValue(),'');
    await p.keyboard.press('Escape');
    await p.locator('#lines input').last().check();
    await play(p,'journal');
    await text(p,'#book','岚舟 共享');
    await p.locator('#modal [data-act=note-add]').click();
    assert.match(await notes.inputValue(),/岚舟 共享/);
    await screen(p,'notes-mobile');
    await p.keyboard.press('Escape');
    await p.setViewportSize({width:1440,height:864});
    await p.keyboard.press('F2');
    await play(p,'seat','0');
    await text(p,'#location','红石大厅');
    log('multi-select · personal notes · targeted and table shares without a declaration');
    await p.reload();
    await text(p,'#location','红石大厅');
    assert.equal(await p.evaluate(()=>location.hash),'');
    log('two-voice history · same editor position · reload keeps seat and save');
  }catch(e){await snapOnFailure(p,'failed-hall');throw e;}finally{await p.close();}
}

async function bedroom(browser){
  const p=await boot(browser,spec.bedroom.authed);
  try{
    await p.waitForTimeout(450);
    await screen(p,'bedroom');
    await play(p,'bag');
    await text(p,'#modal','老祖宗');
    await screen(p,'bag');
    await play(p,'bag','elder');
    await play(p,'detail','elder');
    await screen(p,'portrait');
    await p.keyboard.press('Escape');
    await play(p,'more');
    await play(p,'cloud');
    await p.mouse.click(725,376);
    assert.match(await draft(p),/为中心施放云雾术/);
    await type(p,'');
    await play(p,'map');await play(p,'select','mirror');
    const received=p.waitForResponse(r=>r.url().endsWith('/relief')&&r.ok());
    await play(p,'inspect','mirror',{modifiers:['Control']});
    await shown(p,selector('detail','mirror'));
    await play(p,'detail','mirror');
    await received;
    await text(p,'#detail','木雕');
    await play(p,'rim');
    await p.waitForTimeout(1100);
    await screen(p,'mirror');
    await p.keyboard.press('Escape');
    await play(p,'map');await play(p,'select','wardrobe');
    await play(p,'open','wardrobe',{modifiers:['Control']});
    await shown(p,selector('close','wardrobe'));
    log('bag · portrait · spell radius · seat-authorized mirror closeup · container');
    await play(p,'map');await play(p,'select','bedroom_nursery');
    await play(p,'open','bedroom_nursery',{modifiers:['Control']});
    await text(p,'#ticket','先攻');
    await play(p,'roll-check');
    assert.equal(await draft(p),'');
    await untilUpdated(p,'Shift');
    await p.keyboard.press('F2');await play(p,'seat','1');
    await text(p,'#ticket','先攻');
    await play(p,'roll-check');
    await text(p,'#order','苍白的女子');
    await p.keyboard.press('F2');await play(p,'seat','0');
    await text(p,'#order .current','岚舟');
    await p.keyboard.press('Escape');
    await p.waitForTimeout(470);
    await screen(p,'combat');
    await play(p,'attack');
    await play(p,'select','shade');
    assert.equal(await draft(p),'岚舟用战锤近战攻击苍白的女子。');
    await play(p,'flame');await play(p,'map');await p.locator('#modal g[data-id=shade]').click();
    assert.equal(await draft(p),'岚舟对苍白的女子施放圣火术。');
    await send(p);
    await untilUpdated(p,'Shift');
    await play(p,'end');
    assert.equal(await draft(p),'岚舟结束回合。');
    log('DM-picked initiative is a recorded roll · 3D scene combat targeting and actions');
  }catch(e){await snapOnFailure(p,'failed-bedroom');throw e;}finally{await p.close();}
}
async function reviewDesk(browser){
  const p=await boot(browser,spec.dm);
  const editor=p.locator('#instruction'),audience=p.locator('#audience'),sent=[];
  p.on('request',r=>{
    const path=new URL(r.url()).pathname;
    if(['/dm/decide','/dm/message','/declare','/dm/reply','/dm/approval'].includes(path))sent.push([path,r.postDataJSON()]);
  });
  const record=async()=>{
    await p.keyboard.down('F8');
    await shown(p,'#mic[data-state=recording]');
    await p.waitForTimeout(600);
  };
  try{
    await text(p,'#confirm','开始生成');
    const approval=p.locator('#approval');
    assert.equal(await approval.inputValue(),'manual');
    const initialLog=await p.locator('#history').innerText();
    const queued=words=>p.locator('#upcoming section').filter({hasText:words});
    const choose=async words=>{
      await queued(words).locator('[data-queue=select]').click();
      await text(p,'#work',words);
      await p.waitForFunction(()=>document.querySelector('#work [data-queue=cancel]:not(:disabled)'));
    };
    await editor.fill('窗外的指示');
    await choose('我听见什么？');
    assert.equal(await editor.inputValue(),'');
    await editor.fill('第二条指示');
    await screen(p,'dm-queue');
    await queued('这条也撤回。').locator('[data-queue=cancel]').click();
    await queued('这条也撤回。').waitFor({state:'detached'});
    assert.equal(await editor.inputValue(),'第二条指示');
    await choose('刚才发错了。');
    await p.locator('#work [data-queue=cancel]').click();
    await text(p,'#work','窗外有什么？');
    await text(p,'#confirm','按指示生成');
    assert.equal(await editor.inputValue(),'窗外的指示');
    await choose('我听见什么？');
    assert.equal(await editor.inputValue(),'第二条指示');
    await editor.fill('');
    await choose('窗外有什么？');
    await editor.fill('');
    assert.equal(sent.length,0);
    assert.equal(await p.locator('#history').innerText(),initialLog);
    log('DM picks a later declaration · keeps drafts isolated · silently cancels active and queued requests');
    await record();
    await p.keyboard.press('Enter');
    await p.keyboard.press('Escape');
    await p.keyboard.up('F8');
    assert.equal(await editor.inputValue(),'');
    await editor.fill('幕后指示');
    await record();await p.keyboard.up('F8');
    await text(p,'#confirm','按指示生成');
    await p.waitForFunction(()=>document.querySelector('#instruction').value.includes('我听一听。'));
    await p.locator('#direct').click();
    assert.equal(await editor.inputValue(),'');
    assert.equal(await audience.inputValue(),'p1');
    await editor.fill('风吹过树梢。');
    await p.locator('#direct').click();
    assert.equal(await editor.inputValue(),'幕后指示\n我听一听。');
    await p.locator('#direct').click();
    assert.equal(await editor.inputValue(),'风吹过树梢。');
    await record();await p.keyboard.up('F8');
    await p.waitForFunction(()=>document.querySelector('#instruction').value.endsWith('我听一听。'));
    assert.equal(sent.length,0);
    await screen(p,'dm');
    await editor.press('Enter');
    await text(p,'#work','我听见什么？');
    assert.equal(await audience.inputValue(),'p2');
    await audience.selectOption('team');
    await p.locator('#dictation').selectOption('codex');
    await p.setViewportSize({width:390,height:844});
    await screen(p,'dm-mobile');
    await record();await p.keyboard.down('Control');await p.keyboard.up('F8');await p.keyboard.up('Control');
    await text(p,'#history','我只是在试试。');
    assert.deepEqual(sent.map(([path,x])=>[path,x.to,x.text]),[
      ['/dm/reply','p1','风吹过树梢。\n我听一听。'],['/dm/reply','team','我只是在试试。']]);
    log('DM F8 · Esc · private draft isolation · personal and team replies without model calls');
    await text(p,'#work','再等一会儿。');
    await p.locator('#direct').click();
    await text(p,'#confirm','开始生成');
    await approval.selectOption('auto');
    await text(p,'#history','五秒后，风停了。');
    await p.reload();
    await text(p,'#work','已开启自动批准');
    assert.equal(await approval.inputValue(),'auto');
    assert(await p.evaluate(()=>document.querySelector('.mast').scrollWidth<=document.querySelector('.mast').clientWidth));
    await screen(p,'dm-auto');
    await approval.selectOption('manual');
    await text(p,'#work','按 Enter 开始拟稿');
    assert.deepEqual(sent.slice(2),[['/dm/approval',{auto_approve:true}],['/dm/approval',{auto_approve:false}]]);
    log('DM auto-approval · pending start, tool and delivery · reload and switch back');
    await editor.fill('让工匠提醒雪，小心台阶。');
    await editor.press('Enter');
    await text(p,'#confirm','批准发送');
    await text(p,'#work','将发给　雪');
    await text(p,'#work','warned');
    assert(!(await p.locator('#history').innerText()).includes('小心台阶'));
    await screen(p,'dm-private-proposal');
    await p.locator('#confirm').click();
    await text(p,'#work .receipt','团志已送达　雪 1 条');
    await text(p,'#history','工匠说：「小心台阶。」');
    const logText=await p.locator('#history').innerText();
    assert(!logText.includes('让工匠提醒雪')&&!logText.includes('提醒已送达'));
    await screen(p,'dm-private-receipt');
    log('DM-directed NPC speech · explicit recipient · approved write · separate private receipt');
  }catch(e){await snapOnFailure(p,'failed-dm');throw e;}finally{await p.close();}
}
async function lobby(browser){
  const p=await boot(browser,spec.lobby);
  let guest;
  try{
    await shown(p,'.menu');
    await screen(p,'menu');
    await p.locator('[data-menu=local][data-index="2"]').click();
    await p.locator('[data-menu=enter]').click();
    await text(p,'#location','雾中的村街');
    await text(p,'#party','琥珀');
    const popup=p.context().waitForEvent('page');
    await play(p,'agents');
    const manual=await popup;
    try{
      await text(manual,'#confirm','发送叙述');
      assert(await manual.locator('#calls').isHidden());
      assert(await manual.locator('#approval').isHidden());
      // A late transcript for an idle announcement must not answer a new player.
      let release;
      const hold=new Promise(resolve=>{release=resolve;});
      await manual.route('**/transcribe/whisper',async route=>{
        await hold;
        await route.fulfill({json:{ok:true,data:{text:'迟到的听写'}}});
      });
      await manual.keyboard.down('F8');
      await shown(manual,'#mic[data-state=recording]');
      await manual.waitForTimeout(600);
      const started=manual.waitForRequest('**/transcribe/whisper');
      await manual.keyboard.up('F8');
      await started;
      await send(p,'吹的是什么风？');
      await text(manual,'#work','吹的是什么风？');
      const returned=manual.waitForResponse('**/transcribe/whisper');
      release();await returned;
      await manual.waitForFunction(()=>!document.querySelector('#mic').dataset.state);
      assert.equal(await manual.locator('#instruction').inputValue(),'');
      await manual.locator('#instruction').fill('是西北风。');
      await manual.locator('#confirm').click();
      await text(p,'#lines','是西北风。');
      log('local lobby · open manual desk and answer a player');
    }finally{await manual.close();}
    await p.waitForTimeout(460);
    await screen(p,'village');
    await play(p,'switch');
    assert.equal(await p.locator('[data-act=invite],[data-act=show-seat]').count(),0);
    await p.keyboard.press('Escape');
    // Use a non-loopback browser origin mapped to this disposable server.
    const remote=new URL(spec.lobby);
    remote.hostname='vesper.test';
    const seated=await boot(browser,remote.origin);
    try{
      await screen(seated,'characters');
      assert(!await seated.locator('#message').isVisible());
      await seated.locator('[data-menu=role][data-index="0"]').click();
      await text(seated,'#location','雾中的村街');
      assert.equal(await seated.locator('#party .member').count(),2);
      await play(seated,'roll');
      assert.equal(await draft(seated),'岚舟投掷 1d20。');
      await seated.keyboard.press('F2');
      await seated.locator('#modal [data-menu=role][data-index="1"]').click();
      await seated.locator('#modal').waitFor({state:'hidden'});
      assert.equal(await draft(seated),'');
      await play(seated,'roll');
      assert.equal(await draft(seated),'琥珀投掷 1d20。');
      assert.equal(await seated.locator('#party .member').count(),2);
      log('choose and switch existing players without codes or duplicates');
    }finally{await seated.close();}
    remote.hash='host=misplaced';
    guest=await boot(browser,remote.href,true);
    const checkGuest=async()=>{
      await shown(guest,'body[data-phase=guest] [data-menu=role]');
      assert.equal(new URL(guest.url()).hash,'');
      assert.equal(await guest.locator('#entrance .error:visible,[data-menu=retry]').count(),0);
      assert(await guest.evaluate(()=>!JSON.parse(sessionStorage.getItem('vesper-entry-v1'))?.host&&
        !performance.getEntriesByType('resource').some(r=>['/desk','/art/rug.png','/art/ancestor.png','/art/family.png'].includes(new URL(r.name).pathname))));
    };
    await checkGuest();
    await guest.evaluate(()=>sessionStorage.setItem('vesper-entry-v1',JSON.stringify({host:'old',tokens:[]})));
    await guest.reload();
    await checkGuest();
    await guest.locator('[data-menu=role][data-index="2"]').tap();

    await text(guest,'#location','雾中的村街');
    await text(p,'#party','霜翎');
    await guest.reload();
    await text(guest,'#location','雾中的村街');
    log('remote player · ignore host fragments, clean stale tabs and restore the chosen character');
    const box=await guest.locator('[data-act=roll]').boundingBox();
    assert.ok(box.x>0&&box.x+box.width<=391,JSON.stringify(box));
    await guest.locator('[data-act=roll]').tap();
    assert.equal(await draft(guest),'霜翎投掷 1d20。');
    await guest.locator('#message').blur();
    await screen(guest,'mobile');
    assert.equal(await draft(p),'');
    await play(guest,'map');
    await shown(guest,'#modal svg g');
    await screen(guest,'mobile-map');
    await guest.locator('g[data-act=square][data-id=street][data-arg="5,6"]').tap();
    assert.equal(await draft(guest),'霜翎走到第 6 列第 7 行。');
    await guest.locator('#message').blur();
    for(const [width,height] of [[320,660],[768,1024],[844,390],[1024,768],[1280,720]]){
      await guest.setViewportSize({width,height});
      await guest.waitForTimeout(135);
      const clipped=await guest.evaluate(()=>{
        const bad=[];
        for(const el of document.querySelectorAll('#message,#send,.actions button,#camera button,#scene')){
          const r=el.getBoundingClientRect();
          if(!r.width||!r.height)continue;
          const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
          if(r.left<-.1||r.right>innerWidth+.1||r.bottom>innerHeight+.1||(!el.contains(hit)&&el.id!=='scene'))
            bad.push(el.id||el.dataset.act);
        }
        return bad;
      });
      if(clipped.length)await screen(guest,'clipped-'+width);
      assert.deepEqual(clipped,[],width+' px clipped controls: '+clipped);
      if(width===844)await screen(guest,'landscape');
    }
    log('touch map action and reachable controls at phone, landscape, tablet and laptop sizes');
    await play(p,'grid');
    await p.keyboard.press('q');
    await p.mouse.move(582,344);
    await p.mouse.wheel(0,-155);
    await p.mouse.down({button:'middle'});
    await p.mouse.move(665,297,{steps:3});
    await p.mouse.up({button:'middle'});
    await play(p,'home');await play(p,'help');
    await text(p,'#modal','Ctrl');
    log('local browser lobby · join from a second browser on mobile · camera and grid controls');
  }catch(e){await snapOnFailure(p,'failed-lobby');if(guest)await snapOnFailure(guest,'failed-guest');throw e;}finally{if(guest)await guest.close();await p.close();}
}

async function gallery(browser){
  const p=await boot(browser,spec.foyer.authed);
  try{
    const drawn=await p.evaluate(async rolls=>{
      const {showDice,clearDice}=await import('/dice.js');
      const values=[];
      for(const roll of rolls){
        showDice(roll);
        await new Promise(r=>requestAnimationFrame(r));
        const tray=document.querySelector('#dice');
        if(tray.hidden||!tray.querySelector('canvas'))throw new Error(roll.expr);
        values.push(Number(tray.querySelector('strong').textContent));
      }
      clearDice();
      return values;
    },spec.rolls);
    assert.deepEqual(drawn,spec.rolls.map(r=>r.total));
    log('D4 through D100 · 3D receipts match server totals, including advantage');
    const result=await p.evaluate(async({rooms,models,boards})=>{
      const {World}=await import('/world.js');
      const {group,sculpt,release,bounds}=await import('/miniatures.js');
      const canvas=document.createElement('canvas');
      canvas.style.cssText='width:478px;height:360px;position:fixed;inset:0;z-index:10';
      document.body.append(canvas);
      const stage=new World(canvas);
      const frames=[];
      for(const room of rooms){
        stage.sync(room,{reset:true});
        await new Promise(r=>requestAnimationFrame(r));
        frames.push([room.room.id,stage.renderer.info.render.triangles,stage.renderer.info.render.calls]);
      }
      let count=0;
      for(const id of models){
        const root=group(null);
        sculpt(root,{model:id});
        const box=bounds(root);
        if(!Number.isFinite(box.max.x)||id!=='assembly'&&!root.children.length)throw new Error('geometry '+id);
        count++;
        release(root);
      }
      const T=await import('/vendor/three.module.js');
      const levels=[];
      let passages=0;
      for(const v of boards){
        stage.sync(v,{reset:true});
        await new Promise(r=>requestAnimationFrame(r));
        const plan=v.floorplan;
        if(stage.board.sections.size!==plan.rooms.length)throw new Error('missing room '+plan.level);
        for(const link of plan.links){
          const fixture=stage.pieces.get(link.door);
          if(!fixture||stage.pieces.has(link.back))throw new Error('door duplicated or missing '+link.door);
          for(const [x,z] of link.cells.slice(1,-1)){
            const pick=stage.board.pick(new T.Ray(new T.Vector3(x,20,z),new T.Vector3(0,-1,0)));
            if(pick?.id!==link.door)throw new Error('corridor '+link.door);
          }
          passages++;
        }
        levels.push([plan.level,plan.rooms.length,stage.renderer.info.render.calls]);
      }
      return {frames,count,levels,passages};
    },{rooms:spec.rooms,models:spec.models,boards:spec.boards});
    assert.equal(result.frames.length,42);
    assert.ok(result.frames.every(([,triangles])=>triangles>100));
    log('42 real WebGL renders ·',result.count,'model families · peak draw calls',Math.max(...result.frames.map(r=>r[2])));
    assert.equal(result.levels.length,6);
    assert.equal(result.passages,41);
    assert.deepEqual(result.levels.map(r=>r[1]).sort((a,b)=>a-b),[4,5,6,7,7,13]);
    log('all rooms on six open boards · 41 single door leaves · all corridor cells pickable · largest board draw calls',Math.max(...result.levels.map(r=>r[2])));
  }finally{await p.close();}
}

async function main(){
  const executablePath=process.env.CHROMIUM_BIN||['/usr/bin/chromium','/usr/bin/google-chrome-stable'].find(f=>fs.existsSync(f));
  const browser=await chromium.launch({executablePath,headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader','--disable-dev-shm-usage','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
    '--no-proxy-server','--host-resolver-rules=MAP vesper.test 127.0.0.1']});
  try{
    if(spec.shortcuts)await shortcuts(browser);
    if(spec.transfer)await transfer(browser);
    if(spec.equipment)await equipment(browser);
    if(spec.dm)await reviewDesk(browser);
    if(spec.party)await crowd(browser);
    if(spec.only==='mixed')await mixed(browser);
    if(!spec.only||spec.only==='hall')await hall(browser);
    if(!spec.only||spec.only==='bedroom')await bedroom(browser);
    if(!spec.only||spec.only==='lobby')await lobby(browser);
    if(spec.rooms)await gallery(browser);
    assert.deepEqual(errors,[]);
  }finally{await browser.close();}
}
main().catch(e=>{console.error(e,errors);process.exitCode=1;});
