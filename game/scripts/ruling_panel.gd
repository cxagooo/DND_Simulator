extends ColorRect
## Optional GM console. An interpretation is never a world mutation.
signal accepted(action: String, intent: String, ruling: String)
const LABELS := {
	"ask":"继续澄清","story":"仅记入团志","collapse":"炸断整座桥","break":"破坏一段",
	"repair":"修复一段","dig":"挖坑","fill":"填坑","chop":"伐木","move":"搬运"
}
var intent := LineEdit.new()
var draft := TextEdit.new()
var choices := OptionButton.new()
var info := Label.new()
var record := RichTextLabel.new()
var local_button: Button
var online_button: Button
var confirm: Button
var task: Thread
var request := 0
var prepared_id := -1
var prior: Array = []
var state := {}
var busy := false
var footer := ""
var suggested_story := ""

func setup(hud) -> void:
	hud.ui.add_child(self)
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	color = Color("#051012c4")
	hide()
	var sheet = hud._panel(self,hud._box(hud.BG,hud.BORDER,26,20))
	var v = hud._col(sheet,11)
	v.custom_minimum_size.x = 710
	var top = hud._row(v)
	var title = hud._label(top,"自由行动  /  DM 裁定",24,hud.CREAM)
	title.add_theme_font_override("font",hud.serif)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hud._button(top,"关闭  Esc","dismiss_dm").pressed.connect(dismiss)
	hud._label(v,"描述想法，先看裁定建议。执行前可以改动作，或只留下剧情记录。",16,hud.MUTED)
	intent.placeholder_text = "例如　我要把这个桥炸得稀巴烂"
	intent.max_length = 500
	intent.custom_minimum_size.y = 47
	intent.add_theme_stylebox_override("normal",hud._box(hud.INK,hud.BORDER))
	v.add_child(intent)
	intent.text_changed.connect(func(_s):
		request += 1
		_clear_suggestion())
	intent.text_submitted.connect(func(_s): suggest(false))
	var r = hud._row(v)
	local_button = hud._button(r,"离线识别  Enter","suggest")
	local_button.pressed.connect(suggest.bind(false))
	online_button = hud._button(r,"调用 GPT（付费）","cloud")
	online_button.pressed.connect(suggest.bind(true))
	hud._label(r,"调用时发送本次描述、场景摘要与最近 6 条团志。",14,hud.MUTED)
	hud._label(v,"裁定草案",16,hud.GOLD)
	draft.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	draft.custom_minimum_size = Vector2(690,99)
	draft.placeholder_text = "也可以直接写下你们一致同意的结果，再选择「仅记入团志」。"
	draft.add_theme_stylebox_override("normal",hud._box(hud.INK,hud.BORDER))
	draft.add_theme_stylebox_override("focus",hud._box(Color.TRANSPARENT,hud.GOLD))
	v.add_child(draft)
	var row = hud._row(v)
	for key in LABELS:
		choices.add_item(LABELS[key])
	choices.custom_minimum_size = Vector2(184,42)
	choices.item_selected.connect(func(_id): _set_caption())
	row.add_child(choices)
	confirm = hud._button(row,"接受裁定","confirm",true)
	confirm.pressed.connect(_confirm)
	hud._label(v,"",15,hud.MUTED,info)
	info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	info.custom_minimum_size = Vector2(696,44)
	hud._label(v,"本场团志",16,hud.GOLD)
	record.custom_minimum_size = Vector2(694,116)
	record.add_theme_color_override("default_color",hud.CREAM)
	record.add_theme_font_size_override("normal_font_size",16)
	record.selection_enabled = true
	v.add_child(record)
	hud._place(sheet,Control.PRESET_CENTER,Vector2.ZERO)

func open(plan, history: Array) -> void:
	request += 1
	prior = history.slice(maxi(0,history.size()-6))
	state = {"place":"雾渡桥","gate_open":plan.gate_open,"walkway_intact":plan.intact,
		"broken_segments":plan.edits.breaks.size(),"total_segments":5,"pits":plan.edits.holes.size(),
		"trees_remaining":4-plan.edits.felled.size(),"stacks":plan.edits.stacks.size()}
	record.clear()
	if history.is_empty():
		record.add_text("还没有记录。裁定会随 P 键存档保留。")
	for i in range(history.size()-1,-1,-1):
		var entry: Dictionary = history[i]
		record.add_text("%02d   %s\n%s\n\n" % [i+1,entry.intent,entry.ruling])
	record.scroll_to_line(0)
	intent.clear()
	_clear_suggestion()
	show()
	intent.grab_focus()

func dismiss() -> void:
	request += 1
	hide()

func _clear_suggestion() -> void:
	suggested_story = ""
	draft.text = ""
	choices.select(LABELS.keys().find("story"))
	_set_caption()

func _set_caption() -> void:
	var key: String = LABELS.keys()[choices.selected]
	confirm.disabled = busy or key=="ask"
	if key=="ask":
		confirm.text = "等待澄清"
		footer = "请补充说明再识别，或手动选择裁定。"
	elif key=="story":
		confirm.text = "记入团志"
		footer = "只记录剧情，地图和角色数值保持原样。"
	elif key=="collapse":
		confirm.text = "确认整桥坍塌"
		footer = "五段桥面同时坍塌，桥台和桥下栈道保留。可按 Z 撤销。"
	else:
		confirm.text = "去地图选目标"
		footer = "下一步在地图上点选目标。没有点选前不会修改场景。"
	info.text = footer

func _confirm() -> void:
	if busy or confirm.disabled:
		return
	var text := intent.text.strip_edges()
	var result := draft.text.strip_edges()
	var key: String = LABELS.keys()[choices.selected]
	if key=="story" and not suggested_story.is_empty() and result==suggested_story:
		info.text = "请把提示改写成你们认可的剧情结果，再记入团志。"
		return
	if text.is_empty() or (key=="story" and result.is_empty()):
		info.text = "请填写行动描述。仅记入团志时还需要写下裁定结果。"
		return
	dismiss()
	accepted.emit(key,text,result.left(1500))

func _lock(active: bool) -> void:
	busy = active
	local_button.disabled = active
	online_button.disabled = active
	draft.editable = not active
	choices.disabled = active
	confirm.disabled = active

func suggest(cloud: bool) -> void:
	if busy:
		return
	var text := intent.text.strip_edges()
	if text.is_empty():
		info.text = "请先描述想尝试的行动。"
		return
	if cloud and not OS.has_environment("OPENAI_API_KEY"):
		info.text = "没有配置 OPENAI_API_KEY。未发出请求，可以使用离线识别或手动裁定。"
		return
	request += 1
	prepared_id = request
	var directory := OS.get_user_data_dir()
	var script := ProjectSettings.globalize_path("res://").path_join("../generator/ruling.py").simplify_path()
	var data := JSON.stringify({"text":text,"history":prior,"state":state})
	_lock(true)
	info.text = "正在请求 GPT …" if cloud else "正在离线识别 …"
	task = Thread.new()
	if task.start(_invoke.bind(script,directory,data,cloud))!=OK:
		task = null
		_lock(false)
		_clear_suggestion()
		info.text = "无法启动解释器，可直接手动裁定。"

static func _invoke(script: String, directory: String, data: String, cloud: bool) -> Dictionary:
	var base := directory.path_join("decision-%d-%d" % [OS.get_process_id(),Time.get_ticks_usec()])
	var input_path := base+".in"
	var output_path := base+".out"
	var f := FileAccess.open(input_path,FileAccess.WRITE)
	if not f:
		return {}
	f.store_string(data)
	f.close()
	var args := PackedStringArray([script,input_path,output_path])
	if cloud:
		args.append("--cloud")
	var out: Array = []
	var status := OS.execute("python3",args,out,true)
	var result: Variant = {}
	if status==0 and FileAccess.file_exists(output_path):
		result = JSON.parse_string(FileAccess.get_file_as_string(output_path))
	DirAccess.remove_absolute(input_path)
	if FileAccess.file_exists(output_path):
		DirAccess.remove_absolute(output_path)
	return result if result is Dictionary else {}

func _process(_dt: float) -> void:
	if task==null or task.is_alive():
		return
	var res: Dictionary = task.wait_to_finish()
	task = null
	_lock(false)
	if prepared_id!=request:
		_set_caption()
		return
	if not res.get("action") in LABELS or not res.get("narration") is String:
		_clear_suggestion()
		info.text = "未取得有效建议，地图没有改变。可手动裁定。"
		return
	choices.select(LABELS.keys().find(res.action))
	draft.text = res.narration
	suggested_story = draft.text.strip_edges() if res.get("source")!="gpt" or res.action!="story" else ""
	_set_caption()
	info.text = ("GPT 建议   ·   " if res.get("source")=="gpt" else "离线   ·   ")+footer

func _exit_tree() -> void:
	if task!=null and task.is_started():
		task.wait_to_finish()
