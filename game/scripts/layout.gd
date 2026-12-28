extends RefCounted
## One coordinate system for the builder, ray picking and route planning.
## A surface is convex. Paths change planes only at shared, level portal edges.
const Changes = preload("res://scripts/changes.gd")
const TREES := Changes.TREES
var edits: Dictionary
const EPS := 0.002
const STAIR_Z := 5.8
const LOW_Z := 0.65
const GATE_PAD := 0.57
const BOARD_HALF := 1.0

var spec: Dictionary
var half: float
var width: float
var high: float
var run: float
var pier: float
var door: float
var facing: float
var gate_open: bool
var intact: bool
var zones: Array[Dictionary] = []

func _init(data: Dictionary) -> void:
	spec = data.duplicate(true)
	edits = Changes.parse(data.get("edits",Changes.DEFAULT))
	assert(not edits.is_empty(), "Invalid scene changes")
	half = data.span / 2.0
	width = data.width
	high = data.height
	run = high * 1.25
	pier = half - run - BOARD_HALF
	facing = 1.0 if data.gate_side == "east" else -1.0
	door = facing * (half - 1.25)
	gate_open = data.gate_open
	intact = data.walkway_intact
	rebuild()

func segment_edge(i: int) -> float:
	return lerpf(-half+2.4, half-2.4, i/5.0)

func segment_at(x: float) -> int:
	if x < segment_edge(0) or x > segment_edge(5):
		return -1
	return mini(4,floori(5.0 * inverse_lerp(segment_edge(0),segment_edge(5),x)))

func cell_center(x: int, z: int) -> Vector3:
	return Vector3(signi(x)*(half+absi(x)-.5),high,z+.5)

func cell_at(point: Vector3) -> Vector2i:
	var offset := absf(point.x)-half
	if offset<0 or offset>=7:
		return Vector2i.ZERO
	return Vector2i(int(signf(point.x))*(floori(offset)+1),floori(point.z))

func bank(side: int) -> Vector3:
	return Vector3(side * (half + 3.4), high, 0)

func snapshot() -> Dictionary:
	var data := spec.duplicate(true)
	data.edits = edits.duplicate(true)
	# The input text remains the author's original draft after operating the gate.
	if not data.get("sources") is Dictionary:
		data.sources = {}
	for key in ["gate_open","walkway_intact"]:
		var current := gate_open if key == "gate_open" else intact
		if current != data[key]:
			data.sources[key] = {"kind":"runtime","evidence":[]}
			data[key] = current
	return data

func _patch(id: String, x1: float, x2: float, z1: float, z2: float, y1: float, y2: float) -> void:
	zones.append({"id": id, "a": x1, "b": x2, "lo": z1, "hi": z2, "y": y1, "s": (y2-y1)/(x2-x1)})

# Split the bank into convex rectangles at obstacle edges. Adjacent free
# rectangles are reconnected on both axes. The margin keeps feet off the lip.
func _bank(side: int) -> void:
	var left := half if side>0 else -half-7
	var free := [Rect2(left,-2,7,9)]
	var blocked := []
	for i in TREES.size():
		if i not in edits.felled:
			blocked.append(TREES[i])
	for e in edits.holes+edits.stacks:
		blocked.append(Vector2i(e.x,e.z))
	for cell: Vector2i in blocked:
		if signi(cell.x)!=side:
			continue
		var center := cell_center(cell.x,cell.y)
		var obstacle := Rect2(center.x-.64,center.z-.64,1.28,1.28)
		var next := []
		for patch: Rect2 in free:
			if not patch.intersects(obstacle):
				next.append(patch)
				continue
			var a := patch.position
			var b := patch.end
			var cut := patch.intersection(obstacle)
			var u := cut.position
			var v := cut.end
			if u.y-a.y>EPS:
				next.append(Rect2(a.x,a.y,b.x-a.x,u.y-a.y))
			if b.y-v.y>EPS:
				next.append(Rect2(a.x,v.y,b.x-a.x,b.y-v.y))
			if u.x-a.x>EPS:
				next.append(Rect2(a.x,u.y,u.x-a.x,v.y-u.y))
			if b.x-v.x>EPS:
				next.append(Rect2(v.x,u.y,b.x-v.x,v.y-u.y))
		free = next
	for patch: Rect2 in free:
		if patch.size.x<=EPS or patch.size.y<=EPS:
			continue
		_patch("west" if side<0 else "east",patch.position.x,patch.end.x,patch.position.y,patch.end.y,high,high)

func _span(id: String, start: float, end: float, edge: float) -> void:
	var cursor := start
	for i in 5:
		if i not in edits.breaks:
			continue
		var x := segment_edge(i)
		if x>=end or segment_edge(i+1)<=start:
			continue
		if x>cursor+EPS:
			_patch(id,cursor,x,-edge,edge,high,high)
		cursor = maxf(cursor,segment_edge(i+1))
	if cursor<end-EPS:
		_patch(id,cursor,end,-edge,edge,high,high)

func rebuild() -> void:
	zones.clear()
	var edge := width * .5 - .55
	var d := door
	_bank(-1)
	_bank(1)
	_span("span_w", -half, d-GATE_PAD, edge)
	_span("span_e", d+GATE_PAD, half, edge)
	if gate_open:
		_patch("gate", d-GATE_PAD, d+GATE_PAD, -edge+.48, edge-.48, high, high)
	var top := STAIR_Z + .85
	var bottom := STAIR_Z - .85
	var end := pier + BOARD_HALF
	_patch("w_stairs", -half, -end, bottom, top, high, 0)
	_patch("e_stairs", end, half, bottom, top, 0, high)
	_patch("w_dock", -end, -pier+BOARD_HALF, LOW_Z-.8, top, 0, 0)
	_patch("e_dock", pier-BOARD_HALF, end, LOW_Z-.8, top, 0, 0)
	if intact:
		_patch("crossing", -pier+BOARD_HALF, pier-BOARD_HALF, LOW_Z-.8, LOW_Z+.8, 0, 0)

func floor_at(r: Dictionary, x: float) -> float:
	return r.y + (x-r.a)*r.s

func contains(r: Dictionary, p: Vector3) -> bool:
	return (p.x >= r.a-EPS and p.x <= r.b+EPS and p.z >= r.lo-EPS and p.z <= r.hi+EPS
		and absf(p.y-floor_at(r,p.x)) < EPS)

func occupiable(p: Vector3) -> bool:
	for z in zones:
		if contains(z,p):
			return true
	return false

## Intersect the actual plane of each ramp/platform. The nearest hit wins, so
## selecting the catwalk under the bridge requires the cutaway or a low angle.
func pick(origin: Vector3, ray: Vector3, cut: bool) -> Variant:
	var hit: Variant = null
	var near := INF
	for z in zones:
		if cut and (z.id.begins_with("span") or z.id == "gate"):
			continue
		var denom: float = ray.y - z.s * ray.x
		if absf(denom) < .00001:
			continue
		var t := (floor_at(z,origin.x) - origin.y)/denom
		if t <= 0 or t >= near:
			continue
		var p := origin + t*ray
		if contains(z,p):
			hit = p
			near = t
	return hit

## Place portals on common X or Z edges with overlapping intervals. Cheap
## Euclidean A* on this small graph also handles disabled spans and stairs.
func route(start: Vector3, goal: Vector3) -> PackedVector3Array:
	var graph := AStar3D.new()
	graph.add_point(0,start)
	graph.add_point(1,goal)
	var groups: Array = []
	for z in zones:
		var members: Array[int] = []
		if contains(z,start):
			members.append(0)
		if contains(z,goal):
			members.append(1)
		groups.append(members)
	for i in zones.size():
		var a := zones[i]
		for j in zones.size():
			if i==j:
				continue
			var b := zones[j]
			if a.id in ["west","east"] and b.id==a.id and absf(a.hi-b.lo)<EPS:
				var l := maxf(a.a,b.a)
				var r := minf(a.b,b.b)
				if r-l>.2:
					var idx := graph.get_point_count()
					graph.add_point(idx,Vector3((l+r)*.5,high,a.hi))
					groups[i].append(idx)
					groups[j].append(idx)
			if absf(a.b - b.a) > EPS:
				continue
			var x: float = a.b
			var y := floor_at(a,x)
			if absf(y - floor_at(b,x)) > EPS:
				continue
			var lo := maxf(a.lo,b.lo)
			var hi := minf(a.hi,b.hi)
			if hi - lo < .2:
				continue
			var index := graph.get_point_count()
			graph.add_point(index,Vector3(x,y,0. if lo<-.2 and hi>.2 and y==high else (lo+hi)*.5))
			groups[i].append(index)
			groups[j].append(index)
	for group: Array in groups:
		for i in group.size():
			for j in range(i):
				graph.connect_points(group[i],group[j])
	return graph.get_point_path(0,1)
