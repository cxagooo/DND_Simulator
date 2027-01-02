extends SceneTree
## Each process picks a character from the same address. Synchronize using real party messages.
const Main=preload("res://main.tscn")
var net
var ui
var seat=""
var bad=false

func _initialize():
    call_deferred("run")

func fails(msg):
    if not bad:
        push_error(seat+" · "+msg)
    bad=true
    quit(1)

func wait_for(test,label):
    var end=Time.get_ticks_msec()+15000
    while not bad and not test.call() and Time.get_ticks_msec()<end:
        await create_timer(.042).timeout
    if bad or not test.call():
        fails(label)
        return false
    return true

func saw(text):
    return ui.state.dialogue.any(func(e):return e.text==text)

func shared(text):
    if text:
        ui.dock.editor.text=text
    var before=ui.state.rev
    ui.dock.send_message()
    return await wait_for(func():return not net.sending and not net.unconfirmed and ui.state.rev>before and not ui.state.waiting,"missing DM reply")

func action(cmd):
    ui.draft(cmd)
    return await shared("")

func run():
    var game=Main.instantiate()
    root.add_child(game)
    net=game.client
    ui=game.ui
    seat=OS.get_environment("VESPER_PEER")
    var root_url=OS.get_environment("VESPER_URL")
    net.failed.connect(fails)
    if ui.dialogs.kind!="join":
        fails("expected join dialog")
        return
    var choices=func():return ui.dialogs.body.find_children("*","Button",true,false).filter(func(button):return button.get_meta("character","")==seat)
    if not await wait_for(func():return not choices.call().is_empty(),"missing character"):
        return
    choices.call()[0].pressed.emit()
    if not await wait_for(func():return net.online and ui.state and ui.state.me.id==seat and ui.state.party.size()==4,"wrong seat"):
        return
    var key=net.token
    if not key or key in JSON.stringify(ui.state) or ui.dock.editor.text:
        fails("player session leaked into table")
        return
    if not await shared("ready-"+seat):
        return
    if not await wait_for(func():return saw("ready-p1") and saw("ready-p2") and saw("ready-p3") and saw("ready-p4"),"waiting for all peers"):
        return
    for member in ui.state.party:
        if saw("private-"+member.id)!=(member.id==seat):
            fails("private DM result crossed seats")
            return
    if seat=="p1":
        if not await action({"verb":"equip","target":"elder"}):
            return
        if not await action({"verb":"custom","target":"elder","key":"show","confirm":true}):
            return
        if not await action({"verb":"give","target":"elder","to":"p2"}):
            return
    elif seat=="p2":
        if not await wait_for(func():return ui.state.bag.any(func(e):return e.id=="elder"),"portrait did not transfer"):
            return
        net.connect_to(root_url,key,"",0)
        if not await wait_for(func():return net.state and net.state.me.id==seat and net.state.bag.any(func(e):return e.id=="elder"),"missing item after reconnect"):
            return
        if not await action({"verb":"drop","target":"elder"}):
            return
    if not await wait_for(func():return ui.table.nodes.has("elder"),"dropped picture not replicated"):
        return
    if not ui.state.dialogue.any(func(e):return "画布在半空展开" in e.text and e.speaker=="dm"):
        fails("missing witnessed event")
        return
    if not await shared("ground-"+seat):
        return
    if seat=="p3":
        if not await wait_for(func():return saw("ground-p1") and saw("ground-p2") and saw("ground-p3") and saw("ground-p4"),"not all clients saw dropped picture"):
            return
        if not await action({"verb":"take","target":"elder"}):
            return
    if not await wait_for(func():return not ui.table.nodes.has("elder"),"pickup not replicated"):
        return
    if ui.state.bag.any(func(e):return e.id=="elder")!=(seat=="p3"):
        fails("incorrect final owner")
        return
    print("PEER TEST PASSED · ",seat)
    quit()
