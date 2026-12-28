extends Node3D
## Local adjudication for Dusk, turn 1. All times are measured from the start
## of the shot. The last frame and the persistent map use the same transform.
const Batch = preload("res://scripts/stonework.gd")
const LENGTH := 7.60
const RELEASE := 2.48
const HIT := 1.85
const END := Vector3(-.26,.0,-3.34)
const ANGLE := Vector3(-1.74,1.16,0)
const START := Vector3(0,6.935,-6.78)
const BURNT := Color("402822")
var table
var chapel
var bell:Node3D
var broken := Node3D.new()
var scorch := Node3D.new()
var debris := Node3D.new()
var fx
var bits := []
var rng := RandomNumberGenerator.new()
var rest: Vector3

func build(root) -> void:
	table = root
	chapel = root.get_node("Chapel")
	bell = chapel.bell
	rng.seed = 7144
	for p in [broken,scorch,debris]:
		add_child(p)
	broken.name = "SplitBeam"
	scorch.name = "Soot"
	debris.name = "Chips"
	var beam := Batch.new()
	for s:float in [-1.,1.]:
		beam.block(Vector3(s*1.14,6.956,-6.781),Vector3(.59,.242,.302),BURNT,.02)
		beam.block(Vector3(s*.98,6.956,-6.781),Vector3(.114,.29,.336),Color("8d5932"),.018)
		for i in 7:
			var a := Vector3(s*.862,6.86+i*.028,-6.78+rng.randf_range(-.105,.105))
			var b := a+Vector3(-s*rng.randf_range(.06,.32),rng.randf_range(-.18,.02),.035)
			beam.beam(a,b,.055,BURNT.lightened(rng.randf_range(0,.16)))
	beam.finish(broken,"Splinters")
	var b := Batch.new()
	for i in 24:
		var pos := Vector3(rng.randf_range(-1.05,1.05),4.508,-5.95-rng.randf_range(.0,.62))
		b.block(pos,Vector3(.37,.021,.21),Color("51423e"),.0,Basis(Vector3.UP,rng.randf_range(-1.,1.)))
	b.finish(scorch,"Scars")
	var stones := Batch.new()
	for i in 57:
		var pivot := END+Vector3(rng.randf_range(-1.79,1.73),0,rng.randf_range(-1.11,1.1))
		if pivot.distance_to(Vector3(0,0,.6))<2.55:
			continue
		pivot.y = _floor(pivot)
		var size := rng.randf_range(.049,.19)
		var dark := i%5==0
		stones.block(pivot+Vector3.UP*size*.21,Vector3(size*1.44,size*.67,size),BURNT if dark else Color("937f6b").lightened(rng.randf_range(.0,.28)),.023,Basis.from_euler(Vector3(.23,rng.randf_range(0,PI),.19)))
	stones.finish(debris,"Fragments")
	rest = END
	rest.y = _contact(END,ANGLE)
	restore(false)

# Evaluate the transformed bronze profile against the stairs and raised paving.
func _floor(p:Vector3) -> float:
	var h := .098 if p.distance_to(Vector3(0,0,.6)) < 3.93 else .039
	if absf(p.x)<2.125 and p.z < -3.0425:
		h = maxf(h,clampf(1.+floorf((-3.0425-p.z)/.279),1.,6.)*.175)
	return h

func _contact(p:Vector3,ang:Vector3) -> float:
	var h := .0
	var basis := Basis.from_euler(ang)
	for sample in [[.13,.265],[.5,.393],[.606,.615],[.624,1.064],[.812,1.519],[.942,1.748],[.851,1.766]]:
		for i in 24:
			var v := basis*Vector3(sample[0]*sin(i*TAU/24),-sample[1],sample[0]*cos(i*TAU/24))
			h = maxf(h,_floor(p+Vector3(v.x,0,v.z))-v.y)
	return h

func restore(fallen:bool) -> void:
	broken.visible = fallen
	scorch.visible = fallen
	debris.visible = fallen
	chapel.suspended = not fallen
	chapel.get_node("Yoke").visible = not fallen
	bell.get_node("BellGlow").visible = not fallen
	if fallen:
		bell.global_position = rest
		bell.rotation = ANGLE
	else:
		bell.global_position = START
		bell.rotation = Vector3.ZERO

func prepare() -> void:
	chapel.suspended = false
	fx = load("res://scripts/dusk_fireball.gd").new()
	add_child(fx)
	fx.build(Vector3(.36,1.43,8.83),Vector3(0,5.9,-6.04))
	# Splinters from the yoke, masonry dust and chips from the two impacts.
	for event in [[2.48,Vector3(0,6.94,-6.72)],[3.03,Vector3(.08,4.52,-5.89)],[3.90,Vector3(1.1,.42,-3.33)]]:
		for i in 33:
			var obj := MeshInstance3D.new()
			var mesh := BoxMesh.new()
			var wood:bool = event[0]==2.48
			var size := rng.randf_range(.043,.164)
			mesh.size = Vector3(size*(2.37 if wood else 1.),size*.45,size*.66)
			var mat := StandardMaterial3D.new()
			mat.albedo_color = BURNT.lightened(rng.randf_range(.01,.14)) if wood else Color("aa9983")
			obj.mesh = mesh
			obj.material_override = mat
			add_child(obj)
			obj.visible = false
			var v := Vector3(rng.randf_range(-3.3,3.3),rng.randf_range(.24,3.12),rng.randf_range(.32,3.7))
			bits.append([obj,event[0]+rng.randf_range(0,.13),event[1],v,rng.randf_range(.47,.96)])

func _arc(t:float, a:float,b:float, p:Vector3,q:Vector3, ang0:Vector3,ang1:Vector3, g:=9.81) -> void:
	var f := clampf((t-a)/(b-a),0.,1.)
	bell.global_position = p.lerp(q,f)+Vector3.UP*(.5*g*(b-a)*(b-a)*f*(1.-f))
	bell.rotation = ang0.lerp(ang1,f)

func _drop(t:float) -> void:
	var ledge := Vector3(.055,6.48,-6.0)
	var a := Vector3(-.485,.084,0)
	var step := Vector3(.14,1.45,-4.63)
	var b := Vector3(-1.59,.52,.035)
	var next := Vector3(-.14,1.09,-3.88)
	var c := Vector3(-1.65,.811,-.09)
	if t<RELEASE:
		bell.position = Vector3(0,5.885,1.92)
		bell.rotation = Vector3(.28*sin((t-HIT)*7.3)*smoothstep(HIT,HIT+.12,t),0,.063*sin(t*4.9))
	elif t<3.03:
		_arc(t,RELEASE,3.03,START,ledge,Vector3(-.28,0,-.025),a,2.94)
	elif t<3.9:
		_arc(t,3.03,3.90,ledge,step,a,b,13.1)
	elif t<4.22:
		_arc(t,3.9,4.22,step,next,b,c,15.4)
	elif t<4.52:
		_arc(t,4.22,4.52,next,rest,c,ANGLE,14.3)
	else:
		bell.rotation = ANGLE+Vector3(.064,.024,.024)*exp(-5.*(t-4.52))*sin((t-4.52)*19.)
		bell.global_position = rest
	if t>=3.75 and t<5.67:
		bell.global_position.y = maxf(bell.global_position.y,_contact(bell.global_position,bell.rotation))

func seek(t:float) -> void:
	fx.seek(t-.9)
	broken.visible = t>=RELEASE
	scorch.visible = t>HIT+.11
	debris.visible = t>=3.91
	bell.get_node("BellGlow").visible = t<HIT
	chapel.get_node("Yoke").visible = t<RELEASE
	_drop(t)
	for item in bits:
		var dt:float = t-item[1]
		var obj:MeshInstance3D = item[0]
		obj.visible = dt>0 and dt<item[4]
		if obj.visible:
			obj.position = item[2]+item[3]*dt+Vector3.DOWN*(4.905*dt*dt)
			obj.rotation = item[3]*dt*3.
			obj.scale = Vector3.ONE*clampf((item[4]-dt)*5.,.001,1.)
	var cast := smoothstep(.33,.86,t)*(1.-smoothstep(1.12,1.68,t))
	table.hero._arms[1].rotation.x = cast*1.82
	table.hero._chest.rotation.y = -cast*.27
	var sentry = table.get_node("Sentry")
	var evade := smoothstep(1.87,2.62,t)
	sentry.position = Vector3(-2.98,.02,-3.41).lerp(Vector3(-3.94,.025,-2.74),evade)
	sentry.rotation.y = lerpf(3.43,4.48,evade)-1.02*smoothstep(4.58,5.39,t)
	sentry._arms[1].rotation.x = .36+1.15*evade-.84*smoothstep(4.7,5.61,t)
	table.get_node("Traveler").rotation.y = lerpf(2.53,.83,smoothstep(1.39,2.06,t))
	var fly := smoothstep(1.03,2.38,t)
	var down := smoothstep(2.81,4.52,t)
	var widen := smoothstep(5.4,7.59,t)
	table.focus = table.LOOK.lerp(Vector3(0,4.88,-5.98),fly).lerp(Vector3(.4,1.6,-3.87),down).lerp(Vector3(.12,2.98,-3.59),widen)
	table.camera.size = lerpf(23.75,11.8,fly)-3.22*down+6.1*widen
	table.tilt = lerpf(table.TILT,.393,fly)+.23*down-.046*widen
	table.yaw = lerpf(table.YAW,.27,fly)+.42*down-.43*widen
	for strike:float in [HIT,3.03,3.90,4.22,4.52]:
		if t>=strike:
			var u := t-strike
			var power := .223 if strike==HIT or strike==3.90 else .082
			table.focus += Vector3(sin(u*117),cos(u*84),0)*power*exp(-12.*u)
	table._camera()
