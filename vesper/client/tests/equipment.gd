extends SceneTree
## No game server or saved table. Drive the real controls and journal with a capture transport.
const Player=preload("res://ui/player.gd")
const Tabletop=preload("res://world/tabletop.gd")

class Capture extends "res://scripts/connection.gd":
    var declarations=[]
    func declare(text:String):
        declarations.append(text)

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
    ui.update_view(view)
    await process_frame
    ui.dock.editor.text="保留这句。"
    ui.rail.icons.equipment.pressed.emit()
    var gear=ui.dialogs.gear
    assert(gear.confirm_button.disabled)
    gear.choose("p1_g2")
    gear.select_slot("off")
    gear.choose("p1_g2")
    assert(not gear.draft.has("main"))
    gear.reset()
    assert(gear.confirm_button.disabled and net.declarations.is_empty())
    gear.choose("")
    gear.select_slot("main")
    gear.choose("p1_g2")
    gear.show_group("技能")
    var next=view.duplicate(true)
    next.rev+=1
    next.me.hp-=1
    ui.update_view(next)
    assert(gear.changes().size()==2 and gear.group=="技能")
    assert(next.me.loadout=={"body":"p1_g0","off":"p1_g1"} and not next.me.equip)
    await process_frame
    gear.confirm_button.pressed.emit()
    assert(net.declarations.size()==1)
    assert("主手（main） 空 → 长剑〔p1_g2〕" in net.declarations[0])
    assert("副手（off） 提灯圣徽盾〔p1_g1〕 → 空" in net.declarations[0])
    assert(ui.dock.editor.text=="保留这句。" and not ui.dialogs.kind)
    ui.dialogs.equipment("p1_g3")
    gear=ui.dialogs.gear
    gear.choose("p1_g3")
    next=next.duplicate(true)
    next.bag.remove_at(3)
    ui.update_view(next)
    assert(gear.changes().is_empty() and net.declarations.size()==1)
    print("Godot · equipment draft, refresh, reset, single declaration and stale target verified")
    quit()
