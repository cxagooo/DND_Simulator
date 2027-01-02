import {esc} from './icons.js';

const roles={route:'行动分流',dm:'主 DM',roleplay:'角色扮演',engine:'引擎调整',dictation:'Codex 听写'};
const levels={low:'低',medium:'中',high:'高',xhigh:'极高'};
const types={'thread/start':'会话初始化','thread/resume':'恢复会话','turn/start':'输入',agentMessage:'输出',
  'item/tool/call':'调用工具','tool/result':'工具返回',session:'会话信息','turn/completed':'本轮结束',dispatch:'分流结果',incomplete:'未完成的输出',error:'错误'};
const time=ms=>new Date(ms).toLocaleTimeString('zh-CN',{hour12:false});
const status=c=>c.status==='running'?'进行中':(c.status==='error'?'出错 · ':'')+(c.elapsed/1000).toFixed(2)+' s';
const json=value=>JSON.stringify(value,null,2);

function message({kind,data}){
  const heading=esc(types[kind]||kind)+(data.tool?' · '+esc(data.tool):'');
  // Keep strings literal, including newlines. The JSON view preserves the entire envelope.
  let content;
  if(kind==='turn/start')content=data.input.map(x=>x.type==='text'?x.text:json(x)).join('\n');
  else if(kind.startsWith('thread/'))content=[data.baseInstructions,data.developerInstructions].filter(Boolean).join('\n\n');
  else if(kind==='agentMessage'||kind==='incomplete')content=data.text;
  else if(kind==='tool/result')content=data.result.contentItems.map(x=>x.text??json(x)).join('\n');
  else if(kind==='item/tool/call')content=json(data.arguments);
  else content=json(data);
  const closed=kind.startsWith('thread/')||kind==='session'||kind==='turn/completed';
  return '<details'+(closed?'':' open')+'><summary>'+heading+'</summary><pre>'+esc(content)+'</pre></details>';
}
export async function openAgents(ui,root){
  const read=(path,data)=>ui.link.read(path,data);
  const warn=e=>{if(root.isConnected)ui.toast(e.message);};
  const stack=[null];
  let current=null,detail=null,raw=false,live={},follow=true;
  try{
    const first=await read('/agents');
    if(!root.isConnected)return;
    root.innerHTML='<div class="agent-levels">'+Object.entries(roles).map(([role,label])=>
      '<label>'+label+'<select data-role="'+role+'">'+Object.entries(levels).map(([key,name])=>
        '<option value="'+key+'"'+(first.levels[role]===key?' selected':'')+'>'+name+' · '+key+'</option>').join('')+'</select></label>').join('')+
      '</div><small><strong data-pool></strong>下一条宣告或新任务生效。仅桌主可见，含幕后资料。Codex 录音仅留到停服。记录引擎与 Codex 之间的原文，模型内部上下文与私有推理不可见。</small>'+
      '<section class="agent-calls"><div class="agent-log"><nav><b>调用记录</b><button data-new>较新</button><button data-old>较早</button></nav><div class="agent-rows"></div></div>'+
      '<div class="agent-inspect"><nav><b></b><button data-prev>同会话上次</button><button data-raw>JSON</button><button data-copy>复制</button></nav><article></article></div></section>';
    const get=sel=>root.querySelector(sel);
    const rows=get('.agent-rows'),article=get('article');
    const setLevel=async field=>{
      const role=field.dataset.role,effort=field.value;
      field.disabled=true;
      try{await read('/effort',{role,effort});first.levels[role]=effort;}
      catch(e){field.value=first.levels[role];warn(e);}
      finally{field.disabled=false;}
    };
    root.onchange=e=>setLevel(e.target);
    function render(){
      const c=detail.call;
      get('.agent-inspect b').textContent='#'+c.id+' · '+roles[c.role]+' · '+(c.model||c.effort);
      get('[data-prev]').hidden=!detail.previous;
      get('[data-raw]').textContent=raw?'原文':'JSON';
      article.innerHTML=raw?'<pre>'+esc(json(detail))+'</pre>':detail.events.map(message).join('');
      renderLive();
    }
    function renderLive(){
      if(!detail||raw)return;
      const text=live[current]?.text;
      let pre=article.querySelector('.agent-stream');
      if(!text){pre?.remove();return;}
      if(pre?.textContent===text)return;
      const bottom=!pre||article.scrollHeight-article.scrollTop-article.clientHeight<50;
      if(!pre){
        pre=document.createElement('pre');
        pre.className='agent-stream';
        article.append(pre);
      }
      pre.textContent=text;
      if(bottom)article.scrollTop=article.scrollHeight;
    }
    async function select(id,refresh=false){
      current=id;
      for(const row of rows.children)row.classList.toggle('active',+row.dataset.call===id);
      if(!refresh){detail=null;article.textContent='读取中…';article.scrollTop=0;}
      try{
        const value=await read('/agents/call',{id});
        if(current!==id||!root.isConnected)return;
        if(detail&&value.events.length===detail.events.length&&value.call.status===detail.call.status)return;
        detail=value;
        render();
      }catch(e){warn(e);}
    }
    function list(data){
      live=data.live||{};
      const pool=data.pool;
      get('[data-pool]').textContent=pool?
        '一级池执行 '+pool.running.length+' · 分流 '+pool.checking.length+' · 二级池等待 '+Object.keys(pool.waiting).length+'　':'';
      for(const field of root.querySelectorAll('[data-role]')){
        const role=field.dataset.role;
        if(!field.disabled&&field!==document.activeElement)field.value=first.levels[role]=data.levels[role];
      }
      get('[data-new]').disabled=stack.length===1;
      get('[data-old]').disabled=!data.more;
      get('[data-old]').onclick=()=>{stack.push(data.calls.at(-1).id);reload(true);};
      const html=data.calls.map(c=>'<button title="'+esc(c.label||c.request)+'" data-call="'+c.id+'" class="'+(current===c.id?'active':'')+'"><span>#'+c.id+' · '+roles[c.role]+' · '+esc(c.effort)+
        '</span><small>'+time(c.started)+' · '+status(c)+'</small><small>'+esc(c.label||c.request)+'</small></button>').join('');
      if(rows.innerHTML!==html)rows.innerHTML=html;
      get('.agent-inspect').hidden=!data.calls.length;
      if(!data.calls.length)rows.textContent='还没有调用记录。';
      else if(current==null||follow&&current!==data.calls[0].id)select(data.calls[0].id);
    }
    async function reload(reset=false){
      const before=stack.at(-1);
      try{
        const data=await read('/agents',{before});
        if(!root.isConnected||before!==stack.at(-1))return;
        if(reset){current=null;follow=stack.length===1;rows.scrollTop=0;}
        list(data);
        if(detail?.call.status==='running'){
          if(live[current]?.count!==detail.events.length)await select(current,true);
          else renderLive();
        }
      }catch(e){warn(e);}
    }
    get('[data-new]').onclick=()=>{stack.pop();reload(true);};
    rows.onclick=e=>{const row=e.target.closest('[data-call]');if(row){follow=false;select(+row.dataset.call);}};
    get('[data-raw]').onclick=()=>{if(detail){raw=!raw;render();}};
    get('[data-prev]').onclick=()=>{if(detail?.previous){follow=false;select(detail.previous);}};
    get('[data-copy]').onclick=async()=>{
      if(!detail)return;
      const value=json(detail);
      try{await navigator.clipboard.writeText(value);ui.toast('已复制本次完整记录。');}
      catch{raw=true;render();window.getSelection().selectAllChildren(article);ui.toast('已选中原文，请按 Ctrl+C 复制。');}
    };
    list(first);
    async function tick(){
      if(!root.isConnected)return;
      if(!document.hidden)await reload();
      setTimeout(tick,Object.keys(live).length?160:700);
    }
    setTimeout(tick,160);
  }catch(e){warn(e);root.textContent='无法读取调用记录。';}
}
