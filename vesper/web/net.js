// Same-origin, seat-scoped API. A lost receipt is retried with exactly the same uid.
export class Failure extends Error{
  constructor(message,temporary=false){super(message);this.temporary=temporary;}
}
export async function post(path,body,token) {
  const audio=body instanceof ArrayBuffer;
  const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),audio?75000:9500);
  try{
    const res=await fetch(path,{method:'POST',credentials:'omit',cache:'no-store',redirect:'error',
      headers:{'Content-Type':audio?'application/octet-stream':'application/json','Authorization':'Bearer '+token},
      body:audio?body:JSON.stringify(body),signal:abort.signal});
    const packet=await res.json();
    if(!res.ok||!packet.ok)throw new Failure(packet.error||'桌面暂时没有响应。',res.status>=500);
    return packet;
  }catch(error){
    if(error instanceof Failure)throw error;
    throw new Failure('暂时无法连接团桌。',true);
  }finally{clearTimeout(timer);}
}
export function uid() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
}
export class Link {
  version=0;
  bridge='manual';
  legacyDM=false;
  online=false;
  pending=null;
  busy=false;
  state=null;
  async join(token,role=0,name=''){
    if(this.pending||this.busy)throw new Failure('正在核对上一次提交。');
    const version=++this.version;
    clearTimeout(this.poller);
    const old=this.token;
    this.token=token;
    this.activity="";
    this.watch="";
    this.preview?.('');
    try {
      const res=await post('/join',{name,role},token);
      if(version!==this.version)return;
      this.updateHost(res);this.online=true;
      this.state=null;
      this.accept(res.data);
      this.schedule(420);
    }catch(error){
      if(version===this.version){
        this.token=old;
        if(old)this.schedule(500);
      }
      throw error;
    }
  }
  updateHost(res){
    // Static JS can be newer than the Python process currently serving it.
    const legacy=res.bridge==='codex'&&!(res.dm_api>=1);
    const changed=this.bridge!==res.bridge||this.legacyDM!==legacy||this.agents!==res.agents;
    this.agents=res.agents;
    this.bridge=res.bridge;this.legacyDM=legacy;
    return changed;
  }
  accept(value){
    if(!value?.me||this.state&&value.rev<=this.state.rev)return;
    this.state=value;
    this.update?.(value);
  }
  schedule(delay){
    clearTimeout(this.poller);
    this.poller=setTimeout(()=>this.poll(),delay);
  }
  async poll(){
    if(!this.token)return;
    if(this.busy)return;
    if(this.pending)return this.sendPending();
    const ver=this.version;
    let watching=false;
    try{
      const res=await post('/view',{since:this.state?.rev??-1,watch:this.watch??''},this.token);
      if(ver!==this.version)return;
      if(res.data.rev<this.state?.rev)return;
      watching=typeof res.data.watch==='string';
      this.watch=res.data.watch||'';
      const activity=res.data.activity||(res.data.rendering?'designing':'');
      const changed=this.updateHost(res)||!this.online||this.activity!==activity;
      this.activity=activity;
      this.online=true;
      this.accept(res.data);
      this.preview?.(res.data.stream||'');
      if(changed)this.status?.();
    }catch(error){
      if(ver!==this.version)return;
      this.watch='';
      this.preview?.('');
      if(this.online){this.online=false;this.status?.();}
      if(!error.temporary)this.error?.(error.message);
    }finally{
      if(ver===this.version)this.schedule(this.online?(document.hidden?2100:watching?20:425):1600);
    }
  }
  submit(path,body,editor=null){
    if(this.pending||this.busy){this.error?.('正在核对上一次提交。');return;}
    if(!this.token||!this.state)return;
    const data=path==='/retry'?{rev:this.state.rev}:{...body,uid:uid(),rev:this.state.rev};
    this.pending={path,data,editor};
    this.sendPending();
  }
  async sendPending(){
    if(this.busy||!this.pending)return;
    const {path,data,editor}=this.pending;
    this.busy=true;
    this.status?.();
    clearTimeout(this.poller);
    try {
      const res=await post(path,data,this.token);
      this.updateHost(res);
      this.online=true;this.bridge=res.bridge;
      this.pending=null;
      this.accept(res.data.view||res.data);
      this.received?.(editor,res.data.receipt);
    }catch(error){
      if(error.temporary){this.online=false;}
      else{
        this.pending=null;
        this.error?.(error.message);
      }
    }finally{
      this.busy=false;
      this.status?.();
      this.schedule(this.pending?1550:150);
    }
  }
  async read(path,body={}){
    const v=this.version;
    const res=await post(path,body,this.token);
    if(v!==this.version)throw new Failure('席位已更换。');
    return res.data;
  }
}
