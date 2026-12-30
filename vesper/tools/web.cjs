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
    assert.equal(await p.locator('input,textarea,[contenteditable=true]').count(),1);
    const rect=await b.boundingBox();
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
    await p.keyboard.press('Escape');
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
    await p.waitForTimeout(460);
    await screen(p,'village');
    await play(p,'switch');
    await play(p,'invite');
    const token=await p.locator('#invite code').innerText();
    await p.keyboard.press('Escape');
    guest=await boot(browser,new URL(spec.lobby).origin,true);
    await guest.locator('[data-menu=role][data-index="2"]').tap();
    await send(guest,token);
    await text(guest,'#location','雾中的村街');
    await text(p,'#party','霜翎');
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
    log('local browser lobby · invite a real second browser on mobile · camera and grid controls');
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
  const browser=await chromium.launch({executablePath,headless:true,args:['--enable-unsafe-swiftshader','--use-angle=swiftshader','--disable-dev-shm-usage','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});
  try{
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
