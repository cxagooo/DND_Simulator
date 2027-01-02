extends SceneTree
## Use a temporary projection and a capture transport, never a running table.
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
    net.online=true
    root.add_child(net)
    var table=Tabletop.new()
    root.add_child(table)
    var ui=Player.new()
    var layer=CanvasLayer.new()
    root.add_child(layer)
    layer.add_child(ui)
    ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    ui.setup(table,net,[])
    var view=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("VESPER_QA")+"/transfer.json"))
    ui.update_view(view)
    await process_frame
    ui.dock.editor.text="保留原话。"
    ui.dialogs.bag("p1_g3")
    ui.dialogs.act("transfer","p1_g3")
    var panel=ui.dialogs.transfer_panel
    assert(panel.confirm_button.disabled and not panel.buttons.has("p1"))
    assert(panel.quantities=={"p1_g3":1})
    panel.buttons.azam.pressed.emit()
    assert("阿扎姆" in panel.message)
    panel.rows.p1_g3.all.pressed.emit()
    await process_frame
    assert(panel.rows.p1_g3.spin.get_line_edit().text=="5")
    assert(panel.quantities.p1_g3==5)
    panel.rows.p1_g2.all.pressed.emit()
    assert("长剑〔p1_g2〕 ×1" in panel.message)
    panel.reset_button.pressed.emit()
    assert(panel.confirm_button.disabled and not panel.target and not panel.quantities)
    panel.rows.p1_g3.spin.value=3
    panel.rows.p1_g6.spin.value=4
    panel.buttons.p2.pressed.emit()
    var next=view.duplicate(true)
    next.rev+=1
    next.me.hp-=1
    ui.update_view(next)
    assert(not panel.confirm_button.disabled and panel.quantities.size()==2)
    await process_frame
    if DisplayServer.get_name()!="headless":
        await RenderingServer.frame_post_draw
        root.get_texture().get_image().save_png(OS.get_environment("VESPER_QA")+"/transfer.png")
    assert(not net.declarations)
    panel.confirm_button.pressed.emit()
    assert(net.declarations==["【物品转移】伊莲·渡灯想把以下物品交给米欧〔p2〕，请审核。\n标枪〔p1_g3〕 ×3、口粮〔p1_g6〕 ×4"])
    assert(ui.dock.editor.text=="保留原话。" and not ui.dialogs.kind)
    ui.action("transfer","p1_g3")
    panel=ui.dialogs.transfer_panel
    panel.buttons.p2.pressed.emit()
    next=next.duplicate(true)
    next.bag[3].count=1
    next.party.remove_at(1)
    ui.update_view(next)
    assert(not panel.quantities and not panel.target and panel.confirm_button.disabled)
    panel.rows.p1_g3.all.pressed.emit()
    panel.buttons.azam.pressed.emit()
    next=next.duplicate(true)
    next.me.transfer_pending=true
    ui.update_view(next)
    assert(panel.confirm_button.disabled and net.declarations.size()==1)
    ui.dialogs.close()
    print("Godot · handoff, amount, target, reset, stale and pending selections verified")
    quit()
