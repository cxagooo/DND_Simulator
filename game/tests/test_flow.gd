extends SceneTree
## ./run.sh --headless -s res://tests/test_flow.gd
## Run the real main scene in a child with a fresh user:// for saves and drafts.

const Main = preload("res://scripts/main.gd")
const SCENE = preload("res://main.tscn")
var game: Main
var checks := 0
var failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		# Godot resolves user:// at startup. Keep this temporary directory alive
		# until the child has exited, then let DirAccess clean up its contents.
		var temp := DirAccess.create_temp("mistford-flow-")
		if not temp:
			printerr("Cannot create isolated test directory")
			quit(1)
			return
		var folder := temp.get_current_dir()
		for key in ["XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"]:
			OS.set_environment(key, folder)
		var output: Array = []
		var status := OS.execute(OS.get_executable_path(), [
			"--headless", "--path", ProjectSettings.globalize_path("res://"),
			"-s", "res://tests/test_flow.gd", "--", "--isolated=" + folder
		], output, true)
		var report := "".join(output)
		print(report.strip_edges())
		# Godot can print native engine errors without changing the exit status.
		quit(0 if status == 0 and "Flow tests passed" in report and "ERROR:" not in report else 1)
		return

	var sandbox := args[0].trim_prefix("--isolated=")
	var user_dir := OS.get_user_data_dir().simplify_path()
	if (not sandbox.get_file().begins_with("mistford-flow-")
		or not user_dir.begins_with(sandbox + "/")
		or not ProjectSettings.globalize_path("user://").simplify_path().begins_with(sandbox + "/")
		or FileAccess.file_exists(Main.HUD.SAVE)
		or FileAccess.file_exists("user://draft.txt") or FileAccess.file_exists("user://draft.json")):
		printerr("Refusing to write outside an empty isolated test profile")
		quit(1)
		return
	create_timer(45.0).timeout.connect(func(): printerr("Flow test timed out"); quit(1))
	game = SCENE.instantiate()
	root.add_child(game)
	# Drive the same animation loop at fixed steps to finish trips deterministically.
	game.set_process(false)
	await process_frame
	if not is_instance_valid(game.player):
		printerr("Main scene did not finish building")
		quit(1)
		return
	_test_travel()
	_test_cutaway_and_save()
	_test_generator()
	_test_map_files()
	_test_sandbox_save()
	await process_frame
	game.free()
	if failures == 0:
		print("Flow tests passed: %d checks in isolated profile" % checks)
	else:
		printerr("Flow tests: %d failures in %d checks" % [failures, checks])
	quit(1 if failures else 0)


func _check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", message, " [", game.hud.status.text, "]")


func _key(code: Key) -> void:
	var event := InputEventKey.new()
	event.keycode = code
	event.pressed = true
	root.push_input(event, true)
	event.pressed = false
	root.push_input(event, true)
	game._process(0.0)


func _walk_to(target: Vector3, expect_lower := false) -> void:
	var below := false
	var valid := true
	for i in 200:
		if game.path.is_empty():
			break
		var before := game.player.position
		game._process(0.125)
		below = below or (game.auto_cut and not game.bridge.upper.visible)
		valid = valid and game.plan.occupiable(game.player.position)
		valid = valid and before.distance_to(game.player.position) <= game.SPEED * 0.125 + 0.001
	_check(valid, "movement remained on surfaces at walking speed")
	_check(game.player.position.distance_to(target) < 0.001, "arrived at %s" % target)
	_check(below == expect_lower, "expected automatic cutaway=%s" % expect_lower)
	_check(game.path.is_empty() and game.dots.mesh == null, "arrival cleared path")


func _test_travel() -> void:
	var p := game.plan
	_check(game.player.position == p.bank(-1) and game.east, "start on west bank")
	_check(p.gate_open and p.intact, "sample has both routes")
	_key(KEY_L)
	_check("没有" in game.hud.status.text and game.plan == p, "missing save preserved world")
	_key(KEY_E)
	_check(game.hud.last.disabled, "load button disabled before first save")
	_key(KEY_G)
	_check(p.gate_open, "editor intercepts gameplay keys")
	_key(KEY_ESCAPE)
	_key(KEY_SPACE)
	_walk_to(p.bank(1))
	_check(not game.east and "西岸" in game.hud.go.text, "return destination")
	game.hud.go.pressed.emit()
	game._process(0.25)
	_key(KEY_G)
	_check(not p.gate_open and "石阶" in game.hud.status.text, "reroute while moving")
	_walk_to(p.bank(-1), true)
	_check(game.bridge.upper.visible and game.east, "exited underpass")
	_key(KEY_SPACE)
	game._process(0.25)
	game.hud.board.pressed.emit()
	_check(not p.intact and game.path.is_empty() and game.dots.mesh == null, "lost remaining route")
	_key(KEY_SPACE)
	_check(game.path.is_empty() and "无法" in game.hud.status.text, "blocked trip refused")
	_key(KEY_F)
	_key(KEY_T)
	_key(KEY_R)
	_check(game.player.position == p.bank(-1) and game.east, "reset when disconnected")
	_check(not game.cut and not game.tracking and not p.gate_open and not p.intact, "reset camera only")
	_key(KEY_B)
	_key(KEY_SPACE)
	game._process(1.0)
	_key(KEY_R)
	_check(game.player.position == p.bank(-1) and game.path.is_empty(), "reset moving detour")
	_key(KEY_G)
	var gate := Vector3(p.door, p.high, 0)
	_check(game.travel(gate), "walk into gate")
	_walk_to(gate)
	_key(KEY_G)
	_check(p.gate_open and "离开" in game.hud.status.text, "cannot crush player at gate")
	_key(KEY_R)


func _test_cutaway_and_save() -> void:
	var p := game.plan
	var floor_point := Vector3(0, 0, p.LOW_Z)
	_key(KEY_T)
	_check(game.cut and not game.bridge.upper.visible, "cutaway hides bridge")
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.pressed = true
	click.position = game.camera.unproject_position(floor_point)
	game._unhandled_input(click)
	_walk_to(floor_point, true)
	_key(KEY_B)
	_check(p.intact and "离开" in game.hud.status.text, "cannot remove occupied crossing")
	_key(KEY_T)
	_check(not game.cut and game.auto_cut and game.player.visible, "underpass auto cut")
	_key(KEY_G)
	_key(KEY_P)
	_check(FileAccess.file_exists(Main.HUD.SAVE), "save created")
	_key(KEY_R)
	_key(KEY_B)
	_key(KEY_L)
	_check(game.plan.intact and not game.plan.gate_open, "restored mechanisms")
	_check(game.player.position.distance_to(floor_point) < 0.001 and game.auto_cut, "restored underpass")
	_key(KEY_R)
	_check(not game.auto_cut and game.bridge.upper.visible, "reset from lower level")


func _test_generator() -> void:
	var hud := game.hud
	_key(KEY_E)
	_check(hud.modal.visible and not hud.last.disabled, "opened editor with saved game")
	var submit: Button
	for button in hud.modal.find_children("*", "Button", true, false):
		if "生成并进入" in button.text:
			submit = button
	_check(submit != null, "generation button")
	if not submit:
		return
	var source := "石桥长三十米，宽6米，高差4.5米。西桥头闸门关闭，木栈道完好。"
	hud.story.text = source
	hud.seed_box.get_line_edit().text = "108"
	submit.pressed.emit()
	var p := game.plan
	_check(not hud.modal.visible and p.spec.source_text == source, "applied new source")
	_check(p.half == 15 and p.width == 6 and p.high == 4.5 and p.spec.seed == 108, "editor dimensions and seed")
	_check(p.door < 0 and not p.gate_open and p.intact, "generated a west gate")
	_key(KEY_SPACE)
	_walk_to(p.bank(1), true)
	_key(KEY_E)
	hud.story.text = "石桥长一百米。"
	submit.pressed.emit()
	_check(hud.modal.visible and "超出" in hud.error.text, "rejected invalid length")
	_check(game.plan == p and game.player.position == p.bank(1), "invalid draft preserved world")
	_key(KEY_ESCAPE)
	_check(not hud.modal.visible, "close editor after error")


func _test_map_files() -> void:
	var folder := OS.get_user_data_dir()
	var base := folder.path_join("导出测试")
	var before := game.plan
	_key(KEY_G)
	_key(KEY_B)
	_key(KEY_T)
	_check(game.export_map(base) == OK, "export while viewing lower layer")
	_check(not game.bridge.upper.visible, "export restored cutaway")
	_check(FileAccess.file_exists(base + ".glb"), "GLB written")
	game._build(game.sample)
	game._drop_map(PackedStringArray([base + ".json"]))
	_check(game.plan.door == before.door and game.plan.width == before.width, "reload dimensions")
	_check(game.plan.gate_open and not game.plan.intact, "reload current states")
	_check(game.plan.spec.sources.gate_open.kind == "runtime", "distinguish initial state from changes")
	var active := game.plan
	game._drop_map(PackedStringArray([folder.path_join("draft.txt")]))
	_check(game.hud.modal.visible and "一百米" in game.hud.story.text, "TXT drop for editing")
	_check(game.plan == active, "TXT preview did not replace scene")


func _test_sandbox_save() -> void:
	# Start from a fresh map, independent of the other scenarios' edits and saves.
	game._build(game.sample)
	var box := game.sandbox
	var pit := Vector2i(-3, 1)
	var oak := Vector2i(-6, 3)
	var crate := Vector2i(-6, 1)
	_check(box.change("break", Vector2i.ZERO, 2), "break middle span")
	_check(box.change("dig", pit) and box.change("dig", pit), "excavate two layers")
	_check(box.change("chop", oak), "fell marked tree")
	_check(box.change("move", crate, -1, oak), "move harvested timber onto existing crate")
	var edits := game.plan.edits.duplicate(true)
	_check(edits.breaks == [2] and edits.felled == [0], "bridge and tree indices saved")
	_check(edits.holes == [{"x":-3, "z":1, "depth":2}], "two digs share one pit")
	_check(box.Changes.at(edits.stacks, crate).get("items") == ["crate","log"]
		and box.Changes.at(edits.stacks, oak).is_empty(), "move transferred a single log")

	# Record a private story ruling through the UI, without invoking any model.
	var note := {"intent":"秘密口令：五月的渡口", "ruling":"值守者私下记下了这个口令。"}
	_key(KEY_C)
	_check(box.console.visible, "open free-action panel")
	box.console.intent.text = note.intent
	box.console.draft.text = note.ruling
	box.console.confirm.pressed.emit()
	_check(box.logbook == [note] and game.plan.edits == edits, "story ruling changes only the journal")
	_key(KEY_P)
	var saved: Variant = game._read(Main.HUD.SAVE)
	_check(saved is Dictionary and saved.get("journal") == [note], "private journal written to save")
	game._build(game.sample)
	_check(box.logbook.is_empty() and game.plan.edits != edits, "fresh map clears edits and journal")
	_key(KEY_L)
	_check(game.plan.edits == edits and box.logbook == [note], "load restored all edits and journal")
	_check(not game.bridge.segments[2].visible and not game.plan.occupiable(game.plan.cell_center(-3,1)),
		"load rebuilt visible bridge and walkable ground")

	var base := OS.get_user_data_dir().path_join("sandbox-export")
	var result := game.export_map(base)
	_check(result == OK, "export edited map to isolated directory")
	if result == OK:
		_test_glb_surfaces(base + ".glb")
		var raw := FileAccess.get_file_as_string(base + ".json")
		var data: Variant = JSON.parse_string(raw)
		_check(data is Dictionary and not data.has("journal") and note.intent not in raw
			and note.ruling not in raw, "public JSON contains no private journal data")
		game._build(game.sample)
		game._drop_map(PackedStringArray([base + ".json"]))
		_check(game.plan.edits == edits and box.logbook.is_empty(), "reloaded public JSON restores edits only")

	# Recreate a pre-sandbox save in this test's temporary profile.
	var old := game.sample.duplicate(true)
	old.erase("edits")
	var target := game.plan.bank(1)
	var file := FileAccess.open(Main.HUD.SAVE, FileAccess.WRITE)
	_check(file != null, "create legacy save")
	if file:
		file.store_string(JSON.stringify({"map":old, "position":[target.x,target.y,target.z], "east":false}))
		file.close()
		_key(KEY_L)
		_check(game.player.position.is_equal_approx(target) and not game.east, "legacy position and destination")
		_check(game.plan.edits == box.Changes.DEFAULT and box.logbook.is_empty(),
			"legacy saves receive default terrain and no journal")


func _test_glb_surfaces(path: String) -> void:
	var reader := GLTFDocument.new()
	var state := GLTFState.new()
	var result := reader.append_from_file(path, state)
	_check(result == OK, "reopen exported GLB")
	if result != OK:
		return
	var model := reader.generate_scene(state)
	_check(model != null, "instantiate exported GLB")
	if not model:
		return
	root.add_child(model)
	# Probe exported triangles, independent of scene node names and the live physics world.
	var top := game.plan.high
	var pit := game.plan.cell_center(-3, 1)
	var stack := game.plan.cell_center(-6, 1)
	var stump := game.plan.cell_center(-6, 3)
	var checks_y := {
		Vector2(.13, .69): 0.0,
		Vector2(game.plan.segment_edge(3) + 1.0, .69): top,
		Vector2(pit.x, pit.z): top - 1.70,
		Vector2(pit.x + 1.0, pit.z): top,
		Vector2(stack.x, stack.z): top + .86 + .54,
		Vector2(stump.x, stump.z): top + .055,
	}
	for point: Vector2 in checks_y:
		var start := Vector3(point.x, top + 8.0, point.y)
		var height := -INF
		for part: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
			var local := part.to_local(start)
			var down := part.to_local(start + Vector3.DOWN) - local
			if part.get_aabb().intersects_ray(local, down) == null:
				continue
			var faces := part.mesh.get_faces()
			for i in range(0, faces.size(), 3):
				var hit: Variant = Geometry3D.ray_intersects_triangle(local, down, faces[i], faces[i+1], faces[i+2])
				if hit != null:
					height = maxf(height, part.to_global(hit).y)
		_check(absf(height - checks_y[point]) < .05, "GLB at %s expected %.2f, got %.2f" % [point, checks_y[point], height])
	model.free()
