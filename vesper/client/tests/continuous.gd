extends SceneTree
## Exercise the real click path without opening sockets or a saved game.
const Net=preload("res://scripts/connection.gd")
const Table=preload("res://world/tabletop.gd")
const UI=preload("res://ui/player.gd")

func _initialize():
    call_deferred("run")

func read(which):
    return JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("VESPER_QA")+"/"+which+".json"))

func run():
    var table=Table.new()
    root.add_child(table)
    var net=Net.new()
    root.add_child(net)
    var canvas=CanvasLayer.new()
    root.add_child(canvas)
    var ui=UI.new()
    canvas.add_child(ui)
    ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    ui.setup(table,net,[])
    ui.update_view(read("threshold"))
    await process_frame
    var board=table.board
    var section=table.stage.sections.foyer.root
    var pawn=table.nodes.p1
    var yaw=table.yaw
    assert(table.stage.sections.size()==1)
    assert(not ui.entity("panel"))
    ui.update_view(read("openhall"))
    await process_frame
    assert(table.stage.sections.size()==2)
    assert(table.stage.sections.foyer.root==section)
    assert(ui.entity("panel").room=="hall")
    assert(not ui.entity("hall_foyer"))
    ui.toggle_grid()
    for row in table.stage.sections.values():
        assert(row.house.grid.visible)
    var pos=table.stage.sections.hall.house.at([4,5])
    var pixel=table.cam.unproject_position(pos)
    var hit=table.pick(pixel)
    assert(hit.at==[4,5] and hit.room=="hall" and not hit.id,str(hit))
    ui.click(pixel)
    assert(ui.dock.editor.text.contains("红石大厅的第 5 列第 6 行"),ui.dock.editor.text)
    assert(not net.sending)
    ui.update_hover(pixel)
    ui.receive_preview({"room":"hall","at":[4,5]},{"path":[],"cost":20,"ok":true,"map_path":[[14,13],[14,12],[14,11],[14,10]]})
    assert(is_instance_valid(table.cursor))
    ui.hide_hint()
    ui.show_map()
    await process_frame
    var map_view=ui.dialogs.body.get_children().filter(func(n):return n.has_signal("square"))[0]
    assert(map_view.panels.size()==2)
    var tap=InputEventMouseButton.new()
    tap.pressed=true
    tap.button_index=MOUSE_BUTTON_LEFT
    tap.position=map_view.panels[1][0].position+Vector2(3.5,3.5)*map_view.pitch
    map_view._gui_input(tap)
    assert(ui.dock.editor.text.contains("红石大厅的第 4 列第 4 行"),ui.dock.editor.text)
    assert(not net.sending)
    ui.update_view(read("crossed"))
    assert(table.board==board and table.yaw==yaw)
    assert(table.stage.sections.size()==2 and table.nodes.p1==pawn)
    assert(table.command_tween.has("p1"))
    await create_timer(1.04).timeout
    assert(pawn.position.is_equal_approx(pos))
    ui.update_view(read("shut"))
    assert(table.board==board and not ui.entity("elder"))
    assert(table.stage.sections.size()==1)
    ui.update_view(read("corridor"))
    await process_frame
    var cell=table.stage.links[0].cells[3]
    var on_bridge=table.stage.world(cell)
    var threshold=table.stage.pick(on_bridge+Vector3.UP*20.,Vector3.DOWN,"hall")
    assert(threshold.id=="hall_kitchen")
    ui.dialogs.detail(ui.entity("halllight"))
    var exhibit=table.exhibit
    table.exhibit_angle=0.67
    var updated=read("corridor")
    var lamp=updated.here.filter(func(o):return o.id=="halllight")[0]
    lamp.visuals=[{"parts":[{"shape":"ball","at":[0,0,0],"size":[0.1,0.1,0.1],"color":"88f2ce"}],
        "period":3,"poses":[{"at":[0,1.58,0.3]},{"at":[1.1,1.73,0.3]},{"at":[-1.1,1.4,0.2]}]}]
    updated.me.notes={"誓约":"在日落前归还。"}
    ui.update_view(updated)
    await process_frame
    assert(table.focus=="halllight" and table.exhibit!=exhibit)
    assert(is_equal_approx(table.exhibit_angle,0.67) and table.exhibit_bounds.size.x>2.2)
    var animation=table.exhibit.get_children().filter(func(n):return n.has_method("swept_bounds"))[0]
    animation.sample(0)
    var start=animation.position
    animation.sample(2.999999)
    assert(start.distance_to(animation.position)<.00001)
    ui.dialogs.character_notes()
    ui.update_view(updated)
    assert(ui.dialogs.kind=="notes")
    ui.dialogs.close()
    print("Godot · live update during inspection, camera, animation seam and private character notes")
    print("Godot · same board and pawn, open → preview → click → walk → close → bent corridor")
    quit()
