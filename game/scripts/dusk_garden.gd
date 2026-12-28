extends "res://scripts/landscape.gd"
## A courtyard in metres. Keep distinct silhouettes in their own scene nodes.
const Batch = preload("res://scripts/stonework.gd")
const MASON := Color("817e79")
const PALE := Color("b7a98f")
const POND := Vector3(0,0,.6)
const INK := Color("25343c")
const GEM := Color("66fff1")
var sparks := []
var elapsed := 0.0
var orrery: Node3D

func plant() -> void:
	_rng.seed = 70341
	_lit = StandardMaterial3D.new()
	_lit.vertex_color_use_as_albedo = true
	_lit.vertex_color_is_srgb = true
	_lit.roughness = .91
	_lit.cull_mode = BaseMaterial3D.CULL_DISABLED
	_glow = StandardMaterial3D.new()
	_glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_glow.cull_mode = BaseMaterial3D.CULL_DISABLED
	_glow.albedo_color = Color("ffe1a3")*1.45
	_ground()
	_terrace()
	_pool()
	_bower()
	_pier()
	_boundary()
	_forest()
	_lights()

func _ground() -> void:
	var b := Batch.new()
	b.block(Vector3(12,-2.05,0),Vector3(44,3.94,66),Color("463d34"))
	b.block(Vector3(12,-.051,0),Vector3(44,.095,66),Color("56683f"))
	b.finish(self,"Ground")
	# Separate paving stones and worn paths outside the formal plaza.
	for row in range(-8,33):
		for col in range(-15,17):
			var p := Vector3((col+.5*(row%2))*.676,.008,row*.557)
			if p.x < -9.7 or p.distance_to(POND)<3.72:
				continue
			var path := minf(absf(p.x)-1.28,absf(p.z-.8+.35*minf(p.x,0.))-1)
			if p.x>4.4:
				path = maxf(path,p.x-5.6)
			if path>_rand(-.3,.67):
				continue
			if path>-.43 and _rng.randf()<.27:
				continue
			var colr := _tint(Color("918777") if path<-.54 else Color("766e58"),_rand(.78,1.16))
			_box(p,Vector3(_rand(.587,.662),_rand(.03,.063),_rand(.49,.546)),colr,Basis(Vector3.UP,_rand(-.054,.054)))
	_flush("Road")
	# Carpet of small clover, leaves and irregular stone flecks.
	for i in 1900:
		var p := Vector3(_rand(-9.94,14.),.007,_rand(-10.,14.))
		if p.distance_to(POND)<3.66:
			continue
		var s := _rand(.04,.27)
		var tint := _tint(Color("72844b"),_rand(.73,1.14))
		if i%5==0:
			tint = Color("c99744")
		_box(p,Vector3(s,.006,s*.52),tint,Basis(Vector3.UP,_rand(0,TAU)))
	_flush("Turf",false)
	for i in 440:
		var p := Vector3(_rand(-9.87,12.8),0,_rand(-9.,12.))
		if p.distance_to(POND)<3.9 or absf(p.x)<1.8 or (p.x>4.2 and p.z>-3.8 and p.z<5.6):
			continue
		if absf(p.z-.8+.35*minf(0,p.x))<1.42:
			continue
		_blades(p,_rand(.08,.28),_tint(LEAF,_rand(1.,1.65)))
		if i%8==0:
			_fern(p,_rand(.27,.58))
		if i%9==0:
			_flowers(p,[Color("c5a5e1"),Color("e6b24b"),Color("e7dcd2")][i%4 if i%4<3 else 0])
	_flush("Garden",false)

func _terrace() -> void:
	var b := Batch.new()
	b.block(Vector3(0,.48,-9.25),Vector3(12,1.,8.85),MASON,.09)
	for j in 3:
		for i in 12:
			b.block(Vector3(-5.5+i,.16+j*.31,-4.79),Vector3(.985,.3,.44),_tint(MASON,_rand(.79,1.22)),.035)
	for k in 2:
		for j in 15:
			b.block(Vector3((j-7)*.8,.994,-4.88-k*.65),Vector3(.794,.111,.64),_tint(PALE,_rand(.84,1.06)),.04)
	for i in 6:
		var y := 1.05*(i+1)/6.
		b.block(Vector3(0,y*.5,-3.19-i*.279),Vector3(4.25,y,.295),_tint(PALE,_rand(.88,1.01)),.025)
	for side:float in [-1.,1.]:
		b.block(Vector3(2.32*side,.55,-4.03),Vector3(.42,.44,2.24),MASON,.06,Basis(Vector3.RIGHT,.55))
		for i in 4:
			b.block(Vector3(side*(2.92+i*.87),1.21,-4.99),Vector3(.85,.36,.44),MASON,.04)
		for n in 2:
			var base := Vector3(side*(5.62 if n else 2.34),1.05 if n else 0.,-4.88 if n else -3.29)
			_beacon("StepLamp%d%s"%[n,"E" if side>0 else "W"],base,1.08 if n else 1.24)
	b.finish(self,"Stairs")

func _light(parent: Node3D,p:Vector3, color:Color,power:float,r:float) -> void:
	var l := OmniLight3D.new()
	l.position = p
	l.light_color = color
	l.light_energy = power
	l.omni_range = r
	l.omni_attenuation = 1.22
	parent.add_child(l)

func _orb(parent:Node3D,p:Vector3,col:Color,r:float) -> MeshInstance3D:
	var obj := MeshInstance3D.new()
	var g := SphereMesh.new()
	g.radius = r
	g.height = r*2
	g.radial_segments = 10
	g.rings = 5
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = col
	mat.emission_enabled = true
	mat.emission = col
	mat.emission_energy_multiplier = 1.55
	obj.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	obj.material_override = mat
	obj.mesh = g
	parent.add_child(obj)
	obj.position = p
	return obj

func _beacon(id:String,base:Vector3,height:float) -> void:
	var here := Node3D.new()
	here.name = id
	add_child(here)
	here.position = base
	var b := Batch.new()
	b.block(Vector3(0,.12,0),Vector3(.77,.24,.77),MASON,.045)
	b.block(Vector3(0,height*.5,0),Vector3(.54,height,.54),MASON.darkened(.14),.065)
	b.block(Vector3(0,height-.28,0),Vector3(.6,.12,.6),GOLD,.02)
	b.block(Vector3(0,height-.11,0),Vector3(.76,.22,.76),PALE,.05)
	for h in [height+.07,height+.55]:
		b.block(Vector3(0,h,0),Vector3(.56,.13,.56),INK,.043)
	for i in 4:
		b.block(_horiz(PI*.25+i*PI*.5)*.267+Vector3.UP*(height+.32),Vector3(.044,.43,.044),INK)
	b.block(Vector3.UP*(height+.68),Vector3(.28,.13,.28),GOLD,.04)
	b.finish(here,"Lamp")
	_orb(here,Vector3.UP*(height+.315),Color("ffb545"),.19).scale.y = 1.27
	_light(here,Vector3.UP*(height+.3),Color("ff9940"),2.7,4.9)

func _pool() -> void:
	var b := Batch.new()
	for i in 32:
		var a := TAU*i/32.
		var v := _horiz(a)
		var rot := Basis(Vector3.UP,-a)
		for k in 3:
			var r := 2.55+k*.47
			b.block(POND+v*r+Vector3.UP*.036,Vector3(.465,.114,r*.191),_tint(MASON,_rand(.89,1.15)),.022,rot)
		b.block(POND+v*3.86+Vector3.UP*.041,Vector3(.18,.12,.75),PALE,.024,rot)
		b.block(POND+v*2.23+Vector3.UP*.176,Vector3(.54,.35,.44),_tint(INK,_rand(1.,1.55)),.028,rot)
		b.block(POND+v*2.15+Vector3.UP*.4,Vector3(.39,.25,.423),MASON,.025,rot)
		b.block(POND+v*2.15+Vector3.UP*.57,Vector3(.54,.13,.428),_tint(PALE,_rand(.82,1.18)),.032,rot)
		if i%4==0:
			b.block(POND+v*2.15+Vector3.UP*.65,Vector3(.3,.034,.3),GOLD,.006,rot.rotated(Vector3.UP,.78))
			b.block(POND+v*3.45+Vector3.UP*.097,Vector3(.54,.016,.21),Color("d3aa60"),0.,rot)
	b.finish(self,"Fountain")
	_rod(POND+Vector3.UP*.13,POND+Vector3.UP*.51,1.99,1.99,Color("187c85"),40)
	for i in 60:
		var p := POND+_horiz(_rand(0.,TAU))*_rand(.64,1.85)+Vector3.UP*.514
		_box(p,Vector3(_rand(.06,.29),.006,.027),_tint(GEM,_rand(.44,1.)),Basis(Vector3.UP,.33))
	for i in 10:
		var p := POND+_horiz(i*2.37)*_rand(.93,1.76)+Vector3.UP*.52
		_rod(p,p+Vector3.UP*.01,.15,.16,Color("498547"),8)
		if i%2==1:
			_clump(p+Vector3.UP*.055,Vector3(.097,.095,.097),Color("f5bbce"))
	_flush("Spring",false)
	for i in 4:
		var r := [.68,.51,.32,.52][i] as float
		_rod(POND+Vector3.UP*(.46+i*.18),POND+Vector3.UP*(.64+i*.18),r,r,PALE if i%2==0 else INK,12)
	_flush("Axis")
	orrery = Node3D.new()
	orrery.name = "Orrery"
	add_child(orrery)
	orrery.position = POND+Vector3.UP*1.94
	var globe := Batch.new()
	for i in 3:
		var basis := Basis(Vector3.FORWARD,.41+i*.84)*Basis(Vector3.RIGHT,[.26,1.04,.54][i])
		for n in 48:
			var a := n*TAU/48.
			var r := .94-i*.115
			var start := basis*_horiz(a)*r
			var end := basis*_horiz(a+TAU/48.)*r
			globe.beam(start,end,.065 if i==0 else .041,Color("f2be5e"))
			if n%12==0:
				globe.block(start,Vector3.ONE*.14,GOLD,.04,basis)
	globe.finish(orrery,"Armillary")
	_orb(orrery,Vector3.ZERO,GEM,.263)
	_light(orrery,Vector3(0,.07,0),Color("5efff5"),3.4,4.1)
	_light(self,POND+Vector3.UP*.99,Color("39e8f1"),1.95,3.24)

func _bower() -> void:
	_tree(Vector3(-7.44,0,-3.46),6.08,Color("cd572f"))
	_flush("Maple")
	for i in 205:
		var leaf := Vector3(-7.4+_rand(-2.41,2.7),.027,-3.46+_rand(-2.7,2.68))
		_box(leaf,Vector3(_rand(.049,.186),.024,.062),_tint(Color("ed8c32"),_rand(.68,1.05)),Basis(Vector3.UP,_rand(0.,TAU)))
	_flush("Leaves",false)
	for i in 5:
		var p := Vector3(-8.53+i%3*1.62,0,-.93+floori(i/3.)*1.48)
		var rot := Basis(Vector3.FORWARD,_rand(-.16,.15))
		var h := _rand(.77,1.28)
		_box(p+Vector3.UP*.079,Vector3(.88,.156,.55),MASON)
		_box(p+Vector3.UP*h*.5,Vector3(.64,h,.21),MASON,rot)
		_clump(p+Vector3.UP*h*.92,Vector3(.35,.24,.12),MASON,8)
		_box(p+Vector3.UP*h*.67+Vector3.BACK*.117,Vector3(.186,.205,.04),GOLD,rot.rotated(Vector3.BACK,PI*.25))
		for k in 3:
			_box(p+Vector3(0,h*.42-k*.079,.124),Vector3(_rand(.12,.28),.033,.025),INK,rot)
		_flowers(p+Vector3(.36,0,.14),Color("aa8ce1"))
		_flush("Marker%d"%i)

func _pier() -> void:
	var b := Batch.new()
	for i in 12:
		b.block(Vector3(-9.88-.281*i,.02,4.1),Vector3(.258,.14,_rand(2.43,2.59)),_tint(Color("976444"),_rand(.82,1.22)),.018)
	for x in [-10.3,-12.65]:
		for z in [2.93,5.27]:
			var p := Vector3(x,0,z)
			_rod(p-Vector3.UP,p+Vector3.UP*.6,.164,.146,OAK,9)
			for i in 3:
				_rod(p+Vector3.UP*(.27+i*.06),p+Vector3.UP*(.325+i*.06),.168,.168,PALE,10)
	_flush("Pilings")
	b.finish(self,"Pier")
	# Boat, with keel, thwarts, rowlocks and a pair of crossed oars.
	b = Batch.new()
	var origin := Vector3(-13.86,-.39,3.81)
	for i in 8:
		var z := (i-3.5)*.48
		var a := .81-.119*z*z
		b.block(origin+Vector3(0,.095,z),Vector3(a*1.74,.12,.493),OAK,.02)
		for side:float in [-1.,1.]:
			for j in 3:
				var pos := origin+Vector3(side*(a-.1+.059*j),.14*j+.14+.037*z*z,z)
				b.block(pos,Vector3(.108,.153,.523),Color("b37a42") if j==2 else Color("6e3d28"),.018,Basis(Vector3.UP,-side*.233*z))
		if i in [1,4,6]:
			b.block(origin+Vector3(0,.365,z),Vector3(2*a,.08,.292),Color("cb935e"),.015)
	for j in [-1.,1.]:
		b.block(origin+Vector3(0,.33,1.9*j),Vector3(.87,.544,.096),OAK,.016)
		b.beam(origin+Vector3(-.5*j,.453,-1.2),origin+Vector3(.56*j,.57,1.07),.068,PALE)
		b.block(origin+Vector3(.56*j,.57,1.07),Vector3(.19,.087,.51),OAK,.02,Basis(Vector3.UP,j*.41))
	b.finish(self,"Skiff")
	_beacon("DockLantern",Vector3(-9.47,0,2.25),1.32)

func _boundary() -> void:
	for side:float in [-1.,1.]:
		var b := Batch.new()
		for i in 6:
			var tall := 4 if i in [0,4] else (3 if i in [1,5] else 2)
			var x:float = side*(3.02+i*.92)
			for j in tall:
				b.block(Vector3(x,j*.302+.15,7.8),Vector3(.906,.295,.68),_tint(MASON,_rand(.81,1.1)),.033)
			b.block(Vector3(x,tall*.302+.071,7.8),Vector3(.954,.165,.81),_tint(PALE,_rand(.83,1.05)),.032)
			_clump(Vector3(x,.31,8.3),Vector3(.66,.54,.48),_tint(LEAF,_rand(.75,1.1)),6,true)
		b.finish(self,"EastWall" if side>0 else "WestWall")
		_beacon("EastPost" if side>0 else "WestPost",Vector3(side*2.18,0,7.8),2.32)
	_flush("Hedges")
	# Frayed teal pennants hanging from wooden poles.
	for sign_x:float in [1.,-1.]:
		var p := Vector3(sign_x*2.89,0,7.29)
		_rod(p,p+Vector3.UP*3.85,.075,.05,BEAM)
		_rod(p+Vector3.UP*3.81,p+Vector3.UP*4.10,.144,.005,GOLD)
		_rod(p+Vector3.UP*3.55,p+Vector3.UP*3.55+Vector3.RIGHT*sign_x*1.23,.045,.045,GOLD)
		var a := p+Vector3.UP*3.52+Vector3.RIGHT*sign_x*.106
		var u := Vector3.RIGHT*sign_x
		for k in 6:
			var f := k/6.
			var v := a+u*f+Vector3.BACK*(.068*sin(f*TAU))
			var w := a+u*(f+1./6.)+Vector3.BACK*(.068*sin((f+1./6.)*TAU))
			_quad(v,w,w+Vector3.DOWN*(1.97-absf(f+1./6.-.5)),v+Vector3.DOWN*(1.97-absf(f-.5)),Color("167778"),Vector3.BACK)
		var center := a+u*.5+Vector3(0,-.69,.099)
		_box(center,Vector3(.43,.43,.023),GOLD,Basis(Vector3.BACK,PI*.25))
		_box(center+Vector3.BACK*.018,Vector3(.24,.24,.027),INK,Basis(Vector3.BACK,PI*.25))
		_flush("EastPennant" if sign_x>0 else "WestPennant")

func _forest() -> void:
	for i in 255:
		var p := Vector3(_rand(-9.74,25),0,_rand(-22,23))
		if p.z> -12.34 and p.x<12.65 and (p.z<11.48 or absf(p.x)<4.3):
			continue
		var h := _rand(3.38,8.57)
		if p.z>9. and p.x<13.:
			h *= .61
		if i%7==0:
			_tree(p,h,_tint(Color("859637") if i%2 else Color("c3802f"),_rand(.65,1.06)))
		else:
			_fir(p,h,_tint(Color("185048"),_rand(.67,1.25)))
	_flush("Canopy")
	for p in [Vector3(7,0,-7.9),Vector3(-8.44,0,-9.73),Vector3(9.34,0,-8.7),Vector3(14.05,0,10.2),Vector3(-8.85,0,12.3)]:
		_tree(p,_rand(4.66,7.26),Color("d39131"))
	for i in 18:
		var p := Vector3(_rand(6.08,13.),0,_rand(-13.,-4.69))
		_fir(p,_rand(4.,7.91),_tint(PINE,_rand(.81,1.07)))
	for i in 7:
		var p := Vector3(_rand(-9.85,-6.19),0,_rand(-12.,-7.7))
		_fir(p,_rand(4.,6.99),_tint(PINE,_rand(.76,1.28)))
	_flush("Woods")
	for i in 123:
		var p := Vector3(_rand(-9.66,15.1),0,_rand(-13.,14.))
		if (absf(p.x)<6.74 or p.z> -4.27) and (absf(p.x)<4.15 or p.z<8.97) and p.x<11.96:
			continue
		var h := _rand(.48,1.69)
		_clump(p,Vector3(h,h*.9,h*.9),_tint(STONE,_rand(.61,1.03)),7)
		_clump(p+Vector3.UP*h*.67,Vector3(h*.74,h*.55,h*.82),_tint(LEAF,_rand(.8,1.09)),7,true)
	_flush("Boulders")

func _lights() -> void:
	for i in 54:
		var p := Vector3(_rand(-10.,12.),_rand(.25,2.05),_rand(-6.,9.))
		if absf(p.x)<4.0:
			continue
		var mote := _orb(self,p,Color("ffea77"),_rand(.012,.037))
		sparks.append([mote,p])

func _process(delta:float) -> void:
	elapsed += delta
	if orrery:
		orrery.rotation.y = sin(.21*elapsed)*.47
	for i in sparks.size():
		var t := i*5.63+elapsed*.83
		sparks[i][0].position = sparks[i][1]+Vector3(.33*sin(t),.29*cos(t*.63),.2*sin(1.2*t))
		sparks[i][0].scale = Vector3.ONE*(.59+.41*sin(t*1.72))
