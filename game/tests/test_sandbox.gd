extends SceneTree
## Interaction, actual physics, rerouting and approvals. Never call the network.
const Main = preload("res://scripts/main.gd")
const Changes = Main.Plan.Changes
var game: Main
var s: Main.Sandbox
var checks := 0
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _check(ok: bool, why: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ",why," [",game.hud.status.text,"]")

func _key(code: Key) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	root.push_input(event,true)
	event.pressed = false
	root.push_input(event,true)
	game._process(0.)

func _click(point: Vector3) -> void:
	var event := InputEventMouseButton.new()
	event.position = game.camera.unproject_position(point)
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = true
	root.push_input(event,true)
	event.pressed = false
	root.push_input(event,true)

func _height(point: Vector3, expected: float) -> void:
	await physics_frame
	await physics_frame
	var ray := PhysicsRayQueryParameters3D.create(point+Vector3.UP*6,point-Vector3.UP*9)
	var hit := game.get_world_3d().direct_space_state.intersect_ray(ray)
	_check(not hit.is_empty() and absf(hit.position.y-expected)<.04,
		"height at %s expected %s got %s" % [point,expected,hit.get("position")])

func _run() -> void:
	create_timer(25).timeout.connect(func(): printerr("Sandbox timeout"); quit(1))
	game = Main.new()
	root.add_child(game)
	s = game.sandbox
	game.set_process(false)
	await process_frame
	await _bridge()
	await _terrain()
	await _tools()
	await _rulings()
	_validation()
	game.free()
	await process_frame
	print("Sandbox tests: %d checks, %d failures" % [checks,failures])
	quit(1 if failures else 0)

func _bridge() -> void:
	var p := game.plan
	var middle := Vector3(0,p.high,p.LOW_Z)
	await _height(middle,p.high)
	_key(KEY_SPACE)
	game._process(.15)
	_key(KEY_Q)
	_check(s.tools.visible,"toolbar")
	_key(KEY_1)
	_check(s.mode=="break" and s.overlay.visible,"select break")
	_click(middle)
	_check(p.edits.breaks==[2] and not p.occupiable(middle),"pick center span")
	_check(not game.path.is_empty() and game.path[-1]==p.bank(1),"kept original goal")
	var goes_down := false
	for target in game.path:
		goes_down = goes_down or target.y<.1
	_check(goes_down,"rerouted under bridge")
	await _height(middle,0)
	_key(KEY_B)
	_check(game.path.is_empty() and p.route(p.bank(-1),p.bank(1)).is_empty(),"lost last crossing")
	_key(KEY_2)
	_click(middle)
	_check(p.edits.breaks.is_empty() and not p.route(p.bank(-1),p.bank(1)).is_empty(),"repair in place")
	await _height(middle,p.high)
	_key(KEY_Z)
	_check(p.edits.breaks==[2] and s.mode=="","undo repair")
	_key(KEY_Z)
	_check(p.edits.breaks.is_empty() and game.bridge.transient.get_child_count()==0,"undo break cleans effects")
	_key(KEY_B)
	game.player.position = middle
	_check(not s.change("collapse") and p.edits.breaks.is_empty(),"no collapse on player")
	game._home()
	_key(KEY_7)
	_click(middle)
	_check(s.mode=="" and p.edits.breaks.size()==5,"collapse via hotkey")
	for guard in game.guards.get_children():
		_check(p.segment_at(guard.position.x)==-1,"evacuate guards")
	for i in 5:
		_check(not game.bridge.segments[i].visible,"span gone")
	_key(KEY_Z)
	for guard in game.guards.get_children():
		_check(guard.position==guard.get_meta("post"),"guards back")
	_check(s.change("break",Vector2i.ZERO,3),"open first gap")
	game.player.position = middle
	_check(not s.change("break",Vector2i.ZERO,1) and p.edits.breaks==[3],"protect player on detached island")
	game._home()
	_check(s.change("break",Vector2i.ZERO,1) and p.edits.breaks==[1,2,3],"detached span falls too")
	_check(not s.change("repair",Vector2i.ZERO,2),"no floating repairs")
	_check(s.change("repair",Vector2i.ZERO,1),"repair from a supported edge")
	for i in 3:
		_key(KEY_Z)
	_check(p.edits.breaks.is_empty(),"undo cascade as a single action")

func _terrain() -> void:
	var p := game.plan
	var cell := Vector2i(-2,0)
	var here := p.cell_center(cell.x,cell.y)
	_key(KEY_3)
	_click(here)
	_check(p.edits.holes.size()==1 and not p.occupiable(here),"first dig")
	await _height(here,p.high-.85)
	_click(here)
	await _height(here,p.high-1.70)
	_check(not s.change("dig",cell) and s.undo.size()==2,"depth limit")
	_check(not s.change("dig",Vector2i(-4,0)),"protected spawn")
	var path := p.route(p.bank(-1),p.bank(1))
	_check(not path.is_empty(),"pit has detour")
	var valid := true
	for i in range(1,path.size()):
		for j in 32:
			valid = valid and p.occupiable(path[i-1].lerp(path[i],j/32.0))
	_check(valid,"no cutting through lip of hole")
	_key(KEY_4)
	_click(here)
	_click(here)
	_check(p.occupiable(here) and p.edits.holes.is_empty(),"fill two layers")
	await _height(here,p.high)
	game.player.position = here
	_key(KEY_Z)
	_check(p.occupiable(here) and p.edits.holes.is_empty(),"cannot undo underfoot")
	game._home()
	_key(KEY_Z)
	_check(not p.occupiable(here),"undo fill after leaving")
	_key(KEY_ESCAPE)
	for z in range(-2,7):
		if z!=0:
			_check(s.change("dig",Vector2i(-3,z)),"trench cell")
	_check(s.change("dig",Vector2i(-3,0)),"seal trench")
	_check(p.route(p.bank(-1),p.bank(1)).is_empty(),"trench cuts both routes")
	_check(s.change("fill",Vector2i(-3,-1)) and not p.route(p.bank(-1),p.bank(1)).is_empty(),"reopen crossing")

func _tools() -> void:
	game._build(game.sample)
	var p := game.plan
	var origin := Vector2i(-2,3)
	var at := p.cell_center(-2,3)
	var destination := p.cell_center(-6,1)
	_check(not s.change("dig",origin),"tree obstructs dig")
	_key(KEY_5)
	_click(at+Vector3.UP*2.5)
	_check(p.edits.felled==[1] and not s.change("chop",origin),"select by crown, no repeat")
	await create_timer(.6).timeout
	await _height(at,p.high+.54)
	_key(KEY_6)
	_click(at+Vector3.UP*.25)
	_check(s.source==origin,"picked log")
	_click(destination+Vector3.UP*.55)
	_check(s.source==Vector2i.ZERO and p.occupiable(at),"log removed")
	await _height(destination,p.high+.86+.54)
	_check(s.change("move",Vector2i(6,1),-1,Vector2i(-6,1)),"third level")
	_check(not s.change("move",Vector2i(6,1),-1,Vector2i(-6,1)),"no fourth level")
	_key(KEY_Z)
	_key(KEY_Z)
	_key(KEY_Z)
	_check(p.edits==Changes.DEFAULT and not s.mode,"undo sequence")
	await _height(at,p.high+3.5)

func _suggest(text: String) -> String:
	var dialog := s.console
	dialog.intent.text = text
	dialog.intent.text_submitted.emit(text)
	while dialog.busy:
		await process_frame
	return dialog.LABELS.keys()[dialog.choices.selected]

func _rulings() -> void:
	var p := game.plan
	var dialog := s.console
	_key(KEY_C)
	_check(dialog.visible,"open DM")
	_key(KEY_G)
	_check(p.gate_open,"dialog protects controls")
	_check(await _suggest("如果我把整座桥炸掉会怎么样？")=="ask" and dialog.confirm.disabled,"question needs clarification")
	_check(await _suggest("我要把这个桥炸的稀巴烂")=="collapse" and p.edits.breaks.is_empty(),"offline suggestion alone changes nothing")
	dialog.confirm.pressed.emit()
	_check(p.edits.breaks.size()==5 and not dialog.visible and s.logbook.size()==1,"approve collapse")
	_key(KEY_C)
	_check(await _suggest("我想用徽章换守卫的信任")=="story","unmodeled intent")
	dialog.confirm.pressed.emit()
	_check(dialog.visible and s.logbook.size()==1,"avoid recording placeholder")
	dialog.draft.text = "守卫同意让我先看登记簿。"
	dialog.confirm.pressed.emit()
	_check(s.logbook.size()==2 and p.edits.breaks.size()==5,"story only")
	_key(KEY_Z)
	_check(p.edits.breaks.is_empty() and s.logbook.size()==1 and "登记簿" in s.logbook[0].ruling,"undo only associated note")
	_key(KEY_C)
	_check(await _suggest("我要挖个坑")=="dig","recognize dig")
	dialog.confirm.pressed.emit()
	_check(s.mode=="dig" and p.edits.holes.is_empty(),"needs target")
	_click(p.cell_center(-3,1))
	_check(s.mode=="" and p.edits.holes.size()==1 and s.logbook.size()==2,"one target per approval")
	_key(KEY_C)
	dialog.intent.text = "我要摧毁整座桥"
	dialog.suggest(false)
	_key(KEY_ESCAPE)
	_key(KEY_C)
	while dialog.busy:
		await process_frame
	_check(dialog.intent.text=="" and dialog.draft.text=="" and p.edits.breaks.is_empty(),"ignore stale result")
	_key(KEY_ESCAPE)

func _validation() -> void:
	var data := game.plan.snapshot()
	_check(game._valid(data),"snapshot accepted")
	for invalid in [null,{},[],{"breaks":[1]}]:
		data.edits = invalid
		_check(not game._valid(data),"malformed edits")
	for v in [-1,5,2.1,true,"1",null,{},[]]:
		data.edits = Changes.DEFAULT.duplicate(true)
		data.edits.breaks = [v]
		_check(not game._valid(data),"invalid segment")
	data.edits = Changes.DEFAULT.duplicate(true)
	data.edits.breaks = [0,2]
	_check(not game._valid(data),"invalid floating span")
	data.edits = Changes.DEFAULT.duplicate(true)
	data.edits.holes.append({"x":6,"z":1,"depth":1})
	_check(not game._valid(data),"overlapping objects")
