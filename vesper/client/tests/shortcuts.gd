extends SceneTree
## The same controls used in the live HUD, with a private capture transport.
const Player=preload("res://ui/player.gd")
const Tabletop=preload("res://world/tabletop.gd")
class Capture extends "res://scripts/connection.gd":
    var declarations=[]
    func declare(text:String):
        declarations.append(text)

var dir=OS.get_environment("VESPER_QA")+"/"

func _initialize():
    call_deferred("run")

func fixture(id):
    return JSON.parse_string(FileAccess.get_file_as_string(dir+"quick_"+id+".json"))

func run():
    var net=Capture.new()
    net.online=true
    root.add_child(net)
    var table=Tabletop.new()
    root.add_child(table)
    var layer=CanvasLayer.new()
    root.add_child(layer)
    var ui=Player.new()
    layer.add_child(ui)
    ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    ui.setup(table,net,[])
    var view=fixture("p1")
    ui.update_view(view)
    await process_frame
    assert(ui.rail.shortcuts.size()==9 and ui.rail.icons.has("q-圣疗"))
    ui.rail.icons["q-圣疗"].pressed.emit()
    ui.party_click("p2")
    assert(ui.dock.editor.text=="伊莲·渡灯触碰米欧，尝试用圣疗恢复生命。")
    ui.rail.icons.combat.pressed.emit()
    assert(ui.rail.icons.has("q-至圣斩"))
    ui.rail.icons["q-投标枪"].pressed.emit()
    var next=fixture("without_spears")
    next.rev+=1
    ui.update_view(next)
    assert(not ui.target_mode and not ui.rail.icons.has("q-投标枪"))
    ui.update_view(fixture("p2"))
    assert(ui.quick_page=="explore")
    ui.rail.icons["q-迷踪步"].pressed.emit()
    ui.choose_cell({"room":ui.state.room.id,"at":[2,4],"id":"","stack":[]})
    assert(ui.dock.editor.text.ends_with("米欧施放迷踪步，尝试传送到第 3 列第 5 行。"))
    ui.rail.icons["skill-游说"].pressed.emit()
    ui.choose_target("azam")
    assert("尝试说服阿扎姆。" in ui.dock.editor.text)
    ui.rail.icons.more.pressed.emit()
    assert(ui.dialogs.kind=="abilities")
    ui.dialogs.act("q-微妙法术")
    assert("微妙法术" in ui.dock.editor.text)
    var giff=fixture("p3")
    ui.update_view(giff)
    var battle=giff.duplicate(true)
    battle.round=1
    battle.active="p3"
    ui.update_view(battle)
    assert(ui.quick_page=="combat" and ui.rail.icons.has("q-偏斜攻击"))
    ui.rail.icons["q-力场撕咬"].pressed.emit()
    ui.choose_target("azam")
    assert("指挥钢铁卫士gpt对阿扎姆使用力场撕咬。" in ui.dock.editor.text)
    await process_frame
    if DisplayServer.get_name()!="headless":
        await RenderingServer.frame_post_draw
        root.get_texture().get_image().save_png(dir+"shortcuts.png")
    assert(net.declarations.is_empty())
    ui.update_view(giff)
    assert(ui.quick_page=="explore" and ui.rail.icons.has("q-神导术"))
    ui.rail.icons["q-鉴定术"].pressed.emit()
    ui.dialogs.bag("p3_g1")
    var use=ui.dialogs.info.find_children("*","Button",true,false).filter(func(b): return "鉴定术" in b.text)
    assert(use.size()==1)
    use[0].pressed.emit()
    assert(ui.dock.editor.text=="快乐的河马对盾牌施放鉴定术。")
    print("Godot · role pages, personal drafts, companion, changed inventory and combat switch verified")
    quit()
