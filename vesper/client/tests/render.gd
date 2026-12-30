extends SceneTree
const Table=preload("res://world/tabletop.gd")
var demo
var path
var args
func _initialize():
    call_deferred("run")

func run():
    args=OS.get_cmdline_user_args()
    path=OS.get_environment("VESPER_QA")+"/"
    demo=Table.new()
    root.add_child(demo)
    demo.tray_width=0.
    for s in args:
        var spec=s.split(":")
        var data=JSON.parse_string(FileAccess.get_file_as_string(path+spec[0]+".json"))
        demo.update_view(data)
        if spec.size()>1:
            var row=demo.records.get(spec[1])
            demo.detail(row)
            if spec.size()>2:
                demo.detail_focus()
        elif demo.focus:
            demo.close_detail()
            demo.adjust()
        for i in range(5):
            await process_frame
        if DisplayServer.get_name()!="headless":
            var image=root.get_texture().get_image()
            var file=path+s.replace(":","-")+".png"
            image.save_png(file)
            print("frame ",file," · ",image.get_size()," · ",Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
        else:
            print(s," · ",demo.nodes.size()," rendered")
    quit()
