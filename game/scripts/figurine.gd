extends Node3D
## Low-poly figures in metres. Author all geometry in one rest pose, then
## bake it into the local space of the moving piece that owns it.

const BRASS := Color("d19a4e")
const GOLD := Color("ffda82")
const IRON := Color("526276")
const STEEL := Color("a0afbb")
const HIDE := Color("784333")
const LEATHER := Color("3c2622")
const BOOT := Color("382b26")
const DARK := Color("261f23")
const GREEN := Color("167358")
const MOSS := Color("125142")
const RED := Color("aa3030")
const WINE := Color("692333")
const CAPTAIN_SKIN := Color("bc7858")
const HEAD_PIVOT := Vector3(0, 1.49, 0)
const NOSTRIL := Vector3(-.012, 1.589, -.207)
const LINEN := Color("f2dfb8")
const COTTON := Color("fff8e9")
const EMBER := Vector3(.56, 1.86, -.41)

var _chest: MeshInstance3D
var _head: MeshInstance3D
var _cape: MeshInstance3D
var _arms: Array[MeshInstance3D] = []
var _thighs: Array[MeshInstance3D] = []
var _shins: Array[MeshInstance3D] = []
var _flame: MeshInstance3D
var _light: OmniLight3D
var _ranger: bool
var _captain: bool
var _underdressed := false
var _walking := false
var _reach_left := 0.0
var _flinch_left := 0.0
var _speed := 0.0
var _phase := 0.0
var _time := 0.0

var _surface := SurfaceTool.new()
var _part: MeshInstance3D
var _origin: Vector3
var _material := StandardMaterial3D.new()


func build(kind: String) -> void:
	_ranger = kind == "ranger"
	_captain = kind == "shield"
	_time = {"ranger": 0.0, "shield": 1.7, "torch": 2.6}.get(kind, 0.0)
	_material.vertex_color_use_as_albedo = true
	_material.vertex_color_is_srgb = true
	_material.roughness = .75
	_build_pose()


func set_underdressed(enabled: bool) -> void:
	if not _captain or _underdressed == enabled:
		return
	_underdressed = enabled
	_chest.free()
	for thigh in _thighs:
		thigh.free()
	_arms.clear()
	_thighs.clear()
	_shins.clear()
	_build_pose()


func _build_pose() -> void:
	_chest = _begin(self, Vector3(0, .91, 0))
	if _underdressed:
		_undershirt()
	else:
		_tunic()
	if _ranger:
		_quiver()
	_finish()

	_head = _begin(_chest, HEAD_PIVOT)
	_face()
	_finish()
	if _ranger:
		_cape = _begin(_chest, Vector3(0, 1.42, .12))
		_cloak()
		_finish()
	for side in [-1.0, 1.0]:
		if _underdressed:
			_linen_leg(side)
			_bare_arm(side)
		else:
			_leg(side)
			_arm(side)


func set_walking(active: bool) -> void:
	_walking = active


func reach() -> void:
	_reach_left = 1.0


func nostril_transform() -> Transform3D:
	return _head.global_transform.translated_local(NOSTRIL - HEAD_PIVOT)


func flinch() -> void:
	_flinch_left = .85


func _process(delta: float) -> void:
	if not _chest:
		return
	_time += delta
	_reach_left = maxf(_reach_left-delta,0.0)
	var reach_amount := smoothstep(0.0,.38,minf(_reach_left,1.0-_reach_left))
	_speed = move_toward(_speed, 1.0 if _walking else 0.0, delta * 7.0)
	_phase += delta * 10.5 * _speed
	var breath := sin(_time * 2.3)
	var step := sin(_phase) * _speed
	_chest.rotation = Vector3(-.07 * _speed - .18 * reach_amount, .095 * step, -.035 * step)
	_head.rotation = Vector3(.025 * breath, .10 * sin(_time * 1.28) - .07 * step, 0)
	if _flinch_left > 0.:
		_flinch_left = maxf(0., _flinch_left - delta)
		var recoil := smoothstep(0., .14, .85 - _flinch_left) * smoothstep(0., .54, _flinch_left)
		_chest.rotation.x += .13 * recoil
		_head.rotation.x += .29 * recoil
		_head.rotation.z = .075 * recoil
	# Lower the hips as the stance widens. Use whichever sole reaches farther
	# down, accounting for its changing heel/toe contact during the stride.
	var hip_height := 0.0
	for i in range(2):
		var s := 1.0 if i == 0 else -1.0
		var lift := maxf(0.0, cos(_phase) * s) * _speed
		var thigh := s * step * .53 + .56 * lift
		var shin := thigh - 1.16 * lift
		_thighs[i].rotation.x = thigh
		_shins[i].rotation.x = shin - thigh
		var knee := .41 * cos(thigh) - .04 * sin(thigh)
		var sole := .49 * cos(shin) + sin(shin) * (.148 if shin > 0 else -.176)
		hip_height = maxf(hip_height, knee + sole)
		var swing := .14 if i == 1 else .40
		_arms[i].rotation.x = -s * step * swing + .025 * breath + (1.35 if i==0 else .66)*reach_amount
	for thigh in _thighs:
		thigh.position.y = hip_height
	_chest.position.y = hip_height + .01 + .006 * breath
	if _cape:
		_cape.rotation.x = -.14 * _speed - .065 * abs(step) + .018 * breath
		_cape.rotation.z = -.065 * step
	if _flame:
		var flicker := sin(17.0 * _time) * .12 + sin(29.0 * _time) * .08
		_flame.scale.y = 1.0 + flicker
		_flame.rotation.z = .12 * sin(9.0 * _time)
		_light.light_energy = 2.6 + 3.0 * flicker


# Each rigid part needs just one mesh and one material, including accessories.
func _begin(parent: Node3D, pivot: Vector3) -> MeshInstance3D:
	_part = MeshInstance3D.new()
	parent.add_child(_part)
	_origin = pivot
	_part.position = pivot
	while parent != self:
		_part.position -= parent.position
		parent = parent.get_parent()
	_surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	return _part


func _finish() -> void:
	_part.mesh = _surface.commit()
	_part.material_override = _material


func _tri(a: Vector3, b: Vector3, c: Vector3, color: Color) -> void:
	_surface.set_color(color)
	_surface.set_normal((c - a).cross(b - a).normalized())
	_surface.add_vertex(a - _origin)
	_surface.add_vertex(b - _origin)
	_surface.add_vertex(c - _origin)


func _quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, color: Color) -> void:
	_tri(a, b, c, color)
	_tri(a, c, d, color)


func _ring(center: Vector3, lateral: Vector3, back: Vector3, count: int) -> PackedVector3Array:
	var points := PackedVector3Array()
	for i in range(count):
		var t := TAU * i / count
		points.append(center + lateral * sin(t) - back * cos(t))
	return points


func _join(a: PackedVector3Array, b: PackedVector3Array, color: Color) -> void:
	for i in range(a.size()):
		_quad(a[i-1], a[i], b[i], b[i-1], color)


# Rows describe height, side radius, depth radius and optional offset along Z.
func _profile(x: float, z: float, rows: Array, color: Color, count := 10) -> void:
	var last: PackedVector3Array
	for j in range(rows.size()):
		var r: Array = rows[j]
		var center := Vector3(x, r[0], z + (r[3] if r.size() > 3 else 0.0))
		var ring := _ring(center, Vector3.RIGHT * r[1], Vector3.BACK * r[2], count)
		if j > 0:
			_join(last, ring, color)
		for i in range(count):
			if j == 0:
				_tri(center, ring[i], ring[i-1], color)
			elif j == rows.size() - 1:
				_tri(center, ring[i-1], ring[i], color)
		last = ring


func _rod(a: Vector3, b: Vector3, r: float, end: float, color: Color, n := 7) -> void:
	var axis := (b - a).normalized()
	var u := axis.cross(Vector3.BACK if abs(axis.z) < .9 else Vector3.DOWN).normalized()
	var v := u.cross(axis)
	var low := _ring(a, u*r, v*r, n)
	var high := _ring(b, u*end, v*end, n)
	_join(low, high, color)
	for i in range(n):
		_tri(a, low[i], low[i-1], color)
		_tri(b, high[i-1], high[i], color)


func _leg(s: float) -> void:
	var x := s * .143
	var thigh := _begin(self, Vector3(s * .115, .9, 0))
	_thighs.append(thigh)
	_rod(Vector3(s*.105, .91, 0), Vector3(x, .478, -.04), .123, .082, DARK, 9)
	_finish()
	_shins.append(_begin(thigh, Vector3(x, .49, -.04)))
	_profile(x, 0, [[.083,.077,.081], [.325,.094,.099], [.48,.08,.085,-.04]], BOOT, 8)
	_profile(x, -.021, [[.354,.093,.099],[.418,.107,.113]], HIDE, 8)
	_profile(x, -.028, [[.411,.107,.113],[.426,.107,.113]], BRASS, 8)
	_profile(x, -.097, [[.415,.035,.046],[.478,.087,.066],[.54,.063,.041]], HIDE if _ranger else IRON, 8)
	_profile(x, 0, [[.012,.093,.16,-.054],[.075,.094,.159,-.056],[.123,.076,.094]], BOOT, 8)
	_profile(x, -.054, [[0,.095,.162],[.03,.096,.163]], DARK, 8)
	_profile(x, 0, [[.122,.084,.099],[.155,.085,.099]], HIDE, 8)
	_finish()


func _undershirt() -> void:
	_profile(0, 0, [[.79,.207,.145],[.90,.229,.161],[.98,.202,.146]], COTTON, 12)
	_profile(0, 0, [[.934,.226,.169],[.985,.214,.155]], Color("aaa798"), 12)
	_profile(0, 0, [[.98,.22,.163],[1.079,.186,.14],[1.293,.243,.161],
		[1.398,.226,.124],[1.437,.15,.095]], LINEN, 12)
	_profile(0, 0, [[1.39,.087,.083],[1.576,.089,.08]], CAPTAIN_SKIN)
	_profile(0, 0, [[1.415,.149,.115],[1.437,.122,.102]], COTTON, 12)
	for s in [-1.0,1.0]:
		_rod(Vector3(s*.177,1.334,-.085),Vector3(s*.177,1.427,0),.047,.039,LINEN)
		_rod(Vector3(0,.958,-.172),Vector3(s*.046,.887,-.17),.01,.007,BOOT)


func _linen_leg(s: float) -> void:
	var x := s*.143
	var thigh := _begin(self, Vector3(s*.115,.9,0))
	_thighs.append(thigh)
	_rod(Vector3(x,.677,-.019),Vector3(x,.466,-.04),.096,.073,CAPTAIN_SKIN,9)
	_profile(s*.121,0,[[.64,.139,.141,-.029],[.83,.132,.154],[.945,.103,.129]], COTTON, 10)
	_profile(s*.121,-.028,[[.643,.14,.142],[.668,.141,.143]],Color("adb9c2"),10)
	_finish()
	_shins.append(_begin(thigh,Vector3(x,.49,-.04)))
	_profile(x, 0, [[.064,.053,.065],[.187,.055,.058],[.34,.081,.088],
		[.45,.077,.078,-.037],[.527,.071,.069,-.038]], CAPTAIN_SKIN, 9)
	_profile(x, 0, [[0,.072,.138,-.055],[.06,.078,.143,-.057],
		[.109,.053,.071,-.006]],CAPTAIN_SKIN,9)
	_finish()


func _bare_arm(s: float) -> void:
	var shoulder := Vector3(s*.245,1.355,0)
	var elbow := Vector3(s*.37,1.145,.023)
	var hand := Vector3(s*.43,1.335,-.219)
	_arms.append(_begin(_chest,shoulder))
	_profile(shoulder.x,0,[[1.285,.085,.083],[1.358,.092,.095],[1.421,.043,.05]],CAPTAIN_SKIN)
	_rod(shoulder,elbow,.094,.068,CAPTAIN_SKIN,9)
	_rod(elbow,elbow.lerp(hand,.32),.067,.076,CAPTAIN_SKIN)
	_rod(elbow.lerp(hand,.32),hand,.076,.044,CAPTAIN_SKIN)
	_rod(hand,hand+Vector3(s*.023,.099,-.061),.06,.057,CAPTAIN_SKIN,8)
	_rod(hand,hand+Vector3(-s*.056,.061,-.024),.026,.02,CAPTAIN_SKIN)
	_finish()


func _tunic() -> void:
	var coat := HIDE if _ranger else RED
	_profile(0, 0, [[.66,.287,.21],[.89,.238,.174],[1.07,.188,.144],
		[1.31,.25,.17],[1.405,.239,.132],[1.465,.113,.106]], coat, 12)
	_profile(0, 0, [[.65,.29,.214],[.706,.284,.209]], LEATHER if _ranger else WINE, 12)
	_profile(0, 0, [[.669,.292,.216],[.684,.29,.214]], BRASS, 12)
	# Baldric, belt and a brass clasp.
	_quad(Vector3(-.203,1.395,-.091), Vector3(-.128,1.404,-.143),
		Vector3(.159,1.037,-.107), Vector3(.078,1.036,-.153), LEATHER)
	_rod(Vector3(-.179,1.4,-.111),Vector3(.121,1.028,-.142),.044,.039,LEATHER)
	_profile(0, 0, [[.94,.242,.181],[1.04,.222,.168]], LEATHER, 12)
	_rod(Vector3(0,.991,-.157),Vector3(0,.991,-.194),.058,.057,BRASS,6)
	_rod(Vector3(0,.991,-.19),Vector3(0,.991,-.203),.034,.028,DARK,6)
	_profile(-.209, -.113, [[.808,.062,.044],[.93,.082,.055],[1.004,.062,.042]], HIDE, 8)
	_profile(-.209, -.115, [[.911,.084,.058],[.97,.082,.057]], LEATHER, 8)
	_rod(Vector3(-.209,.927,-.155), Vector3(-.209,.927,-.18), .016,.014, BRASS)
	_profile(0, 0, [[1.387,.097,.09],[1.57,.088,.084]], DARK)
	var scarf := GREEN if _ranger else (WINE if _captain else Color("ce662e"))
	_profile(0, 0, [[1.34,.212,.186],[1.417,.335,.19],[1.49,.158,.143]], scarf, 12)
	_profile(0, 0, [[1.424,.182,.162],[1.503,.167,.162],[1.532,.128,.132]], MOSS if _ranger else scarf, 12)
	_rod(Vector3(0,1.387,-.156),Vector3(0,1.387,-.209),.057,.05,BRASS,8)
	_rod(Vector3(0,1.387,-.208),Vector3(0,1.387,-.231),.032,.013,GOLD,4)


func _face() -> void:
	var skin := Color("df9e75") if not _captain else CAPTAIN_SKIN
	_profile(0, -.041, [[1.5,.054,.065,-.029],[1.55,.099,.098,-.021],
		[1.619,.122,.123],[1.738,.116,.122],[1.767,.09,.086]], skin, 12)
	if _captain:
		_profile(0, -.183, [[1.585,.023,.017,-.003],[1.599,.032,.031],
			[1.617,.021,.023,.008],[1.645,.014,.018,.03]],skin,8)
		for sign_x in [-1.,1.]:
			var opening := Vector3(sign_x * absf(NOSTRIL.x),NOSTRIL.y,NOSTRIL.z)
			_rod(opening + Vector3(0,.006,.009),opening,.007,.006,DARK,6)
	else:
		_rod(Vector3(0,1.633,-.152),Vector3(0,1.592,-.192),.013,.019,skin,5)
	for s in [-1.0, 1.0]:
		_rod(Vector3(s*.032,1.636,-.162),Vector3(s*.074,1.638,-.147),.009,.007,DARK,5)
		_rod(Vector3(s*.023,1.655,-.166),Vector3(s*.085,1.671,-.14),.011,.01,LEATHER,5)
	_rod(Vector3(-.027,1.553,-.161),Vector3(.027,1.553,-.161),.005,.005,WINE,5)
	if _ranger:
		# Deep cowl with a raised trim around the open face.
		var last: PackedVector3Array
		for row in [[.20,.061,.052,1.613], [.084,.179,.171,1.65],
				[-.084,.192,.191,1.654], [-.189,.164,.172,1.66],
				[-.205,.155,.164,1.662], [-.21,.141,.153,1.661],
				[-.134,.106,.119,1.628]]:
			var center := Vector3(0,row[3],row[0])
			var ring := _ring(center, Vector3.RIGHT * row[1], Vector3.UP * row[2], 12)
			for i in range(ring.size()):
				ring[i].z -= (ring[i].y - 1.65) * .34
			if last.is_empty():
				for i in range(12):
					_tri(center,ring[i],ring[i-1],MOSS)
			else:
				var c := GREEN if row[0] > -.21 else BRASS
				_join(last, ring, MOSS if row[0] == -.134 else c)
			last = ring
		for s in [-1.0, 1.0]:
			_rod(Vector3(s*.105,1.694,-.11),Vector3(s*.115,1.482,-.147),.043,.016,LEATHER)
	elif _captain:
		_profile(0, -.069, [[1.438,.048,.061],[1.525,.121,.116],[1.575,.118,.104]], LEATHER)
		if _underdressed:
			_profile(0,.042,[[1.528,.11,.065],[1.68,.145,.097],[1.764,.09,.075]],LEATHER)
			_profile(0,-.025,[[1.688,.135,.15],[1.768,.148,.147],[1.818,.074,.072]],LEATHER)
			_rod(Vector3(-.12,1.691,-.106),Vector3(.075,1.771,-.124),.018,.048,HIDE)
			for s in [-1.0,1.0]:
				_profile(s*.12,-.023,[[1.57,.022,.032],[1.652,.029,.042]],skin,7)
				_rod(Vector3(s*.102,1.54,-.083),Vector3(s*.124,1.709,-.084),.028,.031,LEATHER)
				_rod(Vector3(0,1.58,-.174),Vector3(s*.079,1.552,-.152),.019,.013,DARK)
			_rod(Vector3(0,1.546,-.178),Vector3(0,1.546,-.19),.024,.018,DARK,8)
		else:
			_helmet()
	else:
		_profile(0, .036, [[1.505,.135,.099],[1.699,.151,.137],[1.772,.111,.124]], LEATHER)
		_profile(0, -.039, [[1.684,.148,.154],[1.782,.156,.147],[1.812,.09,.094]], HIDE)
		_rod(Vector3(-.14,1.691,-.118),Vector3(.093,1.758,-.142),.018,.058,HIDE)


func _helmet() -> void:
	_profile(0, 0, [[1.667,.184,.207,-.017],[1.734,.169,.167],
		[1.815,.107,.113],[1.867,.022,.022]], STEEL, 12)
	_profile(0, -.018, [[1.662,.191,.211],[1.687,.188,.201]], IRON, 12)
	_profile(0, -.018, [[1.68,.193,.208],[1.695,.19,.202]], BRASS, 12)
	for s in [-1.0, 1.0]:
		_profile(s*.135, 0, [[1.505,.042,.097],[1.682,.046,.126]], IRON, 6)
	_rod(Vector3(0,1.688,-.211),Vector3(0,1.825,-.106),.019,.017,BRASS)
	_rod(Vector3(0,1.825,-.106),Vector3(0,1.865,0),.017,.012,BRASS)


func make_gear_pile() -> Node3D:
	var pile := Node3D.new()
	pile.name = "WatchGear"
	var cloth := _begin(self,Vector3.ZERO)
	_profile(0,0,[[0,.53,.32],[.058,.561,.363],[.105,.482,.354],[.184,.324,.289]],WINE,12)
	_profile(0,0,[[.071,.568,.378],[.096,.557,.374]],BRASS,12)
	_profile(0,0,[[.094,.562,.374],[.148,.51,.356],[.219,.32,.218]],RED,12)
	_profile(.373,-.148,[[.106,.158,.173],[.255,.148,.139],[.35,.06,.055]],STEEL,9)
	_profile(.373,-.148,[[.136,.159,.173],[.171,.161,.176]],IRON,9)
	_profile(.373,-.148,[[.167,.162,.177],[.183,.159,.172]],BRASS,9)
	_finish()
	cloth.reparent(pile,false)
	var shield := _begin(self,Vector3.ZERO)
	_shield(Vector3(-.02,0,.102))
	_finish()
	shield.reparent(pile,false)
	shield.position = Vector3(-.211,.256,-.02)
	shield.rotation = Vector3(1.571,.368,.19)
	var helm := _begin(self,Vector3.ZERO)
	_origin = Vector3(0,1.505,0)
	_helmet()
	_finish()
	helm.reparent(pile,false)
	helm.position = Vector3(.276,.143,.172)
	helm.rotation.y = -2.67
	return pile


func _cloak() -> void:
	var last: PackedVector3Array
	for row in [[.29,.409,.389],[.339,.41,.376],[.359,.407,.369],
			[.793,.335,.257],[1.254,.312,.183],[1.422,.284,.141],[1.48,.151,.118]]:
		var edge := PackedVector3Array()
		for i in range(13):
			var t := (i - 6) / 6.0
			var folds: float = .033 * (i % 2) * (1.55 - row[0])
			edge.append(Vector3(t * row[1], row[0] + .065 * t*t, row[2] - .126*t*t + folds))
		if not last.is_empty():
			var color := BRASS if row[0] == .359 else (MOSS if row[0] < .359 else GREEN)
			for i in range(12):
				_quad(last[i+1],last[i],edge[i],edge[i+1],color)
				_quad(last[i],last[i+1],edge[i+1],edge[i],MOSS)
		last = edge


func _quiver() -> void:
	var mouth := Vector3(-.223,1.509,.245)
	var axis := Vector3(-.46,.884,-.091).normalized()
	_rod(mouth-axis*.655, mouth, .075,.11, LEATHER, 10)
	for d in [0.0, .088, .595]:
		_rod(mouth-axis*(d+.024), mouth-axis*d, .114-.05*d,.114-.05*d, BRASS, 10)
	for i in range(6):
		var a := Vector3(cos(i*2.4),0,sin(i*2.4))
		var start := mouth + a*.057
		var tip := start + axis*(.228 + .026 * (i%3)) + a*.053
		_rod(start,tip,.008,.008,HIDE,5)
		_rod(tip-axis*.091,tip,.009,.025,Color("f2dcb1"),4)


func _arm(s: float) -> void:
	var shoulder := Vector3(s*.248,1.36,0)
	var elbow := Vector3(s*.331,1.101,.026)
	var hand := Vector3(.407 if _ranger and s > 0 else s*.358,.92,-.169)
	var raised := s > 0 and not _ranger
	if raised:
		elbow = Vector3(.347,1.105,-.013)
		hand = Vector3(.379,1.03,-.269) if _captain else Vector3(.445,1.297,-.28)
	_arms.append(_begin(_chest, shoulder))
	_rod(shoulder,elbow,.107,.071,Color("c69f72") if _ranger else WINE)
	var trim := HIDE if _ranger else IRON
	_profile(shoulder.x,0,[[1.22,.147,.138],[1.337,.143,.138],[1.404,.091,.103],
		[1.427,.04,.046]],MOSS if _ranger else STEEL,8)
	_profile(shoulder.x,0,[[1.217,.148,.139],[1.252,.15,.142]],trim,8)
	_profile(shoulder.x,0,[[1.223,.15,.141],[1.236,.151,.143]],BRASS,8)
	_rod(elbow,hand,.089,.047,trim,8)
	for t in [.125,.731]:
		var r: float = .096 - t*.045
		_rod(elbow.lerp(hand,t),elbow.lerp(hand,t+.08),r,r-.003,BRASS,8)
	_profile(hand.x,hand.z,[[hand.y-.074,.042,.043],[hand.y-.033,.063,.066],
		[hand.y+.049,.059,.067],[hand.y+.075,.042,.043]],LEATHER,8)
	if s < 0:
		if not _ranger:
			_sword(hand)
	elif _ranger:
		_bow(hand)
	elif _captain:
		_shield(hand)
	else:
		_torch(hand)
	_finish()
	if raised and not _captain:
		_fire()


func _sword(hand: Vector3) -> void:
	var axis := Vector3(-.25,-.76,-.61).normalized()
	var hilt := hand + axis*.129
	var crosspiece := Vector3(.955,-.296,0)*.13
	_rod(hand-axis*.145,hilt,.027,.024,HIDE)
	_rod(hand-axis*.158,hand-axis*.105,.031,.036,BRASS)
	_rod(hilt-crosspiece,hilt+crosspiece,.022,.022,BRASS)
	_rod(hilt,hilt+axis*.634,.049,.03,STEEL,4)
	_rod(hilt+axis*.634,hilt+axis*.729,.03,.002,STEEL,4)


func _bow(hand: Vector3) -> void:
	var axis := Vector3(-.077,.635,-.77).normalized()
	var bend := Vector3(.01,-.77,-.635).normalized()
	var middle := hand - bend*.168
	for s in [-1.0, 1.0]:
		var last := hand
		for row in [[.112,0,.024,.023],[.157,.017,.03,.024],[.364,.023,.022,.02],
				[.522,-.039,.02,.018],[.65,-.145,.017,.012],[.724,-.168,.013,.008]]:
			var end: Vector3 = hand + s * row[0] * axis + row[1] * bend
			var c := BRASS if row[0] == .157 or row[0] == .724 else HIDE
			_rod(last,end,row[2],row[3],c)
			last = end
		_rod(last,middle,.004,.004,Color("efcd97"),4)


func _shield(hand: Vector3) -> void:
	var center := hand + Vector3(.02,0,-.102)
	var outer := Vector3(.36,0,-.933).normalized()
	var right := outer.cross(Vector3.UP)
	_rod(center-outer*.071,center,.375,.383,BRASS,16)
	_rod(center-outer*.076,center-outer*.068,.346,.346,HIDE,16)
	_rod(center,center+outer*.018,.358,.355,WINE,16)
	center += outer*.019
	for i in range(8):
		var angle := i * PI/4.0
		var point := center + (right*sin(angle) + Vector3.UP*cos(angle)) * (.322 if i%2 == 0 else .246)
		var width := (right*cos(angle) - Vector3.UP*sin(angle))*.064
		_tri(center+width,point,center-width,BRASS)
	_rod(center,center+outer*.048,.128,.081,BRASS,12)
	_rod(center+outer*.045,center+outer*.091,.084,.033,STEEL,12)


func _torch(hand: Vector3) -> void:
	var axis := (EMBER - hand).normalized()
	_rod(hand-axis*.25,EMBER,.024,.047,HIDE)
	_rod(EMBER-axis*.219,EMBER,.047,.093,DARK,8)
	for t in [0.0,.093,.184]:
		_rod(EMBER-axis*(t+.028),EMBER-axis*t,.1-.21*t,.103-.21*t,BRASS,8)


func _fire() -> void:
	_flame = _begin(_arms[1], EMBER)
	_profile(EMBER.x,EMBER.z,[[1.829,.058,.064],[1.951,.102,.099],
		[2.11,.057,.059,.035],[2.265,.006,.006,-.013]], Color("ff751c"),7)
	_rod(EMBER,EMBER+Vector3(-.126,.23,.022),.085,.004,Color("ff9c20"),6)
	_rod(EMBER,EMBER+Vector3(.124,.268,.037),.082,.004,Color("ff9c20"),6)
	_profile(EMBER.x,EMBER.z,[[1.854,.08,.081],[1.94,.113,.111],
		[2.099,.014,.027,-.079]], Color("fff3a4"),7)
	_finish()
	var fire := StandardMaterial3D.new()
	fire.vertex_color_use_as_albedo = true
	fire.vertex_color_is_srgb = true
	fire.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_flame.material_override = fire
	_flame.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_light = OmniLight3D.new()
	_flame.add_child(_light)
	_light.position.y = .13
	_light.light_color = Color("ff9c4c")
	_light.omni_range = 5.4
