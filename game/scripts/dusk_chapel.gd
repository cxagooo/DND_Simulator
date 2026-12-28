extends Node3D
## Dusk chapel. Local +Z faces the courtyard. The bell and the two oak
## leaves are built relative to their suspension point and hinges.
const Batch = preload("res://scripts/stonework.gd")
const LIMESTONE := Color("#b5a48c")
const ASHLAR := Color("#948779")
const PALE := Color("#dac5a1")
const COPING := Color("#786956")
const TILE := Color("#206077")
const SLATE := Color("#143244")
const VERDIGRIS := Color("#388781")
const GOLD := Color("#edb35b")
const BRASS := Color("#b57238")
const IRON := Color("#3b3531")
const OAK := Color("#905033")
const GLASS := Color("#ffbd54")
const TOWER_Z := 1.36

var rng := RandomNumberGenerator.new()
var walls := Batch.new()
var frames := Batch.new()
var windows := Batch.new()
var ivy := Batch.new()
var bell := Node3D.new()
var suspended := true
var elapsed := 0.0

func build() -> void:
	rng.seed = 3061
	_nave()
	_portal()
	_belfry()
	_bell()
	_roofs()
	_garden()
	walls.finish(self,"Nave")
	frames.finish(self,"StoneTracery")
	ivy.finish(self,"Ivy")
	_illuminate(windows,self,"StainedGlass")

func _illuminate(batch: Batch, parent: Node3D, label: String) -> void:
	batch.finish(parent,label)
	var glass := parent.get_node(label) as MeshInstance3D
	var material := glass.material_override as StandardMaterial3D
	material.emission_enabled = true
	material.emission = Color("#ff821b")
	material.emission_energy_multiplier = 1.65
	glass.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

func _process(delta: float) -> void:
	elapsed += delta
	if suspended:
		bell.rotation.z = .066*sin(1.7*elapsed)

func _tone(c: Color, amount := .11) -> Color:
	var v := rng.randf_range(-amount,amount)
	return c.lightened(v) if v>0 else c.darkened(-v)

func _light(parent: Node3D, label: String, at: Vector3, intensity: float, radius: float) -> void:
	var lamp := OmniLight3D.new()
	lamp.name = label
	lamp.light_color = Color("#ffb060")
	lamp.light_energy = intensity
	lamp.omni_range = radius
	lamp.position = at
	parent.add_child(lamp)

func _nave() -> void:
	# Deep joints behind the ashlar courses stay visible at grazing angles.
	walls.block(Vector3(0,1.44,-.52),Vector3(9.78,2.88,3.86),COPING)
	for j in 8:
		var y := .18+j*.36
		for side in [-1.,1.]:
			var x := -4.94
			while x<4.93:
				var size := rng.randf_range(.54,1.04)
				if x+size>4.58:
					size = 4.94-x
				walls.block(Vector3(x+size*.5,y,-.52+side*1.92),
					Vector3(size-.009,.355,.22),_tone(LIMESTONE),.021)
				x += size
			for i in 5:
				walls.block(Vector3(side*4.87,y,-2.12+i*.80),Vector3(.21,.355,.792),_tone(ASHLAR),.021)
	for y in [.17,.48,2.72,2.94]:
		var size := .34 if y<.2 else .154
		walls.block(Vector3(0,y,-.52),Vector3(10.17,size,4.27),PALE if y>.2 else ASHLAR,.038)
	for side in [-1.,1.]:
		for z in [1.49,-2.51]:
			for j in 6:
				walls.block(Vector3(side*4.78,.24+.48*j,z),Vector3(.62,.478,.57),_tone(ASHLAR),.032)
			for y in [.22,.64,2.73]:
				walls.block(Vector3(side*4.78,y,z),Vector3(.74,.23,.72),PALE,.046)
		for x in [2.25,3.67]:
			_window(Vector3(x*side,0,1.55),Basis.IDENTITY)
		for z in [-1.26,.24]:
			_window(Vector3(side*5.01,0,z),Basis(Vector3.UP,side*PI*.5))

# A radial arrangement of individual arch stones with a projecting keystone.
func _arch(part: Batch, at: Vector3, r: float, thickness: float, depth: float, basis := Basis.IDENTITY) -> void:
	var n := 13 if r>.66 else 9
	var chord := 2*(r+thickness*.45)*tan(.5*PI/n)
	for i in n:
		var angle := (i+.5)*PI/n
		var orientation := basis*Basis(Vector3.BACK,angle)
		var crown := i*2+1==n
		var scale_factor := 1.28 if crown else 1.
		part.block(at+orientation.x*(r+thickness*.5),Vector3(thickness*scale_factor,chord,depth*scale_factor),
			PALE if crown else _tone(LIMESTONE,.075),.019,orientation)

func _window(base: Vector3, axis: Basis) -> void:
	var c := base+Vector3.UP*2.05
	frames.block(base+Vector3.UP*.68,Vector3(1.08,.17,.34),PALE,.03,axis)
	frames.block(base+Vector3.UP*1.414,Vector3(.84,1.35,.085),IRON,.01,axis)
	for side in [-1.,1.]:
		frames.block(base+axis*Vector3(.426*side,1.396,.016),Vector3(.148,1.33,.232),PALE,.018,axis)
		frames.block(c+axis.x*(side*.43),Vector3(.224,.135,.291),LIMESTONE,.023,axis)
	_arch(frames,c,.355,.148,.22,axis)
	for i in 6:
		var x := (i-2.5)*.116
		var h := 1.27+sqrt(.36*.36-x*x)
		windows.block(base+axis*Vector3(x,.78+h*.5,.064),Vector3(.118,h,.044),_tone(GLASS),0,axis)
	for y in [1.18,1.93]:
		frames.block(base+axis*Vector3(0,y,.117),Vector3(.741,.043,.056),IRON,0,axis)
	frames.block(base+axis*Vector3(0,1.586,.104),Vector3(.046,1.655,.06),IRON,0,axis)
	for side in [-1.,1.]:
		for y in [1.18,1.93]:
			frames.beam(base+axis*Vector3(0,y,.121),base+axis*Vector3(.334*side,1.555,.121),.039,BRASS)

func _portal() -> void:
	var entry := Batch.new()
	var lanterns := Node3D.new()
	lanterns.name = "Lanterns"
	add_child(lanterns)
	var lights := Batch.new()
	var flames := Batch.new()
	# The central arch is clear behind both leaves, all the way to the nave.
	for side in [-1.,1.]:
		for i in 8:
			entry.block(Vector3(1.238*side,.198+i*.396,1.91),Vector3(.622,.393,1.31),_tone(ASHLAR),.022)
			entry.block(Vector3(1.057*side,.202+i*.402,2.614),Vector3(.235,.399,.309),_tone(LIMESTONE),.02)
		for y in [.168,1.73,2.91]:
			entry.block(Vector3(1.268*side,y,2.56),Vector3(.64,.19,.44),PALE,.035)
		var at := Vector3(1.4*side,1.92,2.795)
		lights.block(at+Vector3(0,-.28,-.088),Vector3(.112,.27,.24),IRON,.02)
		flames.block(at,Vector3(.206,.39,.199),GLASS,.036)
		for y in [-.209,.209]:
			lights.block(at+Vector3.UP*y,Vector3(.297,.087,.299),BRASS,.031)
		_light(lanterns,"WestLight" if side<0 else "EastLight",at+Vector3.BACK*.118,1.28,2.76)
	lights.finish(lanterns,"GiltFrames")
	_illuminate(flames,lanterns,"Lamps")
	for i in 14:
		var x := (i-6.5)*.134
		var low := 1.741+sqrt(.927*.927-x*x)
		entry.block(Vector3(x,(low+3.15)*.5,1.93),Vector3(.135,3.15-low,1.32),ASHLAR)
	_arch(entry,Vector3(0,1.74,2.644),.929,.25,.338)
	entry.block(Vector3(0,.047,2.226),Vector3(2.31,.094,1.54),PALE,.025)
	entry.block(Vector3(0,1.377,1.626),Vector3(1.87,2.741,.026),Color("#231d21"))
	entry.finish(self,"Portal")
	var door := Node3D.new()
	door.name = "Door"
	door.position = Vector3(0,0,2.577)
	add_child(door)
	for side in [-1.,1.]:
		var hinge := Node3D.new()
		hinge.name = "WestLeaf" if side<0 else "EastLeaf"
		door.add_child(hinge)
		hinge.position.x = side*.926
		var wood := Batch.new()
		for i in 6:
			var x := (i+.5)*.154
			var h := 1.667+sqrt(.929*.929-x*x)
			wood.block(Vector3((x-.926)*side,.081+h*.5,0),Vector3(.153,h,.125),_tone(OAK,.15),.018)
		for y in [.38,1.59]:
			wood.block(Vector3(-side*.39,y,.076),Vector3(.83,.117,.055),IRON,.014)
			for i in 4:
				wood.block(Vector3(-side*(.136+i*.196),y,.116),Vector3(.044,.047,.036),GOLD,.009)
		wood.block(Vector3(-side*.875,1.34,.077),Vector3(.068,2.524,.042),BRASS,.011)
		var grip := Vector3(-side*.73,1.057,.154)
		wood.block(grip-Vector3.BACK*.046,Vector3(.19,.19,.054),IRON,.014,Basis(Vector3.BACK,PI*.25))
		for i in 8:
			var a := Vector3.UP.rotated(Vector3.BACK,i*TAU/8)*.094
			wood.beam(grip+a,grip+a.rotated(Vector3.BACK,TAU/8),.037,GOLD)
		wood.finish(hinge,"CarvedOak")

func _belfry() -> void:
	var tower := Batch.new()
	for y in [3.12,3.34,6.18,6.36]:
		tower.block(Vector3(0,y,TOWER_Z),Vector3(3.4,.225,2.88),PALE if y<3.2 or y>6.3 else ASHLAR,.041)
	for side in [-1.,1.]:
		for z in [.22,2.47]:
			for j in 7:
				tower.block(Vector3(side*1.347,3.631+.361*j,z),Vector3(.404,.359,.413),_tone(LIMESTONE),.023)
			for y in [3.58,3.815,5.24,5.968]:
				tower.block(Vector3(side*1.347,y,z),Vector3(.542,.149,.566),PALE,.029)
			tower.block(Vector3(side*1.347,4.496,z+.193),Vector3(.073,1.28,.083),BRASS,.017)
		tower.beam(Vector3(side*1.32,5.25,2.48),Vector3(side*.63,6.112,2.48),.179,PALE)
		tower.beam(Vector3(side*1.32,5.25,.23),Vector3(side*1.32,6.112,.948),.184,PALE)
		tower.beam(Vector3(side*1.32,5.25,2.48),Vector3(side*1.32,6.112,1.788),.184,PALE)
	var yoke := Batch.new()
	yoke.block(Vector3(0,5.906,1.919),Vector3(2.865,.247,.302),OAK,.023)
	for x in [-.98,-.25,.25,.98]:
		yoke.block(Vector3(x,5.906,1.919),Vector3(.114,.29,.336),BRASS,.019)
	yoke.finish(self,"Yoke")
	tower.finish(self,"Belfry")

func _bell() -> void:
	bell.name = "Bell"
	bell.position = Vector3(0,5.885,1.92)
	add_child(bell)
	_light(bell,"BellGlow",Vector3(.06,-1.265,1.035),2.35,2.89)
	var copper := Batch.new()
	# The outer wall rolls over the lip onto a recessed, dark inner surface.
	var profile := [[.13,-.068,IRON],[.13,-.265,GOLD],[.34,-.284,BRASS],
		[.50,-.393,GOLD],[.587,-.554,BRASS],[.606,-.615,GOLD],
		[.58,-.69,BRASS],[.624,-1.064,Color("#dc8d3e")],[.689,-1.265,Color("#d78239")],
		[.772,-1.413,GOLD],[.812,-1.519,BRASS],[.928,-1.667,Color("#e49847")],
		[.942,-1.748,GOLD],[.851,-1.766,BRASS],[.708,-1.562,Color("#643b2c")],
		[.453,-.975,Color("#502b20")],[.429,-.655,Color("#49231b")],
		[.215,-.492,Color("#371a13")],[.012,-.455,Color("#2e1917")]]
	for j in range(1,profile.size()):
		var prev: Array = profile[j-1]
		var row: Array = profile[j]
		for i in 24:
			var a := Vector3.BACK.rotated(Vector3.UP,i*TAU/24)
			var b := a.rotated(Vector3.UP,TAU/24)
			var n: Vector3 = ((a+b)*.5*(prev[1]-row[1])+Vector3.UP*(row[0]-prev[0])).normalized()
			copper.face(a*prev[0]+Vector3.UP*prev[1],b*prev[0]+Vector3.UP*prev[1],
				b*row[0]+Vector3.UP*row[1],a*row[0]+Vector3.UP*row[1],n,row[2])
	for i in 12:
		var rot := Basis(Vector3.UP,i*TAU/12)
		copper.block(rot*Vector3(0,-.947,.605),Vector3(.122,.188,.067),GOLD,.018,rot*Basis(Vector3.BACK,PI*.25))
	copper.block(Vector3(0,-1.413,0),Vector3(.092,1.234,.092),IRON)
	copper.block(Vector3(0,-1.946,0),Vector3(.263,.265,.26),BRASS,.076,Basis(Vector3.BACK,PI*.25))
	copper.finish(bell,"CastBronze")
	var material := bell.get_node("CastBronze").material_override as StandardMaterial3D
	material.metallic = .29
	material.roughness = .38

func _roofs() -> void:
	var nave := Batch.new()
	var spire := Batch.new()
	# Rings describe half-width, half-depth and elevation of each tile course.
	var courses: Array = []
	for i in 8:
		courses.append(Vector3(5.25-.24*i,2.361-.328*i,3.02+.198*i))
	_hip(nave,-.52,courses)
	nave.block(Vector3(0,4.443,-.52),Vector3(7.236,.175,.274),VERDIGRIS,.055)
	for side in [-1.,1.]:
		nave.block(Vector3(side*3.48,4.516,-.52),Vector3(.194,.257,.21),BRASS,.047)
		_finial(nave,Vector3(side*3.48,4.643,-.52),.64)
	nave.finish(self,"AisleRoofs")
	_hip(spire,TOWER_Z,[Vector3(1.81,1.556,6.47),Vector3(1.404,1.203,6.68),
		Vector3(1.133,.962,6.905),Vector3(.878,.746,7.153),Vector3(.633,.544,7.431),
		Vector3(.424,.367,7.736),Vector3(.19,.164,8.096)])
	_finial(spire,Vector3(0,8.076,TOWER_Z),1.)
	spire.finish(self,"Steeple")

func _finial(part: Batch, at: Vector3, size: float) -> void:
	part.block(at+Vector3.UP*.081*size,Vector3(.413,.164,.384)*size,BRASS,.047)
	part.block(at+Vector3.UP*.375*size,Vector3(.066,.783,.069)*size,GOLD,.012)
	var center := at+Vector3.UP*.471*size
	for i in 4:
		var v := Vector3.UP.rotated(Vector3.BACK,i*PI*.5)*.272*size
		part.beam(center+v,center+v.rotated(Vector3.BACK,PI*.5),.057*size,GOLD)

func _corners(z: float, v: Vector3) -> PackedVector3Array:
	return PackedVector3Array([Vector3(-v.x,v.z,z+v.y),Vector3(v.x,v.z,z+v.y),
		Vector3(v.x,v.z,z-v.y),Vector3(-v.x,v.z,z-v.y)])

func _hip(part: Batch, z: float, levels: Array) -> void:
	for i in range(1,levels.size()):
		var low := _corners(z,levels[i-1])
		var high := _corners(z,levels[i])
		for k in 4:
			var a := low[k-1]
			var b := low[k]
			var d := high[k-1]
			var c := high[k]
			# Overlap courses so the bottom edge casts a narrow shadow.
			var out := Vector3.UP.cross(b-a).normalized() * -.049 if i>1 else Vector3.ZERO
			a += out
			b += out
			var normal := (b-a).cross(d-a).normalized()
			var count := ceili(a.distance_to(b)/.352)
			for j in count:
				var t := float(j)/count
				var u := float(j+1)/count
				var p := a.lerp(b,t)
				var q := a.lerp(b,u)
				var tint := _tone(VERDIGRIS if rng.randf()<.11 else TILE,.088)
				part.face(p,q,d.lerp(c,u),d.lerp(c,t),normal,tint)
				part.face(p,q,q-Vector3.UP*.043,p-Vector3.UP*.043,
					Vector3(normal.x,0,normal.z).normalized(),SLATE)
			part.beam(a,d,.084,BRASS)
		if i==1:
			part.block(Vector3(0,levels[0].z-.077,z),Vector3(levels[0].x*2,.161,levels[0].y*2),SLATE,.024)

func _garden() -> void:
	for root: Vector3 in [Vector3(-4.734,2.88,1.891),Vector3(-3.114,2.753,1.69),
			Vector3(4.588,2.833,1.877),Vector3(1.398,3.344,2.813),
			Vector3(-1.56,6.344,2.798)]:
		for branch in 3:
			var at := root+Vector3.RIGHT*(branch-1)*.164
			for i in rng.randi_range(5,13):
				var end := at+Vector3(rng.randf_range(-.098,.105),-.119,0)
				ivy.beam(at,end,.025,Color("#505128"))
				var s := rng.randf_range(.078,.184)
				var rot := Basis.from_euler(Vector3(.39,rng.randf_range(-.41,.41),rng.randf_range(-1.2,1.2)))
				ivy.block(at,Vector3(s,s*1.29,s*.49),_tone(Color("#668244"),.215),.031,rot)
				at = end
