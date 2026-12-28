extends SceneTree
## Export an inspectable sample and verify Godot can import it again.
const Main = preload("res://scripts/main.gd")
func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var demo := Main.new()
	root.add_child(demo)
	await process_frame
	var base := ProjectSettings.globalize_path("res://../exports/雾渡桥").simplify_path()
	var err := demo.export_map(base)
	if err != OK:
		printerr(error_string(err))
		quit(1)
		return
	var reader := GLTFDocument.new()
	var data := GLTFState.new()
	err = reader.append_from_file(base+".glb",data)
	if err != OK:
		printerr(error_string(err))
		quit(1)
		return
	var scene := reader.generate_scene(data)
	var meshes := scene.find_children("*","MeshInstance3D",true,false)
	var triangles := 0
	for m in meshes:
		triangles += m.mesh.get_faces().size()/3
	var spec: Variant = demo._read(base+".json")
	var valid: bool = demo._valid(spec) and spec.span == demo.plan.spec.span and spec.seed == demo.plan.spec.seed
	print("GLB round trip: %d meshes, %d faces. Map schema: %s" % [meshes.size(),triangles,valid])
	scene.free()
	quit(0 if triangles>10000 and valid else 1)
