extends SceneTree
## ./run.sh --headless -s res://tests/test_layout.gd
## Exercise real physics after each deferred collision change, without a camera or UI.

const Plan = preload("res://scripts/layout.gd")
const Bridge = preload("res://scripts/bridge.gd")
const TOL := 0.003
var cases := 0
var checks := 0
var failures := 0
var context := ""


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, description: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		if failures <= 20:
			printerr("FAIL [", context, "] ", description)


func _near(actual: Variant, expected: Vector3, description: String) -> void:
	_check(actual is Vector3 and expected.distance_to(actual) < TOL,
		"%s: expected %s, got %s" % [description, expected, actual])


func _ray(bridge: Bridge, start: Vector3, finish: Vector3) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(start, finish)
	return bridge.get_world_3d().direct_space_state.intersect_ray(query)


func _route(p: Plan, start: Vector3, finish: Vector3, reachable: bool) -> PackedVector3Array:
	var path := p.route(start, finish)
	_check(path.is_empty() != reachable, "unexpected reachability %s -> %s" % [start, finish])
	if not path.is_empty():
		_near(path[0], start, "path origin")
		_near(path[-1], finish, "path goal")
		# Both ends must belong to the same convex surface for *each* segment.
		# This catches connecting two valid points by walking across air or through stone.
		for i in range(1, path.size()):
			var supported := false
			for zone in p.zones:
				if p.contains(zone, path[i-1]) and p.contains(zone, path[i]):
					supported = true
					break
			_check(supported, "unsupported segment %s -> %s" % [path[i-1], path[i]])
	return path


func _test_routes(p: Plan) -> void:
	var upper := Vector3(0, p.high, p.LOW_Z)
	var lower := Vector3(0, 0, p.LOW_Z)
	var air := upper.lerp(lower, 0.5)
	_check(not p.occupiable(air), "midair is walkable")
	_check(p.occupiable(Vector3(p.door, p.high, 0)) == p.gate_open, "gate footprint")
	_check(p.occupiable(lower) == p.intact, "walkway footprint")
	_route(p, upper, air, false)
	_route(p, air, lower, false)
	for side in [-1, 1]:
		var path := _route(p, p.bank(side), p.bank(-side), p.gate_open or p.intact)
		if path.is_empty():
			continue
		var used_lower := false
		for point in path:
			used_lower = used_lower or absf(point.y) < TOL
		_check(used_lower == (not p.gate_open), "wrong route through gate or over planks")
	# The deck and crossing occupy the same X/Z. A change in elevation needs a bank.
	var between := _route(p, upper, lower, p.intact)
	if not between.is_empty():
		var reached_bank := false
		for point in between:
			reached_bank = reached_bank or absf(point.x) >= p.half - TOL
		_check(reached_bank, "teleported directly from deck to crossing")


func _test_picking_and_physics(p: Plan, bridge: Bridge) -> void:
	var upper := Vector3(0, p.high, p.LOW_Z)
	var lower := Vector3(0, 0, p.LOW_Z)
	var eye := Vector3.UP * 1.5
	_near(p.pick(upper + eye, Vector3.DOWN, false), upper, "nearest deck")
	var cut_hit: Variant = p.pick(upper + eye, Vector3.DOWN, true)
	if p.intact:
		_near(cut_hit, lower, "cutaway selects planks")
		_near(p.pick(lower + eye, Vector3.DOWN, false), lower, "under-bridge selection")
	else:
		_check(cut_hit == null, "cutaway selected missing planks")
	_check(p.pick(upper + eye, Vector3.UP, false) == null, "picked behind ray origin")
	var deck_hit := _ray(bridge, upper + eye, lower + eye)
	_near(deck_hit.get("position"), upper, "deck must block sight to lower eye")
	_check(not _ray(bridge, lower + eye, upper + eye).is_empty(), "reverse sight through deck")
	var board_hit := _ray(bridge, lower + eye, lower - Vector3.UP)
	_check(board_hit.is_empty() != p.intact, "walkway collision")
	_check(bridge.crossing.visible == p.intact, "walkway visibility")
	_check(bridge.grate.visible != p.gate_open, "gate visibility")
	var gate_hit := _ray(bridge, p.bank(-1) + eye, p.bank(1) + eye)
	_check(gate_hit.is_empty() == p.gate_open, "gate line of sight")
	if not gate_hit.is_empty():
		_check(absf(gate_hit.position.x - p.door) < 0.2, "blocked at wrong end of bridge")


func _test_stairs(p: Plan, bridge: Bridge) -> void:
	for side in [-1, 1]:
		for fraction in [0.25, 0.5, 0.75]:
			var pos := Vector3(side * (p.half - p.run * fraction),
				p.high * (1.0 - fraction), p.STAIR_Z)
			_check(p.occupiable(pos), "missing slope")
			_check(not p.occupiable(pos + Vector3.UP * 0.1), "floating above slope")
			var offset := Vector3(0.2 * side, 1, 0.1)
			_near(p.pick(pos + offset, -offset.normalized(), false), pos, "oblique slope pick")
			var surface := _ray(bridge, pos + Vector3.UP, pos - Vector3.UP)
			_near(surface.get("position"), pos, "ramp collision disagrees with slope")
			_route(p, p.bank(side), pos, true)


func _run() -> void:
	# A runtime error inside a coroutine should also terminate a headless CI run.
	create_timer(60.0).timeout.connect(func(): printerr("Layout test timed out"); quit(1))
	var sizes := [Vector3(24.384, 4.8768, 4.572)]
	for length in [20, 40]:
		for width in [4, 7]:
			for height in [3.5, 6]:
				sizes.append(Vector3(length, width, height))
	for size in sizes:
		for side in ["east", "west"]:
			var p := Plan.new({"span": size.x, "width": size.y, "height": size.z,
				"seed": 42, "gate_side": side, "gate_open": true, "walkway_intact": true})
			var bridge := Bridge.new()
			root.add_child(bridge)
			bridge.build(p)
			context = "%s %s" % [size, side]
			_check((p.door > 0) == (side == "east"), "gate on wrong bank")
			for state in [[true, true], [false, true], [false, false], [true, false]]:
				p.gate_open = state[0]
				p.intact = state[1]
				p.rebuild()
				bridge.set_gate(false)
				bridge.set_crossing()
				await physics_frame
				await physics_frame
				cases += 1
				context = "%s %s open=%s intact=%s" % [size, side, p.gate_open, p.intact]
				_test_routes(p)
				_test_picking_and_physics(p, bridge)
				_test_stairs(p, bridge)
			bridge.free()
	print("Layout tests: %d scenes/states, %d checks, %d failures" % [cases, checks, failures])
	quit(1 if failures > 0 or cases != 72 else 0)
