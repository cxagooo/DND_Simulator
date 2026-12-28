extends Node3D
## Quayside assemblies. Each mesh is in the local coordinates of its own
## rigid body so that a broken support releases the whole moving part.
const Batch = preload("res://scripts/stonework.gd")
const OAK := Color("#93532e")
const TIMBER := Color("#bc7940")
const ENDGRAIN := Color("#d49956")
const WALNUT := Color("#603923")
const IRON := Color("#3a4550")
const STEEL := Color("#627079")
const BRASS := Color("#e4ac56")
const HEMP := Color("#d2a067")
const TURQUOISE := Color("#069592")
const LINEN := Color("#fff1ca")
const QUAY := Vector3(-2.3,0,-3.25)
const LOAD := Vector3(1.65,1.9,-1.65)
const MARKET := Vector3(-10.9,0,2.1)
const SHOP_ANGLE := .175
var rng := RandomNumberGenerator.new()

func build(world) -> void:
	rng.seed = 1097
	var offset := (LOAD-QUAY)*Vector3(1,0,1)
	var yaw := -atan2(offset.z,offset.x)
	_crane(world,yaw)
	_boom(world,yaw,offset.length())
	_rope(world,yaw)
	_cargo(world,yaw)
	_market(world)
	_awning(world)
	_produce(world)
	_barrel(world,"barrel",Vector3(-13.2,.55,4.95))
	_barrel(world,"barrel2",Vector3(-8.,.55,3.8))

func _tone(c: Color, amount := .14) -> Color:
	var v := rng.randf_range(-amount,amount)
	return c.lightened(v) if v>0 else c.darkened(-v)

# A turned wood or metal component around an arbitrary axle.
func _drum(part: Batch, a: Vector3, b: Vector3, r0: float, r1: float, color: Color, sides := 12) -> void:
	var axis := (b-a).normalized()
	var u := axis.cross(Vector3.RIGHT if absf(axis.x)<.85 else Vector3.UP).normalized()
	var slope := (r0-r1)/a.distance_to(b)
	for i in sides:
		var d := u.rotated(axis,TAU*i/sides)
		var e := u.rotated(axis,TAU*(i+1)/sides)
		var normal := ((d+e)*.5+slope*axis).normalized()
		part.face(a+d*r0,a+e*r0,b+e*r1,b+d*r1,normal,color)
		if i%2==0:
			var f := u.rotated(axis,TAU*(i+2)/sides)
			part.face(a,a+d*r0,a+e*r0,a+f*r0,-axis,color)
			part.face(b,b+d*r1,b+e*r1,b+f*r1,axis,color)

func _wheel(part: Batch, center: Vector3, radius: float, width: float, spokes: int) -> void:
	var hub := center+Vector3.BACK*width*.56
	for i in spokes*2:
		var a := Vector3.UP.rotated(Vector3.BACK,TAU*i/(spokes*2))*radius
		var b := a.rotated(Vector3.BACK,PI/spokes)
		part.beam(center+a,center+b,width,TIMBER)
		part.beam(hub+a*.96,hub+b*.96,width*.32,IRON)
		if i%2==0:
			part.beam(center,center+a,width*.55,OAK)
			part.block(hub+a*.96,Vector3.ONE*width*.43,BRASS,.013)
	_drum(part,center-Vector3.BACK*width,hub+Vector3.BACK*.064,radius*.237,radius*.24,IRON)
	_drum(part,hub+Vector3.BACK*.061,hub+Vector3.BACK*.095,radius*.151,radius*.147,BRASS)

func _crane(world, yaw: float) -> void:
	var body: RigidBody3D = world.piece("crane","wood",QUAY+Vector3.UP*2.32,Vector3(1.89,4.64,1.81),570.,65.,true)
	body.rotation.y = yaw
	var base := Batch.new()
	for i in 5:
		base.block(Vector3(0,-2.182,(i-2)*.356),Vector3(1.86,.276,.35),_tone(WALNUT),.025)
	for side in [-1.,1.]:
		base.block(Vector3(side*.705,-1.944,0),Vector3(.291,.212,1.78),TIMBER,.021)
		for edge in [-1.,1.]:
			base.beam(Vector3(side*.72,-1.907,edge*.681),Vector3(side*.19,-.266,edge*.152),.206,OAK)
			base.block(Vector3(side*.711,-1.819,edge*.688),Vector3(.324,.129,.263),IRON,.018)
	base.block(Vector3(0,.114,0),Vector3(.64,4.383,.639),OAK,.04)
	for x in [-.209,.209]:
		base.block(Vector3(x,.11,.317),Vector3(.079,4.31,.045),TIMBER,.013)
	for y in [-1.68,-.594,.244,1.331,2.038]:
		base.block(Vector3(0,y,0),Vector3(.736,.159,.748),IRON,.026)
		for x in [-.223,.223]:
			base.block(Vector3(x,y,.395),Vector3(.069,.07,.046),BRASS,.015)
	base.block(Vector3(0,2.191,0),Vector3(1.394,.25,.878),WALNUT,.028)
	for sign_x in [-1.,1.]:
		base.beam(Vector3(sign_x*.173,1.369,0),Vector3(sign_x*.692,2.12,0),.205,TIMBER)
	# Windlass, drum windings and the moving line leading up to the jib.
	_drum(base,Vector3(0,-.573,.283),Vector3(0,-.573,.64),.312,.312,WALNUT)
	for i in 6:
		var z := .348+.043*i
		_drum(base,Vector3(0,-.573,z),Vector3(0,-.573,z+.039),.336,.336,HEMP)
	_wheel(base,Vector3(0,-.573,.679),.734,.155,8)
	base.beam(Vector3(-.339,-.572,.49),Vector3(-.525,2.31,.251),.054,HEMP)
	base.finish(body,"WindlassAndMast")

func _boom(world, yaw: float, reach: float) -> void:
	var length := reach+1.68
	var offset := length*.5-1.28
	var pos := QUAY+Vector3(offset,5.17,0).rotated(Vector3.UP,yaw)
	var body: RigidBody3D = world.piece("boom","wood",pos,Vector3(length,1.04,.79),162.,35.,true,"crane")
	body.rotation.y = yaw
	var part := Batch.new()
	var tip := reach-offset
	var heel := -length*.5
	for side in [-1.,1.]:
		var z: float = side*.217
		part.block(Vector3(0,-.335,z),Vector3(length,.302,.177),OAK,.019)
		part.block(Vector3(-.207,.319,z),Vector3(length-.444,.155,.15),TIMBER,.016)
		for i in 10:
			var x := lerpf(heel+.097,tip-.122,float(i)/10.)
			var end := lerpf(heel+.097,tip-.122,float(i+1)/10.)
			var high := .33 if i%2==0 else -.245
			part.beam(Vector3(x,high,z),Vector3(end,.085-high,z),.13,_tone(TIMBER))
	for x in [heel+.106,-offset-.35,-offset+.35,tip-1.71,tip-.509]:
		part.block(Vector3(x,-.016,0),Vector3(.149,.912,.688),IRON,.023)
		for y in [-.332,.311]:
			part.block(Vector3(x,y,.354),Vector3(.083,.08,.071),BRASS,.012)
	part.block(Vector3(heel+.444,-.027,0),Vector3(.605,.802,.726),STEEL,.061)
	for x in [heel+.266,heel+.61]:
		part.block(Vector3(x,-.029,0),Vector3(.107,.875,.761),IRON,.014)
	var pulley := Vector3(tip-.267,.062,.146)
	_wheel(part,pulley,.319,.114,6)
	part.beam(Vector3(-offset-.525,-.509,.251),Vector3(-offset-.43,.434,.166),.047,HEMP)
	part.beam(Vector3(-offset-.43,.434,.166),pulley+Vector3.UP*.351,.047,HEMP)
	part.beam(pulley+Vector3.RIGHT*.274,Vector3(tip,-.516,0),.054,HEMP)
	part.finish(body,"TrussedJibAndPulley")

func _rope(world, yaw: float) -> void:
	var pos := Vector3(LOAD.x,3.615,LOAD.z)
	var body: RigidBody3D = world.piece("rope","rope",pos,Vector3(.159,2.05,.159),4.,6.,true,"boom")
	body.rotation.y = yaw
	var part := Batch.new()
	_drum(part,Vector3(0,-.373,0),Vector3(0,1.025,0),.047,.047,HEMP,8)
	for y in [-.24,.854]:
		_drum(part,Vector3(0,y,0),Vector3(0,y+.105,0),.068,.068,WALNUT,8)
	part.block(Vector3(0,-.421,0),Vector3(.168,.236,.165),IRON,.036)
	_drum(part,Vector3(0,-.42,.075),Vector3(0,-.42,.105),.048,.048,BRASS,8)
	for x in [-.699,.699]:
		for z in [-.601,.601]:
			part.beam(Vector3(0,-.475,0),Vector3(x,-1.025,z),.049,HEMP)
	part.finish(body,"HoistAndSlings")

func _cargo(world, yaw: float) -> void:
	var body: RigidBody3D = world.piece("cargo","wood",LOAD,Vector3(1.712,1.36,1.49),180.,32.,true,"rope")
	body.rotation.y = yaw
	var part := Batch.new()
	for i in 7:
		part.block(Vector3((i-3)*.215,0,0),Vector3(.21,1.217,1.269),_tone(TIMBER),.017)
	for side in [-1.,1.]:
		for edge in [-1.,1.]:
			part.block(Vector3(side*.707,0,edge*.623),Vector3(.21,1.331,.164),WALNUT,.018)
			part.block(Vector3(0,edge*.58,side*.634),Vector3(1.667,.157,.188),OAK,.013)
			part.block(Vector3(side*.737,edge*.58,0),Vector3(.148,.168,1.371),OAK,.017)
			for y in [-.529,.529]:
				part.block(Vector3(side*.717,y,edge*.633),Vector3(.26,.281,.223),IRON,.028)
				part.block(Vector3(side*.717,y,edge*.75),Vector3(.071,.07,.03),BRASS,.011)
		part.beam(Vector3(-.589,-.533,side*.643),Vector3(.589,.533,side*.643),.109,ENDGRAIN)
		part.beam(Vector3(side*.775,-.527,-.55),Vector3(side*.775,.527,.55),.114,TIMBER)
		part.block(Vector3(side*.459,0,0),Vector3(.077,1.348,1.331),IRON,.012)
	part.finish(body,"BoundFreight")

func _shop_point(y: float, z: float) -> Vector3:
	return MARKET+Vector3(0,y,z).rotated(Vector3.UP,SHOP_ANGLE)

func _market(world) -> void:
	var body: RigidBody3D = world.piece("stall","wood",_shop_point(1.17,-.493),Vector3(4.33,2.34,2.024),177.,42.,true)
	body.rotation.y = SHOP_ANGLE
	var part := Batch.new()
	for x in [-2.057,2.057]:
		for z in [-.896,.896]:
			part.block(Vector3(x,0,z),Vector3(.174,2.334,.179),OAK,.019)
			for y in [-1.003,.95]:
				part.block(Vector3(x,y,z),Vector3(.198,.124,.204),BRASS,.013)
			part.beam(Vector3(x,.447,z),Vector3(x*.74,1.084,z),.12,TIMBER)
		part.block(Vector3(x,1.036,0),Vector3(.213,.213,1.957),WALNUT,.019)
	for i in 13:
		part.block(Vector3((i-6)*.304,-.646,-.871),Vector3(.299,1.021,.119),_tone(OAK),.018)
	for y in [-.189,.469,1.078]:
		part.block(Vector3(0,y,-.802),Vector3(4.193,.16,.267),TIMBER,.017)
	part.block(Vector3(0,-.34,0),Vector3(4.153,.174,1.795),WALNUT,.015)
	for i in 7:
		var x := -1.68+i*.55
		var h := rng.randf_range(.232,.477)
		var c := _tone(Color("#a94829") if i%2==0 else Color("#4d7879"))
		_drum(part,Vector3(x,-.253,-.642),Vector3(x,h*.674-.253,-.642),.127,.191,c,8)
		_drum(part,Vector3(x,h*.674-.253,-.642),Vector3(x,h-.253,-.642),.19,.091,c,8)
	part.finish(body,"MerchantsStand")

func _awning(world) -> void:
	var body: RigidBody3D = world.piece("awning","cloth",_shop_point(2.933,0),Vector3(4.8,1.158,3.496),33.,14.,true,"stall")
	body.rotation.y = SHOP_ANGLE
	var part := Batch.new()
	# Cloth hangs between the ridge pole, the battens and a low scalloped hem.
	var sections := [Vector2(-1.709,-.119),Vector2(-1.053,.036),Vector2(-.361,.454),
		Vector2(.287,.145),Vector2(1.023,-.069),Vector2(1.702,-.151)]
	for x in [-2.071,2.071]:
		part.block(Vector3(x,-.042,-.361),Vector3(.143,1.059,.132),OAK,.018)
		for j in [0,3]:
			part.beam(Vector3(x,-.519,sections[j].x+.166),Vector3(x,.355,-.361),.116,TIMBER)
	for i in [0,2,5]:
		var p: Vector2 = sections[i]
		part.block(Vector3(0,p.y-.049,p.x),Vector3(4.773,.092,.091),OAK,.015)
		for x in [-2.33,2.33]:
			part.block(Vector3(x,p.y-.015,p.x),Vector3(.122,.152,.093),BRASS,.021)
	for i in 13:
		var left := -2.363+4.726*i/13.
		var right := left+4.726/13.
		var color := _tone(TURQUOISE if i%2==0 else LINEN,.046)
		for j in range(1,sections.size()):
			var a: Vector2 = sections[j-1]
			var b: Vector2 = sections[j]
			var n := Vector3(0,b.x-a.x,a.y-b.y).normalized()
			var p := Vector3(left,a.y,a.x)
			var q := Vector3(left,b.y,b.x)
			var u := Vector3.RIGHT*(right-left)
			part.face(p,p+u,q+u,q,n,color)
			part.face(p,p+u,q+u,q,-n,color.darkened(.18))
		for j in 4:
			var t := j/4.
			var u := (j+1)/4.
			var a := Vector3(lerpf(left,right,t),-.151,1.702)
			var b := Vector3(lerpf(left,right,u),-.151,1.702)
			var c := b-Vector3.UP*(.229+.141*sin(PI*u))
			var d := a-Vector3.UP*(.229+.141*sin(PI*t))
			part.face(a,b,c,d,Vector3.BACK,color)
			part.face(a,b,c,d,Vector3.FORWARD,color)
			part.beam(c,d,.026,BRASS)
	part.finish(body,"ScallopedCanvas")

func _produce(world) -> void:
	var body: RigidBody3D = world.piece("produce","wood",_shop_point(.69,1.094),Vector3(4.18,1.38,1.109),91.,18.,true,"stall")
	body.rotation.y = SHOP_ANGLE
	var part := Batch.new()
	for i in 14:
		part.block(Vector3((i-6.5)*.287,-.284,.389),Vector3(.282,.711,.112),_tone(TIMBER),.017)
	for y in [-.578,.048]:
		part.block(Vector3(0,y,.448),Vector3(4.083,.115,.119),WALNUT,.012)
	for x in [-1.949,0.,1.949]:
		for z in [-.392,.371]:
			part.block(Vector3(x,-.315,z),Vector3(.179,.747,.179),OAK,.016)
	part.block(Vector3(0,.084,0),Vector3(4.173,.127,1.041),ENDGRAIN,.024)
	var colors := [Color("#e84b2d"),Color("#ffb321"),Color("#88ba33"),Color("#904589")]
	for i in 4:
		var x := (i-1.5)*1.008
		for sign_z in [-1.,1.]:
			part.block(Vector3(x,.236,sign_z*.464),Vector3(.973,.206,.072),_tone(OAK),.01)
			part.block(Vector3(x+sign_z*.453,.231,0),Vector3(.078,.213,.926),TIMBER,.011)
		for j in 2:
			var n := 4-j
			for u in n:
				for v in n:
					var at := Vector3(x+(u-(n-1)*.5)*.199,.244+.159*j,(v-(n-1)*.5)*.197)
					var radius := rng.randf_range(.091,.112)
					var c := _tone(colors[i])
					_drum(part,at-Vector3.UP*.087,at,.055,radius,c,6)
					_drum(part,at,at+Vector3.UP*.084,radius,.057,c.lightened(.044),6)
					if j==1:
						part.block(at+Vector3(.023,.095,0),Vector3(.104,.029,.05),Color("#407338"),.008,
							Basis(Vector3.UP,rng.randf()*TAU)*Basis(Vector3.BACK,.32))
	part.finish(body,"FruitAndCounter")

func _barrel(world, id: String, at: Vector3) -> void:
	var body: RigidBody3D = world.piece(id,"wood",at,Vector3(.924,1.1,.924),51.,20.,false)
	var part := Batch.new()
	for i in 14:
		var a := Vector3.BACK.rotated(Vector3.UP,i*TAU/14)
		var b := a.rotated(Vector3.UP,TAU/14-.014)
		var c := _tone(TIMBER,.18)
		for side in [-1.,1.]:
			var end: Vector3 = Vector3.UP*side*.529
			part.face(a*.453,b*.453,b*.386+end,a*.386+end,(a+b+Vector3.UP*side*.25).normalized(),c)
	_drum(part,Vector3.DOWN*.539,Vector3.UP*.527,.381,.381,OAK,14)
	for y in [-.468,-.252,.252,.468]:
		var r := .472-absf(y)*.13
		_drum(part,Vector3.UP*(y-.046),Vector3.UP*(y+.046),r,r,IRON,14)
		for i in 6:
			var turn := Basis(Vector3.UP,i*TAU/6)
			part.block(turn*Vector3(0,y,r-.006),Vector3(.041,.041,.03),BRASS,.009,turn)
	for i in 5:
		var x := (i-2)*.138
		var length := 2.*sqrt(.369*.369-x*x)
		part.block(Vector3(x,.536,0),Vector3(.134,.024,length),_tone(TIMBER),.01)
	_drum(part,Vector3(.159,.544,.089),Vector3(.159,.564,.089),.043,.039,WALNUT,8)
	part.finish(body,"IronboundCask")
