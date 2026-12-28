extends Node3D
## The editable banks are real height columns. Terrain, loose objects, and
## their collision shapes are projections of the same saved edits.

const Batch = preload("res://scripts/stonework.gd")
const DIG_STEP := 0.85
const TREE_HEIGHT := 3.50
const CRATE_HEIGHT := 0.86
const LOG_HEIGHT := 0.54
const BOTTOM := -1.88
const GRASS := Color("#617d52")
const SOIL := Color("#6a4936")
const WOOD := Color("#95552e")
const BARK := Color("#653f2c")
const CUT := Color("#edbc71")
const IRON := Color("#495059")
const BRASS := Color("#efac55")

var plan
var _depth := {}
var _models := {}
var _trees := {}
var _solid: StaticBody3D
var _falling: Tween
var _rng := RandomNumberGenerator.new()
var _mat := StandardMaterial3D.new()


static func item_height(item: String) -> float:
	return LOG_HEIGHT if item == "log" else CRATE_HEIGHT


func build(value) -> void:
	plan = value
	_mat.vertex_color_use_as_albedo = true
	_mat.vertex_color_is_srgb = true
	_mat.roughness = 0.93
	_models.clear()
	_models["crate"] = _crate()
	_models["log"] = _logs()
	_models["stump"] = _stump()
	for i in plan.TREES.size():
		_rng.seed = int(plan.spec.seed) * 19 + i
		_models[i] = _tree(i)
	refresh()


func refresh() -> void:
	if _falling != null:
		_falling.kill()
		_falling = null
	for node in get_children():
		node.free()
	_trees.clear()
	_depth.clear()
	for entry in plan.edits.holes:
		_depth[Vector2i(entry.x, entry.z)] = int(entry.depth)
	_solid = StaticBody3D.new()
	_solid.name = "BankCollision"
	add_child(_solid)
	var terrain := Batch.new()
	for side: int in [-1, 1]:
		_bank(terrain, side)
	terrain.finish(self, "Banks")
	for stack in plan.edits.stacks:
		var key := Vector2i(stack.x, stack.z)
		var p: Vector3 = plan.cell_center(key.x, key.y)
		p.y -= DIG_STEP * int(_depth.get(key, 0))
		for item in stack.items:
			_place(item, p)
			var height := item_height(item)
			_collision(p + Vector3.UP * (height * .5), Vector3(.86, height, .86))
			p.y += height
	for i in plan.TREES.size():
		var key: Vector2i = plan.TREES[i]
		var p: Vector3 = plan.cell_center(key.x, key.y)
		if i in plan.edits.felled:
			if not _depth.has(key):
				_place("stump", p)
			continue
		_trees[i] = _place(i, p)
		_collision(p + Vector3.UP * 1.14, Vector3(.39, 2.28, .39))
		_collision(p + Vector3.UP * 2.65, Vector3(1.07, 1.70, 1.07))


func fell(index: int) -> void:
	# The caller has already changed the world. Only the visible snapshot lags.
	if not _trees.has(index) or not is_inside_tree() or _falling != null:
		refresh()
		return
	var tree: MeshInstance3D = _trees[index]
	_falling = create_tween()
	_falling.tween_property(tree, "rotation:x", -.095, .085)
	_falling.tween_property(tree, "rotation:x", 1.5, .32).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	_falling.parallel().tween_property(tree, "scale", Vector3.ONE * .33, .17).set_delay(.23)
	_falling.tween_callback(func():
		_falling = null
		refresh()
	)


func _place(id: Variant, p: Vector3) -> MeshInstance3D:
	var mesh := MeshInstance3D.new()
	mesh.mesh = _models[id]
	mesh.material_override = _mat
	mesh.position = p
	mesh.name = ("Tree%d" % id) if id is int else str(id).capitalize()
	add_child(mesh, true)
	return mesh


func _collision(p: Vector3, size: Vector3) -> void:
	var shape := BoxShape3D.new()
	shape.size = size
	var obj := CollisionShape3D.new()
	obj.shape = shape
	obj.position = p
	_solid.add_child(obj)


func _column(x: float, z: float, width: float, length: float, y: float) -> void:
	_collision(Vector3(x, (y + BOTTOM) * .5, z), Vector3(width, y - BOTTOM, length))


func _outer(batch: Batch, x: float, z: float, width: float, length: float) -> void:
	var y: float = plan.high
	_column(x, z, width, length, y)
	batch.block(Vector3(x, (y + BOTTOM - .23) * .5, z), Vector3(width, y - BOTTOM - .23, length), SOIL)
	batch.block(Vector3(x, y - .115, z), Vector3(width, .23, length), GRASS)


func _bank(batch: Batch, side: int) -> void:
	var half: float = plan.half
	_outer(batch, side * (half + 8.5), 0.0, 3.0, 22.0)
	_outer(batch, side * (half + 3.5), -6.5, 7.0, 9.0)
	_outer(batch, side * (half + 3.5), 9.0, 7.0, 4.0)
	for z in range(-2, 7):
		# Merge adjacent cells at the same depth into a single solid box.
		var start := 0
		var level := int(_depth.get(Vector2i(side, z), 0))
		for n in range(1, 8):
			var key := Vector2i(side * n, z)
			var p: Vector3 = plan.cell_center(key.x, key.y)
			p.y -= level * DIG_STEP
			_rng.seed = int(plan.spec.seed) * 128 + (key.x + 7) * 13 + z
			if level > 0:
				_pit(batch, p, key, level)
			else:
				_turf(batch, p, key)
			var after := int(_depth.get(Vector2i(side * (n + 1), z), 0))
			if level != after or n == 7:
				_column(side * (half + (start + n) * .5), z + .5, n - start, 1, p.y)
				start = n
				level = after
	# Exterior underside and the vertical river-facing return behind the masonry.
	var a := Vector3(side * half, BOTTOM, -2)
	var b := a + Vector3.BACK * 9
	var across := Vector3.RIGHT * 7 * side
	batch.face(a, b, b + across, a + across, Vector3.DOWN, SOIL)
	for n in 9:
		var key := Vector2i(side, n - 2)
		var rise := Vector3.UP * (float(plan.high) - BOTTOM - DIG_STEP * int(_depth.get(key, 0)))
		var low := a + Vector3.BACK * n
		batch.face(low, low + rise, low + rise + Vector3.BACK, low + Vector3.BACK, Vector3.LEFT * side, SOIL)


func _tile(batch: Batch, p: Vector3, col: Color) -> void:
	var x := Vector3.RIGHT * .5
	var z := Vector3.BACK * .5
	batch.face(p - x - z, p + x - z, p + x + z, p - x + z, Vector3.UP, col)


func _turf(batch: Batch, p: Vector3, key: Vector2i) -> void:
	_tile(batch, p, GRASS.lightened(_rng.randf_range(0.0, .023)))
	# Paving remains entirely within its owning cell when a neighbour is dug out.
	if key.y < 2:
		for j in [-.25, .25]:
			var z: float = p.z + j
			if absf(z) > float(plan.width) * .5 - .18 - abs(key.x) * .055:
				continue
			var split := _rng.randf_range(-.17, .17)
			for side: int in [-1, 1]:
				if _rng.randf() < abs(key.x) * .026:
					continue
				var x := p.x + (split + side * .50) * .5
				var tint := Color("#948d83").lightened(_rng.randf_range(-.10, .13))
				batch.block(Vector3(x, p.y - .012, z), Vector3(.486 - side * split, .058, .478), tint, .024)
		return
	if _rng.randf() < .56 and key not in plan.TREES:
		var rot := Basis(Vector3.UP, _rng.randf_range(-.42, .42))
		batch.block(p + Vector3(0, -.012, .04), Vector3(.55, .044, .36), Color("#888383"), .015, rot)
	else:
		for j in 3:
			var at := p + Vector3(_rng.randf_range(-.35, .35), .008, _rng.randf_range(-.35, .35))
			var angle := _rng.randf_range(0, TAU)
			var d := Vector3(cos(angle), 0, sin(angle)) * .085
			var v := d.cross(Vector3.UP) * .48
			batch.face(at - d, at + v, at + d, at - v, Vector3.UP, Color("#b9984c"))


func _pit(batch: Batch, p: Vector3, key: Vector2i, level: int) -> void:
	_tile(batch, p, Color("#79513b") if level == 1 else Color("#594035"))
	# Only the exposed part of each neighbouring column needs a cut face.
	# Outer strips already have their own vertical walls.
	for d: Vector2i in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
		var neighbour := key + d
		if neighbour.x == 0 or abs(neighbour.x) > 7 or neighbour.y < -2 or neighbour.y > 6:
			continue
		var other := int(_depth.get(neighbour, 0))
		var normal := Vector3(-d.x, 0, -d.y)
		var along := normal.cross(Vector3.UP) * .50
		for layer in range(other, level):
			var base := p - normal * .50 + Vector3.UP * ((level - layer - 1) * DIG_STEP)
			var heights := [0.0, .33, .68, DIG_STEP]
			var shades := [Color("#755341"), Color("#935d39"), GRASS if layer == 0 else Color("#684430")]
			for line in 3:
				var a := base + Vector3.UP * float(heights[line])
				var b := base + Vector3.UP * float(heights[line + 1])
				batch.face(a - along, a + along, b + along, b - along, normal, shades[line])
	for j in 5:
		var rock := p + Vector3(_rng.randf_range(-.37, .37), -.006, _rng.randf_range(-.37, .37))
		batch.block(rock, Vector3(.17, .068, .12), SOIL.lightened(_rng.randf_range(.04, .23)), .019, Basis(Vector3.UP, j))


# Reusable meshes are authored upright with their pivot on the ground.
func _bake(batch: Batch) -> ArrayMesh:
	batch.tool.index()
	return batch.tool.commit()


func _crate() -> ArrayMesh:
	var shape := Batch.new()
	var c := Vector3.UP * (CRATE_HEIGHT * .5)
	shape.block(c, Vector3.ONE * .73, BARK, .028)
	# Timber slats, reinforced frame and a diagonal brace on each side.
	for rot in [Basis.IDENTITY, Basis(Vector3.UP, PI/2), Basis(Vector3.RIGHT, PI/2)]:
		var basis: Basis = rot
		for s: int in [-1, 1]:
			var face := c + basis.z * .365 * s
			for i in 5:
				var plank := face + basis.x * ((i - 2) * .137)
				shape.block(plank, Vector3(.130, .677, .047), WOOD.lightened((i % 3) * .062), .006, basis)
			for k: int in [-1, 1]:
				var frame := c + basis.z * .38 * s + basis.x * .38 * k
				shape.block(frame, Vector3(.10, .75, .10), Color("#cb8544"), .009, basis)
			shape.block(face + basis.z * s * .039, Vector3(.89, .078, .046), Color("#e6ab62"), .006, basis * Basis(Vector3.BACK, PI * .25 * s))
	for x: int in [-1, 1]:
		for y: int in [-1, 1]:
			for z: int in [-1, 1]:
				shape.block(c + Vector3(x, y, z) * .37, Vector3.ONE * .12, IRON, .013)
				shape.block(c + Vector3(x * .37, y * .37, z * .429), Vector3(.036, .036, .012), BRASS, .003)
	return _bake(shape)


func _logs() -> ArrayMesh:
	var shape := Batch.new()
	for j in 2:
		for k in 3:
			var p := Vector3((k - 1) * .264, .138 + j * .264, 0)
			var end := Vector3.BACK * (.418 - ((j + k) % 2) * .029)
			_rod(shape, p - end, p + end, .132, .132, BARK.lightened((k + j) * .037))
			for side: int in [-1, 1]:
				var tip := p + end * side
				var out := Vector3.BACK * side
				_rod(shape, tip, tip + out * .006, .11, .11, CUT)
				_rod(shape, tip + out * .006, tip + out * .01, .061, .061, WOOD.lightened(.22))
				_rod(shape, tip + out * .01, tip + out * .013, .037, .037, CUT)
	# Two ochre bindings wrap the whole bundle.
	for z: float in [-.224, .224]:
		for side: int in [-1, 1]:
			shape.block(Vector3(0, .27 + side * .251, z), Vector3(.662, .038, .055), BRASS, .008)
			shape.block(Vector3(side * .389, .27, z), Vector3(.046, .356, .055), BRASS, .008)
			for y: int in [-1, 1]:
				shape.beam(Vector3(side * .305, .27 + y * .24, z), Vector3(side * .39, .27 + y * .155, z), .052, BRASS)
	return _bake(shape)


func _stump() -> ArrayMesh:
	var shape := Batch.new()
	_rod(shape, Vector3.DOWN * .025, Vector3.UP * .044, .27, .23, BARK)
	_rod(shape, Vector3.UP * .043, Vector3.UP * .049, .18, .18, CUT)
	_rod(shape, Vector3.UP * .049, Vector3.UP * .052, .12, .12, WOOD)
	_rod(shape, Vector3.UP * .052, Vector3.UP * .055, .087, .087, CUT)
	return _bake(shape)


func _tree(index: int) -> ArrayMesh:
	var shape := Batch.new()
	var palette := [Color("#a4ad39"), Color("#d1862c"), Color("#c5822f"), Color("#72953a")]
	var leaves: Color = palette[index]
	_rod(shape, Vector3.ZERO, Vector3.UP * 1.32, .199, .156, BARK)
	_rod(shape, Vector3.UP * 1.30, Vector3.UP * 2.72, .162, .068, BARK)
	# Mark harvestable trunks with a red-and-gold forester's band.
	_rod(shape, Vector3.UP * .68, Vector3.UP * .91, .192, .187, Color("#c03329"))
	for y: float in [.688, .90]:
		_rod(shape, Vector3.UP * y, Vector3.UP * (y + .029), .197, .193, BRASS)
	for k in 5:
		var a := k * TAU / 5.0 + .16 * index
		var d := Vector3(cos(a), 0, sin(a))
		_rod(shape, Vector3.UP * .31, d * .41 + Vector3.UP * .038, .116, .038, BARK, 5)
		var end := d * .421 + Vector3.UP * _rng.randf_range(1.95, 2.42)
		_rod(shape, Vector3.UP * 1.25, end, .109, .063, BARK, 5)
		_crown(shape, end, Vector3(.46, .56, .46), leaves.darkened(_rng.randf_range(.04, .19)))
	_crown(shape, Vector3.UP * 2.58, Vector3(.84, .714, .84), leaves)
	_crown(shape, Vector3(.054, 2.98, .05), Vector3(.59, TREE_HEIGHT - 2.98, .59), leaves.lightened(.12))
	return _bake(shape)


func _crown(shape: Batch, center: Vector3, size: Vector3, tint: Color) -> void:
	var ring := PackedVector3Array()
	var phase := _rng.randf() * PI
	for j in 8:
		var a := phase + j * PI * .25
		ring.append(Vector3(cos(a), _rng.randf_range(-.25, .25), sin(a)) * size * _rng.randf_range(.78, 1.01))
	for j in 8:
		var a := ring[j]
		var b := ring[(j + 1) % 8]
		var light := tint.lightened(_rng.randf_range(0, .09))
		_tri(shape, center + a, center + b, center + Vector3.UP * size.y, Vector3.UP, light)
		_tri(shape, center + a, center + b, center - Vector3.UP * size.y, Vector3.DOWN, tint.darkened(.19))


func _rod(shape: Batch, a: Vector3, b: Vector3, r: float, tip: float, col: Color, n := 9) -> void:
	var axis := (b - a).normalized()
	var u := axis.cross(Vector3.RIGHT).normalized()
	var v := axis.cross(u)
	var last := u
	for j in range(1, n + 1):
		var next := u * cos(j * TAU / n) + v * sin(j * TAU / n)
		shape.face(a + last * r, a + next * r, b + next * tip, b + last * tip, (last + next).normalized(), col)
		_tri(shape, b, b + next * tip, b + last * tip, axis, col)
		_tri(shape, a, a + next * r, a + last * r, -axis, col)
		last = next


func _tri(shape: Batch, a: Vector3, b: Vector3, c: Vector3, outside: Vector3, col: Color) -> void:
	var normal := (c - a).cross(b - a).normalized()
	if normal.dot(outside) < 0:
		normal = -normal
		var swap := b
		b = c
		c = swap
	shape.tool.set_normal(normal)
	shape.tool.set_color(col)
	shape.tool.add_vertex(a)
	shape.tool.add_vertex(b)
	shape.tool.add_vertex(c)
