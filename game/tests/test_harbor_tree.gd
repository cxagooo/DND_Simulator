extends SceneTree
const Harbor = preload("res://scripts/harbor.gd")

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var w := Harbor.new()
	w.tests = true
	root.add_child(w)
	var temp := DirAccess.create_temp("harbor-tree-")
	w.env = temp.get_current_dir()
	w.bodies.hero.position = Vector3(-1.58,.89,15.2)
	for i in 6: await physics_frame
	print(w.execute({"mode":"climb","target":"perch"}))
	for i in 85: await physics_frame
	print(w.bodies.hero.position,w.items.hero.support)
	print(w.execute({"mode":"pluck","target":"branch"}))
	for i in 10: await physics_frame
	print(w.execute({"mode":"lob","target":"branch","to":"watch"}))
	for i in 160: await physics_frame
	var hit := FileAccess.get_file_as_string(w.env.path_join("impact.json"))
	print(hit, w.bodies.branch.position)
	var ok:bool = w.items.hero.support == "perch" and w.items.branch.support == "" and '"watch"' in hit and '"helmet"' in hit
	w.free()
	quit(0 if ok else 1)
