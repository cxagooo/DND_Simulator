extends SceneTree
## Automated on-device rendering smoke test. Requires a real display.
const Main = preload("res://scripts/main.gd")
var demo: Main

func _initialize() -> void:
	_run.call_deferred()

func _shot(id: String) -> void:
	for i in 4:
		await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	var file := ProjectSettings.globalize_path("res://../.local/"+id+".png").simplify_path()
	DirAccess.make_dir_recursive_absolute(file.get_base_dir())
	if img.save_png(file) != OK:
		push_error("Screenshot failed: "+file)
	print(file)

func _run() -> void:
	root.size = Vector2i(1440,900)
	demo = Main.new()
	root.add_child(demo)
	await _shot("bridge")
	demo._on_action("gate")
	demo.bridge.set_gate(false)
	demo._on_action("layer")
	demo.travel(demo.plan.bank(1))
	await _shot("lower")
	demo._on_action("edit")
	await _shot("editor")
	demo._on_action("close")
	demo._home()
	demo.focus = Vector3(2,4.6,0)
	demo.camera.size = 13
	demo.elevation = .44
	demo.heading = -.83
	demo._update_camera()
	await _shot("detail")
	quit()
