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

func _contact(w:Harbor) -> bool:
	var nose:Transform3D = w.bodies.watch.get_node("Figure").nostril_transform()
	var tip:Vector3 = w.bodies.branch.to_global(Harbor.TWIG_TIP)
	print("Nostril offset (m) ",nose.affine_inverse()*tip)
	return tip.distance_to(nose.origin)<.006 and w.items.branch.get("socket","")=="nostril"

func _run() -> void:
	var temp := DirAccess.create_temp("harbor-twig-")
	var w := Harbor.new()
	w.tests = true
	root.add_child(w)
	w.env = temp.get_current_dir()
	var stick:RigidBody3D = w.bodies.branch
	w._gear(Vector3(-3.69,.22,-4.2))
	w._fog_at(Vector3(-4.83,0,-4.48),"hero")
	w._drop("branch",Vector3.ZERO)
	stick.position = Vector3(-5.051,.052,-5.695)
	w.bodies.hero.position = Vector3(-6,.89,-5.2)
	await _frames(10)
	var pick := {"mode":"pickup","target":"branch"}
	var move := {"mode":"nose","target":"branch","to":"watch"}
	_check(w.execute(move)!="ok","no distant manipulation")
	_check(w.execute(pick)=="ok","pickup")
	await _frames(40)
	_check(w.execute({"mode":"go","target":[-6.,0.,-3.8]})=="ok","return to guard")
	await _frames(60)
	_check(w.execute(move)=="ok","gesture")
	await _frames(50)
	_check(_contact(w),"attached during recoil")
	await _frames(60)
	_check(_contact(w) and stick==w.bodies.branch and w.items.watch.hp==34.,"same item held in place")
	w.tests = false
	w._save()
	w.tests = true
	var copy := Harbor.new()
	copy.tests = true
	root.add_child(copy)
	copy.env = w.env
	copy._restore()
	await _frames(8)
	_check(_contact(copy),"saved attachment")
	_check(copy.execute(pick)=="ok","retrieve")
	await _frames(40)
	_check(copy.items.branch.support=="hero" and copy.items.branch.socket=="hand","back in hand")
	copy.free()
	w.free()
	print("Twig failures: ",failures)
	quit(1 if failures else 0)
