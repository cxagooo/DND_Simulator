import {$,btn,esc} from './icons.js';
import {uid} from './net.js';

// Both views select the same immutable delivery IDs, including paged-out rows.
export class Journal {
  selected=new Set();
  drafts=new Map();
  constructor(ui){
    this.ui=ui;
    document.addEventListener('change',event=>{
      const el=event.target;
      if(el.matches('[data-pick]')){
        const n=Number(el.dataset.pick);
        if(!el.checked)this.selected.delete(n);
        else if(this.selected.size<100)this.selected.add(n);
        else ui.toast('每次最多选择 100 条。');
        this.sync();
      }
      if(el.matches('[name=recipient]'))$('send-chosen').disabled=!document.querySelector('[name=recipient]:checked');
    });
  }
  sync(){
    const n=this.selected.size;
    const dock=$('lines');
    const follow=dock.scrollHeight-dock.scrollTop-dock.clientHeight<10;
    document.querySelectorAll('[data-pick]').forEach(el=>el.checked=this.selected.has(Number(el.dataset.pick)));
    document.querySelectorAll('.journal-tools').forEach(bar=>{
      const full=bar.parentElement===$('modal');
      bar.hidden=!full&&!n;
      if(bar.dataset.count===String(n))return;
      bar.dataset.count=n;
      bar.innerHTML=(n?'<span>已选 '+n+'</span>'+btn('share','共享','teal')+btn('note-add','加入笔记')+
        btn('note-clear','取消','bare'):'<span>勾选消息可共享或加入笔记</span>')+
        (full&&!n?btn('notebook','个人笔记'):'');
    });
    if(follow)dock.scrollTop=dock.scrollHeight;
  }
  clear(){
    this.selected.clear();
    this.retry=null;
    this.sync();
  }
  async open(root,kind,add=false){
    const ui=this.ui,seat=ui.v.me.id;
    root.textContent='正在读取…';
    try{
      if(kind==='share'){
        const {roles}=await ui.link.read('/roles');
        if(!root.isConnected)return;
        const players=roles.filter(p=>p.player&&p.player!==seat);
        if(!players.length){root.textContent='还没有其他玩家入座。';return;}
        root.innerHTML='<p>共享 '+this.selected.size+' 条消息，保留原发言人。共享不会触发主持回复。</p>'+
          '<div class="recipients">'+players.map(p=>'<label><input type="checkbox" name="recipient" value="'+
          esc(p.player)+'">'+esc(p.name)+' <small>'+esc(p.player)+'</small></label>').join('')+'</div>'+
          '<footer>'+btn('note-team','共享给所有人')+'<button class="primary" id="send-chosen" data-act="note-chosen" disabled>共享给已选玩家</button></footer>';
        return;
      }
      const draft=this.drafts.get(seat);
      const book=draft||await (add?this.submit('/notebook',{}):ui.link.read('/notebook'));
      if(!root.isConnected)return;
      if(add&&!draft)this.clear();
      root.innerHTML='<p class="muted">同一角色共用这份笔记。内容不会发给其他角色或 Agent。</p>'+
        '<textarea id="note-editor" aria-label="个人笔记" placeholder="记录线索、约定或下一步计划…" spellcheck="false"></textarea>'+
        '<footer><small role="status"></small>'+btn('note-read','重新读取','bare')+btn('note-save','保存笔记','primary')+'</footer>';
      const editor=$('note-editor'),status=root.querySelector('small'),save=root.querySelector('[data-act=note-save]');
      editor.value=book.text;
      const dirty=()=>{
        this.drafts.set(seat,{version:book.version,text:editor.value});
        status.textContent='未保存';
        save.disabled=false;
      };
      editor.oninput=dirty;
      status.textContent=draft?'未保存':add?'已加入笔记并保存':'已保存';
      if(add&&draft)ui.toast('请先保存草稿，再将所选消息加入笔记。');
      editor.focus();
      if(add){editor.setSelectionRange(editor.value.length,editor.value.length);editor.scrollTop=editor.scrollHeight;}
      save.disabled=!draft;
      save.onclick=async()=>{
        save.disabled=true;editor.readOnly=true;status.textContent='保存中…';
        const reload=root.querySelector('[data-act=note-read]');
        reload.disabled=true;
        const text=editor.value;
        try{
          const saved=await ui.link.read('/notebook',{version:book.version,text});
          if(this.drafts.get(seat)?.text===text)this.drafts.delete(seat);
          book.version=saved.version;
          status.textContent='已保存';
        }catch(error){status.textContent=error.message;save.disabled=false;}
        finally{editor.readOnly=false;reload.disabled=false;}
      };
      root.querySelector('[data-act=note-read]').onclick=()=>{
        if(this.drafts.has(seat)&&!confirm('放弃未保存的修改，读取最新笔记？'))return;
        this.drafts.delete(seat);ui.dialog.show('notebook');
      };
      editor.onkeydown=e=>{
        if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){e.preventDefault();save.click();}
      };
    }catch(error){if(root.isConnected)root.textContent=error.message;}
  }
  async submit(path,extra){
    const body={ids:[...this.selected].sort((a,b)=>a-b),...extra};
    const key=JSON.stringify(body);
    if(this.retry?.key!==key)this.retry={key,uid:uid()};
    return this.ui.link.read(path,{...body,uid:this.retry.uid});
  }
  async share(team){
    const root=$('journal-panel');
    const to=team?'team':Array.from(root.querySelectorAll('input:checked'),el=>el.value);
    const controls=root.querySelectorAll('button,input');
    controls.forEach(el=>el.disabled=true);
    try{
      const result=await this.submit('/journal/share',{to});
      if(!root.isConnected)return;
      this.clear();
      this.ui.dialog.close();
      this.ui.toast('已向 '+result.recipients.length+' 位玩家共享 '+result.shared+' 条消息。');
    }catch(error){
      if(!root.isConnected)return;
      this.ui.toast(error.message);
      controls.forEach(el=>el.disabled=false);
      $('send-chosen').disabled=!root.querySelector('input:checked');
    }
  }
}
