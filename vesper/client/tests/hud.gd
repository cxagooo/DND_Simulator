extends SceneTree
## Rendering and event smoke test. Projections come from temporary tables only.
const Net=preload("res://scripts/connection.gd")
const Table=preload("res://world/tabletop.gd")
const UI=preload("res://ui/player.gd")
const Die=preload("res://ui/die.gd")
var path=OS.get_environment("VESPER_QA")+"/"
var ui
var world
var net

func _initialize():
    call_deferred("run")

func run():
    world=Table.new()
    root.add_child(world)
    net=Net.new()
    net.online=true
    net.url="http://127.0.0.1:8274"
    root.add_child(net)
    var canvas=CanvasLayer.new()
    root.add_child(canvas)
    ui=UI.new()
    canvas.add_child(ui)
    ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    ui.setup(world,net,[])
    for arg in OS.get_cmdline_user_args():
        var cuts=arg.split(":")
        var data=JSON.parse_string(FileAccess.get_file_as_string(path+cuts[0]+".json"))
        ui.dialogs.close()
        if is_instance_valid(ui.pending_roll):
            ui.pending_roll.free()
            ui.pending_roll=null
        ui.state={}
        ui.dock.drafts.clear()
        ui.update_view(data)
        await process_frame
        if cuts.size()>1:
            match cuts[1]:
                "select": ui.select(cuts[2])
                "doorway": ui.dialogs.doorway(ui.entity(cuts[2]))
                "inspect":
                    ui.dialogs.detail(ui.entity(cuts[2]))
                    if cuts.size()>3:
                        world.detail_focus()
                "pin": ui.toggle_pin()
                "roll": ui.action("roll")
                "receipt":
                    var r=data.events.back()
                    ui.dice_toast(r)
                    for die in ui.pending_roll.get_children():
                        if die is Die:
                            die.elapsed=1.
                "report": ui.action("report")
                "help": ui.show_help()
                "sheet": ui.dialogs.sheet()
                "map": ui.show_map()
                "routes": ui.dialogs.routes()
                "more": ui.dialogs.abilities()
                "bag": ui.dialogs.bag("elder")
                "give":
                    assert(data.party.size()==10)
                    assert(ui.rail.party_scroll.get_v_scroll_bar().max_value>325)
                    ui.rail.party_scroll.scroll_vertical=800
                    await process_frame
                    assert(ui.rail.party_scroll.scroll_vertical>0)
                    ui.dialogs.give(data.bag[0].id)
                "rest": ui.dialogs.rest()
                "join":
                    ui.state={}
                    ui.main_layer.hide()
                    ui.dock.leave_seat()
                    ui.dialogs.join(net.url,"","",0)
                "spell": ui.action("flame","shade")
                "attack":
                    ui.action("attack")
                    ui.choose_target("shade")
                "draft": ui.action("open","wardrobe")
                "label":
                    world.show_labels=true
                    ui.rebuild_tags()
                "path":
                    ui.toggle_grid()
                    world.preview([3,2],[[5,3],[4,3],[3,2]])
        for i in range(5):
            await process_frame
        if DisplayServer.get_name()!="headless":
            root.get_texture().get_image().save_png(path+"ui-"+arg.replace(":","-")+".png")
        print("HUD · ",arg)
    quit()
