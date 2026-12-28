extends SceneTree

const Harbor = preload("res://scripts/harbor.gd")
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _check(ok:bool,label:String) -> void:
	if not ok:
		printerr("FAIL ",label)
		failures += 1

func _frames(n:int) -> void:
	for i in n:
		await physics_frame

func _run() -> void:
	var temp := DirAccess.create_temp("harbor-mist-")
	var w := Harbor.new()
	w.tests = true
	root.add_child(w)
	w.env = temp.get_current_dir()
	w.bodies.hero.position = Vector3(-1.49,3.375,13.81)
	w.items.hero.support = "perch"
	await _frames(4)
	_check(w.execute({"mode":"descend"})=="ok","descend")
	await _frames(90)
	print("Ashore ",w.bodies.hero.position)
	_check(w.items.hero.support=="" and is_equal_approx(w.bodies.hero.position.y,.89),"ground")
	_check(w.execute({"mode":"fog","target":"watch"})=="ok","cast fog")
	var remove := {"mode":"ungear","target":"watch"}
	_check(w.execute(remove)!="ok","no remote interaction")
	_check(w.execute({"mode":"go","target":[-6.,0.,-3.8]})=="ok","path from tree")
	await _frames(320)
	print("Approach ",w.bodies.hero.position)
	_check(w.mover=="" and w._obscured(w.bodies.hero.position),"arrived in cloud")
	w._clear_fog()
	_check(w.execute(remove)!="ok","no cover")
	w.execute({"mode":"fog","target":"watch"})
	_check(w.execute(remove)=="ok","unfasten")
	await _frames(105)
	var state := w._inventory()
	_check(state.watch.outfit=="underwear" and state.has("watch_gear"),"guard and gear")
	_check(w.execute(remove)!="ok","no duplicate")
	w.tests = false
	w._save()
	w.tests = true
	var restored := Harbor.new()
	restored.tests = true
	root.add_child(restored)
	restored.env = w.env
	restored._restore()
	var after := restored._inventory()
	_check(after.watch.obscured and after.watch.outfit=="underwear" and after.has("watch_gear"),"reload")
	restored.fog_remaining = .01
	await _frames(3)
	_check(not restored._inventory().watch.obscured,"fog expires")
	restored.free()
	w.free()
	print("Fog interaction failures: ",failures)
	quit(1 if failures else 0)
