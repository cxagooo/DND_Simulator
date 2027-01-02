extends SceneTree
## A read-only still from a seat projection, independent of the player's window.
const Connection=preload("res://scripts/connection.gd")
const Tabletop=preload("res://world/tabletop.gd")
const Player=preload("res://ui/player.gd")

func _initialize():
    call_deferred("render")

func render():
    var path=OS.get_environment("VESPER_FRAME")+"/"
    var frame=JSON.parse_string(FileAccess.get_file_as_string(path+"frame.json"))
    var options=frame.options
    var net=Connection.new()
    net.online=true
    root.add_child(net)
    var world=Tabletop.new()
    root.add_child(world)
    var layer=CanvasLayer.new()
    root.add_child(layer)
    var ui=Player.new()
    layer.add_child(ui)
    ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    ui.setup(world,net,[])
    ui.update_view(frame.view)
    await process_frame
    if options.has("yaw"):
        world.yaw=deg_to_rad(options.yaw)
        world.aim_yaw=world.yaw
    if options.grid:
        ui.toggle_grid()
    world.adjust()
    if options.labels:
        world.show_labels=true
        ui.rebuild_tags()
    match options.mode:
        "doorway": ui.dialogs.doorway(ui.entity(options.target))
        "board":
            if options.target:
                ui.select(options.target)
        "inspect":
            ui.dialogs.detail(ui.entity(options.target))
            if options.has("yaw"):
                world.exhibit_angle=deg_to_rad(options.yaw)
                world.adjust()
        "map": ui.show_map()
        "routes": ui.dialogs.routes()
        "sheet": ui.dialogs.sheet()
        "bag": ui.dialogs.bag(options.target)
        "equipment": ui.dialogs.equipment(options.target)
    for i in range(5):
        await process_frame
    var result=root.get_texture().get_image().save_png(path+"frame.png")
    quit(0 if result==OK else 1)
