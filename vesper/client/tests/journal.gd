extends SceneTree
## Exercise the same controls as the player, with an isolated transport.
const Player=preload("res://ui/player.gd")
const Tabletop=preload("res://world/tabletop.gd")

class Capture extends "res://scripts/connection.gd":
    var events=[{"n":1,"speaker":"player","name":"夏","text":"检查石墙。"},
                {"n":3,"speaker":"dm","text":"有暗门。","shared_name":"雪"}]
    var shared=[]
    var note={"version":0,"text":""}
    func send_request(path:String,body,cb:Callable):
        match path:
            "/journal":
                cb.call(true,{"events":events})
            "/roles":
                cb.call(true,{"roles":[{"name":"夏","player":"p1"},{"name":"雪","player":"p2"},{"name":"风","player":"p3"}]})
            "/journal/share":
                shared.append(body)
                cb.call(true,{"recipients":["p2"],"shared":body.ids.size()})
            "/notebook":
                if body.has("ids"):
                    assert(body.ids==[1,3])
                    note={"version":1,"text":"检查石墙。\n有暗门。"}
                elif body.has("text"):
                    assert(body.version==1)
                    note={"version":2,"text":body.text}
                cb.call(true,note.duplicate())
            _:
                assert(false,"Unexpected request "+path)

func button(parent,text):
    for b in parent.find_children("*","Button",true,false):
        if b.text==text:
            return b
    assert(false,text)

func _initialize():
    call_deferred("run")

func run():
    var net=Capture.new()
    root.add_child(net)
    var table=Tabletop.new()
    root.add_child(table)
    var ui=Player.new()
    root.add_child(ui)
    ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    ui.setup(table,net,[])
    var view=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("VESPER_QA")+"/gear.json"))
    view.dialogue=net.events
    ui.update_view(view)
    await process_frame
    var dock=ui.dock
    var d=ui.dialogs
    dock.editor.text="留给主持的草稿。"
    var picks=dock.lines.find_children("*","CheckBox",true,false)
    picks[1].button_pressed=true
    ui.show_journal()
    var full=d.body.find_children("*","CheckBox",true,false)
    assert(full[1].button_pressed)
    full[0].button_pressed=true
    assert(picks[0].button_pressed)
    button(d.body,"加入笔记").pressed.emit()
    assert(d.kind=="notebook" and dock.actions.picked.is_empty())
    var editor=d.body.find_children("*","TextEdit",true,false)[0]
    assert("有暗门" in editor.text)
    editor.text="改过的内容\n第二行"
    editor.text_changed.emit()
    button(d.body,"保存笔记").pressed.emit()
    assert(net.note.version==2)
    d.close()
    button(dock,"笔记").pressed.emit()
    assert(d.body.find_children("*","TextEdit",true,false)[0].text=="改过的内容\n第二行")
    d.close()
    picks[0].button_pressed=true
    button(dock,"共享").pressed.emit()
    var choices=d.body.find_children("*","CheckBox",true,false)
    assert(choices.size()==2)
    choices[0].button_pressed=true
    button(d.body,"共享给已选玩家").pressed.emit()
    assert(net.shared[0].to==["p2"] and net.shared[0].ids==[1])
    picks[1].button_pressed=true
    button(dock,"共享").pressed.emit()
    button(d.body,"共享给所有人").pressed.emit()
    assert(net.shared[1].to=="team" and net.shared[1].ids==[3])
    assert(dock.editor.text=="留给主持的草稿。")
    picks[0].button_pressed=true
    dock.leave_seat()
    assert(dock.actions.picked.is_empty())
    print("Godot · multi-select, notebook edit, targeted and team share verified")
    quit()
