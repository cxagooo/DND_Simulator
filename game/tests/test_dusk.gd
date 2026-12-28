extends SceneTree
## Prove a live table can apply, reject and recover turns without touching the current game.
const Table = preload("res://scripts/dusk.gd")
var failures := 0
var checks := 0

func _initialize() -> void:
	_run.call_deferred()

func _check(value:bool,label:String) -> void:
	checks+=1
	if not value:
		failures+=1
		printerr(label)

func _write(path:String,state:Dictionary) -> void:
	var f := FileAccess.open(path,FileAccess.WRITE)
	f.store_string(JSON.stringify(state))
	f.close()

func _run() -> void:
	var tmp := DirAccess.create_temp("dusk-test-")
	var path := tmp.get_current_dir().path_join("test.json")
	var t := Table.new()
	t.file = path
	root.add_child(t)
	var start := t.hero.position
	_check(t.hero.visible,"figure on table")
	var state := {"pieces":{"Ranger":{"at":[0,.05,8.5],"angles":[0,-90,0]},"Sentry":{"visible":false}},"walk":[[0,.05,8.92]]}
	_write(path,state)
	t._read_turn(false)
	_check(t.hero._walking and t.hero.position==start,"start at previous position")
	_check(not t.get_node("Sentry").visible,"change the scene")
	await create_timer(.53).timeout
	_check(not t.hero._walking and t.hero.position.is_equal_approx(Vector3(0,.05,8.5)),"arrive")
	_check(absf(t.hero.rotation_degrees.y+90.)<.01,"restore desired facing")
	_write(path,{"pieces":{"Ranger":{"at":[false]}}})
	t._read_turn(false)
	_check(t.hero.position.z==8.5 and not t.get_node("Sentry").visible,"invalid snapshot preserved")
	t.free()
	_write(path,state)
	t = Table.new()
	t.file = path
	root.add_child(t)
	_check(t.hero.position.z==8.5 and not t.get_node("Sentry").visible and not t.hero._walking,"restore after restart")
	_write(path,{})
	t._read_turn(false)
	_check(t.hero.position==start and t.get_node("Sentry").visible,"restore original scene")
	t.free()
	print("Dusk: %d checks, %d failures" % [checks,failures])
	quit(1 if failures else 0)
