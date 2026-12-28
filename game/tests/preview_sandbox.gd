extends SceneTree
## Capture a real render and time local edits separately from interpretation.
const Main = preload("res://scripts/main.gd")
var demo: Main

func _initialize() -> void:
	_run.call_deferred()

func _shot(id: String) -> void:
	for i in 3:
		await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	var file := ProjectSettings.globalize_path("res://../.local/"+id+".png").simplify_path()
	DirAccess.make_dir_recursive_absolute(file.get_base_dir())
	if img.save_png(file) != OK:
		push_error("Screenshot failed: "+file)
	print(file, " ",Engine.get_process_frames()," ",Time.get_ticks_msec(),"ms ", demo.bridge.transient.get_child_count())

func _measure(tool: String, pos := Vector2i.ZERO, span := -1) -> void:
	await process_frame
	var t := Time.get_ticks_usec()
	if not demo.sandbox.change(tool,pos,span):
		push_error("Failed edit "+tool)
		return
	await RenderingServer.frame_post_draw
	print("%s main %.2f ms, through frame_post_draw %.2f ms" % [tool,demo.sandbox.last_us/1000.,(Time.get_ticks_usec()-t)/1000.])

func _run() -> void:
	root.size = Vector2i(1440,900)
	demo = Main.new()
	root.add_child(demo)
	var s := demo.sandbox
	await _shot("sandbox")
	demo._on_action("dm")
	s.console.intent.text = "我要把这个桥炸的稀巴烂"
	var start := Time.get_ticks_usec()
	s.console.suggest(false)
	while s.console.busy:
		await process_frame
	print("Offline request to reply %.2f ms"%[(Time.get_ticks_usec()-start)/1000.])
	await _shot("sandbox_dm")
	s.console.dismiss()
	demo._on_action("tools")
	demo.camera.size = 20
	demo.elevation = .49
	demo._update_camera()
	await _shot("sandbox_tools")
	await _measure("collapse")
	await create_timer(.33).timeout
	await _shot("sandbox_collapse")
	await create_timer(1.05).timeout
	s.command("undo")
	await _measure("break",Vector2i.ZERO,2)
	await create_timer(.39).timeout
	await _shot("sandbox_break")
	await create_timer(1.0).timeout
	demo._on_action("trip")
	demo.set_process(false)
	demo.camera.size = 31
	demo.elevation = .78
	demo._update_camera()
	await _shot("sandbox_detour")
	demo._stop()
	demo.focus = demo.plan.cell_center(-3,2)-Vector3.UP*.48
	demo.camera.size = 11
	demo.heading = .32
	demo.elevation = .83
	demo._update_camera()
	await _measure("dig",Vector2i(-3,1))
	s.change("dig",Vector2i(-3,1))
	s.change("dig",Vector2i(-3,2))
	s.change("dig",Vector2i(-4,2))
	await _measure("chop",Vector2i(-2,3))
	await create_timer(.62).timeout
	s.change("move",Vector2i(-6,1),-1,Vector2i(-2,3))
	var example := FileAccess.open(ProjectSettings.globalize_path("res://../.local/断桥营地.json").simplify_path(),FileAccess.WRITE)
	example.store_string(JSON.stringify(demo.plan.snapshot(),"  ",true,true)+char(10))
	example.close()
	await _shot("sandbox_bank")
	s.choose("dig")
	await _shot("sandbox_cells")
	quit()
