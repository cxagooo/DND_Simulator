extends Node3D
## The node's origin is the ground under the spell's centre.
const FOG := preload("res://scripts/harbor_fog.gdshader")

func setup(radius:float) -> void:
	var field := PackedByteArray()
	var rng := RandomNumberGenerator.new()
	rng.seed = 65023
	field.resize(128 * 128)
	for i in field.size():
		field[i] = rng.randi() % 256
	var noise := Image.create_from_data(128,128,false,Image.FORMAT_R8,field)
	var mat := ShaderMaterial.new()
	mat.shader = FOG
	mat.set_shader_parameter("field",ImageTexture.create_from_image(noise))
	mat.set_shader_parameter("radius",radius)
	var box := BoxMesh.new()
	box.size = Vector3(2.*radius,3.6,2.*radius)
	var volume := MeshInstance3D.new()
	volume.position.y = 1.8
	volume.mesh = box
	volume.material_override = mat
	volume.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(volume)
	if is_inside_tree():
		mat.set_shader_parameter("spread",.05)
		var grow := func(value:float): mat.set_shader_parameter("spread",value)
		create_tween().tween_method(grow,.05,1.,.86).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
