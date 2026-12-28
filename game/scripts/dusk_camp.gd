extends Node3D
## Merchant's camp. All distances in metres. The vendor stands at (0.5, 0, 1.3).
const Batch = preload("res://scripts/stonework.gd")
const OAK := Color("#9c6136")
const WALNUT := Color("#573326")
const HONEY := Color("#ce8747")
const IRON := Color("#323643")
const BRASS := Color("#e0a64a")
const RED := Color("#bb3926")
const CREAM := Color("#ffdfa2")
const TEAL := Color("#216066")
const AMBER := Color("#ffb132")
const FLAX := Color("#cca271")
const ASH := Color("#746859")
const UP := Vector3.UP
const X := Vector3.RIGHT
const Z := Vector3.BACK

var _fire: Node3D
var _glow: OmniLight3D
var _sparks: MeshInstance3D
var _time := 0.0


func build() -> void:
	for child in get_children():
		child.free()
	_time = 0.0
	_wagon(_group("CoveredWagon", Vector3(-.33, 0, -2.13)))
	_cargo(_group("Supplies", Vector3(2.29, 0, 1.69)))
	_lantern(_group("Waylamp", Vector3(2.87, 0, -.28)))
	_hearth(_group("Hearth", Vector3(-1.62, 0, 1.82)))


func _group(label: String, pos: Vector3) -> Node3D:
	var part := Node3D.new()
	part.name = label
	part.position = pos
	add_child(part)
	return part


func _tri(shape: Batch, a: Vector3, b: Vector3, c: Vector3, outward: Vector3, col: Color) -> void:
	var n := (c - a).cross(b - a).normalized()
	if n.dot(outward) < 0:
		n = -n
		var swap := b
		b = c
		c = swap
	shape.tool.set_normal(n)
	shape.tool.set_color(col)
	shape.tool.add_vertex(a)
	shape.tool.add_vertex(b)
	shape.tool.add_vertex(c)
	shape.count += 1


func _tube(shape: Batch, a: Vector3, b: Vector3, r: float, tip: float, col: Color, sides := 9) -> void:
	var axis := (b - a).normalized()
	var u := axis.cross(X if absf(axis.x) < .85 else UP).normalized()
	var v := axis.cross(u)
	var last := u
	for j in range(1, sides + 1):
		var next := u * cos(TAU * j / sides) + v * sin(TAU * j / sides)
		shape.face(a + last * r, a + next * r, b + next * tip, b + last * tip, (last + next).normalized(), col)
		_tri(shape, b, b + next * tip, b + last * tip, axis, col)
		_tri(shape, a, a + next * r, a + last * r, -axis, col)
		last = next


func _radiant(shape: Batch, parent: Node3D, label: String) -> MeshInstance3D:
	shape.finish(parent, label)
	var part: MeshInstance3D = parent.get_node(label)
	part.material_override.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	return part


func _light(parent: Node3D, pos: Vector3, radius: float, power: float) -> OmniLight3D:
	var lamp := OmniLight3D.new()
	lamp.name = "WarmLight"
	lamp.position = pos
	lamp.light_color = Color("#ff9342")
	lamp.light_energy = power
	lamp.omni_range = radius
	lamp.shadow_enabled = false
	parent.add_child(lamp)
	return lamp


func _wagon(parent: Node3D) -> void:
	var body := Batch.new()
	body.block(Vector3(0,.93,0), Vector3(4.15,.21,1.94), WALNUT, .04)
	for side: int in [-1, 1]:
		var axle := X * 1.36 * side + UP * .723
		_tube(body, axle - Z * 1.28, axle + Z * 1.28, .109, .109, IRON)
		for face: int in [-1, 1]:
			_wheel(parent, axle + Z * 1.14 * face, side, face)
		for i in 3:
			body.block(Vector3(0,1.13 + .18 * i,.94 * side), Vector3(4.16,.175,.115), TEAL.lightened(.036 * i), .012)
		body.block(Vector3(0,1.62,side), Vector3(4.28,.12,.18), HONEY, .018)
		body.block(Vector3(0,1.046,side), Vector3(4.21,.065,.09), BRASS)
		for x: float in [-1.98,-1.04,1.04,1.98]:
			body.block(Vector3(x,1.68,side), Vector3(.124,1.30,.134), WALNUT, .011)
			body.block(Vector3(x,1.5,side * 1.075), Vector3(.127,.164,.048), BRASS, .012)
		for j in 7:
			body.block(Vector3(side * 2.01,1.68,(j-3)*.258), Vector3(.115,1.28,.25), OAK.lightened((j%3)*.06), .012)
		body.block(Vector3(side*2.087,1.65,0), Vector3(.08,.097,1.99), BRASS, .01)
		# A pair of shafts, a driver's bench and a low step.
		body.beam(Vector3(1.75,.93,side*.58), Vector3(3.50,.11,side*.58), .117, HONEY)
		body.block(Vector3(2.35,1.18,side*.54),Vector3(.12,.55,.094), OAK)
	body.block(Vector3(2.30,1.41,0),Vector3(.53,.143,1.51), WALNUT,.022)
	body.block(Vector3(2.38,1.50,0),Vector3(.36,.09,1.34), RED,.044)
	body.block(Vector3(2.82,.64,0),Vector3(.38,.103,1.27), OAK,.024)
	body.block(Vector3(0,1.955,-.94),Vector3(4.04,.68,.098),TEAL)
	body.finish(parent, "Chassis")
	_canopy(parent)
	_shop(parent)


func _wheel(parent: Node3D, pos: Vector3, side: int, face: int) -> void:
	var rim := Batch.new()
	for j in 16:
		var angle := TAU * j / 16.0
		var dir := Vector3(cos(angle),sin(angle),0)
		var basis := Basis(Z, angle)
		rim.block(dir * .633, Vector3(.126,.261,.158), OAK.lightened(.07*(j%2)), .012, basis)
		rim.block(dir * .702, Vector3(.052,.287,.183), IRON, .007, basis)
		if j % 2 == 0:
			rim.block(dir * .33, Vector3(.55,.064,.074), HONEY, .008, basis)
			rim.block(dir * .643 + Z * .084 * face, Vector3(.054,.052,.043), BRASS, .006, basis)
	_tube(rim, -Z * .11, Z * .11, .157, .157, WALNUT, 12)
	_tube(rim, Z * face * .105, Z * face * .176, .106, .076, BRASS, 10)
	var label := ("Front" if side > 0 else "Rear") + ("LeftWheel" if face > 0 else "RightWheel")
	rim.finish(parent, label)
	parent.get_node(label).position = pos


func _hoop(x: float, a: float) -> Vector3:
	return Vector3(x, 2.265 + 1.16 * sin(a), 1.113 * cos(a))


func _canopy(parent: Node3D) -> void:
	var cloth := Batch.new()
	var brass := Batch.new()
	# Nine stitched bands over curved timber hoops. The fabric billows slightly.
	for band in 9:
		var stripe := RED if band % 2 == 0 else CREAM
		var left := (band - 4.5) * .49
		for j in 16:
			var a := PI * j / 16.0
			var b := PI * (j + 1) / 16.0
			var n := Vector3(0,sin((a+b)*.5),cos((a+b)*.5))
			for half in 2:
				var x := left + half * .245
				var va := Vector3(0,sin(a),cos(a)) * .036
				var vb := Vector3(0,sin(b),cos(b)) * .036
				var lo := _hoop(x,a) + va * half
				var hi := _hoop(x+.245,a) + va * (1 - half)
				var next := _hoop(x+.245,b) + vb * (1 - half)
				var end := _hoop(x,b) + vb * half
				cloth.face(lo,hi,next,end,n,stripe)
			if band == 0 or band == 8:
				var side := -1 if band == 0 else 1
				var cx := float(side) * 2.20
				var c := Vector3(cx,2.26,0)
				_tri(cloth, c, _hoop(cx,a), _hoop(cx,b), X * side, TEAL)
				brass.beam(_hoop(cx,a),_hoop(cx,b),.081,BRASS)
		# A scalloped edge and gold piping above the open shop window.
		var p := Vector3(left,2.265,1.13)
		var end := Vector3(left,2.063,1.526)
		cloth.face(p,p+X*.49,end+X*.49,end,UP+Z,stripe)
		var bottom := end - UP * .137
		cloth.face(end,end+X*.49,bottom+X*.49,bottom,Z,stripe)
		var tip := bottom + X*.245 - UP*.123
		_tri(cloth,bottom,bottom+X*.49,tip,Z,stripe)
		brass.beam(bottom,tip,.024,BRASS)
		brass.beam(tip,bottom+X*.49,.024,BRASS)
	for s: int in [-1,1]:
		var hub := Vector3(s*2.226,2.705,0)
		_tube(brass,hub,hub+X*.033*s,.321,.321,BRASS,12)
		_tube(brass,hub+X*.034*s,hub+X*.046*s,.245,.245,RED,12)
		brass.block(hub + X*.062*s,Vector3(.042,.245,.245),CREAM,.0,Basis(X,PI/4))
		brass.block(Vector3(0,2.235,s*1.106),Vector3(4.48,.095,.089),OAK,.012)
	cloth.finish(parent,"StripedCanvas")
	brass.finish(parent,"CanopyTrim")


func _shop(parent: Node3D) -> void:
	var goods := Batch.new()
	goods.block(Vector3(0,1.954,.552), Vector3(4.01,.688,.096), WALNUT)
	goods.block(Vector3(0,1.65,1.116),Vector3(4.29,.097,.667),OAK,.016)
	for i in 9:
		var p := Vector3((i-4)*.20,1.70,1.303 if i%2 else 1.07)
		var glass := [Color("#2c9395"),Color("#7f395e"),Color("#ac7e21")]
		var col: Color = glass[i%3]
		_tube(goods,p,p+UP*.158,.075,.089,col)
		_tube(goods,p+UP*.158,p+UP*.204,.089,.033,col)
		_tube(goods,p+UP*.203,p+UP*.253,.033,.033,BRASS)
	for side: int in [-1,1]:
		for i in 3:
			var cloth := [CREAM,RED,TEAL]
			goods.block(Vector3(side*1.43,1.746+i*.084,1.077),Vector3(.58,.081,.48),cloth[i],.016)
	goods.finish(parent,"TradingCounter")


func _barrel(shape: Batch, p: Vector3, size: float) -> void:
	var low := p + UP * .49 * size
	var top := p + UP * .98 * size
	_tube(shape,p,low,.33*size,.402*size,OAK,12)
	_tube(shape,low,top,.402*size,.33*size,OAK,12)
	for h: float in [.13,.465,.81]:
		var r := (.418 - absf(.465-h)*.14)*size
		var start := p + UP * h * size
		_tube(shape,start,start+UP*.064*size,r,r,IRON,12)
	_tube(shape,top,top+UP*.024*size,.31*size,.31*size,HONEY,12)
	_tube(shape,top+X*.15*size,top+(X*.15+UP*.053)*size,.045,.045,WALNUT,7)


func _cargo(parent: Node3D) -> void:
	var supply := Batch.new()
	_barrel(supply, Vector3(-.31,0,-.70),1.07)
	_barrel(supply, Vector3(.54,0,-.44),.834)
	_barrel(supply, Vector3(.38,0,.40),.722)
	for i in 2:
		var p := Vector3(-.433,.34 + i*.666,.279)
		var basis := Basis(UP,-.15 + i*.4)
		supply.block(p,Vector3(.65,.65,.65),OAK,.019,basis)
		for side: int in [-1,1]:
			supply.block(p+basis.y*.325*side,Vector3(.699,.055,.699),HONEY,.014,basis)
			for k: int in [-1,1]:
				supply.block(p+basis.x*.318*side+basis.z*.318*k,Vector3(.071,.635,.071),WALNUT,.0,basis)
		supply.block(p+basis.z*.331,Vector3(.779,.072,.043),HONEY,.0,basis*Basis(Z,PI*.25))
	for j in 4:
		var p := Vector3((j-1.5)*.318,.16,1.317)
		_tube(supply,p-Z*.46,p+Z*.46,.146,.146,RED if j%2 else TEAL)
		for side: int in [-1,1]:
			_tube(supply,p+Z*.22*side,p+Z*.27*side,.156,.156,FLAX)
			_tube(supply,p+Z*.46*side,p+Z*.467*side,.10,.10,CREAM)
	supply.finish(parent,"CasksCratesAndBedrolls")


func _lantern(parent: Node3D) -> void:
	var pole := Batch.new()
	pole.block(UP*.13,Vector3(.46,.26,.46),ASH,.027)
	pole.block(UP*1.67,Vector3(.148,3.22,.148),WALNUT,.012)
	pole.block(UP*2.96-X*.38,Vector3(1.27,.125,.15),OAK,.012)
	pole.beam(UP*2.33,UP*2.916-X*.59,.102,OAK)
	for y: float in [.34,.48,2.67,3.107]:
		pole.block(UP*y,Vector3(.184,.084,.184),BRASS,.007)
	var c := Vector3(-.826,2.208,0)
	_tube(pole,c+UP*.30,c+UP*.685,.021,.021,IRON)
	_tube(pole,c+UP*.241,c+UP*.44,.346,.063,IRON,6)
	for side: int in [-1,1]:
		pole.block(c+UP*.252*side,Vector3(.438,.069,.438),BRASS,.02)
		for z: int in [-1,1]:
			pole.block(c+Vector3(side*.176,0,z*.176),Vector3(.035,.482,.035),IRON)
	pole.finish(parent,"LampFrame")
	var light := Batch.new()
	light.block(c,Vector3(.342,.439,.342),Color("#ffe688"),.028)
	_radiant(light,parent,"LanternGlass")
	_light(parent,c,3.42,2.26)


func _hearth(parent: Node3D) -> void:
	var bed := Batch.new()
	_tube(bed,Vector3.ZERO,UP*.058,.912,.875,Color("#52372f"),15)
	_tube(bed,UP*.058,UP*.07,.62,.65,Color("#392a2b"),11)
	for j in 13:
		var radial := Basis(UP,TAU*j/13.0)
		var stone := radial.x*.748+UP*.113
		bed.block(stone,Vector3(.301,.214+(j%3)*.04,.311),ASH.lightened((j%4)*.044),.062,radial*Basis(Z,.13*sin(j)))
	for j in 5:
		var dir := (Basis(UP,j * PI*.4)).x
		var start := dir*.546 + UP*.152
		_tube(bed,start,-dir*.242+UP*(.272+.051*j),.104,.084,WALNUT)
		_tube(bed,start,start+dir*.015,.086,.086,HONEY)
	bed.finish(parent,"StoneRingAndFuel")
	var stools := Batch.new()
	for j in 2:
		var pos := Vector3(-1.17,0,.624) if j == 0 else Vector3(.273,0,1.664)
		var dir := Vector3(.325,0,.902) if j == 0 else Vector3(.942,0,-.087)
		for n: int in [-1,1]:
			var foot := pos + dir * .462 * n
			_tube(stools,foot,foot+UP*.373,.134,.112,WALNUT)
		stools.block(pos+UP*.39,Vector3(1.45,.124,.39),OAK,.031,Basis(UP,-atan2(dir.z,dir.x)))
	stools.finish(parent,"Benches")
	_fire = Node3D.new()
	_fire.name = "Campfire"
	_fire.position = UP*.165
	parent.add_child(_fire)
	var flames := Batch.new()
	for j in 9:
		var d := Basis(UP,TAU*j/9.0).x
		var a := d*.287
		var b := d*.224 + UP*.30
		var c := d*.187 + UP*(.55+.21*sin(j*2.26))
		var col := Color("#ff6124") if j%2 else AMBER
		_tube(flames,a,b,.129,.157,col,5)
		_tube(flames,b,c,.157,.007,col,5)
	_tube(flames,UP*.068,UP*.58,.21,.243,Color("#ffdc57"),6)
	_tube(flames,UP*.58,UP*1.10+X*.126,.243,.004,Color("#fff093"),6)
	_radiant(flames,_fire,"Flames")
	var flecks := Batch.new()
	for i in 10:
		var at := Vector3(.254*cos(i*4.05),.76+.081*i,.183*sin(i*2.74))
		flecks.block(at,Vector3(.023,.056,.023),AMBER)
	_sparks = _radiant(flecks,_fire,"FlyingEmbers")
	_glow = _light(_fire,UP*.776,4.1,3.64)


func _process(dt: float) -> void:
	if not is_instance_valid(_fire):
		return
	_time = fmod(_time + dt, TAU*10)
	var pulse := sin(_time*9.1)*.082 + sin(_time*14.3)*.041
	_fire.scale.y = 1.0 + pulse
	_fire.rotation.y = sin(_time*3.4)*.34
	_glow.light_energy = 3.64 + pulse*4.2
	_sparks.position.y = sin(_time*5.2)*.165
	_sparks.rotation.y = _time*1.6
