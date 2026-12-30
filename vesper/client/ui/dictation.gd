extends Node
## The muted bus and live microphone exist only while the button is held.
const RATE=16000
const LIMIT=30
var dock
var active=""
var working=false
var serial=0
var capture
var player
var bus_name=""

func start(key,stream=null):
    if active or not dock.host.state or dock.host.dialogs.kind:
        return
    active=key
    serial+=1
    var job=serial
    var bus=AudioServer.bus_count
    AudioServer.add_bus()
    bus_name="Dictation"+str(get_instance_id())
    AudioServer.set_bus_name(bus,bus_name)
    AudioServer.set_bus_mute(bus,true)
    capture=AudioEffectCapture.new()
    capture.buffer_length=LIMIT+1
    AudioServer.add_bus_effect(bus,capture)
    player=AudioStreamPlayer.new()
    add_child(player)
    player.bus=bus_name
    player.stream=stream if stream else AudioStreamMicrophone.new()
    player.play()
    dock.update_status()
    get_tree().create_timer(LIMIT).timeout.connect(func():
        if job==serial:
            finish(key,false)
    )

func release_mic():
    if player:
        player.stop()
        player.queue_free()
        player=null
        var bus=AudioServer.get_bus_index(bus_name)
        if bus>0:
            AudioServer.remove_bus(bus)
    capture=null

func cancel():
    if not active:
        return
    serial+=1
    release_mic()
    active=""
    working=false
    dock.update_status()

func _notification(what):
    if what==NOTIFICATION_APPLICATION_FOCUS_OUT and active and not working:
        cancel()

func _exit_tree():
    release_mic()

static func pcm16(frames:PackedVector2Array,rate:float)->PackedByteArray:
    var step=rate/RATE
    var count=mini(int(frames.size()/step),RATE*LIMIT)
    var data=PackedByteArray()
    data.resize(2*count)
    var pos=0
    for i in count:
        var until=mini(frames.size(),int((i+1)*step))
        var first=pos
        var sample=0.
        while pos<until:
            sample+=frames[pos].x+frames[pos].y
            pos+=1
        sample=sample/(2*maxi(1,pos-first))
        data.encode_s16(i*2,int(clampf(sample,-1.,1.)*32767))
    return data

func finish(key,direct):
    if key!=active or working:
        return
    working=true
    var job=serial
    var count=capture.get_frames_available()
    var frames=capture.get_buffer(count) if count else PackedVector2Array()
    release_mic()
    if count<AudioServer.get_mix_rate()*0.25:
        cancel()
        dock.host.toast("录音太短，请按住说话并检查麦克风。")
        return
    dock.update_status()
    var pcm=pcm16(frames,AudioServer.get_mix_rate())
    var client=dock.client
    client.send_request("/transcribe/"+dock.source.text.to_lower(),pcm,func(ok,text):
        if job!=serial:
            return
        cancel()
        if not ok:
            dock.host.toast(text)
        elif direct and not client.sending and not client.unconfirmed and not dock.host.dialogs.kind:
            dock.submit(text)
        elif dock.editor.text.length()+text.length()+(0 if dock.editor.text.is_empty() or dock.editor.text.ends_with("\n") else 1)>1500:
            dock.host.toast("一次最多 1500 字，原草稿已保留。")
        else:
            dock.prefill(text,true)
            dock.generated=""
    )
