extends Node3D
const ExportMap = preload("res://scripts/export_map.gd")
const Plan = preload("res://scripts/layout.gd")
const Bridge = preload("res://scripts/bridge.gd")
const Landscape = preload("res://scripts/landscape.gd")
const Figure = preload("res://scripts/figurine.gd")
const HUD = preload("res://scripts/hud.gd")
const Sandbox = preload("res://scripts/sandbox.gd")
const SAMPLE := "res://maps/mistford.json"
const SPEED := 4.6
const KEYMAP := {
	KEY_Q:"tools", KEY_C:"dm", KEY_Z:"undo",
	KEY_1:"tool_break", KEY_2:"tool_repair", KEY_3:"tool_dig", KEY_4:"tool_fill",
	KEY_5:"tool_chop", KEY_6:"tool_move", KEY_7:"tool_collapse",
	KEY_G:"gate", KEY_B:"board", KEY_T:"layer", KEY_R:"reset", KEY_SPACE:"trip",
	KEY_E:"edit", KEY_ESCAPE:"stop", KEY_F:"follow", KEY_O:"export", KEY_P:"save", KEY_L:"load"
}

var plan: Plan
var bridge: Bridge
var region: Node3D
var player: Figure
var guards: Node3D
var scenery: Landscape
var hud := HUD.new()
var sandbox := Sandbox.new()
var camera := Camera3D.new()
var focus := Vector3.ZERO
var heading := -.46
var elevation := .61
var cut := false
var tracking := false
var auto_cut := false
var east := true
var path := PackedVector3Array()
var next := 0
var dots: MeshInstance3D
var marker: MeshInstance3D
var sample: Dictionary

func _ready() -> void:
	Engine.max_fps = 60
	get_window().files_dropped.connect(_drop_map)
	_lights()
	add_child(camera)
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.far = 148.0
	camera.current = true
	add_child(hud)
	add_child(sandbox)
	sandbox.setup(self,hud,hud.actions)
	hud.action.connect(_on_action)
	hud.generate.connect(_generate)
	var input := SAMPLE
	for flag in OS.get_cmdline_user_args():
		if flag.begins_with("--map="):
			input = flag.trim_prefix("--map=")
	var raw: Variant = _read(input)
	if not _valid(raw):
		push_error("地图无效，检查版本、单位与雾渡桥模板的参数范围。")
		get_tree().quit(2)
		return
	sample = raw
	_build(sample)

func _read(file: String) -> Variant:
	if not FileAccess.file_exists(file):
		return null
	return JSON.parse_string(FileAccess.get_file_as_string(file))

func _drop_map(files: PackedStringArray) -> void:
	if sandbox.console.visible:
		sandbox.console.info.text = "请先关闭自由行动窗口，再拖入剧本或地图。"
		return
	if files.size() != 1:
		_message("请一次拖入一个 TXT 或 JSON 文件")
		return
	var file := FileAccess.open(files[0],FileAccess.READ)
	if file == null or file.get_length() > 1024*1024:
		_message("请使用 1 MB 以内的场景文件")
		return
	var text := file.get_as_text()
	match files[0].get_extension().to_lower():
		"txt":
			hud.open_editor(plan.spec)
			hud.story.text = text
		"json":
			var data: Variant = JSON.parse_string(text)
			if _valid(data):
				_build(data)
			else:
				hud.modal.hide()
				_message("不是有效的雾渡桥地图，已保留原现场")
		_:
			_message("支持拖入 TXT 剧本或 JSON 地图")

func _valid(d: Variant) -> bool:
	if not d is Dictionary or d.get("version") != 1 or d.get("unit") != "m":
		return false
	if d.has("edits") and Plan.Changes.parse(d.edits).is_empty():
		return false
	if typeof(d.get("source_text")) != TYPE_STRING or d.get("gate_side") not in ["east","west"]:
		return false
	for field in ["gate_open","walkway_intact"]:
		if typeof(d.get(field)) != TYPE_BOOL:
			return false
	for field in ["span","height","width","seed"]:
		if typeof(d.get(field)) not in [TYPE_INT,TYPE_FLOAT] or not is_finite(d[field]):
			return false
	return (20 <= d.span and d.span <= 40 and 4 <= d.width and d.width <= 7
		and 3.5 <= d.height and d.height <= 6 and 0 <= d.seed and d.seed <= 2147483647)

func _lights() -> void:
	var world := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#183039")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#d1e7ff")
	env.ambient_light_energy = .40
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_DEPTH
	env.fog_depth_begin = 66.
	env.fog_depth_end = 110.
	env.fog_depth_curve = 1.5
	env.fog_density = .92
	env.fog_light_color = Color("#73969a")
	env.fog_light_energy = .72
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_white = 3.5
	world.environment = env
	add_child(world)
	var sun := DirectionalLight3D.new()
	add_child(sun)
	sun.rotation_degrees = Vector3(-40,132,0)
	sun.light_color = Color("#ffe1b5")
	sun.light_energy = 1.5
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_split_1 = .65
	sun.directional_shadow_max_distance = 105
	sun.shadow_bias = .065
	sun.shadow_normal_bias = 1.7

func _build(data: Dictionary) -> void:
	_stop()
	if region:
		region.free()
	region = Node3D.new()
	add_child(region)
	plan = Plan.new(data)
	bridge = Bridge.new()
	region.add_child(bridge)
	bridge.build(plan)
	scenery = Landscape.new()
	region.add_child(scenery)
	scenery.build(data)
	guards = Node3D.new()
	bridge.upper.add_child(guards)
	for kind in ["shield","torch"]:
		var unit := Figure.new()
		guards.add_child(unit)
		unit.build(kind)
		var s := plan.facing
		unit.position = Vector3(s*(plan.half*.45 if kind=="torch" else -plan.half*.16),plan.high+.01,(-1 if kind=="torch" else 1)*(plan.width*.5-.99))
		unit.rotation.y = s*1.74
	player = Figure.new()
	region.add_child(player)
	player.build("ranger")
	marker = MeshInstance3D.new()
	var ring := TorusMesh.new()
	ring.inner_radius = .72
	ring.outer_radius = .80
	ring.rings = 32
	ring.ring_segments = 6
	marker.mesh = ring
	marker.material_override = _glow(Color("#ffd173"))
	region.add_child(marker)
	dots = MeshInstance3D.new()
	dots.material_override = _glow(Color("#ffe0a0"))
	region.add_child(dots)
	sandbox.reset(plan,bridge)
	_home()
	hud.modal.hide()
	var defaults: Array[String] = []
	var sources: Dictionary = data.sources if data.get("sources") is Dictionary else {}
	for field in sources:
		if sources[field] is Dictionary and sources[field].get("kind") == "default":
			defaults.append({"span":"长","width":"宽","height":"高差","gate_side":"方位","gate_open":"闸门","walkway_intact":"栈道"}.get(field,field))
	if defaults.size()>0:
		_message("采用默认值   " + "、".join(defaults))

func _glow(color: Color) -> StandardMaterial3D:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = color
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = .65
	return mat

func _home() -> void:
	_stop()
	east = true
	player.position = plan.bank(-1)
	player.rotation.y = -PI/2
	cut = false
	auto_cut = false
	tracking = false
	heading = -.35
	elevation = .64
	focus = Vector3(0,plan.high*.75,.0)
	camera.size = (plan.half*2+21)/1.6
	_update_camera()
	_state_message()

func _state_message() -> void:
	var crossing := plan.route(plan.bank(-1),plan.bank(1))
	if crossing.is_empty():
		_message("两岸已隔断   ·   请检查桥面、栈道和路障")
	elif not plan.edits.breaks.is_empty():
		_message("桥面已断   ·   可经石阶绕行桥下")
	elif not plan.gate_open:
		_message("闸门已落   ·   可经石阶绕行桥下")
	else:
		for point in crossing:
			if point.y < plan.high-.1:
				_message("桥头受阻   ·   可经石阶绕行桥下")
				return
		_message("桥面通行   ·   选择落脚点或前往对岸")

func _message(text: String) -> void:
	hud.status.text = text
	hud.update_state(plan,cut,east,tracking)

func _update_camera() -> void:
	focus.x = clampf(focus.x,-plan.half-7,plan.half+7)
	focus.z = clampf(focus.z,-9,10)
	var v := Vector3(sin(heading)*cos(elevation),sin(elevation),cos(heading)*cos(elevation))
	camera.position = focus+v*65
	camera.look_at(focus)

func _stop() -> void:
	if is_instance_valid(player):
		player.set_walking(false)
	if is_instance_valid(dots):
		dots.mesh = null
	path.clear()
	next = 0

func travel(target: Vector3) -> bool:
	_stop()
	path = plan.route(player.position,target)
	if path.is_empty():
		_message("无法抵达   ·   请检查闸门、断桥、路障和栈道")
		return false
	next = 1
	var dist := 0.0
	var lower := false
	for i in range(1,path.size()):
		dist += path[i].distance_to(path[i-1])
		lower = lower or path[i].y < plan.high-.1
	_message(("沿石阶与栈道" if lower else "沿上层通路")+"   ·   约 %d 英尺" % roundi(dist/.3048))
	player.set_walking(true)
	_draw_path()
	return true

func _draw_path() -> void:
	var mesh := ImmediateMesh.new()
	mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in range(1,path.size()):
		var a := path[i-1]
		var b := path[i]
		var n := maxi(1,ceili(a.distance_to(b)/.54))
		for j in range(1,n+1):
			var center := a.lerp(b,float(j)/n)+Vector3.UP*.165
			var r := .22 if (i==path.size()-1 and j==n) else .066
			for k in 8:
				mesh.surface_add_vertex(center)
				mesh.surface_add_vertex(center+Vector3.RIGHT.rotated(Vector3.UP,-k*TAU/8)*r)
				mesh.surface_add_vertex(center+Vector3.RIGHT.rotated(Vector3.UP,-(k+1)*TAU/8)*r)
	mesh.surface_end()
	dots.mesh = mesh

func _toggle(door: bool) -> void:
	if door:
		plan.gate_open = not plan.gate_open
	else:
		plan.intact = not plan.intact
	plan.rebuild()
	if not plan.occupiable(player.position):
		if door:
			plan.gate_open = not plan.gate_open
		else:
			plan.intact = not plan.intact
		plan.rebuild()
		_message("角色正站在机关上   ·   请先离开")
		return
	if door:
		bridge.set_gate()
	else:
		bridge.set_crossing()
	if path.size():
		travel(path[-1])
	else:
		_state_message()

func _on_action(id: String) -> void:
	if id in ["tools","dm","undo"] or id.begins_with("tool_"):
		sandbox.command(id)
		return
	if id in ["edit","reset","trip","layer","stop"] and not sandbox.mode.is_empty():
		sandbox.choose("")
	match id:
		"gate": _toggle(true)
		"board": _toggle(false)
		"trip":
			cut = false
			travel(plan.bank(1 if east else -1))
		"stop":
			_stop()
			_message("已停止行走")
		"layer":
			cut = not cut
			_message("剖视下层   ·   可点选桥下栈道" if cut else "全景视角")
		"follow":
			tracking = not tracking
			if tracking:
				camera.size = 14
			_message("镜头跟随游侠" if tracking else "镜头自由移动")
		"reset": _home()
		"edit": hud.open_editor(plan.spec)
		"close": hud.modal.hide()
		"sample": hud.open_editor(sample)
		"seed": hud.seed_box.value = randi_range(1,2147483646)
		"export":
			var stamp := Time.get_datetime_string_from_system().replace(":","").replace("-","")
			var dest := ProjectSettings.globalize_path("res://").path_join("../exports/雾渡桥-"+stamp).simplify_path()
			if FileAccess.file_exists(dest+".glb") or FileAccess.file_exists(dest+".json"):
				dest += "-" + str(Time.get_ticks_msec())
			var result := export_map(dest)
			_message("已导出 GLB 和 JSON 到项目 exports 文件夹" if result==OK else "导出失败   ·   "+error_string(result))
		"save": _save()
		"load": _restore()

func export_map(base: String) -> Error:
	# A cutaway is only a viewing aid. Export the entire bridge at rest.
	var shown := bridge.upper.visible
	bridge.upper.visible = true
	bridge.set_gate(false)
	sandbox.earth.refresh()
	var result := ExportMap.write(base,bridge,scenery,plan)
	bridge.upper.visible = shown
	return result

func _save() -> void:
	var file := FileAccess.open(HUD.SAVE,FileAccess.WRITE)
	if not file:
		_message("无法写入存档")
		return
	var data: Dictionary = plan.snapshot()
	var p := player.position
	file.store_string(JSON.stringify({"map":data,"position":[p.x,p.y,p.z],"east":east,"journal":sandbox.logbook},"  ",true,true))
	file.close()
	_message("现场已保存   ·   按 L 读取")

func _restore() -> void:
	var d: Variant = _read(HUD.SAVE)
	if not d is Dictionary or not _valid(d.get("map")) or not d.get("position") is Array or d.position.size()!=3:
		_message("没有可用存档")
		hud.error.text = "没有可用存档"
		return
	for v in d.position:
		if typeof(v) not in [TYPE_INT,TYPE_FLOAT] or not is_finite(v):
			_message("存档位置无效")
			return
	var point := Vector3(d.position[0],d.position[1],d.position[2])
	_build(d.map)
	sandbox.load_notes(d.get("journal",[]))
	if plan.occupiable(point):
		player.position = point
		east = d.get("east",true) == true
	_message("已恢复上次保存的现场")

func _generate(text: String, seed_value: int) -> void:
	var file := FileAccess.open("user://draft.txt",FileAccess.WRITE)
	if not file:
		hud.error.text = "无法写入草稿"
		return
	file.store_string(text)
	file.close()
	var output: Array = []
	var compiler := ProjectSettings.globalize_path("res://").path_join("../generator/generate.py").simplify_path()
	var result := OS.execute("python3",PackedStringArray([compiler,OS.get_user_data_dir().path_join("draft.txt"),"--seed",str(seed_value),"-o",OS.get_user_data_dir().path_join("draft.json")]),output,true)
	if result != 0:
		var detail := "".join(output).strip_edges().get_slice("error: ",1)
		hud.error.text = detail if detail else "无法运行解析器，请检查 Python 3 和 generator/generate.py。"
		return
	var d: Variant = _read("user://draft.json")
	if not _valid(d):
		hud.error.text = "生成失败，请检查场景参数。"
		return
	_build(d)

func _process(delta: float) -> void:
	if not plan:
		return
	if not hud.modal.visible and not sandbox.console.visible:
		var step := Vector2(float(Input.is_key_pressed(KEY_D))-float(Input.is_key_pressed(KEY_A)),
			float(Input.is_key_pressed(KEY_W))-float(Input.is_key_pressed(KEY_S)))
		if step.length_squared() > 0:
			_pan(step*delta*camera.size*.51)
		var remaining := SPEED*delta
		while next < path.size() and remaining>0:
			var goal := path[next]
			var diff := goal - player.position
			if diff.length()>.0001:
				player.rotation.y = atan2(-diff.x,-diff.z)
			player.position = player.position.move_toward(goal,remaining)
			remaining -= diff.length()
			if player.position.distance_to(goal)<.0001:
				player.position = goal
				next += 1
		if not path.is_empty() and next == path.size():
			_stop()
			east = player.position.x <= 0
			_message("已到达   ·   选择下一个落脚点")
		if tracking:
			focus = focus.lerp(player.position+Vector3.UP*.4,1-exp(-delta*6.))
			_update_camera()
	var pos := player.position
	auto_cut = (pos.y < plan.high-.2 and absf(pos.z)<plan.width/2+1.4
		and sandbox.mode not in ["break","collapse","repair"])
	bridge.upper.visible = not cut and not auto_cut
	player.visible = not (cut and absf(pos.x)<plan.half and pos.y >= plan.high-.01 and absf(pos.z)<plan.width/2)
	marker.visible = player.visible
	marker.position = pos+Vector3.UP*(.17 if pos.y>0 and pos.y<plan.high else .065)

func _pan(amount: Vector2) -> void:
	tracking = false
	var right := camera.global_basis.x
	focus += right*amount.x + Vector3.UP.cross(right)*amount.y
	_update_camera()
	hud.update_state(plan,cut,east,tracking)

func _input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode==KEY_ESCAPE and (hud.modal.visible or sandbox.console.visible):
		if sandbox.console.visible:
			sandbox.console.dismiss()
		else:
			hud.modal.hide()
		get_viewport().set_input_as_handled()

func _unhandled_input(event: InputEvent) -> void:
	if hud.modal.visible or sandbox.console.visible or not plan:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		if KEYMAP.has(event.keycode):
			_on_action(KEYMAP[event.keycode])
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_LEFT:
			if not sandbox.mode.is_empty():
				sandbox.click(event.position)
				return
			var pos: Variant = plan.pick(camera.project_ray_origin(event.position),camera.project_ray_normal(event.position),cut or auto_cut)
			if pos!=null:
				travel(pos)
			else:
				_message("请选择路面、石阶或木栈道")
		elif event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
			camera.size = clampf(camera.size*(.88 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.135),5,48)
	elif event is InputEventMouseMotion:
		if event.button_mask & MOUSE_BUTTON_MASK_RIGHT:
			heading -= event.relative.x*.007
			elevation = clampf(elevation+event.relative.y*.006,.22,1.48)
			_update_camera()
		elif event.button_mask & MOUSE_BUTTON_MASK_MIDDLE:
			_pan(Vector2(-event.relative.x,event.relative.y)*camera.size/get_viewport().get_visible_rect().size.y)
