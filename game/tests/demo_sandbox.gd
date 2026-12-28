extends SceneTree
## Reproducible, silent 30 fps in-engine capture. No user save or GPT requests.
## ./run.sh --write-movie "$PWD/.local/sandbox.avi" --fixed-fps 30 -s res://tests/demo_sandbox.gd
const Main = preload("res://scripts/main.gd")
var game: Main

func _initialize() -> void:
	_run.call_deferred()

func _frames(count: int) -> void:
	for i in count:
		await process_frame

func _camera(size: float, tilt: float, angle: float, target: Vector3) -> void:
	game.camera.size = size
	game.elevation = tilt
	game.heading = angle
	game.focus = target
	game._update_camera()

func _select(cell: Vector2i, height := .0) -> void:
	var point := game.plan.cell_center(cell.x,cell.y)+Vector3.UP*height
	game.sandbox.click(game.camera.unproject_position(point))

func _run() -> void:
	root.size = Vector2i(1280,800)
	game = Main.new()
	root.add_child(game)
	var panel := game.sandbox.console
	var target := Vector3(0,game.plan.high*.66,.0)
	_camera(27,.63,-.35,target)
	await _frames(27)
	game._on_action("dm")
	panel.intent.text = "我要把这个桥炸得稀巴烂！"
	panel.suggest(false)
	while panel.busy:
		await process_frame
	if panel.LABELS.keys()[panel.choices.selected]!="collapse":
		printerr("Expected collapse")
		quit(1)
		return
	await _frames(63)
	_camera(22.5,.47,-.35,target)
	panel.confirm.pressed.emit()
	await _frames(54)
	for i in 30:
		var t := smoothstep(0,29,i)
		_camera(22.5+8*t,.47+.26*t,-.35,target)
		await process_frame
	game._on_action("trip")
	await _frames(125)
	game._on_action("reset")
	var timber := Vector2i(-2,3)
	var crates := Vector2i(-6,1)
	var wall := Vector2i(-5,1)
	var site := game.plan.cell_center(-3,2)-Vector3.UP*.44
	_camera(12,.81,.33,site)
	game._on_action("tool_dig")
	await _frames(25)
	for cell in [Vector2i(-3,1),Vector2i(-3,1),Vector2i(-3,2),Vector2i(-4,2)]:
		_select(cell)
		await _frames(14)
	game._on_action("tool_chop")
	await _frames(22)
	_select(timber,2.)
	await _frames(34)
	game._on_action("tool_move")
	_select(crates,.6)
	await _frames(17)
	_select(wall)
	await _frames(16)
	_select(timber,.32)
	await _frames(18)
	_select(wall,.45)
	await _frames(16)
	game.sandbox.choose("")
	game._message("西岸   ·   沟渠与木料路障")
	await _frames(42)
	if game.plan.edits.holes.size()!=3 or game.sandbox.Changes.at(game.plan.edits.stacks,wall).get("items")!=["crate","log"]:
		printerr("Demo placement failed")
		quit(1)
		return
	quit()
