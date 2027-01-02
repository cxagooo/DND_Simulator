extends Node
## Authenticated player API only. No host credentials, scene files or rule data.
signal received(snapshot:Dictionary)
signal speech_changed(text:String)
signal status_changed(online:bool,bridge:String)
signal failed(message:String)
signal finished(receipt:Dictionary)
signal previewed(query:Dictionary,reply:Dictionary)
signal history_loaded(events:Array)
var url:=""
var token:=""
var seat_name:=""
var role:=0
var state:Dictionary={}
var online:=false
var bridge:="manual"
var agents=false
var activity:=""
var watch:=""
var awaiting=false
var sending=false
var polling=false
var aiming=false
var next_preview={}
var retry_clock=0.
var interval=.39
var generation=0
var joining=false
var last_error=""
var unconfirmed:Dictionary={}

func _ready():
    set_process(true)

func connect_to(addr:String,seat:String,nick="",role_index=0):
    generation+=1
    url=addr.strip_edges().trim_suffix("/")
    token=seat.strip_edges()
    seat_name=nick.strip_edges()
    role=role_index
    state={}
    agents=false
    activity=""
    watch=""
    speech_changed.emit("")
    joining=true
    online=false
    awaiting=false
    sending=false
    polling=false
    aiming=false
    next_preview={}
    unconfirmed={}
    enter()

func enter():
    if awaiting:
        return
    awaiting=true
    send_request("/join",{"name":seat_name,"role":role},func(ok,data):
        awaiting=false
        if ok:
            joining=false
            accept(data)
        else:
            if online:
                # A connected host rejected this key or role. Let the player
                # correct it, instead of retrying a permanent refusal forever.
                joining=false
                token=""
            else:
                retry_clock=3.
            failed.emit(data)
    )

func accept(data):
    if data.has("me") and int(data.rev)>=int(state.get("rev",-1)):
        state=data
        received.emit(state)

func refresh(force=false):
    if polling or joining or not token:
        return
    polling=true
    send_request("/view",{"since":-1 if force else int(state.get("rev",-1)),"watch":watch},func(ok,data):
        polling=false
        if ok:
            if data.get("rev",-1)<state.get("rev",-1):
                return
            if data.has("watch"):
                retry_clock=.02
            watch=data.get("watch","")
            var phase=data.get("activity","designing" if data.get("rendering",false) else "")
            if activity!=phase:
                activity=phase
                status_changed.emit(online,bridge)
            accept(data)
            speech_changed.emit(data.get("stream",""))
        else:
            watch=""
            speech_changed.emit("")
            if online and last_error!=data:
                failed.emit(data)
                last_error=data
    )

func declare(text:String):
    queue_submission({"text":text})

func roll_check(ticket:String):
    var pending=state.get("ticket",{})
    if not pending.get("roll_now",false) or pending.get("id","")!=ticket:
        failed.emit("检定已变化，请重新查看。")
        return
    queue_submission({"ticket":ticket})

func queue_submission(body:Dictionary):
    if sending or state.is_empty():
        failed.emit("请等待上次提交送达。")
        return
    if unconfirmed:
        failed.emit("连接中断，正在核对上一次提交。")
        return
    body.uid=Crypto.new().generate_random_bytes(12).hex_encode()
    body.rev=int(state.rev)
    unconfirmed=body
    submit()

func submit():
    if not unconfirmed or sending:
        return
    sending=true
    var endpoint="/roll-check" if unconfirmed.has("ticket") else "/declare"
    send_request(endpoint,unconfirmed,func(ok,data):
        sending=false
        if ok:
            unconfirmed={}
            accept(data.view)
            finished.emit(data.receipt)
        elif online:
            unconfirmed={}
            failed.emit(data)
            refresh(true)
        else:
            retry_clock=1.5
    )

func retry_dm():
    # A retry never sends text. The displayed revision pins the original request.
    if sending or unconfirmed or not online or bridge!="codex" or not state.get("interruption",{}).get("retry",false):
        return
    sending=true
    send_request("/retry",{"rev":int(state.rev)},func(ok,data):
        sending=false
        if ok:
            accept(data)
        else:
            failed.emit(data)
            refresh(true)
    )

func request_preview(query):
    if joining or not online:
        return
    if aiming:
        next_preview=query
        return
    aiming=true
    send_request("/preview",query,func(ok,data):
        aiming=false
        previewed.emit(query,data if ok else {"error":data})
        if next_preview:
            var next=next_preview
            next_preview={}
            request_preview(next)
    )

func history(after:int):
    send_request("/journal",{"after":after},func(ok,data):
        if ok:
            history_loaded.emit(data.events)
        else:
            failed.emit(data)
    )

func _process(dt):
    if not token:
        return
    retry_clock-=dt
    if retry_clock<=0:
        retry_clock=interval if online else 1.7
        if joining:
            enter()
        elif unconfirmed:
            submit()
        else:
            refresh()

func send_request(path:String,body,cb:Callable):
    var req=HTTPRequest.new()
    add_child(req)
    var audio=body is PackedByteArray
    req.timeout=75. if audio else 6.
    var version=generation
    req.request_completed.connect(func(result,status,_headers,raw):
        req.queue_free()
        # An Agent panel may have been closed while its last refresh was in flight.
        if generation!=version or not cb.is_valid():
            return
        var data=null
        if result==HTTPRequest.RESULT_SUCCESS:
            data=JSON.parse_string(raw.get_string_from_utf8())
        var is_up=data is Dictionary and data.has("ok") and status<500
        if audio:
            if not is_up:
                cb.call(false,"听写连接失败，请重试。")
            elif not data.ok:
                cb.call(false,data.error)
            else:
                cb.call(true,data.data.text)
            return
        var adapter=data.get("bridge",bridge) if data is Dictionary else bridge
        var access=data.get("agents",false) if is_up and data.ok else agents
        if online!=is_up or adapter!=bridge or access!=agents:
            agents=access
            bridge=adapter
            online=is_up
            status_changed.emit(online,bridge)
        if not is_up:
            cb.call(false,"无法连接团桌，正在重试。")
        elif not data.ok:
            cb.call(false,str(data.get("error","操作未结算")))
        else:
            cb.call(true,data.data)
    )
    var mime="application/octet-stream" if audio else "application/json"
    var headers=PackedStringArray(["Content-Type: "+mime])
    if token and path not in ["/roles","/choose"]:
        headers.append("Authorization: Bearer "+token)
    var payload=body if audio else JSON.stringify(body).to_utf8_buffer()
    var err=req.request_raw(url+path,headers,HTTPClient.METHOD_POST,payload)
    if err!=OK:
        req.queue_free()
        online=false
        cb.call(false,"连接地址无效")
