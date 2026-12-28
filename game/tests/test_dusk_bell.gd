extends SceneTree
const Table = preload("res://scripts/dusk.gd")
func _initialize() -> void:
	run.call_deferred()
func run() -> void:
	var t := Table.new()
	t.file = ProjectSettings.globalize_path("res://../.local/unplayed-test-only").simplify_path()
	root.add_child(t)
	var action = t.fall
	var b:Node3D = action.bell
	var start := b.global_position
	assert(t.get_node("Chapel/Yoke").visible)
	action.prepare()
	for n in 229:
		action.seek(n/30.)
		assert(b.global_position.is_finite())
		if n==72:
			assert(b.global_position.is_equal_approx(start))
		if n==112:
			assert(not t.get_node("Chapel/Yoke").visible)
			assert(b.global_position.y<start.y)
	var landing := b.global_transform
	action.restore(true)
	print("Landed local ", b.position, " angles ", b.rotation_degrees, " world ", b.global_position)
	assert(b.global_position.distance_to(landing.origin)<.002)
	assert(not b.get_node("BellGlow").visible)
	assert(t.get_node("Chapel/Door").visible and t.get_node("Chapel/Steeple").visible)
	action.restore(false)
	assert(b.global_position.is_equal_approx(start))
	assert(t.get_node("Chapel/Yoke").visible and b.get_node("BellGlow").visible)
	t.free()
	print("Dusk bell checks passed")
	quit()
