import {$,icon} from './icons.js';

// Decode in the browser. The server only accepts bounded mono 16-bit PCM.
async function pcm16(blob){
  const audio=await new OfflineAudioContext(1,1,16000).decodeAudioData(await blob.arrayBuffer());
  const n=Math.min(audio.length,30*16000),samples=new Int16Array(n);
  for(let c=0;c<audio.numberOfChannels;c++){
    const channel=audio.getChannelData(c);
    for(let i=0;i<n;i++)samples[i]+=Math.max(-1,Math.min(1,channel[i]))*32767/audio.numberOfChannels;
  }
  return samples.buffer;
}

export class Dictation {
  constructor(ui){
    this.ui=ui;
    const mic=$('mic');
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
  show(state,note){
    const mic=$('mic');
    mic.dataset.state=state;
    mic.innerHTML=state==='working'?'…':icon('mic',20);
    mic.setAttribute('aria-label',note||'按住说话');
    $('dictation').disabled=!!state;
    this.ui.link.voiceNote=note;
    this.ui.link.status();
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
    if(this.active||!this.ui.v||this.ui.dialog.kind)return;
    if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)
      return this.ui.toast('请使用本机 localhost 或 HTTPS，并允许浏览器使用麦克风。');
    const job=this.active={id,source:$('dictation').value,parts:[]};
    this.show('opening','正在打开麦克风…');
    try{
      const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1}});
      if(this.active!==job){stream.getTracks().forEach(t=>t.stop());return;}
      job.stream=stream;
      const recorder=job.recorder=new MediaRecorder(stream);
      recorder.ondataavailable=e=>job.parts.push(e.data);
      recorder.onstop=()=>this.transcribe(job);
      recorder.onerror=()=>{if(this.active===job){this.cancel();this.ui.toast('录音中断，请重试。');}};
      recorder.start();
      job.timer=setTimeout(()=>this.finish(id,{}),30000);
      this.show('recording','录音中 · 松开转写 · Esc 取消');
    }catch{
      if(this.active===job){this.cancel();this.ui.toast('无法打开麦克风，请检查设备和浏览器权限。');}
    }
  }
  finish(id,ev){
    const job=this.active;
    if(!job||job.id!==id||job.done)return;
    if(!job.recorder){this.cancel();return this.ui.toast('麦克风尚未就绪，请重新按住说话。');}
    job.done=true;
    job.direct=ev.ctrlKey&&!ev.shiftKey;
    clearTimeout(job.timer);
    this.show('working',job.source==='codex'?'Codex 听写中…':'Whisper 听写中…');
    if(job.recorder.state==='recording')job.recorder.stop();
    job.stream.getTracks().forEach(t=>t.stop());
  }
  async transcribe(job){
    if(this.active!==job)return;
    try{
      if(!job.done)throw new Error('录音中断，请重试。');
      const pcm=await pcm16(new Blob(job.parts,{type:job.recorder.mimeType}));
      if(this.active!==job)return;
      const {text}=await this.ui.link.read('/transcribe/'+job.source,pcm);
      if(this.active!==job)return;
      const link=this.ui.link;
      if(job.direct&&!link.pending&&!link.busy&&!this.ui.dialog.kind)link.submit('/declare',{text});
      else this.ui.prefill(text,true,true);
    }catch(err){
      if(this.active===job)this.ui.toast(err instanceof DOMException?'录音太短或无法解码，请重试。':err.message);
    }finally{if(this.active===job)this.cancel();}
  }
}
