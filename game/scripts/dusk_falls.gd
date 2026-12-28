extends Node3D
## The courtyard owns the terrain east of x = -10. Water flows toward +Z.
const Scenery = preload("res://scripts/landscape.gd")
const RIVER = preload("res://scripts/river.gdshader")
const ROCK := Color("#5b6874")
const MOSS := Color("#75925c")
const FIR := Color("#20564f")
const FOAM := Color("#ccf5ef")
const WATER_Y := -0.48
const LIP := 4.54
const CENTER := -12.80
var grove: Scenery

func build() -> void:
	for child in get_children():
		child.free()
	grove = Scenery.new()
	grove.name = "WesternValley"
	add_child(grove)
	grove._rng.seed = 88173
	grove._lit = StandardMaterial3D.new()
	grove._lit.vertex_color_use_as_albedo = true
	grove._lit.vertex_color_is_srgb = true
	grove._lit.cull_mode = BaseMaterial3D.CULL_DISABLED
	grove._lit.roughness = 0.95
	_river("LowerStream", Vector3(-13.65, WATER_Y, 10), Vector2(7.3, 43))
	_river("Headwater", Vector3(CENTER, LIP, -20.8), Vector2(3.35, 20.6))
	_cliffs()
	_banks()
	_forest()
	_falls()


func _river(label: String, center: Vector3, extent: Vector2) -> void:
	var surface := MeshInstance3D.new()
	surface.name = label
	var plane := PlaneMesh.new()
	plane.size = extent
	plane.subdivide_width = 14
	plane.subdivide_depth = ceili(extent.y * 3.2)
	surface.mesh = plane
	var material := ShaderMaterial.new()
	material.shader = RIVER
	surface.material_override = material
	surface.position = center
	surface.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(surface)


func _rand(a: float, b: float) -> float:
	return grove._rand(a, b)


func _rock(at: Vector3, size: Vector3, moss := true) -> void:
	var tint := grove._tint(ROCK, _rand(0.68, 1.24))
	grove._clump(at, size, tint, 7)
	if moss:
		grove._clump(at + Vector3.UP * size.y * 0.79,
			size * Vector3(0.66, 0.26, 0.68), grove._tint(MOSS, _rand(0.75, 1.06)), 6, true)


func _cliffs() -> void:
	grove._box(Vector3(-24.3, -1.24, 0), Vector3(17.4, 2.8, 64), Color("#455e47"))
	grove._box(Vector3(-21.5, 0.6, -21.35), Vector3(23, 7.7, 21.3), Color("#404c5b"))
	# Two shoulders frame the flowing notch. The stepped rock face is mostly
	# in the shadow of the falling sheet, with smaller shelves at its edges.
	for i in 16:
		var x := -10.77 - float(i) * 1.46
		var apron := absf(x - CENTER) < 1.7
		var top := 4.24 if apron else _rand(4.9, 6.5)
		var face := -10.67 if apron else _rand(-10.1, -9.45)
		for j in 3:
			var segment := (top + 1.4) / 3.0
			var p := Vector3(x, -1.4 + segment * (j + 0.5), face - _rand(0.7, 1.03))
			grove._box(p, Vector3(1.50, segment + 0.05, 1.8), grove._tint(ROCK, _rand(0.65, 0.95)))
		if not apron:
			_rock(Vector3(x, top - 0.2, face - 0.67), Vector3(1.05, 0.76, 1.25))
			_rock(Vector3(x, 1.2, face), Vector3(1.1, 2.5, 1.36))
			if i > 2:
				grove._fir(Vector3(x, top + 0.25, face - 0.7), _rand(2.3, 5.2), FIR)
	# Forest floor at the upstream end and high ground behind the western trees.
	for i in 13:
		var z := -11.35 - i * 1.56
		_rock(Vector3(-14.91, 4.45, z), Vector3(1.4, 0.79, 1.73))
		_rock(Vector3(-10.68, 4.52, z), Vector3(0.73, 1.26, 1.74))
		if i % 2 == 1:
			grove._fir(Vector3(-15.3, 4.82, z), _rand(3.5, 5.7), FIR)
	for i in 22:
		_rock(Vector3(_rand(-31.0, -17.0), 4.53, _rand(-30.0, -14.0)),
			Vector3(3.1, _rand(1.55, 4.4), 3.2))
	grove._flush("CascadeCliffs")


func _banks() -> void:
	for i in 49:
		var z := -9.25 + i * 0.85
		var stone := Vector3(-15.85 + 0.38 * sin(z * 0.74), -0.18, z)
		var r := _rand(0.70, 1.31)
		_rock(stone, Vector3(1.32, 1.09, 1.23) * r)
		if i % 4 == 1:
			_rock(stone + Vector3(0.78, -0.16, 0.11), Vector3(0.8, 0.48, 0.8), false)
		# Nothing overlaps the east pier, including its two approaches.
		if z < 1.95 or z > 6.1:
			var p := Vector3(-10.14, -0.45, z)
			_rock(p, Vector3(_rand(0.43, 0.78), _rand(0.44, 0.8), 0.8), i % 3 != 0)
			_rock(p + Vector3(-0.42, -0.09, 0.21), Vector3(0.29, 0.28, 0.43), false)
	for z in [-6.4, -1.5, 0.1, 6.48, 9.7, 13.1]:
		var p := Vector3(-13.04 + sin(z * 0.42) * 1.27, WATER_Y, z)
		_rock(p, Vector3(0.64, 0.54, 0.74), true)
		for j in 3:
			_rock(p + grove._horiz(j * 2.5) * 0.60, Vector3(0.36, 0.25, 0.40), false)
	grove._flush("MossyBankStones")
	for i in 49:
		var z := -9.0 + i * 0.79
		if z > 1.85 and z < 6.22:
			continue
		for side in 2:
			var p := Vector3(-10.48 if side else -14.98, WATER_Y - 0.07, z)
			grove._blades(p, _rand(0.56, 1.12), Color("#81934e"))
			if i % 4 == 0:
				for j in 4:
					var base := p + grove._horiz(j * 1.75) * 0.18
					var tip := base + Vector3(_rand(-0.13, 0.13), _rand(0.76, 1.23), 0.07)
					grove._rod(base, tip, 0.021, 0.016, MOSS, 4)
					grove._rod(tip, tip + Vector3.UP * 0.18, 0.045, 0.03, Color("#c08c43"), 5)
	grove._flush("RushesAndCattails", false)


func _forest() -> void:
	for i in 4:
		for j in 14:
			var p := Vector3(-17.55 - i * 3.8 + _rand(-0.65, 0.65), 0.15,
				-8.1 + 2.95 * j + _rand(-0.93, 0.93))
			var h := _rand(3.9, 6.6) + i * 0.89
			if i == 0 and j in [2, 6, 9]:
				grove._tree(p, h * 0.87, Color("#c18039") if j == 2 else Color("#668849"))
			else:
				grove._fir(p, h, grove._tint(FIR, _rand(0.63, 1.3)))
			if i < 2:
				_rock(p - Vector3(0.7, 0.1, 0.3), Vector3(1.9, 1.0, 1.64))
	grove._flush("WesternPines")
	for j in 64:
		var p := Vector3(_rand(-18.9, -16.1), 0.15, _rand(-8.7, 22.0))
		grove._clump(p, Vector3(0.85, 0.80, 0.9), grove._tint(MOSS, _rand(0.56, 1.12)), 6, true)
		if j % 2 == 1:
			grove._fern(p + Vector3(0.58, 0.35, 0), 0.63)
			grove._flowers(p + Vector3(0.32, 0.55, 0), Color("#eca760"))
	grove._flush("WesternUndergrowth", false)


func _falls() -> void:
	# A parabolic sheet curves away from the lip. UV.y tracks time of flight.
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for j in 16:
		for i in 18:
			for corner in [Vector2.ZERO, Vector2.DOWN, Vector2.ONE, Vector2.ZERO, Vector2.ONE, Vector2.RIGHT]:
				var uv: Vector2 = (Vector2(i, j) + corner) / Vector2(18, 16)
				var t := uv.y
				var x := CENTER + (uv.x - 0.5) * (2.44 + 0.5 * t)
				var z := -11.08 + 2.56 * t + 0.064 * cos(uv.x * 32.0)
				surface.set_uv(uv)
				surface.add_vertex(Vector3(x, LIP + 0.06 - 5.30 * t * t, z))
	var sheet := MeshInstance3D.new()
	sheet.name = "FallingWater"
	sheet.mesh = surface.commit()
	sheet.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := ShaderMaterial.new()
	mat.shader = Shader.new()
	mat.shader.code = """
shader_type spatial;
render_mode unshaded, cull_disabled;
void fragment() {
	float u = UV.x * 74.0;
	float t = UV.y * 17.0 - TIME * 14.0;
	float strands = sin(u + sin(u*0.36) + sin(t)*0.42) * sin(u*1.71+t*0.29);
	float white = smoothstep(0.25,0.94,strands+0.17*sin(t*1.9+u));
	vec3 current = mix(vec3(0.02,0.21,0.24), vec3(0.13,0.52,0.54), UV.y);
	ALBEDO = mix(current,vec3(0.72,0.96,0.91),max(white,smoothstep(0.81,1.0,UV.y)));
}"""
	sheet.material_override = mat
	add_child(sheet)
	for i in 42:
		var p := Vector3(CENTER + _rand(-1.6, 1.6), WATER_Y - 0.04, _rand(-9.2, -8.05))
		var r := _rand(0.28, 0.61)
		grove._clump(p, Vector3(1.0, 0.81, 1.04) * r, grove._tint(FOAM, _rand(0.81, 1.11)))
	for i in 38:
		var p := Vector3(CENTER + _rand(-1.68, 1.68), WATER_Y + 0.012, _rand(-8.14, -6.1))
		grove._clump(p, Vector3(_rand(0.06, 0.33), 0.042, _rand(0.07, 0.18)), FOAM, 5)
	grove._flush("PlungePoolFoam", false)
	var spray := CPUParticles3D.new()
	spray.name = "WaterSpray"
	spray.position = Vector3(CENTER, WATER_Y + 0.08, -8.54)
	spray.amount = 105
	spray.lifetime = 0.88
	spray.preprocess = 1.0
	spray.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	spray.emission_box_extents = Vector3(1.51, 0.08, 0.36)
	spray.direction = Vector3(0, 1, 0.25)
	spray.spread = 44.0
	spray.initial_velocity_min = 2.6
	spray.initial_velocity_max = 4.45
	spray.scale_amount_min = 0.26
	spray.scale_amount_max = 1.0
	spray.gravity = Vector3(0, -9.8, 0)
	var drop := SphereMesh.new()
	drop.radius = 0.059
	drop.height = 0.14
	drop.radial_segments = 5
	drop.rings = 2
	var white := StandardMaterial3D.new()
	white.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	white.albedo_color = FOAM
	drop.material = white
	spray.mesh = drop
	add_child(spray)
