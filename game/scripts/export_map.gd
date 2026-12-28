extends RefCounted
## A snapshot for 3D tools. The separate JSON is used to rebuild the interactive map.
const Plan = preload("res://scripts/layout.gd")

static func _copy_meshes(source: Node3D, target: Node3D, parent: Transform3D) -> void:
	if not source.visible or source.name=="Transient":
		return
	var pose := parent*source.transform
	if source is MeshInstance3D and source.mesh != null:
		var obj := MeshInstance3D.new()
		obj.mesh = source.mesh
		obj.material_override = source.material_override
		if obj.material_override is ShaderMaterial:
			var color := StandardMaterial3D.new()
			color.albedo_color = Color("#276e72")
			color.roughness = .32
			obj.material_override = color
		obj.name = source.name
		obj.transform = pose
		target.add_child(obj, true)
	for child in source.get_children():
		if child is Node3D:
			_copy_meshes(child,target,pose)

static func write(base: String, bridge: Node3D, scenery: Node3D, layout: Plan) -> Error:
	var err := DirAccess.make_dir_recursive_absolute(base.get_base_dir())
	if err != OK:
		return err
	var root := Node3D.new()
	root.name = "Mistford"
	_copy_meshes(bridge,root,Transform3D.IDENTITY)
	_copy_meshes(scenery,root,Transform3D.IDENTITY)
	var writer := GLTFDocument.new()
	var state := GLTFState.new()
	err = writer.append_from_scene(root,state)
	if err == OK:
		err = writer.write_to_filesystem(state,base+".glb")
	root.free()
	if err != OK:
		return err
	var file := FileAccess.open(base+".json",FileAccess.WRITE)
	if not file:
		return FileAccess.get_open_error()
	var spec := layout.snapshot()
	file.store_string(JSON.stringify(spec,"  ",true,true)+char(10))
	file.close()
	return OK
