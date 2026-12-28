extends Node3D
## Red-sailed cutter. Body placement is in harbour coordinates; meshes are local.
const Batch = preload("res://scripts/stonework.gd")
const OAK := Color("#a4552c")
const TEAK := Color("#c48248")
const TAR := Color("#452629")
const GOLD := Color("#efb855")
const BRONZE := Color("#b77932")
const IRON := Color("#34404a")
const ROPE := Color("#d4a76a")
const BLUE := Color("#1a4853")
const RED := Color("#bb1831")
const X := Vector3.RIGHT
const Y := Vector3.UP
const Z := Vector3.BACK
const DECK := 0.75
const SAIL_ROT := Basis(Vector3.UP, 0.17)
var rng := RandomNumberGenerator.new()


func build(world) -> void:
	rng.seed = 431
	_hull(world.piece("hull","ship",Vector3(8.4,-0.6,-0.9),Vector3(4.3,1.5,10),5000,300))
	_mast(world.piece("mast","wood",Vector3(8.4,4.86,-1.48),Vector3(.36,9.4,.36),220,45,true,"hull"))
	_sail(world.piece("sail","cloth",Vector3(8.4,5.33,-.32),Vector3(6.15,4.7,1.68),38,12,true,"mast"))
	_stern(world.piece("stern","wood",Vector3(8.4,.86,-5.06),Vector3(3.38,1.4,2.0),540,78,true,"hull"))
	_helm(world.piece("helm","wood",Vector3(8.4,2.20,-4.61),Vector3(1.04,1.26,.45),24,18,true,"stern"))
	_windlass(world.piece("windlass","wood",Vector3(8.52,.53,.55),Vector3(1.38,.74,.76),110,30,true,"hull"))
	_crate(world.piece("ship_crate","wood",Vector3(7.20,.62,-.65),Vector3(.90,.91,.90),28,12,false,"hull"))
	_barrel(world.piece("ship_barrel","wood",Vector3(9.62,.70,1.35),Vector3(.79,1.06,.79),55,15,false,"hull"))
	_chest(world.piece("ship_chest","wood",Vector3(8.15,.52,2.61),Vector3(1.20,.71,.72),32,16,false,"hull"))


func _tube(b: Batch, p: Vector3, q: Vector3, r: float, r2: float, c: Color, n := 12) -> void:
	var axis := (q-p).normalized()
	var u := axis.cross(Z if absf(axis.z)<.9 else X).normalized()
	var v := axis.cross(u)
	var last := u
	for i in range(1,n+1):
		var a := TAU*i/n
		var d := u*cos(a)+v*sin(a)
		b.face(p+last*r,p+d*r,q+d*r2,q+last*r2,(d+last).normalized(),c)
		b.face(p,p+d*r,p+last*r,p,-axis,c)
		b.face(q,q+d*r2,q+last*r2,q,axis,c)
		last = d


func _line(b: Batch, p: Vector3, q: Vector3, drop: float, width := .035) -> void:
	var last := p
	for j in range(1,9):
		var t := j/8.
		var next := p.lerp(q,t)-Y*(4.0*t*(1.0-t)*drop)
		b.beam(last,next,width,ROPE.darkened(.25))
		last = next


func _lamp(parent: Node3D, b: Batch, p: Vector3) -> void:
	b.block(p,Vector3(.235,.36,.235),Color("#ffd98a"))
	for side in [-1.,1.]:
		b.block(p+Y*.2*float(side),Vector3(.31,.073,.31),BRONZE,.02)
		for back in [-1.,1.]:
			b.block(p+Vector3(side*.113,0,back*.113),Vector3(.032,.38,.032),IRON)
	_tube(b,p+Y*.24,p+Y*.38,.21,.05,IRON,6)
	var lamp := OmniLight3D.new()
	lamp.light_color = Color("#ffa938")
	lamp.light_energy = 2.12
	lamp.omni_range = 2.45
	lamp.position = p
	parent.add_child(lamp)


func _width(z: float) -> float:
	return 2.30*(1.0-.25*pow(maxf(-z/5.25,0),3)-.96*pow(maxf(z/5.60,0),2.74))


func _hull(parent: Node3D) -> void:
	var b := Batch.new()
	# Taper the courses down to a narrow keel, leaving the working deck flat.
	var heights := [-1.47,-1.12,-.79,-.46,-.15,.13,.41,.65,DECK]
	var widths := [.14,.51,.73,.87,.951,.989,1.,1.,1.]
	for i in 28:
		var a := lerpf(-5.25,5.6,i/28.)
		var z := lerpf(-5.25,5.6,(i+1)/28.)
		b.face(Vector3(-_width(a),DECK-.012,a),Vector3(_width(a),DECK-.012,a),
			Vector3(_width(z),DECK-.012,z),Vector3(-_width(z),DECK-.012,z),Y,TAR)
		for j in 14:
			var left := j/7.-1.+.003
			var right := (j+1)/7.-1.-.003
			var tint := TEAK.darkened(.035*(j%4)+rng.randf_range(.0,.062))
			b.face(Vector3(_width(a)*left,DECK,a),Vector3(_width(a)*right,DECK,a),
				Vector3(_width(z)*right,DECK,z),Vector3(_width(z)*left,DECK,z),Y,tint)
		for s in [-1.,1.]:
			var u := Vector3(float(s)*_width(a),DECK,a)
			var v := Vector3(float(s)*_width(z),DECK,z)
			for j in heights.size()-1:
				var tint := OAK.darkened(.05*(j%3)+rng.randf_range(.02,.13))
				if j < 3:
					tint = TAR
				if j == 5:
					tint = BLUE
				var p := Vector3(u.x*widths[j],heights[j],a)
				var q := Vector3(v.x*widths[j],heights[j],z)
				var r := Vector3(v.x*widths[j+1],heights[j+1],z)
				var t := Vector3(u.x*widths[j+1],heights[j+1],a)
				b.face(p,q,r,t,(q-p).cross(t-p).normalized()*-float(s),tint)
				if j in [3,4,5,7]:
					b.beam(t,r,.084 if j!=7 else .146,BRONZE if j<7 else GOLD)
				if j == 5 and i%3==0 and i<22:
					var c := (p+r)*.5
					_tube(b,c,c+X*float(s)*.12,.138,.125,GOLD)
					_tube(b,c+X*float(s)*.12,c+X*float(s)*.132,.09,.09,IRON)
			if (s<0 and z>1.07 and a<3.32) or a < -3.4:
				continue
			var top_a := u+Y*(.52+.014*maxf(0,a*a-7.))
			var top_b := v+Y*(.52+.014*maxf(0,z*z-7.))
			b.beam(u,top_a,.116,TAR)
			b.beam(top_a,top_b,.12,OAK)
			b.beam(top_a+Y*.063,top_b+Y*.063,.052,GOLD)
			b.beam(u.lerp(top_a,.44),v.lerp(top_b,.44),.065,TAR)
			if i%3==0:
				b.block(top_a,Vector3.ONE*.16,BRONZE,.03)
	b.block(Vector3(0,DECK-.145,0),Vector3(2.1,.23,8.45),TAR)
	b.block(Vector3(0,-.015,-5.21),Vector3(3.39,1.52,.15),OAK,.04)
	b.beam(Vector3(0,-.92,5.02),Vector3(0,1.73,5.65),.24,TAR)
	b.beam(Vector3(0,-.77,5.16),Vector3(0,1.82,5.78),.095,GOLD)
	var tip := Vector3(0,2.29,6.98)
	_tube(b,Vector3(0,.80,4.06),tip,.145,.068,OAK)
	for i in 5:
		var c := tip-Vector3(0,.065,.13)*i
		_tube(b,c,c+Vector3(0,.027,.054),.096,.096,GOLD)
	_lamp(parent,b,Vector3(0,1.78,5.52))
	for side in [-1.,1.]:
		_line(b,tip,Vector3(side*1.7,.74,3.26),.13)
		for i in 7:
			var height := .205*(i+1)
			b.block(Vector3(side*1.41,DECK+height*.5,-1.92-i*.185),Vector3(.78,height,.186),OAK,.012)
			b.block(Vector3(side*1.41,DECK+height,-1.92-i*.185),Vector3(.81,.05,.226),TEAK,.015)
	b.finish(parent,"TeakHullAndBowsprit")


func _mast(parent: Node3D) -> void:
	var b := Batch.new()
	_tube(b,-Y*4.7,Y*4.7,.225,.115,OAK)
	for h in [-4.53,-4.32,-2.68,-.1,2.78,3.25,4.36]:
		var r := .24 if h < 0 else .158
		_tube(b,Y*float(h),Y*(h+.118),r,r,BRONZE)
	for side in [-1,1]:
		var start := Vector3(side*2.12,-4.45,-.65)
		var end := Y*3.08
		for k in 3:
			_line(b,start-Z*(k*.59),end-Z*(k*.095),.045,.048)
		for i in 15:
			var t := i*.053+.07
			var p := start.lerp(end,t)-Y*.042
			b.beam(p,p-Z*lerpf(1.18,.19,t),.036,ROPE.darkened(.29))
	_tube(b,Y*3.03,Y*3.3,.28,.65,TAR)
	_tube(b,Y*3.30,Y*3.61,.65,.67,OAK)
	_tube(b,Y*3.61,Y*3.68,.702,.702,GOLD)
	_tube(b,Y*4.60,Y*4.92,.145,.012,GOLD)
	for i in 8:
		var a := i/8.
		var z := (i+1)/8.
		var p := Vector3(-a*2.47,4.49+sin(a*6.)*.12,sin(a*8.)*.24)
		var q := Vector3(-z*2.47,4.49+sin(z*6.)*.12,sin(z*8.)*.24)
		b.face(p,q,q-Y*(.78-.69*z),p-Y*(.78-.69*a),Z,RED.lightened(.06))
		b.face(p,q,q-Y*(.78-.69*z),p-Y*(.78-.69*a),-Z,RED)
		b.beam(p,q,.028,GOLD)
	b.finish(parent,"MastShroudsAndPennant")


# The same curved cloth coordinates carry the hem, highlights and gold inlay.
func _cloth(uv: Vector2, raise := 0.) -> Vector3:
	var x := uv.x
	var y := uv.y
	var swell := (1.-x*x)*(1.-y*y)
	var ripple := (.052*sin(x*27.+y*1.19)+.025*sin(49.*x-y))*(.78-y*.21)
	return SAIL_ROT * Vector3(x*(3.04-.24*y),y*2.29-.28*(1.-x*x),
		-.78*y+.86*swell+ripple+raise)


func _patch(b: Batch, p: Vector2, q: Vector2, r: Vector2, s: Vector2, color: Color, offset: float) -> void:
	var a := _cloth(p,offset)
	var z := _cloth(q,offset)
	var c := _cloth(r,offset)
	var d := _cloth(s,offset)
	var n := (z-a).cross(d-a).normalized()
	if n.z < 0:
		n = -n
	b.face(a,z,c,d,n,color)
	if offset==0:
		b.face(a,z,c,d,-n,color.darkened(.16))


func _sail(parent: Node3D) -> void:
	var b := Batch.new()
	for j in 22:
		for i in 48:
			var p := Vector2(i/24.-1.,j/11.-1.)
			var dx := Vector2(1./24.,0)
			var dy := Vector2(0,1./11.)
			var tint := RED.lightened(.08+.075*cos(i*.54)+.018*(i%4))
			if j==0 or j==21 or i==0 or i==47:
				tint = Color("#81142a")
			_patch(b,p,p+dx,p+dx+dy,p+dy,tint,0)
	for side in [-1.,1.]:
		for i in 48:
			var f := i/24.-1.
			var g := (i+1)/24.-1.
			b.beam(_cloth(Vector2(f,side*.936),.028),_cloth(Vector2(g,side*.936),.028),.043,GOLD)
			b.beam(_cloth(Vector2(side*.964,f),.026),_cloth(Vector2(side*.964,g),.026),.04,BRONZE)
		_line(b,_cloth(Vector2(side,1)),Vector3(0,3.20,-1.16),.09)
		_line(b,_cloth(Vector2(side,-1)),Vector3(side*2.09,-4.51,.81),.13)
	# The compass rose is laid in narrow strips so its points follow the folds.
	var ratio := Vector2(.77,1)
	for i in 64:
		var p := Vector2.from_angle(i*TAU/64.)*ratio
		var q := Vector2.from_angle((i+1)*TAU/64.)*ratio
		_patch(b,p*.458,p*.488,q*.488,q*.458,GOLD,.055)
	for i in 8:
		var n := Vector2.from_angle(i*TAU/8.)
		var reach := .78 if i%2==0 else .52
		for j in 9:
			var f := j/9.
			var g := minf((j+1)/9.,.999)
			var p := n*reach*f
			var q := n*reach*g
			for s in [-1.,1.]:
				var w := n.orthogonal()*float(s)*.126
				var col := Color("#fff1a8") if s>0 else GOLD
				_patch(b,p*ratio,q*ratio,(q+w*(1.-g))*ratio,(p+w*(1.-f))*ratio,col,.084)
	var cross := SAIL_ROT*Vector3(0,2.37,-.78)
	_tube(b,cross+SAIL_ROT*X*-3.35,cross+SAIL_ROT*X*3.35,.096,.096,TAR)
	b.beam(cross,Vector3(0,2.37,-1.16),.17,BRONZE)
	for i in range(-7,8):
		var x := i*.45
		_tube(b,cross+SAIL_ROT*X*(x-.044),cross+SAIL_ROT*X*(x+.044),.116,.116,ROPE)
		if abs(i)<7:
			b.beam(cross+SAIL_ROT*X*x,_cloth(Vector2(x/2.8,.966),.034),.031,ROPE)
	b.finish(parent,"ScarletCanvasAndWindRose")


func _stern(parent: Node3D) -> void:
	var b := Batch.new()
	b.block(Vector3.ZERO,Vector3(3.4,1.37,2.04),BLUE,.085)
	for side in [-1.,1.]:
		for i in 3:
			var p := Vector3(side*1.72,-.05,(i-1)*.60)
			b.block(p,Vector3(.056,.57,.49),GOLD)
			b.block(p,Vector3(.085,.60,.051),TAR)
			b.block(p,Vector3(.095,.056,.50),TAR)
		for j in 5:
			var p := Vector3(side*1.7,.73,-.96+.48*j)
			b.beam(p,p+Y*.53,.10,TAR)
		b.beam(Vector3(side*1.70,1.24,-1),Vector3(side*1.70,1.24,1),.115,GOLD)
		_lamp(parent,b,Vector3(side*1.7,1.51,.94))
	for j in 11:
		b.block(Vector3((j-5)*.33,.665,0),Vector3(.324,.08,2.09),TEAK.darkened(.058*(j%3)))
	for h in [-.59,.4,.62]:
		b.block(Y*float(h),Vector3(3.58,.095,2.14),BRONZE,.022)
	b.block(Z*1.05,Vector3(.86,1.26,.12),TAR,.04)
	for i in 4:
		b.block(Vector3((i-1.5)*.19,-.087,1.122),Vector3(.18,1.12,.045),OAK)
	b.block(Vector3(.23,-.06,1.18),Vector3.ONE*.09,GOLD)
	b.finish(parent,"Quarterdeck")


func _helm(parent: Node3D) -> void:
	var b := Batch.new()
	b.block(Vector3(0,-.3,-.095),Vector3(.19,.68,.17),TAR,.03)
	_tube(b,Vector3(0,0,-.21),Vector3(0,0,.19),.13,.13,BRONZE)
	for j in 24:
		var d := Vector3(cos(j*TAU/24.),sin(j*TAU/24.),0)
		b.beam(d*.396,d.rotated(Z,TAU/24.)*.396,.061,TEAK)
		if j%3==0:
			_tube(b,d*.12,d*.57,.036,.041,OAK,6)
			_tube(b,d*.505,d*.57,.057,.046,GOLD,6)
	b.finish(parent,"SpokedWheel")


func _windlass(parent: Node3D) -> void:
	var b := Batch.new()
	for side in [-1.,1.]:
		b.block(X*float(side)*.53,Vector3(.14,.73,.51),OAK,.021)
		_tube(b,X*float(side)*.43,X*float(side)*.48,.345,.345,IRON)
	_tube(b,-X*.68,X*.68,.18,.18,BRONZE)
	for j in 13:
		var p := X*((j-6)*.064)
		_tube(b,p-X*.028,p+X*.028,.25,.25,ROPE,10)
	b.beam(X*.65,X*.65+Y*.34,.057,IRON)
	b.beam(X*.65+Y*.34,X*.82+Y*.34,.062,TAR)
	b.finish(parent,"RopeDrum")


func _crate(parent: Node3D) -> void:
	var b := Batch.new()
	b.block(Vector3.ZERO,Vector3.ONE*.824,TEAK,.017)
	for i in 3:
		var basis := Basis(Vector3.ONE.normalized(),TAU*i/3.)
		for s in [-1.,1.]:
			for t in [-1.,1.]:
				b.block(basis*Vector3(s*.401,t*.402,0),Vector3(.09,.09,.9),OAK,.01,basis)
		b.beam(basis*Vector3(-.36,-.36,.415),basis*Vector3(.36,.36,.415),.066,OAK)
	b.finish(parent,"CrateBattens")


func _barrel(parent: Node3D) -> void:
	var b := Batch.new()
	_tube(b,-Y*.53,Vector3.ZERO,.33,.395,OAK)
	_tube(b,Vector3.ZERO,Y*.53,.395,.33,TEAK)
	for h in [-.47,-.24,.24,.47]:
		var r := .405-.118*absf(h)
		_tube(b,Y*(h-.033),Y*(h+.033),r,r,IRON)
	_tube(b,Y*.535,Y*.548,.28,.28,OAK)
	b.finish(parent,"BandedCask")


func _chest(parent: Node3D) -> void:
	var b := Batch.new()
	b.block(Y*-.09,Vector3(1.17,.52,.69),BLUE,.042)
	b.block(Y*.245,Vector3(1.19,.21,.70),OAK,.08)
	for s in [-1.,1.]:
		b.block(X*float(s)*.445,Vector3(.092,.71,.72),BRONZE,.034)
	b.block(Y*.136,Vector3(1.2,.057,.711),GOLD,.012)
	b.block(Vector3(0,.09,.372),Vector3(.172,.193,.041),GOLD,.021)
	b.finish(parent,"BrassBoundChest")
