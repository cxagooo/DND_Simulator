extends SceneTree
## Godot's own seat follows a Three.js player through the same open doorway.
const Main=preload("res://main.tscn")

func _initialize():
    call_deferred("run")

func wait_for(test,label):
    var end=Time.get_ticks_msec()+30000
    while not test.call() and Time.get_ticks_msec()<end:
        await create_timer(.043).timeout
    if not test.call():
        push_error("mixed session: "+label)
        quit(1)
        return false
    return true

func run():
    var game=Main.instantiate()
    root.add_child(game)
    var ui=game.ui
    var world=game.world
    if not await wait_for(func():return ui.state and ui.state.me.id=="p2","join"):
        return
    var board=world.board
    var scout=world.nodes.p1
    if not await wait_for(func():return world.stage.sections.has("hall"),"open door"):
        return
    if not await wait_for(func():return ui.entity("p1").get("room","")=="hall","first crossing"):
        return
    assert(world.board==board and world.nodes.p1==scout)
    assert(world.command_tween.has("p1"))
    assert(ui.state.events.any(func(e):return e.kind=="motion" and e.actor=="p1" and e.map_path))
    if not await wait_for(func():return not world.command_tween.p1.is_running(),"walk animation"):
        return
    assert(scout.position.is_equal_approx(world.stage.sections.hall.house.at([4,5])))
    ui.choose_cell({"room":"hall","at":[3,5],"id":""})
    assert(ui.dock.editor.text=="琥珀走到红石大厅的第 4 列第 6 行。")
    ui.dock.send_message()
    if not await wait_for(func():return ui.state.room.id=="hall","second crossing"):
        return
    if not await wait_for(func():return not world.stage.sections.has("foyer"),"closed by other player"):
        return
    assert(world.board==board and world.nodes.p1==scout)
    assert(not ui.entity("elder"))
    print("MIXED PASS · Godot saw the same path and followed")
    quit()
