extends SceneTree
const Harbor = preload("res://scripts/harbor.gd")
var failures := 0
var checks := 0
var world:Harbor
func _initialize() -> void:
	_run.call_deferred()
func _check(ok:bool,why:String) -> void:
	checks += 1
	if not ok:
		printerr("FAIL ",why)
		failures+=1

func _frames(n:int) -> void:
	for i in n:
		await physics_frame

func _run() -> void:
	var temp := DirAccess.create_temp("harbor-test-")
	world = Harbor.new()
	world.tests = true
	root.add_child(world)
	world.env = temp.get_current_dir()
	await _frames(16)
	for id in world.items:
		var p = world.items[id].support
		_check(p=="" or p in world.items,"missing support "+id)
	var a := world.bodies
	var d := world.items
	_check(world.execute({"mode":"fire","target":"missing"})!="ok","reject missing")
	var command := {"key":"test-1","mode":"cut","target":"rope","sent":Time.get_unix_time_from_system()}
	world._write("command",command)
	await _frames(8)
	_check(d.rope.gone and not a.cargo.freeze,"release")
	_check(a.cargo.position.y<1.9 and a.cargo.position.y>0.,"in flight")
	await _frames(55)
	_check(a.cargo.position.y<-.78,"in water")
	print("Contact Y ",a.cargo.position.y," acknowledgement ",FileAccess.get_file_as_string(world.env.path_join("ack.json")))
	await _frames(96)
	_check(a.cargo.position.y> -2.8 and not d.cargo.gone,"buoyancy")
	var landing:Vector3 = a.cargo.position
	await _frames(135)
	_check(a.cargo.position.z>landing.z+.5,"water drag carries floating objects downstream")
	await _frames(480)
	print("Water drift ",landing," -> ",a.cargo.position)
	_check(a.cargo.position.z>2.6 and not d.cargo.gone,"crate passes between pilings")
	_check(world.execute({"mode":"fire","target":"sail"})=="ok","cast")
	await _frames(12)
	_check(not d.sail.gone,"no damage before impact")
	await _frames(42)
	_check(d.sail.gone and not d.hull.gone,"fire damage by material")
	_check(world.execute({"mode":"ice","target":[4.,-1.,-5.]})=="ok" and "ice0" in d,"sea ice")
	_check(world.execute({"mode":"ignite","target":"crate2"})=="ok" and "crate2" in world.flames,"catch fire")
	_check(world.execute({"mode":"water","target":"crate2"})=="ok" and "crate2" not in world.flames,"douse")
	var old:Vector3 = a.crate1.position
	world.execute({"mode":"push","target":"crate1","to":[-1,1,1]})
	await _frames(30)
	_check(old.distance_to(a.crate1.position)>.4,"impulse shifted body")
	_check(world.execute({"mode":"dig","target":[-5.,0.,4.]})=="ok","dig")
	_check(world.execute({"mode":"fill","target":[-5.,0.,4.]})=="ok","fill")
	if FileAccess.file_exists("res://scripts/harbor_path.gd"):
		_check(world.execute({"mode":"go","target":[-5.,0.,1.]})=="ok","walk request")
		await _frames(145)
		_check(a.hero.position.distance_to(Vector3(-5.,.89,1.))<.6,"walked")
	world.tests = false
	world._save()
	world.tests = true
	var copy := Harbor.new()
	copy.tests = true
	root.add_child(copy)
	copy.env = temp.get_current_dir()
	copy._restore()
	_check(copy.items.rope.gone and copy.items.sail.gone and not copy.items.hull.gone,"save restore")
	copy.free()
	world.free()
	print("Harbor: %d checks, %d failures"%[checks,failures])
	quit(1 if failures else 0)
