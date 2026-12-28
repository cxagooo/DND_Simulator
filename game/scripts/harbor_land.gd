extends Node3D
## Harbour headland and its five separately addressable building parts.
const Painter = preload("res://scripts/landscape.gd")
const UP := Vector3.UP
const X := Vector3.RIGHT
const Z := Vector3.BACK
const WHITE := Color("#eee3c9")
const ASH := Color("#a69a87")
const BLUE := Color("#245482")
const SKY := Color("#3983a4")
const BRASS := Color("#e5a443")
const IRON := Color("#323e4a")
const OAK := Color("#935534")
const DARK := Color("#543329")
const TERRA := Color("#be512f")


func build(world) -> void:
	var tower := _part(world.piece("lighthouse","stone",Vector3(-5.4,3.2,-8.3),
		Vector3(2.44,6.4,2.44),15000.0,200.0), "WhiteTower")
	_tower(tower)
	var light := _part(world.piece("beacon","glass",Vector3(-5.4,7.48,-8.3),
		Vector3(1.86,2.16,1.86),190.0,20.0,true,"lighthouse"), "LanternRoom")
	_beacon(light)
	var store := _part(world.piece("warehouse","stone",Vector3(-11.9,1.75,-7.15),
		Vector3(5.8,3.50,5.2),11600.0,170.0), "GuildStore")
	_warehouse(store)
	var roof := _part(world.piece("warehouse_roof","wood",Vector3(-11.9,4.45,-7.15),
		Vector3(6.14,1.9,5.87),870.0,65.0,true,"warehouse"), "TerracottaRoof")
	_roof(roof)
	var door := _part(world.piece("warehouse_door","wood",Vector3(-11.9,1.26,-4.37),
		Vector3(2.04,2.52,.30),96.0,32.0,true,"warehouse"), "LoadingDoor")
	_door(door)
	_coast(_part(self,"Headland"))
	_shore_tree(world)


func _shore_tree(world) -> void:
	var tree := _part(world.piece("tree","wood",Vector3(-2.25,1.45,13.81),
		Vector3(.38,2.9,.38),260.,66.),"ShoreOak")
	var foot := -UP*1.45
	var bark := Color("63412c")
	var gold := Color("aea03e")
	tree._rod(foot,foot+UP*.52,.299,.19,bark,9)
	tree._rod(foot+UP*.50,foot+UP*2.85,.194,.144,bark,9)
	for i in 6:
		var tip := Basis(UP,i*TAU/6).x*tree._rand(.40,.64)
		tree._rod(foot+UP*.35,foot+tip+UP*.022,.107,.039,bark,5)
	# Draw the crown away from the climber, toward the west and the back.
	var fork := foot+UP*2.58
	var knots := [Vector3(-.97,3.02,.35),Vector3(-.74,3.28,-.58),
		Vector3(-.34,3.45,.16),Vector3(-.2,3.17,-.91)]
	for i in knots.size():
		var tip: Vector3 = foot+knots[i]
		var joint := fork.lerp(tip,.58)-UP*.14
		tree._rod(fork,joint,.12,.089,bark,7)
		tree._rod(joint,tip,.092,.044,bark,6)
		var r := .46 if i>1 else .62
		tree._clump(tip,Vector3(r,.52,r*1.12),tree._tint(gold,.85+.061*i),8,true)
		tree._clump(tip-X*.41-UP*.124,Vector3(.445,.326,.461),gold,6,true)
	tree._clump(foot+Vector3(-.498,3.72,-.221),Vector3(.64,.53,.71),gold.lightened(.095),8,true)
	tree._rod(fork,foot+Vector3(.059,3.054,-.255),.118,.084,bark)
	tree._rod(foot+Vector3(.059,3.054,-.255),foot+Vector3(.27,3.32,-.46),.085,.05,bark)
	tree._flush("TrunkAndCrown")
	var perch := _part(world.piece("perch","wood",Vector3(-1.49,2.38,13.81),
		Vector3(1.55,.21,.42),30.,29.,true,"tree"),"ClimbingBough")
	# Flatten the upper face of the fork exactly at the collision surface.
	perch._box(Vector3(0,.027,0),Vector3(1.55,.156,.365),bark)
	for s: int in [-1,1]:
		perch._rod(Vector3(-.76,-.004,s*.095),Vector3(.774,.005,s*.098),.112,.089,bark,8)
	perch._rod(Vector3(-.76,-.64,0),Vector3(-.043,-.053,0),.144,.085,bark,7)
	perch._rod(Vector3(.49,-.024,.076),Vector3(.799,.087,.247),.074,.031,bark,6)
	perch._clump(Vector3(.835,.093,.274),Vector3(.201,.104,.179),gold,6,true)
	perch._flush("LoadBearingBranch")


func _part(parent: Node, label: String) -> Painter:
	var g := Painter.new()
	g.name = label
	g._rng.seed = 73123
	g._lit = StandardMaterial3D.new()
	g._lit.vertex_color_use_as_albedo = true
	g._lit.vertex_color_is_srgb = true
	g._lit.cull_mode = BaseMaterial3D.CULL_DISABLED
	g._lit.roughness = .86
	g._glow = StandardMaterial3D.new()
	g._glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	g._glow.albedo_color = Color("#ffdc85")
	g._glow.emission_enabled = true
	g._glow.emission = Color("#ffa128")
	g._glow.emission_energy_multiplier = 1.45
	parent.add_child(g)
	return g


func _lamp(g: Painter, at: Vector3, energy: float, radius: float) -> void:
	var lamp := OmniLight3D.new()
	lamp.position = at
	lamp.light_energy = energy
	lamp.light_color = Color("#ffac50")
	lamp.omni_range = radius
	lamp.shadow_enabled = false
	g.add_child(lamp)


func _tower(g: Painter) -> void:
	# Randomized courses of tapered limestone with a recessed mortar backing.
	var foot := UP * -3.2
	g._rod(foot,foot+UP*6.22,1.345,.89,ASH,20)
	for row in 15:
		var y := row * .40
		var r := 1.405 - y*.074
		for i in 15:
			var ang := TAU * (i + (row%2)*.5) / 15.0
			var a := Basis(UP,ang+.006).z
			var b := Basis(UP,ang+TAU/15-.006).z
			var start := foot + UP*y
			var end := start + UP*.393
			var stone := g._tint(WHITE,g._rand(.91,1.045))
			g._quad(start+a*r,start+b*r,end+b*(r-.03),end+a*(r-.03),stone,a+b)
	for band in [[.0,.38,1.51,1.47,ASH],[.38,.54,1.47,1.39,WHITE],
			[1.97,2.18,1.30,1.26,BLUE],[2.17,2.24,1.28,1.26,BRASS],
			[5.30,5.66,1.045,1.036,BLUE],[5.66,5.73,1.05,1.05,BRASS],
			[5.95,6.23,1.04,1.394,WHITE],[6.23,6.40,1.44,1.44,BLUE]]:
		g._rod(foot+UP*float(band[0]),foot+UP*float(band[1]),band[2],band[3],band[4],20)
	# Slender mullioned windows step up the spiral stair.
	for i in 7:
		var y := 2.68 + i*.34
		var basis := Basis(UP, i*.97)
		var p := foot+UP*y+basis.z*(1.40-.074*y)
		g._box(p,Vector3(.385,.69,.127),BLUE,basis)
		g._box(p+basis.z*.064,Vector3(.244,.53,.052),BRASS,basis)
		g._box(p+basis.z*.093,Vector3(.267,.048,.036),IRON,basis)
		g._box(p-UP*.36,Vector3(.482,.105,.22),ASH,basis)
	g._box(foot+Z*1.382+UP*.991,Vector3(1.09,1.98,.14),ASH)
	for i in 5:
		g._box(foot+Vector3((i-2)*.17,.921,1.48),Vector3(.16,1.811,.073),BLUE.lightened(.018*i))
	for y: float in [.39,1.52]:
		g._box(foot+Vector3(0,y,1.537),Vector3(.86,.069,.044),BRASS)
	g._box(foot+Vector3(0,.09,1.637),Vector3(1.26,.18,.53),ASH)
	g._flush("LimestoneAndShutters")
	for i in 7:
		var y := 2.68 + i*.34
		var basis := Basis(UP,i*.97)
		g._box(foot+UP*y+basis.z*(1.49-.074*y),Vector3(.20,.48,.012),WHITE,basis)
	g._flush("StairWindows",false,true)


func _beacon(g: Painter) -> void:
	var base := UP * -1.08
	# Balcony handrail and heavy bronze lantern cage.
	for i in 16:
		var a := Basis(UP,TAU*i/16.0).z
		var b := Basis(UP,TAU*(i+1)/16.0).z
		g._rod(base+a*1.323,base+a*1.323+UP*.546,.033,.032,IRON,5)
		g._rod(base+a*1.323+UP*.52,base+b*1.323+UP*.52,.039,.039,BRASS,5)
		if i%2==0:
			g._rod(base+a*.784,base+a*.784+UP*1.145,.061,.061,IRON,6)
	for h: float in [.04,.55,1.083]:
		g._rod(base+UP*h,base+UP*(h+.057),.834,.834,BRASS,8)
	g._rod(base+UP*1.14,base+UP*1.22,1.065,1.10,BLUE,16)
	g._rod(base+UP*1.22,base+UP*1.86,1.11,.14,BLUE,16)
	for j in 8:
		var d := Basis(UP,j*TAU/8).z
		g._rod(base+UP*1.245+d*1.1,base+UP*1.887+d*.117,.034,.022,SKY,5)
	g._rod(base+UP*1.805,base+UP*2.195,.082,.031,BRASS)
	g._clump(base+UP*1.897,Vector3.ONE*.119,BRASS,7)
	g._flush("CopperGallery")
	g._rod(base+UP*.085,base+UP*1.106,.74,.74,WHITE,8)
	g._flush("BeaconGlass",false,true)
	_lamp(g,base+UP*.76+Z*.92,3.65,5.20)


func _warehouse(g: Painter) -> void:
	g._box(Vector3.ZERO,Vector3(5.8,3.5,5.2),Color("#d2b78a"))
	for i in 8:
		for side: int in [-1,1]:
			g._box(Vector3((i-3.5)*.724,-1.488,side*2.604),Vector3(.715,.524,.106),g._tint(ASH,g._rand(.83,1.09)))
			g._box(Vector3(side*2.902,-1.488,(i-3.5)*.65),Vector3(.112,.524,.637),g._tint(ASH,g._rand(.83,1.09)))
	for y: float in [-1.16,1.14,1.653]:
		g._box(UP*y,Vector3(5.94,.179,5.34),DARK)
	for side: int in [-1,1]:
		for z: float in [-2.54,-.86,.86,2.54]:
			g._box(Vector3(side*2.88,0,z),Vector3(.154,3.5,.169),DARK)
		for x: float in [1.14,2.78]:
			g._box(Vector3(side*x,0,2.624),Vector3(.162,3.5,.158),OAK)
		g._window(Vector3(side*1.925,-.071,2.63),0,.874,1.315)
		for z: float in [-1.71,0,1.71]:
			g._window(Vector3(side*2.939,-.126,z),side*PI*.5,.926,1.28)
	# Shaded recess remains behind the separate doors if they break.
	g._box(Vector3(0,-.461,2.612),Vector3(2.155,2.57,.03),Color("#292127"))
	g._box(Vector3(0,.914,2.739),Vector3(2.65,.193,.25),DARK)
	for x: float in [-2.65,-1.29,1.29,2.65]:
		g._box(Vector3(x,-.382,3.381),Vector3(.158,2.735,.158),OAK)
		g._box(Vector3(x,-1.565,3.381),Vector3(.261,.37,.267),ASH)
		g._box(Vector3(x,.726,3.179),Vector3(.114,.119,.69),DARK,Basis(X,.77))
	g._box(Vector3(0,1.033,3.41),Vector3(6.03,.143,.174),DARK)
	for i in 17:
		g._box(Vector3((i-8)*.352,1.303,3.081),Vector3(.347,.115,1.191),g._tint(TERRA,g._rand(.81,1.14)),Basis(X,.349))
	g._flush("Arcade")
	for side: int in [-1,1]:
		g._box(Vector3(side*1.925,-.071,2.693),Vector3(.874,1.315,.015),WHITE)
		for z: float in [-1.71,0,1.71]:
			g._box(Vector3(side*3.002,-.126,z),Vector3(.014,1.28,.926),WHITE)
	g._flush("WarmWindows",false,true)
	_lamp(g,Vector3(1.96,.01,3.091),1.52,2.8)


func _door(g: Painter) -> void:
	for side: int in [-1,1]:
		var p := X*.51*side
		g._box(p-Z*.067,Vector3(1.01,2.509,.14),DARK)
		for i in 5:
			g._box(p+X*((i-2)*.196),Vector3(.186,2.4,.086),g._tint(OAK,g._rand(.84,1.14)))
		for j: int in [-1,1]:
			g._box(p+UP*(j*.971)+Z*.071,Vector3(.995,.138,.064),DARK)
			g._box(p+Vector3(side*.31,j*.971,.114),Vector3(.386,.091,.049),IRON)
		g._box(p+Z*.076,Vector3(.103,2.034,.063),DARK,Basis(Z,side*.449))
		g._box(Vector3(side*.151,.046,.122),Vector3(.125,.198,.053),BRASS)
	g._flush("OakDoors")


func _roof(g: Painter) -> void:
	for side: int in [-1,1]:
		var base := Vector3(0,-.95,side*2.607)
		g._tri(base-X*2.891,base+X*2.891,base+UP*1.82,WHITE,Z*side)
		g._box(base+UP*.821,Vector3(.152,1.68,.112),DARK)
		for signum: int in [-1,1]:
			g._box(base+Vector3(signum*1.104,.48,0),Vector3(.113,1.01,.114),DARK)
		var slope := Basis(Z,-side*.553)
		var ridge := UP*.93
		g._box(ridge+slope.x*1.855*side-slope.y*.084,Vector3(3.71,.165,5.99),DARK,slope)
		for i in 9:
			for j in 14:
				var p := ridge+slope.x*side*(i*.414+.201)+Z*(j-6.5)*.428
				g._box(p,Vector3(.451,.108,.419),g._tint(TERRA,g._rand(.81,1.18)),slope*Basis(Z,side*.116))
		g._box(ridge+slope.x*1.85*side+Z*3.036,Vector3(3.852,.158,.134),OAK,slope)
	g._rod(Vector3(0,.994,-3.11),Vector3(0,.994,3.11),.123,.123,OAK)
	g._flush("TerracottaAndGables")


func _coast(g: Painter) -> void:
	for row in 18:
		var z := -33.08 + row*3.53
		for col in 10:
			var x := -33.39 + col*3.25
			if x > -16.0 and z > -13.72 and (z < 13.7 or x > -9.9):
				continue
			var p := Vector3(x+g._rand(-.72,.72),0,z+g._rand(-.68,.68))
			g._vista_growth(p,z<10.8,true)
			if col%2 == 0:
				g._clump(p+X*.55,Vector3(1.657,1.37,1.54),g._tint(ASH,g._rand(.63,.93)))
	g._flush("CypressGrove",false)
	for i in 76:
		var p := Vector3(g._rand(-15.97,-15.48),0,g._rand(-12.53,14.0))
		if i%2==0:
			p = Vector3(g._rand(-15.4,-2.1),0,g._rand(-13.75,-12.62))
		var r := g._rand(.42,.785)
		if i%4==1:
			g._fern(p,r)
		else:
			g._clump(p,Vector3(1,.97,1.15)*r,g._tint(g.LEAF,g._rand(.81,1.36)),6,true)
		if i%5==0:
			g._flowers(p+Z*.37,WHITE if i%2 else Color("#ca80d1"))
	g._flush("CoastScrub")
	for i in 4:
		var p := Vector3(5.7+i*7.86,-1.59,g._rand(-28.0,-21.6))
		var r := g._rand(.72,1.32)
		g._clump(p,Vector3(3.5,2.6,3.2)*r,Color("#687473"),7)
		g._clump(p+UP*1.74*r,Vector3(2.04,1.077,2.21)*r,Color("#627b49"),7,true)
		g._fir(p+UP*2.376*r,3.81*r,g.PINE)
		for j in 6:
			var rock := p+Basis(UP,j*TAU/6).x*r*3.18
			g._clump(rock,Vector3(1.63,1.37,1.49)*r,g._tint(ASH,g._rand(.56,.81)))
	g._flush("SeaStacks",false)
	for i in 42:
		var p := Vector3(g._rand(-1.54,-.43),-.41,g._rand(-19.,-10.82))
		if i>21:
			p.z = g._rand(10.2,18.7)
		var r := g._rand(.4,1.33)
		g._clump(p,Vector3(1.,.83,1.3)*r,ASH.darkened(g._rand(.25,.52)),6)
		g._clump(p+UP*r*.8,Vector3(.74,.39,.87)*r,Color("6d863a"))
	for i in 64:
		var p := Vector3(g._rand(-14.8,-1.69),.06,g._rand(10.16,12.03))
		if i%2==0:
			p.z = g._rand(-14.,-11.15)
		elif absf(p.x+5.9)<1.8:
			continue
		g._clump(p,Vector3(.73,.68,.8)*g._rand(.55,1.36),g._tint(g.LEAF,g._rand(.74,1.2)),7,true)
		g._fern(p+X*.34,.47)
		if i%3==1:
			g._flowers(p+Z*.61,Color("fcab54"))
	g._tree(Vector3(-2.92,0.,-12.55),5.61,Color("ae8c34"))
	g._fir(Vector3(-2.47,0.,-14.58),7.51,Color("296753"))
	g._tree(Vector3(-13.2,0.,12.68),5.88,Color("97a437"))
	g._flush("Headlands")
