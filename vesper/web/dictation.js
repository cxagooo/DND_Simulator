import {$,icon} from './icons.js';

// Decode in the browser. The server only accepts bounded mono 16-bit PCM.
async function pcm16(blob,upload){
  if(upload&&blob.size>16*1024*1024)throw new Error('录音文件过大，请选择 16 MB 以内的短录音。');
  const audio=await new OfflineAudioContext(1,1,16000).decodeAudioData(await blob.arrayBuffer());
  if(upload&&audio.length>30*16000)throw new Error('请选取不超过 30 秒的录音。');
  const n=Math.min(audio.length,30*16000),samples=new Int16Array(n);
  for(let c=0;c<audio.numberOfChannels;c++){
    const channel=audio.getChannelData(c);
    for(let i=0;i<n;i++)samples[i]+=Math.max(-1,Math.min(1,channel[i]))*32767/audio.numberOfChannels;
  }
  return samples.buffer;
}

export class Dictation {
  constructor({ready,read,status,toast,accept}){
    Object.assign(this,{ready,read,status,toast,accept});
    const mic=$('mic');
    this.canRecord=!!(navigator.mediaDevices?.getUserMedia&&window.MediaRecorder);
    mic.hidden=!this.canRecord;
    const upload=this.upload=document.createElement('button');
    upload.id='audio-upload';
    upload.className='tool';
    upload.type='button';
    upload.title='上传录音到桌主机转写 · 最长 30 秒'+(this.canRecord?'':' · 远程按住说话需 HTTPS');
    upload.setAttribute('aria-label','上传录音转写');
    upload.innerHTML=icon('upload',19);
    upload.onclick=()=>this.chooseAudio();
    mic.before(upload);
    mic.innerHTML=icon('mic',20);
    mic.oncontextmenu=e=>e.preventDefault();
    mic.onpointerdown=e=>{
      if(e.button!==0||!e.isPrimary)return;
      e.preventDefault();
      mic.setPointerCapture(e.pointerId);
      this.start(e.pointerId);
    };
    mic.onpointerup=e=>this.finish(e.pointerId,e);
    mic.onpointercancel=e=>{if(this.active?.id===e.pointerId)this.cancel();};
    document.addEventListener('keyup',e=>{if(e.key==='F8')this.finish('key',e);});
    window.addEventListener('blur',()=>{if(this.active?.recorder?.state==='recording')this.cancel();});
    document.addEventListener('visibilitychange',()=>{if(document.hidden)this.cancel();});
  }
  chooseAudio(){
    if(this.active||!this.ready())return;
    const picker=document.createElement('input');
    picker.type='file';
    picker.accept='audio/*,.wav,.mp3,.m4a,.ogg,.opus,.webm,.flac';
    picker.onchange=()=>{
      const file=picker.files[0];
      if(!file||this.active||!this.ready())return;
      // Files always go to the current draft, even if Ctrl was held in the picker.
      const job=this.active={id:'file',source:$('dictation').value,done:true,direct:false};
      this.show('working','正在转写录音…');
      this.transcribe(job,file);
    };
    picker.click();
  }
  show(state,note){
    const mic=$('mic');
    mic.dataset.state=state;
    mic.innerHTML=state==='working'?'…':icon('mic',20);
    mic.setAttribute('aria-label',note||'按住说话');
    $('dictation').disabled=!!state;
    this.upload.disabled=!!state;
    this.upload.innerHTML=state&&mic.hidden?'…':icon('upload',19);
    this.status(note);
  }
  cancel(){
    const job=this.active;
    if(!job)return;
    this.active=null;
    clearTimeout(job.timer);
    if(job.recorder?.state==='recording')job.recorder.stop();
    job.stream?.getTracks().forEach(t=>t.stop());
    this.show('','');
  }
  async start(id){
    if(this.active||!this.ready())return;
    if(!this.canRecord)return this.toast('远程按住说话需 HTTPS。也可点上传按钮，选择一段录音转写。');
    const job=this.active={id,source:$('dictation').value,parts:[]};
    this.show('opening','正在打开麦克风…');
    try{
      const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1}});
      if(this.active!==job){stream.getTracks().forEach(t=>t.stop());return;}
      job.stream=stream;
      const recorder=job.recorder=new MediaRecorder(stream);
      recorder.ondataavailable=e=>job.parts.push(e.data);
      recorder.onstop=()=>this.transcribe(job);
      recorder.onerror=()=>{if(this.active===job){this.cancel();this.toast('录音中断，请重试。');}};
      recorder.start();
      job.timer=setTimeout(()=>this.finish(id,{}),30000);
      this.show('recording','录音中 · 松开转写 · Esc 取消');
    }catch{
      if(this.active===job){this.cancel();this.toast('无法打开麦克风，请检查设备和浏览器权限。');}
    }
  }
  finish(id,ev){
    const job=this.active;
    if(!job||job.id!==id||job.done)return;
    if(!job.recorder){this.cancel();return this.toast('麦克风尚未就绪，请重新按住说话。');}
    job.done=true;
    job.direct=ev.ctrlKey&&!ev.shiftKey;
    clearTimeout(job.timer);
    this.show('working',job.source==='codex'?'Codex 听写中…':'Whisper 听写中…');
    if(job.recorder.state==='recording')job.recorder.stop();
    job.stream.getTracks().forEach(t=>t.stop());
  }
  async transcribe(job,file){
    if(this.active!==job)return;
    try{
      if(!job.done)throw new Error('录音中断，请重试。');
      const pcm=await pcm16(file||new Blob(job.parts,{type:job.recorder.mimeType}),!!file);
      if(this.active!==job)return;
      const {text}=await this.read('/transcribe/'+job.source,pcm);
      if(this.active!==job)return;
      this.cancel();
      this.accept(text,job.direct);
    }catch(err){
      if(this.active===job)this.toast(err instanceof DOMException?'无法解码录音，请尝试 WAV 或 MP3。':err.message);
    }finally{if(this.active===job)this.cancel();}
  }
}
