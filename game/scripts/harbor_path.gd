extends RefCounted
## Plan against the current harbour snapshot. No physics-server queries or edits.
const STEP := .20
const PAD := .40
const CENTER := .89
const REGION := Rect2i(-75, -55, 131, 156)


static func _rect(lo: Vector2, hi: Vector2) -> Rect2i:
	var a := Vector2i((lo / STEP - Vector2.ONE * .0001).ceil())
	var b := Vector2i((hi / STEP + Vector2.ONE * .0001).floor())
	return Rect2i(a, b - a + Vector2i.ONE).intersection(REGION)


static func _mark(grid: AStarGrid2D, box: Rect2i, solid: bool) -> void:
	if box.has_area():
		grid.fill_solid_region(box, solid)


static func _floor(w, grid: AStarGrid2D) -> Dictionary:
	# Start with water, then add the active paving, surviving pier sections,
	# sloped gangway and ship deck. Do not bridge a missing segment.
	_mark(grid, REGION, true)
	# The paved entrance continues south through the grass by the climbing tree.
	_mark(grid, _rect(Vector2(-15 + PAD, -11 + PAD), Vector2(-1 - PAD, 20 - PAD)), false)
	var surfaces := {}
	for id: String in ["pier1","pier2","pier3","pier4","pier5","gangway","hull"]:
		if id not in w.items or w.items[id].gone:
			continue
		var body: RigidBody3D = w.bodies[id]
		var half: Vector3 = w.items[id].size * .5
		var p := body.position
		var up := body.basis.y
		if up.y < .93 or absf(body.basis.x.z) > .025 or absf(p.y + half.y) > .35:
			continue
		var left := p.x - half.x
		var right := p.x + half.x
		var back := p.z - half.z + PAD
		var front := p.z + half.z - PAD
		if id == "hull":
			# Taper the walkable strip to stay inside the curved bow and rail.
			for z in range(ceili(back / STEP), floori(front / STEP) + 1):
				var along := z * STEP - p.z
				var beam := 2.30 * (1. - .25 * pow(maxf(-along/5.25,0.),3)
					- .96 * pow(maxf(along/5.60,0.),2.74))
				# Along the straight port deck the figure can pass sideways
				# between the crate and the railing (0.65 m of clearance).
				var radius := minf(half.x, beam - .185)
				if "gangway" not in surfaces:
					radius = minf(radius, half.x - PAD)
				if radius > 0:
					_mark(grid, _rect(Vector2(p.x-radius,z*STEP),Vector2(p.x+radius,z*STEP)), false)
		else:
			# A small lip bridges the plank seams. Water cannot fill whole cells.
			left -= PAD + .01 if id=="pier1" else .10
			if id == "pier5" and "gangway" in w.items and not w.items.gangway.gone:
				# Route across the sloped planks, not over the rail beside them.
				right = minf(right, w.bodies.gangway.position.x - .57)
			if id == "gangway" and "hull" in w.items and not w.items.hull.gone:
				# Land on the ship inside the safety margin at its open railing.
				right += PAD
			_mark(grid, _rect(Vector2(left,back),Vector2(right+.08,front)), false)
		if id in ["hull","gangway"]:
			surfaces[id] = [p, half, up]
	for key: Vector2i in w.quay.pits:
		if w.quay.pits[key] > 0:
			var p := Vector2(key)
			_mark(grid, _rect(p - Vector2.ONE*PAD, p + Vector2.ONE*(1.+PAD)), true)
	return surfaces


static func _center(cell: Vector2i, surfaces: Dictionary) -> Vector3:
	var pos := Vector3(cell.x * STEP, CENTER, cell.y * STEP)
	for id: String in ["gangway","hull"]:
		if id not in surfaces:
			continue
		var p: Vector3 = surfaces[id][0]
		var half: Vector3 = surfaces[id][1]
		var up: Vector3 = surfaces[id][2]
		var offset := pos - p
		if absf(offset.x) <= half.x and absf(offset.z) <= half.z:
			var rise := (half.y - up.x*offset.x - up.z*offset.z) / up.y
			pos.y += p.y + rise
			break
	return pos


static func _obstacles(w, actor: String, target: Vector3, grid: AStarGrid2D) -> Rect2:
	var goal := Rect2(Vector2(target.x,target.z), Vector2.ZERO)
	for id: String in w.items:
		if id == actor or w.items[id].gone or w.items[id].support == actor:
			continue
		var body: RigidBody3D = w.bodies[id]
		var size: Vector3 = w.items[id].size
		var box: AABB = body.transform * AABB(-size*.5, size)
		if body.position.distance_squared_to(target) < .0001 and id != "hull":
			goal = Rect2(box.position.x, box.position.z, box.size.x, box.size.z)
		if id.begins_with("pier") or id in ["hull","gangway"]:
			continue
		if box.end.y < .045 or box.position.y > 1.94:
			continue
		var margin := Vector2(.318,PAD) if id == "ship_crate" else Vector2.ONE*PAD
		var lo := Vector2(box.position.x, box.position.z) - margin
		var hi := Vector2(box.end.x, box.end.z) + margin
		_mark(grid, _rect(lo, hi), true)
	return goal


# Integer supercover traversal. Reject diagonal shortcuts through two corners
# even if none of the central sample points would lie inside a blocked cell.
static func _clear(grid: AStarGrid2D, a: Vector2i, b: Vector2i) -> bool:
	var size := (b - a).abs()
	var step_x := Vector2i(signi(b.x - a.x), 0)
	var step_z := Vector2i(0, signi(b.y - a.y))
	var x := 0
	var z := 0
	while a != b:
		var test := (2*x + 1)*size.y - (2*z + 1)*size.x
		if test == 0 and (grid.is_point_solid(a + step_x) or grid.is_point_solid(a + step_z)):
			return false
		if test <= 0:
			a += step_x
			x += 1
		if test >= 0:
			a += step_z
			z += 1
		if grid.is_point_solid(a):
			return false
	return true


static func find(w, actor: String, target: Vector3) -> PackedVector3Array:
	var result := PackedVector3Array()
	if actor not in w.bodies or w.items[actor].gone or not target.is_finite():
		return result
	var origin: Vector3 = w.bodies[actor].position
	var start := Vector2i((Vector2(origin.x,origin.z)/STEP).round())
	var finish := Vector2i((Vector2(target.x,target.z)/STEP).round())
	if not REGION.has_point(start) or not REGION.has_point(finish):
		return result
	var grid := AStarGrid2D.new()
	grid.region = REGION
	grid.cell_size = Vector2.ONE*STEP
	grid.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	grid.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	grid.update()
	var planes := _floor(w, grid)
	var goal := _obstacles(w, actor, target, grid)
	if grid.is_point_solid(start):
		return result
	var cells := grid.get_id_path(start, finish, grid.is_point_solid(finish))
	if cells.is_empty():
		return result
	# A blocked object centre is expected. Only accept a partial route if it
	# reaches the object's actual perimeter, never the opposite side of a gap.
	var end := Vector2(cells[-1])*STEP
	if end.distance_to(end.clamp(goal.position,goal.end)) > .84:
		return result
	result.append(origin)
	var i := 0
	while i < cells.size()-1:
		var j := i+1
		var level := _center(cells[i],planes).y
		# Preserve both ends of each change in grade across the gangway.
		while j+1 < cells.size() and absf(_center(cells[j],planes).y-level) < .001:
			if absf(_center(cells[j+1],planes).y-level) > .001:
				break
			j += 1
		while j > i+1 and not _clear(grid,cells[i],cells[j]):
			j -= 1
		result.append(_center(cells[j],planes))
		i = j
	return result
