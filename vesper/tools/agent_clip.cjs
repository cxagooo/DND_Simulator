// Record an animation test using the actual Three.js viewer and the specialist's delivered track data.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const {chromium}=(()=>{try{return require('playwright')}catch{
  return require(path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright'));
}})();

async function main(){
  const [url,out,scene='raven']=process.argv.slice(2);
  assert.ok(['raven','moths'].includes(scene));
  const tracks=JSON.parse(fs.readFileSync('examples/'+scene+'.json','utf8'))[0].tracks;
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_BIN||'/usr/bin/chromium',
    args:['--enable-unsafe-swiftshader','--use-angle=swiftshader','--disable-dev-shm-usage']});
  const errors=[];
  try {
    const p=await browser.newPage({viewport:{width:1152,height:864}});
    p.on('pageerror',e=>errors.push(String(e)));
    await p.goto(url);
    await p.locator('#loading').waitFor({state:'detached'});
    await p.evaluate(async ({tracks,scene})=>{
      const {World}=await import('/world.js');
      const {sampleTrack}=await import('/miniatures.js');
      const moths=scene==='moths';
      const canvas=document.createElement('canvas');
      canvas.style.cssText='position:fixed;inset:0;width:1152px;height:864px';
      document.body.append(canvas);
      const w=new World(canvas);
      w.mode={};
      w.dirty=()=>{};
      w.detail(moths?{model:'lantern',kind:'prop',lit:true,visuals:tracks}:
        {model:'knight',kind:'player',face:0,shield:true,visuals:tracks});
      const m=w.inspection;
      if(!m.tracks.length)throw Error('No animation tracks');
      for(const layer of m.tracks){
        sampleTrack(layer,0);layer.updateMatrix();
        const start=layer.matrix.elements.slice();
        sampleTrack(layer,layer.userData.track.period-1e-8);layer.updateMatrix();
        if(layer.matrix.elements.some((x,i)=>Math.abs(x-start[i])>.00001))throw Error('Open animation seam');
      }
      if(moths&&(!m.lamps.length||m.span<1||m.span>1.55||m.mid.y<1.4))throw Error('Missing prop light or incorrect framing');
      const composite=document.createElement('canvas');
      composite.width=1152;composite.height=864;
      const g=composite.getContext('2d');
      const grad=g.createRadialGradient(576,430,40,576,430,720);
      grad.addColorStop(0,'#293d42');grad.addColorStop(.74,'#101f24');grad.addColorStop(1,'#09141b');
      g.textAlign='left';
      window.capture=(n,total)=>{
        const a=n/total*Math.PI*2;
        m.yaw=m.aim.yaw=.16+.55*Math.sin(a);
        m.pitch=m.aim.pitch=.18+.074*Math.cos(a);
        w.renderer.shadowMap.needsUpdate=true;
        w.frame(n*40);
        g.fillStyle=grad;g.fillRect(0,0,1152,864);
        for(const r of [394,402]){
          g.beginPath();g.arc(576,432,r,0,2*Math.PI);
          g.strokeStyle='rgba(207,170,98,.18)';g.stroke();
        }
        g.drawImage(canvas,0,0);
        g.fillStyle='#d4af70';g.font='16px sans-serif';
        g.fillText(moths?'V E S P E R    /    02':'V E S P E R    /    01',38,49);
        g.font='bold 30px serif';g.fillStyle='#f2dfba';
        g.fillText(moths?'守灯人的光蛾':'银鸦板甲',38,95);
        return {frame:composite.toDataURL('image/png').split(',')[1],
          state:m.tracks.map(t=>t.matrix.elements.slice())};
      };
    },{tracks,scene});
    const ff=spawn('ffmpeg',['-loglevel','error','-n','-f','image2pipe','-framerate','25','-i','pipe:0',
      '-vcodec','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',out],{stdio:['pipe','ignore','inherit']});
    const finish=once(ff,'exit');
    let original;
    try{
      const total=scene==='moths'?280:230;
      for(let i=0;i<total;i++){
        const row=await p.evaluate(([i,n])=>window.capture(i,n),[i,total]);
        if(i===0)original=row.state;
        if(i===30)assert.notDeepEqual(row.state,original);
        if(scene==='raven'&&i===115)row.state.forEach((m,k)=>m.forEach((n,j)=>assert.ok(Math.abs(n-original[k][j])<1e-6)));
        if(!ff.stdin.write(Buffer.from(row.frame,'base64')))await once(ff.stdin,'drain');
      }
    }finally{ff.stdin.end();}
    assert.equal((await finish)[0],0);
    assert.deepEqual(errors,[]);
    console.log('CLIP PASS ·',scene,'· actual WebGL frames · continuous transforms');
  }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
