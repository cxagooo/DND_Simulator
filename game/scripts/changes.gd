extends RefCounted
## Stable metre cells and segment numbers survive regeneration and JSON round trips.
const TREES := [Vector2i(-6,3),Vector2i(-2,3),Vector2i(2,3),Vector2i(6,3)]
const DEFAULT := {"breaks":[], "holes":[], "felled":[], "stacks":[
	{"x":-6,"z":1,"items":["crate"]},{"x":6,"z":1,"items":["crate","crate"]}]}

static func legal(cell: Vector2i) -> bool:
	return absi(cell.x) in range(1,8) and cell.y >= -2 and cell.y <= 6

static func protected(cell: Vector2i) -> bool:
	return absi(cell.x)==4 and cell.y in [-1,0]

static func at(collection: Array, cell: Vector2i) -> Dictionary:
	for e in collection:
		if e.x == cell.x and e.z == cell.y:
			return e
	return {}

static func _int_between(v: Variant, low: int, high: int) -> bool:
	return (typeof(v) in [TYPE_INT,TYPE_FLOAT] and is_finite(v)
		and low<=v and v<=high and v==int(v))

## Normalize integers decoded as floats, and reject overlapping or orphaned objects.
static func parse(raw: Variant) -> Dictionary:
	if not raw is Dictionary:
		return {}
	var clean := {"breaks":[],"holes":[],"felled":[],"stacks":[]}
	for field in clean:
		if not raw.get(field) is Array or raw[field].size()>126:
			return {}
	for field in ["breaks","felled"]:
		for v in raw[field]:
			if not _int_between(v,0,4 if field=="breaks" else 3) or int(v) in clean[field]:
				return {}
			clean[field].append(int(v))
	var gaps: Array = clean.breaks
	if gaps.size()>1 and gaps.max()-gaps.min()+1!=gaps.size():
		return {}
	var filled := {}
	for field in ["holes","stacks"]:
		for e in raw[field]:
			if not e is Dictionary or not _int_between(e.get("x"),-7,7) or not _int_between(e.get("z"),-2,6):
				return {}
			var cell := Vector2i(e.x,e.z)
			if not legal(cell) or protected(cell) or cell in filled:
				return {}
			if cell in TREES and TREES.find(cell) not in clean.felled:
				return {}
			filled[cell] = true
			var rec := {"x":cell.x,"z":cell.y}
			if field=="holes":
				if not _int_between(e.get("depth"),1,2):
					return {}
				rec.depth = int(e.depth)
			else:
				if not e.get("items") is Array or e.items.size() not in [1,2,3]:
					return {}
				for v in e.items:
					if v not in ["log","crate"]:
						return {}
				rec.items = e.items.duplicate()
			clean[field].append(rec)
	return clean

## Modify a private candidate. Only the caller can publish it after occupancy checks.
static func modify(d: Dictionary, tool: String, cell: Vector2i, segment: int, src: Vector2i) -> String:
	if tool=="collapse":
		if d.breaks.size()==5:
			return "五段桥面均已断裂"
		d.breaks = [0,1,2,3,4]
		return ""
	if tool in ["break","repair"]:
		if segment<0 or segment>=5:
			return "请选择两座桥台之间的桥面"
		if tool=="break":
			if segment in d.breaks:
				return "这一段已断裂"
			d.breaks.append(segment)
			# Only the two abutments support the deck. A second gap can leave
			# a detached island with no path to either bank.
			d.breaks = range(d.breaks.min(),d.breaks.max()+1)
		else:
			if segment not in d.breaks:
				return "这一段仍然完好"
			if segment-1 in d.breaks and segment+1 in d.breaks:
				return "缺少支撑   ·   请从缺口两端开始修复"
			d.breaks.erase(segment)
		return ""
	if not legal(cell):
		return "请在两岸标出的范围内选择位置"
	if protected(cell):
		return "角色出发点需要留空"
	var tree := TREES.find(cell)
	var hole := at(d.holes,cell)
	var stack := at(d.stacks,cell)
	if tool=="chop":
		if tree<0 or tree in d.felled:
			return "请选择河岸上带标记的树"
		d.felled.append(tree)
		d.stacks.append({"x":cell.x,"z":cell.y,"items":["log"]})
		return ""
	if tree>=0 and tree not in d.felled:
		return "这里有树，请先伐木"
	if not stack.is_empty() and tool!="move":
		return "请先移走格子上的物品"
	match tool:
		"dig":
			if hole.is_empty():
				d.holes.append({"x":cell.x,"z":cell.y,"depth":1})
			elif hole.depth==1:
				hole.depth = 2
			else:
				return "这里已挖到 1.70 米深"
		"fill":
			if hole.is_empty():
				return "请选择一个坑"
			if hole.depth==1:
				d.holes.erase(hole)
			else:
				hole.depth = 1
		"move":
			var origin := at(d.stacks,src)
			if origin.is_empty() or cell==src:
				return "请选择另一处落点"
			if not hole.is_empty():
				return "请先填平这个坑"
			if not stack.is_empty() and stack.items.size()>=3:
				return "最多堆放三层"
			var item: String = origin.items.pop_back()
			if origin.items.is_empty():
				d.stacks.erase(origin)
			if stack.is_empty():
				d.stacks.append({"x":cell.x,"z":cell.y,"items":[item]})
			else:
				stack.items.append(item)
		_:
			return "该行动需要 DM 裁定"
	return ""
