extends Node
## The same edit path serves the mouse, hotkeys and player-approved DM proposals.
const Plan = preload("res://scripts/layout.gd")
const Changes = preload("res://scripts/changes.gd")
const Earth = preload("res://scripts/earth.gd")
const Console = preload("res://scripts/ruling_panel.gd")
const MODES := {
	"break":["断桥","点选桥段   ·   失去两端支撑的部分会一起坍塌"],
	"repair":["修桥","从缺口两端点选桥段修复"],
	"dig":["挖坑","点选岸边方格，重复点击可以加深"],
	"fill":["填坑","点击坑口，每次填回一层"],
	"chop":["伐木","点选标记的树，砍倒后可搬运木料"],
	"move":["搬运","点选要搬运的木料或箱子"],
	"collapse":["整桥坍塌","点击桥面确认摧毁全部五段，Esc 取消"]
}
const ACCENT := Color("#ffda8c")
const WARN := Color("#fc8364")
const COOL := Color("#7ffad3")
var game
var plan: Plan
var earth: Earth
var console := Console.new()
var mode := ""
var tools: PanelContainer
var overlay := Control.new()
var source := Vector2i.ZERO
var logbook: Array = []
var undo: Array = []
var pending := ""
var options := {}
var tool_toggle: Button
var last_us := 0

func setup(owner_game, hud, row: HBoxContainer) -> void:
	game = owner_game
	tool_toggle = hud._button(row,"沙盒工具   Q","tools")
	row.move_child(tool_toggle,0)
	var creative = hud._button(row,"自由行动   C","dm")
	row.move_child(creative,1)
	hud._place(row,Control.PRESET_TOP_RIGHT,Vector2(-24,24))
	hud.ui.add_child(overlay)
	hud.ui.move_child(overlay,0)
	overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	overlay.draw.connect(_draw)
	tools = hud._panel(hud.ui,hud._box(hud.BG,hud.BORDER,10,9))
	hud.ui.move_child(tools,-2)
	var strip = hud._row(tools,6)
	for i in MODES.size():
		var key: String = MODES.keys()[i]
		var btn = hud._button(strip,"%d  %s" % [i+1,MODES[key][0]],"tool_"+key)
		btn.tooltip_text = MODES[key][1]
		options[key] = btn
	hud._button(strip,"撤销   Z","undo").tooltip_text = "撤销最近一次沙盒编辑"
	hud._place(tools,Control.PRESET_TOP_RIGHT,Vector2(-24,80))
	console.setup(hud)
	console.accepted.connect(_accept)
	_show_tools(false)

func reset(p: Plan, parent: Node3D) -> void:
	plan = p
	earth = Earth.new()
	parent.add_child(earth)
	earth.build(p)
	undo.clear()
	logbook.clear()
	console.dismiss()
	_show_tools(false)
	sync_guards()

func sync_guards() -> void:
	# In the editor, evacuate the stand-in figures to surviving abutments.
	for guard in game.guards.get_children():
		if not guard.has_meta("post"):
			guard.set_meta("post",guard.position)
		var spot: Vector3 = guard.get_meta("post")
		if plan.segment_at(spot.x) in plan.edits.breaks:
			spot.x = signf(spot.x)*(plan.half-.42)
			spot.z = signf(spot.z)*.71
		guard.position = spot

func _show_tools(on: bool) -> void:
	tools.visible = on
	tool_toggle.text = "收起工具   Q" if on else "沙盒工具   Q"
	choose("")

func choose(key: String) -> void:
	mode = key
	source = Vector2i.ZERO
	pending = ""
	for k in options:
		var btn: Button = options[k]
		btn.add_theme_stylebox_override("normal",game.hud._box(ACCENT if key==k else game.hud.DIM,game.hud.BORDER,16,9))
		btn.add_theme_color_override("font_color",game.hud.INK if key==k else game.hud.CREAM)
	overlay.visible = not key.is_empty()
	game.hud.tip.text = ("左键应用工具     ·     Esc 返回行走     ·     Z 撤销     ·     滚轮缩放     ·     中键或 WASD 平移"
		if overlay.visible else game.hud.MOVE_TIP)
	if not key.is_empty():
		if not tools.visible:
			tools.show()
			tool_toggle.text = "收起工具   Q"
		if key in ["break","repair","collapse"]:
			game.cut = false
		game._message(MODES[key][1])
	elif plan:
		game._state_message()

func command(key: String) -> void:
	match key:
		"tools":
			_show_tools(not tools.visible)
			if tools.visible:
				game._message("选择工具，再点击地图   ·   Esc 返回行走")
		"dm":
			_show_tools(false)
			console.open(plan,logbook)
		"undo":
			choose("")
			_undo()
		_:
			if key.begins_with("tool_"):
				var action := key.trim_prefix("tool_")
				choose("" if mode==action else action)

func _accept(action: String, intent: String, ruling: String) -> void:
	if action=="story":
		_note(intent,ruling)
		game._message("裁定已记入团志   ·   地图未变动")
	elif action=="collapse":
		pending = intent
		change(action)
		pending = ""
	elif action in MODES:
		choose(action)
		pending = intent

func _note(intent: String, result: String) -> void:
	logbook.append({"intent":intent.left(500),"ruling":result.left(1500)})
	if logbook.size()>100:
		logbook.pop_front()

func load_notes(entries: Variant) -> void:
	if entries is Array:
		for note in entries.slice(-100):
			if note is Dictionary and note.get("intent") is String and note.get("ruling") is String:
				_note(note.intent,note.ruling)

func _apply(old: Dictionary, animate: bool, felled := -1) -> void:
	if old.breaks != plan.edits.breaks:
		game.bridge.set_breaks(animate)
		sync_guards()
	if old.holes != plan.edits.holes or old.felled != plan.edits.felled or old.stacks != plan.edits.stacks:
		if felled!=-1 and animate:
			earth.fell(felled)
		else:
			earth.refresh()
	if game.path.size():
		game.travel(game.path[-1])

func change(tool: String, cell := Vector2i.ZERO, segment := -1, from := Vector2i.ZERO) -> bool:
	var start := Time.get_ticks_usec()
	var old := plan.edits
	var candidate := old.duplicate(true)
	var error := Changes.modify(candidate,tool,cell,segment,from)
	if error!="":
		game._message(error)
		return false
	plan.edits = candidate
	plan.rebuild()
	if not plan.occupiable(game.player.position):
		plan.edits = old
		plan.rebuild()
		game._message("游侠在影响范围内   ·   请先移开角色")
		return false
	var entry := {"edits":old}
	undo.append(entry)
	if undo.size()>50:
		undo.pop_front()
	var walking: bool = not game.path.is_empty()
	_apply(old,true,Plan.TREES.find(cell) if tool=="chop" else -1)
	last_us = Time.get_ticks_usec()-start
	var where := "桥段 %d" % [segment+1] if segment>=0 else ("西岸" if cell.x<0 else "东岸")+" (%d, %d)"%[absi(cell.x),cell.y]
	if tool=="collapse":
		where = "桥身五段"
	var result: String = MODES[tool][0]+"   ·   "+where
	if tool=="break" and candidate.breaks.size()>old.breaks.size()+1:
		result += "   ·   连带坍塌 %d 段" % (candidate.breaks.size()-old.breaks.size()-1)
	if tool=="dig":
		result = "坑深 %.2f 米   ·   " % (Changes.at(candidate.holes,cell).depth*Earth.DIG_STEP)+where
	if tool=="chop":
		result = "树已砍倒，留下木料   ·   "+where
	if tool=="move":
		result = "已放置，共 %d 层   ·   " % Changes.at(candidate.stacks,cell).items.size()+where
	if pending!="":
		_note(pending,result)
		entry.note = logbook.back()
		choose("")
	if walking:
		result += "   ·   "+("已停止" if game.path.is_empty() else "已改道")
	elif tool in ["break","collapse"]:
		result += "   ·   "+("栈道仍在" if plan.intact else "栈道已断")
	if tool=="collapse" and not mode.is_empty():
		choose("")
	game._message(result)
	return true

func _undo() -> void:
	if undo.is_empty():
		game._message("没有可撤销的沙盒改动")
		return
	var old := plan.edits
	var entry: Dictionary = undo.back()
	plan.edits = entry.edits
	plan.rebuild()
	if not plan.occupiable(game.player.position):
		plan.edits = old
		plan.rebuild()
		game._message("游侠正站在要还原的位置，请先移开")
		return
	undo.pop_back()
	if entry.has("note"):
		for i in logbook.size():
			if is_same(logbook[i],entry.note):
				logbook.remove_at(i)
				break
	_apply(old,false)
	game._message("已撤销最近一次地形或物件改动")

func _plane(pos: Vector2) -> Variant:
	var camera: Camera3D = game.camera
	var origin := camera.project_ray_origin(pos)
	var ray := camera.project_ray_normal(pos)
	return Plane(Vector3.UP,plan.high).intersects_ray(origin,ray)

func _target_cell(pos: Vector2) -> Vector2i:
	var camera: Camera3D = game.camera
	var origin := camera.project_ray_origin(pos)
	var ray := camera.project_ray_normal(pos)
	var floor_hit: Variant = _plane(pos)
	if floor_hit==null:
		return Vector2i.ZERO
	var cell := plan.cell_at(floor_hit)
	var near := INF
	if mode=="chop":
		for i in Plan.TREES.size():
			if i in plan.edits.felled:
				continue
			var key: Vector2i = Plan.TREES[i]
			var p := plan.cell_center(key.x,key.y)
			var crown := AABB(p+Vector3(-.82,1.1,-.82),Vector3(1.64,2.45,1.64))
			var trunk := AABB(p+Vector3(-.25,0,-.25),Vector3(.5,1.5,.5))
			for box: AABB in [trunk,crown]:
				var hit: Variant = box.intersects_ray(origin,ray)
				if hit!=null and origin.distance_to(hit)<near:
					near = origin.distance_to(hit)
					cell = key
	if mode=="move":
		for e in plan.edits.stacks:
			var p := plan.cell_center(e.x,e.z)
			var h := 0.0
			for item in e.items:
				h += Earth.item_height(item)
			var hit: Variant = AABB(p-Vector3(.46,0,.46),Vector3(.92,h,.92)).intersects_ray(origin,ray)
			if hit!=null and origin.distance_to(hit)<near:
				near = origin.distance_to(hit)
				cell = Vector2i(e.x,e.z)
	return cell

func _target_segment(pos: Vector2) -> int:
	var hit: Variant = _plane(pos)
	return -1 if hit==null or absf(hit.z)>plan.width*.5 else plan.segment_at(hit.x)

func click(pos: Vector2) -> void:
	if mode in ["break","repair","collapse"]:
		var idx := _target_segment(pos)
		if idx<0:
			game._message("请点选两座桥台之间的桥身")
		else:
			change(mode,Vector2i.ZERO,idx)
		return
	var cell := _target_cell(pos)
	if mode=="move":
		if source==Vector2i.ZERO:
			if Changes.at(plan.edits.stacks,cell).is_empty():
				game._message("请先点选木料或木箱")
				return
			source = cell
			game._message("点选落点或其他木箱堆叠   ·   再点原处取消")
		elif cell==source:
			source = Vector2i.ZERO
			game._message("已取消选取")
		elif change(mode,cell,-1,source):
			source = Vector2i.ZERO
	else:
		change(mode,cell)

func _process(_dt: float) -> void:
	if overlay.visible:
		overlay.queue_redraw()

func _outline(c: Vector3, dx: float, dz: float, tint: Color, weight: float, fill := .0) -> void:
	var poly := PackedVector2Array()
	for v in [Vector3(-dx,0,-dz),Vector3(dx,0,-dz),Vector3(dx,0,dz),Vector3(-dx,0,dz)]:
		poly.append(game.camera.unproject_position(c+v))
	if fill>0:
		overlay.draw_colored_polygon(poly,Color(tint,fill))
	poly.append(poly[0])
	overlay.draw_polyline(poly,tint,weight,true)

func _draw() -> void:
	if not plan or mode.is_empty():
		return
	var mouse := overlay.get_local_mouse_position()
	if mode in ["break","repair","collapse"]:
		var hover := _target_segment(mouse)
		var affected: Array = [hover]
		if mode=="break" and hover>=0 and hover not in plan.edits.breaks:
			affected.append_array(plan.edits.breaks)
			affected = range(affected.min(),affected.max()+1)
		for i in 5:
			var a := plan.segment_edge(i)
			var b := plan.segment_edge(i+1)
			var tint := COOL if i in plan.edits.breaks else ACCENT
			var selected: bool = hover==i or (mode=="collapse" and hover>=0) or (i in affected and i not in plan.edits.breaks)
			if selected:
				tint = WARN if mode!="repair" else COOL
			_outline(Vector3((a+b)*.5,plan.high,0),(b-a)*.49,plan.width*.495,tint,2.4 if selected else 1.2,.35 if selected else .065)
		return
	var over := _target_cell(mouse)
	if mode!="chop":
		for x in range(-7,8):
			if x==0:
				continue
			for z in range(-2,7):
				var key := Vector2i(x,z)
				if Changes.protected(key):
					continue
				var chosen := key==over or key==source
				var active := not Changes.at(plan.edits.holes,key).is_empty() if mode=="fill" else not Changes.at(plan.edits.stacks,key).is_empty() and mode=="move"
				var tint := ACCENT if chosen else (COOL if active else Color("#80fef0bf"))
				_outline(plan.cell_center(x,z),.49,.49,tint,2. if chosen or active else .65,.3 if chosen else 0.)
	else:
		for i in Plan.TREES.size():
			if i in plan.edits.felled:
				continue
			var key: Vector2i = Plan.TREES[i]
			var p: Vector2 = game.camera.unproject_position(plan.cell_center(key.x,key.y)+Vector3.UP*3.65)
			overlay.draw_circle(p,10,Color("#182925"))
			overlay.draw_arc(p,9,0,TAU,20,ACCENT,2,true)
			overlay.draw_circle(p,5,ACCENT if key==over else COOL)
