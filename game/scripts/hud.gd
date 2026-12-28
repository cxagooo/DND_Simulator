extends CanvasLayer
signal action(command: String)
signal generate(description: String, seed_value: int)
const CREAM := Color("#ffecc7")
const GOLD := Color("#e5b76b")
const BG := Color("#121e20f5")
const BORDER := Color("#8a7147")
const MUTED := Color("#b7c8c1")
const DIM := Color("#1f3132")
const INK := Color("#151d20")
const SAVE := "user://mistford-save.json"
const MOVE_TIP := "左键行走     ·     右键旋转     ·     滚轮缩放     ·     中键或 WASD 平移     ·     F 跟随     ·     Esc 停止"
var ui := Control.new()
var font := SystemFont.new()
var serif := SystemFont.new()
var title := Label.new()
var info := Label.new()
var status := Label.new()
var gate: Button
var board: Button
var go: Button
var layers: Button
var modal := ColorRect.new()
var story := TextEdit.new()
var seed_box := SpinBox.new()
var error := Label.new()
var last: Button
var meta := Label.new()
var tip := Label.new()
var actions: HBoxContainer

func _box(c: Color, line: Color, px := 12, py := 8) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = c
	style.border_color = line
	style.set_border_width_all(1)
	style.set_corner_radius_all(5)
	style.content_margin_left = px
	style.content_margin_right = px
	style.content_margin_top = py
	style.content_margin_bottom = py
	return style

func _button(node: Node, text: String, key: String, primary := false) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size.y = 42
	var bg := GOLD if primary else DIM
	b.add_theme_color_override("font_color",INK if primary else CREAM)
	b.add_theme_color_override("font_hover_color",INK if primary else Color.WHITE)
	b.add_theme_color_override("font_pressed_color",CREAM)
	b.add_theme_stylebox_override("normal",_box(bg,BORDER,16,9))
	b.add_theme_stylebox_override("hover",_box(bg.lightened(.17),GOLD,16,9))
	b.add_theme_stylebox_override("pressed",_box(INK,GOLD,16,9))
	b.add_theme_stylebox_override("disabled",_box(INK,DIM,16,9))
	b.add_theme_font_size_override("font_size",17)
	node.add_child(b)
	b.pressed.connect(func(): action.emit(key))
	return b

func _label(node: Node, t: String, size: int, color: Color, l := Label.new()) -> Label:
	l.text = t
	l.add_theme_color_override("font_color",color)
	l.add_theme_font_size_override("font_size",size)
	node.add_child(l)
	return l

func _panel(node: Node, style: StyleBoxFlat) -> PanelContainer:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel",style)
	node.add_child(p)
	return p

func _row(node: Node, separation := 10) -> HBoxContainer:
	var r := HBoxContainer.new()
	r.add_theme_constant_override("separation",separation)
	node.add_child(r)
	return r

func _col(node: Node, separation := 6) -> VBoxContainer:
	var c := VBoxContainer.new()
	c.add_theme_constant_override("separation",separation)
	node.add_child(c)
	return c

func _place(n: Control, preset: int, offset: Vector2) -> void:
	n.set_anchors_and_offsets_preset(preset,Control.PRESET_MODE_MINSIZE)
	n.position += offset

func _ready() -> void:
	font.font_names = PackedStringArray(["Source Han Sans CN","Noto Sans CJK SC","Microsoft YaHei","PingFang SC"])
	serif.font_names = PackedStringArray(["Source Han Serif CN","Noto Serif CJK SC","Songti SC","SimSun"])
	var theme := Theme.new()
	theme.default_font = font
	theme.default_font_size = 17
	ui.theme = theme
	ui.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(ui)
	ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var p := _panel(ui,_box(BG,BORDER,19,10))
	var group := _row(p,16)
	var compass := Control.new()
	compass.custom_minimum_size = Vector2(46,60)
	compass.draw.connect(func():
		var o := compass.size*.5
		compass.draw_arc(o,20,0,TAU,48,BORDER,1.3,true)
		compass.draw_arc(o,14,0,TAU,48,BORDER,.9,true)
		for i in 4:
			var v := Vector2.UP.rotated(PI*i/2.0)
			var n := v.orthogonal()
			compass.draw_colored_polygon(PackedVector2Array([o+n*4,o+v*23,o-n*4,o+v*3]),GOLD)
		compass.draw_circle(o,2.5,CREAM))
	group.add_child(compass)
	var details := _col(group,1)
	_label(details,"雾渡桥",27,CREAM,title)
	title.add_theme_font_override("font",serif)
	_label(details,"",14,MUTED,info)
	_place(p,Control.PRESET_TOP_LEFT,Vector2(24,22))
	actions = _row(ui)
	_button(actions,"导出 3D   O","export")
	_button(actions,"保存现场   P","save")
	_button(actions,"剧本生成   E","edit",true)
	_place(actions,Control.PRESET_TOP_RIGHT,Vector2(-24,24))
	var bottom := _col(ui,8)
	var tray := _panel(bottom,_box(BG,BORDER,15,9))
	var stack := _col(tray,9)
	var header := _row(stack,12)
	_label(header,"◆",15,GOLD)
	_label(header,"",17,CREAM,status)
	status.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_label(header,"",15,MUTED,meta)
	var tools := _row(stack)
	go = _button(tools,"前往东岸   Space","trip",true)
	gate = _button(tools,"落下闸门   G","gate")
	board = _button(tools,"拆除栈道   B","board")
	layers = _button(tools,"查看下层   T","layer")
	_button(tools,"复位   R","reset")
	for b in tools.get_children():
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_label(bottom,MOVE_TIP,15,CREAM,tip)
	tip.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	tip.add_theme_constant_override("outline_size",5)
	tip.add_theme_color_override("font_outline_color",Color("#0e171ae5"))
	_place(bottom,Control.PRESET_CENTER_BOTTOM,Vector2(0,-13))
	_init_editor()

func _init_editor() -> void:
	ui.add_child(modal)
	modal.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	modal.color = Color("#051012ba")
	modal.hide()
	var sheet := _panel(modal,_box(BG,BORDER,28,23))
	var v := _col(sheet,15)
	v.custom_minimum_size.x = 635
	var top := _row(v)
	var h := _label(top,"雾渡桥  /  剧本生成",25,CREAM)
	h.add_theme_font_override("font",serif)
	h.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_button(top,"关闭   Esc","close")
	_label(v,"离线石桥模板   ·   修改文字后重新生成，未识别的字段沿用模板默认值。",16,MUTED)
	story.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	story.custom_minimum_size = Vector2(620,206)
	story.add_theme_stylebox_override("normal",_box(INK,BORDER,13,10))
	story.add_theme_stylebox_override("focus",_box(Color.TRANSPARENT,GOLD,13,10))
	story.add_theme_color_override("font_color",CREAM)
	story.add_theme_font_size_override("font_size",19)
	v.add_child(story)
	_label(v,"桥长 20–40 米    ·    宽 4–7 米    ·    高差 3.5–6 米    ·    可写英尺",16,MUTED)
	_label(v,"东或西桥头    ·    闸门开关    ·    木栈道完好或断裂",16,MUTED)
	var switches := _row(v)
	_label(switches,"景观种子",17,GOLD)
	seed_box.max_value = 2147483647
	seed_box.custom_minimum_size.x = 151
	switches.add_child(seed_box)
	_button(switches,"换一组","seed")
	_button(switches,"初始示例","sample")
	last = _button(switches,"读取存档","load")
	_label(v,"",16,Color("#ffad84"),error)
	error.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	error.custom_minimum_size = Vector2(622,52)
	var btn := _button(v,"生成并进入地图","generate",true)
	btn.pressed.connect(func():
		seed_box.apply()
		generate.emit(story.text,int(seed_box.value)))
	_place(sheet,Control.PRESET_CENTER,Vector2.ZERO)

func open_editor(d: Dictionary) -> void:
	story.text = d.source_text
	seed_box.value = d.seed
	last.disabled = not FileAccess.file_exists(SAVE)
	error.text = ""
	modal.show()
	story.grab_focus()

func update_state(plan, cut: bool, east: bool, following: bool) -> void:
	info.text = "长 %s  ·  宽 %s  ·  高差 %s 英尺" % [str(snappedf(plan.half*2/.3048,.1)),str(snappedf(plan.width/.3048,.1)),str(snappedf(plan.high/.3048,.1))]
	gate.text = "落下闸门   G" if plan.gate_open else "升起闸门   G"
	board.text = "拆除栈道   B" if plan.intact else "修复栈道   B"
	go.text = "前往东岸   Space" if east else "前往西岸   Space"
	layers.text = "显示全景   T" if cut else "查看下层   T"
	meta.text = ("跟随  ·  " if following else "")+("东闸" if plan.facing>0 else "西闸")+("已开" if plan.gate_open else "已关")+("    栈道完好" if plan.intact else "    栈道已断")
	if not plan.edits.breaks.is_empty():
		meta.text += "    缺口 %d/5" % plan.edits.breaks.size()
