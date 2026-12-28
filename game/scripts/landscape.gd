extends Node3D
## Seeded scenery on both banks. Units are metres; +Z faces the player.
## Decorative geometry only. No collision, navigation, or gameplay state here.

const BARK := Color("#533d31")
const OAK := Color("#7b5033")
const BEAM := Color("#513527")
const GOLD := Color("#e8ae52")
const SLATE := Color("#354656")
const MOSS := Color("#709542")
const STONE := Color("#787c70")
const PINE := Color("#18544a")
const LEAF := Color("#427637")
const OCHRE := Color("#d89a34")
const IVORY := Color("#e8dabb")
const RUBY := Color("#9f2e32")

var _rng := RandomNumberGenerator.new()
var _half: float
var _top: float
var _width: float
var _mirror: bool
var _vertices := PackedVector3Array()
var _normals := PackedVector3Array()
var _colors := PackedColorArray()
var _lit: StandardMaterial3D
var _glow: StandardMaterial3D


func build(spec: Dictionary) -> void:
	for child in get_children():
		child.free()
	_half = float(spec.span) * 0.5
	_top = float(spec.height)
	_width = float(spec.width)
	_mirror = spec.get("gate_side", "east") == "west"
	_lit = StandardMaterial3D.new()
	_lit.vertex_color_use_as_albedo = true
	_lit.vertex_color_is_srgb = true
	_lit.roughness = 0.94
	_lit.cull_mode = BaseMaterial3D.CULL_DISABLED
	_glow = StandardMaterial3D.new()
	_glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_glow.cull_mode = BaseMaterial3D.CULL_DISABLED
	_glow.albedo_color = Color("#ffcd68")
	for side in [-1, 1]:
		_rng.seed = int(spec.seed) * 13 + side
		_shore(side)
		_flush("RockW" if side < 0 else "RockE")
		_woodland(side)
		_flush("GroveW" if side < 0 else "GroveE")
		_understory(side)
		_flush("BrushW" if side < 0 else "BrushE", false)
	_rng.seed = int(spec.seed) * 37
	_guardhouse(Vector3(_half + 4.0, _top, -5.6))
	_standard(Vector3(_half + 1.18, _top, -4.08), 1, 5.55)
	_standard(Vector3(-_half - 1.55, _top, -4.0), -1, 4.25)
	_flush("Standards")
	_rng.seed = int(spec.seed) * 97
	_vista()
	_flush("Vista", false)


func _rand(lo: float, hi: float) -> float:
	return _rng.randf_range(lo, hi)


func _tint(c: Color, value: float) -> Color:
	return Color(minf(c.r * value, 1.0), minf(c.g * value, 1.0), minf(c.b * value, 1.0))


# Emit flat-shaded triangles with outward normals, batched by bank and material.
func _tri(a: Vector3, b: Vector3, c: Vector3, col: Color, outward: Vector3) -> void:
	if _mirror:
		a.x = -a.x
		b.x = -b.x
		c.x = -c.x
		outward.x = -outward.x
	var normal := (c - a).cross(b - a).normalized()
	if normal.dot(outward) < 0.0:
		normal = -normal
		var swap := b
		b = c
		c = swap
	_vertices.append(a)
	_vertices.append(b)
	_vertices.append(c)
	for i in 3:
		_normals.append(normal)
		_colors.append(col)


func _quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color, outward: Vector3) -> void:
	_tri(a, b, c, col, outward)
	_tri(c, d, a, col, outward)


func _flush(label: String, shadows := true, glowing := false) -> void:
	if _vertices.is_empty():
		return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = _vertices
	arrays[Mesh.ARRAY_NORMAL] = _normals
	arrays[Mesh.ARRAY_COLOR] = _colors
	var geo := ArrayMesh.new()
	geo.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var item := MeshInstance3D.new()
	item.name = label
	item.mesh = geo
	item.material_override = _glow if glowing else _lit
	if not shadows:
		item.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(item)
	_vertices = PackedVector3Array()
	_normals = PackedVector3Array()
	_colors = PackedColorArray()


func _box(p: Vector3, size: Vector3, col: Color, basis := Basis.IDENTITY) -> void:
	var x := basis.x * size.x * 0.5
	var y := basis.y * size.y * 0.5
	var z := basis.z * size.z * 0.5
	for i in [-1.0, 1.0]:
		var face := p + x * float(i)
		_quad(face - y - z, face - y + z, face + y + z, face + y - z, col, face - p)
		face = p + y * float(i)
		_quad(face - x - z, face - x + z, face + x + z, face + x - z, col, face - p)
		face = p + z * float(i)
		_quad(face - x - y, face - x + y, face + x + y, face + x - y, col, face - p)


func _rod(a: Vector3, b: Vector3, r: float, end_r: float, col: Color, sides := 6) -> void:
	var axis := (b - a).normalized()
	var u := axis.cross(Vector3.FORWARD if absf(axis.z) < 0.8 else Vector3.RIGHT).normalized()
	var v := axis.cross(u)
	var last := u
	for j in range(1, sides + 1):
		var angle := TAU * j / sides
		var radial := u * cos(angle) + v * sin(angle)
		_quad(a + last * r, b + last * end_r, b + radial * end_r, a + radial * r, col, radial + last)
		_tri(b, b + radial * end_r, b + last * end_r, col, axis)
		last = radial


func _horiz(angle: float) -> Vector3:
	return Vector3(cos(angle), 0, sin(angle))


# Two irregular rings and a broken top silhouette give boulders and leaf crowns
# broad facets. A darker underside also reads well without expensive screen AO.
func _clump(p: Vector3, radius: Vector3, col: Color, facets := 6, tuft := false) -> void:
	var phase := _rand(0.0, TAU)
	var cap := p + Vector3(0.08, 1, -0.13) * radius
	var foot := p - Vector3.UP * radius.y
	var lower := PackedVector3Array()
	var upper := PackedVector3Array()
	for j in facets:
		var a := phase + TAU * j / facets
		lower.append(p + radius * (_horiz(a) * _rand(0.79, 1.15) - Vector3.UP * _rand(0.08, 0.48)))
		upper.append(p + radius * (_horiz(a + 0.34) * _rand(0.54, 0.94) + Vector3.UP * _rand(0.30, 0.79)))
	for j in facets:
		var k := (j + 1) % facets
		var outward := lower[j] + lower[k] - p * 2.0
		_tri(foot, lower[j], lower[k], _tint(col, 0.68), Vector3.DOWN)
		_tri(lower[j], upper[j], lower[k], _tint(col, _rand(0.80, 0.97)), outward)
		_tri(upper[j], upper[k], lower[k], _tint(col, _rand(0.9, 1.07)), outward)
		var light := _tint(col, _rand(1.09, 1.29) if tuft else _rand(1.0, 1.12))
		_tri(upper[j], upper[k], cap, light, Vector3.UP)


func _shore(side: int) -> void:
	# Leave the masonry abutments and stair landings clear on the river side.
	for i in 23:
		var z := -10.25 + i * 0.93 + _rand(-0.21, 0.21)
		if absf(z) < _width * 0.5 + 1.0 or (z > 0.0 and z < 8.45):
			continue
		var y := _top * _rand(0.24, 0.49)
		var p := Vector3(side * (_half - 0.10), y, z)
		var radius := Vector3(_rand(0.72, 1.40), y + 1.05, _rand(0.85, 1.66))
		_clump(p, radius, _tint(STONE, _rand(0.72, 0.95)), 7)
		for n in 3:
			var pos := Vector3(side * (_half - _rand(0.45, 2.08)), -0.45, z + _rand(-0.34, 0.34))
			var r := _rand(0.3, 0.88)
			_clump(pos, r * Vector3(1.15, _rand(0.66, 1.16), 1), _tint(STONE, _rand(0.55, 0.81)))
		# Mossy capstones under the turf and green sprays cascading off the bank.
		var rim := Vector3(side * (_half + 0.09), _top - 0.32, z)
		_clump(rim, Vector3(0.68, 0.63, 0.89), STONE)
		_clump(rim + Vector3.UP * 0.41, Vector3(0.6, 0.32, 0.86), _tint(MOSS, _rand(0.76, 1.04)), 6, true)
		for n in 3:
			var vine := rim + Vector3(-side * 0.49, 0.41, _rand(-0.54, 0.54))
			var count := _rng.randi_range(3, 8)
			for t in count:
				var length := 0.27 * (1.0 - 0.5 * t / count)
				_clump(vine, Vector3(0.17, length, length), _tint(LEAF, _rand(0.82, 1.25)), 4, true)
				vine += Vector3(-side * 0.027, -0.21, _rand(-0.065, 0.065))


func _tree(p: Vector3, h: float, col: Color) -> void:
	var bend := _horiz(_rand(0.0, TAU)) * (h * 0.054)
	var fork := p + Vector3.UP * h * 0.39 + bend
	var middle := p + Vector3.UP * h * 0.15 - bend * 0.12
	var r := h * 0.034
	_rod(p - Vector3.UP * 0.16, middle, r * 1.6, r, BARK, 8)
	_rod(middle, fork, r, r * 0.81, BARK, 7)
	for j in 5:
		var root := p + _horiz(j * TAU / 5.0) * r * _rand(2.7, 4.5)
		_rod(p + Vector3.UP * r * 1.65, root, r * 0.68, 0.035, BARK, 5)
	var phase := _rand(-PI, PI)
	for j in 5:
		var reach := _horiz(phase + TAU * j / 5.0)
		var branch := fork + reach * h * 0.11 + Vector3.UP * h * _rand(0.075, 0.18)
		var end := branch + Vector3.UP * h * _rand(0.078, 0.18) + reach * h * 0.057
		_rod(fork, branch, r * 0.59, r * 0.43, BARK)
		_rod(branch, end, r * 0.44, r * 0.20, BARK, 5)
		var shade := _tint(col, _rand(0.79, 1.11))
		_clump(end, h * Vector3(0.169, 0.155, 0.171), shade, 7, true)
		_clump(end + reach * h * 0.088 - Vector3.UP * h * 0.042, h * Vector3(0.121, 0.081, 0.122), shade, 6, true)
	var crown := p + Vector3.UP * h * 0.81 + bend
	_rod(fork, crown, r * 0.72, r * 0.18, BARK)
	_clump(crown, h * Vector3(0.193, 0.196, 0.195), _tint(col, 1.13), 8, true)


func _fir(p: Vector3, h: float, col: Color) -> void:
	_rod(p - Vector3.UP * 0.13, p + Vector3.UP * h * 0.92, h * 0.033, h * 0.009, BARK)
	for k in 5:
		var base := p + Vector3.UP * h * (0.18 + k * 0.144)
		var peak := base + Vector3.UP * h * (0.387 - k * 0.031)
		var radius := h * (0.213 - 0.034 * k)
		var ring := PackedVector3Array()
		var shade := _tint(col, 0.79 + k * 0.09)
		for j in 14:
			var a := j * TAU / 14.0 + k * 1.8
			var tooth := 1.04 if j % 2 == 0 else 0.76
			ring.append(base + _horiz(a) * radius * tooth * _rand(0.9, 1.07) + Vector3.UP * radius * (1.0 - tooth))
		for j in 14:
			var nxt := (j + 1) % 14
			_tri(peak, ring[j], ring[nxt], _tint(shade, _rand(0.92, 1.13)), ring[j] - base)
			_tri(base, ring[j], ring[nxt], _tint(shade, 0.64), Vector3.DOWN)


func _woodland(side: int) -> void:
	for i in 6:
		var p := Vector3(side * (_half + 0.68 + i * 1.72), _top, _rand(-10.58, -9.25))
		if i == 2 or i == 5:
			_tree(p, _rand(6.0, 7.8), _tint(LEAF if i == 2 else OCHRE, _rand(0.81, 1.02)))
		else:
			_fir(p, _rand(6.8, 9.3), _tint(PINE, _rand(0.81, 1.18)))
	for j in 4:
		var p := Vector3(side * (_half + _rand(8.81, 9.38)), _top, -7.35 + j * 2.24)
		if j == 1:
			_tree(p, 6.8, _tint(LEAF, 0.90))
		else:
			_fir(p, _rand(4.2, 6.84), PINE)
	if side < 0:
		_tree(Vector3(-_half - 4.73, _top, -6.61), 6.25, OCHRE)
		_fir(Vector3(-_half - 1.34, _top, -7.06), 5.55, _tint(PINE, 1.29))
		_fir(Vector3(-_half - 7.12, _top, -4.09), 4.78, _tint(LEAF, 0.82))
	else:
		_tree(Vector3(_half + 7.6, _top, -4.8), 5.4, OCHRE)
	# Rounded stones and multi-tone shrubs blur the back edge of the terrain.
	for j in 40:
		var x := _rand(0.55, 9.59)
		var z := _rand(-10.4, -4.15)
		if side > 0 and x < 6.77 and z > -8.03:
			continue
		var p := Vector3(side * (_half + x), _top, z)
		var r := _rand(0.35, 1.18)
		_clump(p, Vector3(1.21, 1.11, 1) * r, _tint(STONE, _rand(0.8, 1.03)))
		for k in 3:
			var d := _horiz(TAU * k / 3.0)
			_clump(p + d * r * 0.68 + Vector3.UP * 0.18, Vector3(0.68, 0.68, 0.63) * r, _tint(LEAF, _rand(0.82, 1.38)), 6, true)


func _fern(p: Vector3, r: float) -> void:
	var phase := _rand(0.0, TAU)
	for j in 8:
		var d := _horiz(phase + j * TAU / 8.0)
		var cross := d.cross(Vector3.UP)
		var span := r * _rand(0.78, 1.18)
		var rise := _rand(0.23, 0.56)
		var col := _tint(MOSS, _rand(0.78, 1.38))
		var end := p + d * span + Vector3.UP * rise * span
		var mid := p + (d * 0.48 + Vector3.UP * (rise + 0.24)) * span
		_tri(p, mid - cross * r * 0.04, mid + cross * r * 0.04, col, Vector3.UP)
		_tri(end, mid - cross * r * 0.04, mid + cross * r * 0.04, col, Vector3.UP)
		for k in 4:
			var t := 0.2 + k * 0.19
			var loc := p.lerp(mid, 2.0 * t) if t < 0.5 else mid.lerp(end, (t - 0.5) * 2)
			var edge := loc + d * 0.10 * span
			for signum in [-1, 1]:
				var tip := loc + span * (d * 0.20 + cross * float(signum) * (0.18 - k * 0.023) + Vector3.UP * (0.23 - k * 0.10))
				_tri(loc, tip, edge, col, Vector3.UP)


func _blades(p: Vector3, h: float, col: Color) -> void:
	for j in 6:
		var dir := _horiz(_rand(0, TAU))
		var perp := dir.cross(Vector3.UP)
		var base := p + dir * h * 0.28
		var tip := base + dir * h * _rand(0.15, 0.77) + Vector3.UP * h * _rand(0.5, 1.1)
		_tri(base - perp * 0.035, base + perp * 0.035, tip, _tint(col, _rand(0.8, 1.21)), Vector3.UP)


func _flowers(p: Vector3, col: Color) -> void:
	for j in 6:
		var d := _horiz(_rand(0.0, TAU))
		var base := p + d * _rand(0.03, 0.32)
		var peak := base + Vector3.UP * _rand(0.22, 0.52) + d * 0.08
		_tri(base - Vector3.RIGHT * 0.024, base + Vector3.RIGHT * 0.024, peak, LEAF, Vector3.BACK)
		_clump(peak, Vector3(0.071, 0.084, 0.071), _tint(col, _rand(0.9, 1.21)), 4, true)
	_blades(p, 0.26, LEAF)


func _understory(side: int) -> void:
	# Keep the path between bridge and stairs clear. Low growth frames the near edge.
	for i in 65:
		var x := _rand(0.51, 9.67)
		var z := _rand(8.34, 10.52)
		if i >= 29 and i < 51:
			x = _rand(8.02, 9.58)
			z = _rand(-2.97, 7.97)
		elif i >= 51:
			z = _rand(-3.88, -3.43)
			if side > 0 and x > 1.55 and x < 6.6:
				continue
		var p := Vector3(side * (_half + x), _top, z)
		var r := _rand(0.26, 0.70)
		if i % 3 == 0:
			_clump(p, Vector3(1.18, 0.81, 1.1) * r, _tint(STONE, _rand(0.81, 1.21)))
		elif i % 3 == 1:
			_clump(p, Vector3(1.12, 0.84, 1.1) * r, _tint(LEAF, _rand(0.81, 1.42)), 7, true)
		else:
			_fern(p, r)
		if i % 4 == 0:
			var colors := [Color("#bd91df"), Color("#ffca4c"), IVORY]
			_flowers(p + Vector3(0.3, 0.0, 0.30), colors[i % 3])
	for i in 218:
		var x := _rand(0.12, 9.85)
		var z := _rand(-3.5, 10.76)
		# Editable ground owns all its decoration, including individual grass tufts.
		if absf(z) < 1.82 or (x < 7.52 and z < 7.82 and z > -2.82):
			continue
		var p := Vector3(side * (_half + x), _top - 0.014, z)
		_blades(p, _rand(0.15, 0.37), _tint(MOSS, _rand(0.75, 1.24)))
	# Flat flecks of fallen leaves at the edge of the canopy.
	for i in 132:
		var p := Vector3(side * (_half + _rand(0.27, 9.7)), _top + _rand(0.012, 0.023), _rand(-4.6, 3.55))
		if absf(p.x) < _half + 7.18 and p.z > -2.18:
			continue
		var d := _horiz(_rand(0.0, TAU)) * _rand(0.05, 0.14)
		var across := d.cross(Vector3.UP) * 0.49
		_quad(p - d, p + across, p + d, p - across, _tint(OCHRE, _rand(0.63, 1.15)), Vector3.UP)


func _window(p: Vector3, angle: float, width: float, height: float) -> void:
	var basis := Basis(Vector3.UP, angle)
	_box(p, Vector3(width + 0.19, height + 0.19, 0.10), BEAM, basis)
	for j in 3:
		_box(p + basis.y * (j - 1) * height * 0.5 + basis.z * 0.096, Vector3(width + 0.10, 0.06, 0.065), OAK, basis)
		_box(p + basis.x * (j - 1) * width * 0.5 + basis.z * 0.1, Vector3(0.06, height + 0.10, 0.072), OAK, basis)
	_box(p - basis.y * (height * 0.5 + 0.08) + basis.z * 0.084, Vector3(width + 0.32, 0.11, 0.31), STONE, basis)


func _guardhouse(p: Vector3) -> void:
	# Stone base, timber frame, limewashed infill. Door opens towards +Z.
	var plaster := Color("#caad7f")
	_box(p + Vector3.UP * 1.37, Vector3(4.18, 2.74, 3.59), plaster)
	for i in 2:
		for j in 6:
			var x := (j - 2.5) * 0.71
			var y := 0.152 + i * 0.31
			_box(p + Vector3(x, y, 1.79), Vector3(0.694, 0.30, 0.26), _tint(STONE, _rand(0.83, 1.24)))
			for s: int in [-1, 1]:
				_box(p + Vector3(s * 2.075, y, x * 0.84), Vector3(0.20, 0.301, 0.58), _tint(STONE, _rand(0.86, 1.13)))
	for y: float in [0.66, 2.66]:
		_box(p + Vector3.UP * y, Vector3(4.48, 0.17, 3.88), BEAM)
	for s: int in [-1, 1]:
		for z: float in [-1.76, 0.0, 1.76]:
			_box(p + Vector3(2.07 * s, 1.39, z), Vector3(0.215, 2.78, 0.215), BEAM)
		_box(p + Vector3(0.67 * s, 1.34, 1.85), Vector3(0.16, 2.68, 0.15), BEAM)
		_window(p + Vector3(s * 1.35, 1.66, 1.814), 0.0, 0.78, 1.08)
		for z: float in [-0.86, 0.86]:
			_window(p + Vector3(s * 2.106, 1.65, z), s * PI * 0.5, 0.89, 1.0)
	# Front door and threshold.
	_box(p + Vector3(0, 1.21, 1.93), Vector3(1.33, 2.41, 0.12), BEAM)
	for j in 6:
		_box(p + Vector3((j - 2.5) * 0.178, 1.2, 2.012), Vector3(0.168, 2.04, 0.08), _tint(OAK, _rand(0.85, 1.2)))
	for y: float in [0.61, 1.94]:
		_box(p + Vector3(-0.26, y, 2.081), Vector3(0.61, 0.093, 0.046), SLATE)
	_clump(p + Vector3(0.35, 1.24, 2.105), Vector3.ONE * 0.075, GOLD)
	_box(p + Vector3(0, 0.094, 2.24), Vector3(1.62, 0.19, 0.57), STONE)
	# Timbered gables.
	for s: int in [-1, 1]:
		var edge := p + Vector3(0, 2.70, s * 1.80)
		_tri(edge - Vector3.RIGHT * 2.14, edge + Vector3.RIGHT * 2.14, edge + Vector3.UP * 1.83, plaster, Vector3.BACK * s)
		_box(edge + Vector3(0, 0.90, 0), Vector3(0.16, 1.84, 0.16), BEAM)
		for signum: int in [-1, 1]:
			_box(edge + Vector3(0.79 * signum, 0.59, 0), Vector3(0.13, 1.20, 0.15), BEAM)
			_box(edge + Vector3(1.05 * signum, 0.88, 0), Vector3(2.84, 0.16, 0.18), BEAM, Basis(Vector3.BACK, -signum * 0.69))
	# Overlapping blue slate courses, ridge cap and rough-stone chimney.
	for s: int in [-1, 1]:
		var slope := Basis(Vector3.BACK, -s * 0.704)
		var peak := p + Vector3.UP * 4.60
		_box(peak + slope.x * s * 1.66, Vector3(3.32, 0.195, 4.53), BEAM, slope)
		for i in 8:
			var row := peak + slope.x * s * (i * 0.415 + 0.204) + slope.y * 0.12
			for j in 9:
				_box(row + slope.z * ((j - 4) * 0.505), Vector3(0.46, 0.089, 0.499), _tint(SLATE, _rand(0.97, 1.38)), slope * Basis(Vector3.BACK, s * 0.095))
		_box(peak + slope.x * s * 1.71 + Vector3.BACK * 2.30, Vector3(3.48, 0.17, 0.14), OAK, slope)
	_box(p + Vector3.UP * 4.73, Vector3(0.32, 0.235, 4.81), BEAM)
	for j in 8:
		_box(p + Vector3(1.18, 3.23 + j * 0.297, -0.84), Vector3(0.63, 0.285, 0.68), _tint(STONE, _rand(0.87, 1.17)))
	_box(p + Vector3(1.18, 5.51, -0.84), Vector3(0.83, 0.18, 0.88), SLATE)
	# Flush the building before batching its luminous window glass separately.
	_flush("Cottage")
	for s: int in [-1, 1]:
		_box(p + Vector3(s * 1.35, 1.66, 1.88), Vector3(0.78, 1.08, 0.017), Color.WHITE)
		for z: float in [-0.86, 0.86]:
			_box(p + Vector3(s * 2.17, 1.65, z), Vector3(0.018, 1.0, 0.89), Color.WHITE)
	_flush("WindowLight", false, true)


func _standard(p: Vector3, side: int, h: float) -> void:
	var peak := p + Vector3.UP * h
	var arm := peak - Vector3.UP * 0.48
	_box(p + Vector3.UP * 0.17, Vector3(0.54, 0.34, 0.54), STONE)
	_rod(p, peak, 0.109, 0.062, BEAM, 8)
	_rod(arm - Vector3.RIGHT * 0.76, arm + Vector3.RIGHT * 0.76, 0.05, 0.05, OAK)
	_clump(peak, Vector3(0.145, 0.28, 0.145), GOLD, 5)
	for delta in [-0.64, 0.64]:
		_clump(arm + Vector3.RIGHT * float(delta), Vector3.ONE * 0.083, GOLD, 5)
	var c := arm + Vector3.BACK * 0.115
	for j in 8:
		var x := (j - 4) * 0.135
		var u := Vector3(x, 0, 0.032 * cos(j * 1.7))
		var v := Vector3(x + 0.135, 0, 0.032 * cos((j + 1) * 1.7))
		var b := c + Vector3(0.08 * side, -1.91, 0.09)
		var stripe := GOLD if j == 0 or j == 7 else _tint(RUBY, 0.88 + (j % 2) * 0.17)
		_quad(c + u, c + v, b + v + Vector3.UP * absf(v.x), b + u + Vector3.UP * absf(u.x), stripe, Vector3.BACK)
	var star := c + Vector3(0.03 * side, -0.79, 0.127)
	for j in 4:
		var a := j * PI * 0.5
		var d := Vector3(cos(a), sin(a), 0)
		var w := d.cross(Vector3.BACK) * 0.122
		_tri(star + w, star - w, star + d * (0.335 if j % 2 == 0 else 0.50), GOLD, Vector3.BACK)


# Everything beyond the active 22 m strip is a single, independently hideable
# background mesh. All banks join the existing ground at its exact edge height.
func _vista() -> void:
	for side: int in [-1, 1]:
		_extend_bank(side, -1, 20, 55.0)
		_extend_bank(side, 1, 14, 42.0)
		# The two long outer margins run past both ends of the playable strip.
		for row in 32:
			var za := -55.0 + row * 97.0 / 32.0
			var zb := -55.0 + (row + 1) * 97.0 / 32.0
			var a := Vector3(side * (_half + 10.0), _top, za)
			var b := Vector3(a.x, _top, zb)
			var beyond := Vector3(side * 28, 0, 0)
			_quad(a, b, b + beyond, a + beyond, _tint(Color("#617844"), _rand(0.93, 1.04)), Vector3.UP)
			for j in 7:
				var pos := a.lerp(b, _rand(0.05, 0.95))
				pos.x += side * (j * 3.62 + _rand(0.83, 3.13))
				_vista_growth(pos, pos.z < -3.2, j > 2)
	# The stream splits around two weathered outcrops. Keep the central sightline open.
	for s: int in [-1, 1]:
		var z := -19.7 if s < 0 else -31.5
		var island := Vector3(_half * s * 0.34, -0.69, z)
		_clump(island, Vector3(2.81, 1.47, 3.61), _tint(STONE, 0.81), 8)
		_clump(island + Vector3.UP * 0.94, Vector3(2.02, 0.72, 2.39), MOSS, 7, true)
		_vista_growth(island + Vector3.UP * 1.46, true, false)
		for j in 9:
			var point := island + _horiz(j * TAU / 9.0) * Vector3(2.31, 0, 3.30)
			_clump(point, Vector3(1.0, 0.85, 1.16) * _rand(0.42, 1.15), _tint(STONE, _rand(0.69, 0.97)), 5)
		for j in 6:
			var point := Vector3(s * _half * _rand(0.44, 0.73), -0.60, _rand(13.4, 26.5))
			_clump(point, Vector3(0.83, 0.63, 1.16) * _rand(0.39, 0.97), _tint(STONE, _rand(0.62, 1.01)), 5)


func _extend_bank(side: int, downstream: int, count: int, extent: float) -> void:
	var far_bank := downstream < 0
	var a := Vector3(side * _half, _top, downstream * 11.0)
	var edge := Vector3(side * (_half + 10.0), _top, a.z)
	for j in range(1, count + 1):
		var z := downstream * lerpf(11.0, extent, float(j) / count)
		var curve := 1.82 + 1.20 * sin(z * 0.31 + side * 1.86) + 0.51 * cos(z * 0.65)
		var reach := minf(j * 0.38, 1.0) * curve * (1.0 if far_bank else 0.51)
		var dy := sin(z * 0.36 + side) * 0.52 + _rand(-0.34, 0.31)
		var b := Vector3(side * (_half - reach), _top + (dy if far_bank else -absf(dy)), z)
		var end := Vector3(edge.x, _top, z)
		var foot := Vector3(a.x, -1.56, a.z)
		var next_foot := Vector3(b.x, -1.56, b.z)
		_quad(a, b, next_foot, foot, _tint(STONE, _rand(0.65, 0.88)), Vector3.LEFT * side)
		_quad(a, b, end, edge, _tint(Color("#657f43"), _rand(0.92, 1.04)), Vector3.UP)
		# Broad faceted buttresses, with broken ledges and lighter moss on the rim.
		var rim := a.lerp(b, 0.54)
		var ledge := Vector3(rim.x, rim.y * 0.41, rim.z)
		var size := Vector3(_rand(1.12, 2.08), rim.y * 0.61, _rand(1.35, 2.3))
		_clump(ledge, size, _tint(STONE, _rand(0.71, 0.99)), 6)
		_clump(rim, Vector3(1.25, 0.61, 1.41), _tint(LEAF, _rand(0.83, 1.34)), 6, true)
		for j2 in 2:
			var p := Vector3(rim.x - side * _rand(0.8, 2.61), -0.45, rim.z + _rand(-1.0, 1.0))
			_clump(p, Vector3(1.12, 1.34, 1.23) * _rand(0.44, 1.24), _tint(STONE, _rand(0.57, 0.86)), 5)
		for k in 4:
			var t := _rand(0.08, 0.96)
			var pos := a.lerp(b, t).lerp(edge.lerp(end, t), 0.17 + 0.22 * k)
			pos.y -= 0.11
			_vista_growth(pos, far_bank, false)
		a = b
		edge = end


# Simplified distant crowns; no high silhouettes on the near bank.
func _vista_growth(p: Vector3, allow_tree: bool, distant: bool) -> void:
	var r := _rand(0.73, 1.45)
	if not allow_tree:
		var tint := _tint(LEAF if _rng.randf() < 0.7 else MOSS, _rand(0.73, 1.21))
		_clump(p, Vector3(1.62, 0.62, 1.41) * r, tint, 5, true)
		return
	var h := _rand(4.4, 9.3) if distant else _rand(3.57, 7.85)
	var style := _rng.randf()
	if style < 0.22:
		_clump(p, Vector3(1.73, 1.19, 1.83) * r, _tint(LEAF, _rand(0.7, 1.35)), 5, true)
		return
	if style < 0.48:
		var foliage := OCHRE if style < 0.273 else LEAF
		_rod(p - Vector3.UP * 0.26, p + Vector3.UP * h * 0.57, 0.23, 0.099, BARK, 4)
		_clump(p + Vector3.UP * h * 0.62, Vector3(0.32, 0.35, 0.32) * h, _tint(foliage, _rand(0.72, 1.24)), 6, true)
		return
	var col := _tint(PINE, _rand(0.74, 1.29))
	for k in 3:
		var base := p + Vector3.UP * h * (k * 0.251 - 0.025)
		var peak := base + Vector3.UP * h * 0.53
		var radius := h * (0.24 - 0.047 * k)
		var shade := _tint(col, 0.83 + k * 0.155)
		for j in 7:
			var dir := _horiz(TAU * j / 7.0 + k)
			var next := _horiz(TAU * (j + 1) / 7.0 + k)
			_tri(peak, base + dir * radius, base + next * radius, shade, dir)
