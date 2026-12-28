extends Node3D
const B = preload("res://scripts/stonework.gd")
const WATER = preload("res://scripts/river.gdshader")
const F = preload("res://scripts/figurine.gd")
const STONE := Color("958782")
const OAK := Color("a47242")
const IRON := Color("414044")
var w
var rng := RandomNumberGenerator.new()
var tiles := {}
var pits := {}

func build(world) -> void:
	w = world
	rng.seed = 551
	var sea := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(146.,146.)
	plane.subdivide_width = 110
	plane.subdivide_depth = 190
	sea.mesh = plane
	var shader := ShaderMaterial.new()
	shader.shader = WATER
	sea.material_override = shader
	sea.position.y = -1.
	sea.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sea)
	_fixed(Vector3(-19,-3,0),Vector3(36,2,70))
	var road := B.new()
	for j in 19:
		for k in 3:
			road.block(Vector3(-6.21+k*.993,.001,11.28+j*.522),Vector3(.98,.048,.506),STONE.darkened(rng.randf()*.24),.02)
	road.finish(self,"Entry")
	var under := B.new()
	under.block(Vector3(-19,-2.4,0),Vector3(36,.8,70),Color("6e4c3b"))
	under.finish(self,"Subsoil")
	for a in [[-26.,0.,22.,70.],[-8.,-23.,14.,24.],[-8.,23.,14.,24.]]:
		var c := Vector3(a[0],-1.,a[1])
		var sz := Vector3(a[2],2.,a[3])
		_fixed(c,sz)
		var t := B.new()
		t.block(c,sz,Color("627549"))
		t.finish(self,"Shore")
	for x in range(-15,-1):
		for z in range(-11,11):
			var p := Vector3(x+.5,-1.,z+.5)
			var node := _fixed(p,Vector3(1,2,1))
			tiles[Vector2i(x,z)] = node
			var tile := B.new()
			tile.block(Vector3(0,-.115,0),Vector3(1.,1.77,1.),Color("774d3b"))
			var moss:bool = (x<-12 or z>8 or (x< -6 and z< -6)) and not (x in [-7,-6])
			tile.block(Vector3(0,.854,0),Vector3(1.,.185,1.),Color("56663e") if moss else Color("615757"))
			if moss:
				tile.block(Vector3(0,.965,0),Vector3(1.,.07,1.),Color("617548").lightened(rng.randf()*.047))
				for i in 7:
					tile.block(Vector3(rng.randf_range(-.45,.45),1.,rng.randf_range(-.45,.45)),Vector3(.071,.025,.06),Color("b99b47"))
			else:
				var rock := Color("a79986") if x in [-8,-7,-6] or z in [0,1,2] else Color("867d77")
				for i in 2:
					tile.block(Vector3(0,.964,i*.5-.25),Vector3(.986,.072,.484),rock.lightened(rng.randf_range(-.137,.13)),.028)
			if x==-2:
				for i in 4:
					tile.block(Vector3(.5,.78-i*.42,0),Vector3(.28,.411,.989),STONE.darkened(i*.088),.034)
			tile.finish(node,"Paving")
	_pier()
	_props()
	_actor("hero","ranger",Vector3(-6.34,0.,7.12),-.37)
	_actor("watch","shield",Vector3(-4.83,0.,-4.48),2.82)
	_actor("sailor","torch",Vector3(-1.82,0.,2.59),1.7)

func _fixed(p:Vector3,sz:Vector3) -> StaticBody3D:
	var node := StaticBody3D.new()
	add_child(node)
	node.position = p
	var c := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = sz
	c.shape = box
	node.add_child(c)
	return node

func dig(point:Vector3,depth:int) -> bool:
	var cell := Vector2i(floori(point.x),floori(point.z))
	if cell not in tiles or depth<0 or depth>2:
		return false
	pits[cell] = depth
	tiles[cell].position.y = -1.-depth*.83
	return true

func _pier() -> void:
	for i in 5:
		var x := -.275+1.45*i
		var id := "pier"+str(i+1)
		var body:RigidBody3D = w.piece(id,"wood",Vector3(x,-.15,1.3),Vector3(1.443,.30,2.6),230.,36.)
		var b := B.new()
		for k in 5:
			b.block(Vector3((k-2)*.29,.068,0),Vector3(.278,.162,2.61),OAK.lightened(rng.randf_range(-.17,.14)),.013)
			for s:float in [-1.,1.]:
				b.block(Vector3((k-2)*.29,.151,s*1.01),Vector3(.047,.01,.044),IRON)
		for s:float in [-1.,1.]:
			b.block(Vector3(0,-.08,s*.99),Vector3(1.448,.17,.21),Color("594033"))
		b.finish(body,"Deck")
		if i%2==0:
			for s:float in [-1.,1.]:
				var post:RigidBody3D = w.piece("post%d%s"%[i,"n" if s<0 else "s"],"wood",Vector3(x,-.503,1.3+s*1.39),Vector3(.227,2.12,.22),83,22,true,id)
				var p := B.new()
				p.block(Vector3.ZERO,Vector3(.24,2.12,.24),Color("61402b"),.022)
				for k in 3:
					p.block(Vector3(0,.73+k*.084,0),Vector3(.267,.073,.264),Color("c7a671"),.01)
				p.finish(post,"Tie")
	# The last few centimetres of the gangway rise to the ship's deck.
	var plank:RigidBody3D = w.piece("gangway","wood",Vector3(6.04,.079,1.3),Vector3(.74,.086,1.78),31.,17.,true,"pier5")
	plank.rotation.z = .22
	var t := B.new()
	for i in 4:
		t.block(Vector3((i-1.5)*.181,0,0),Vector3(.177,.086,1.78),OAK,.01)
	t.finish(plank,"Planks")

func _props() -> void:
	var counter := 0
	for p:Vector3 in [Vector3(-2.4,.46,4.58),Vector3(-3.36,.46,4.58),Vector3(-2.43,1.39,4.58),Vector3(-3.41,.46,5.57),Vector3(-8.38,.46,-3.71),Vector3(-9.34,.46,-3.73),Vector3(-8.34,1.39,-3.7),Vector3(-8.37,.46,-2.68)]:
		counter += 1
		var box:RigidBody3D = w.piece("crate"+str(counter),"wood",p,Vector3.ONE*.91,33.,18.,false)
		var b := B.new()
		b.block(Vector3.ZERO,Vector3.ONE*.824,Color("89522e"),.02)
		for axis in 3:
			var r:Basis = [Basis.IDENTITY,Basis(Vector3.UP,PI*.5),Basis(Vector3.RIGHT,PI*.5)][axis]
			for side:float in [-1.,1.]:
				for k:float in [-1.,1.]:
					b.block(r*Vector3(.374*k,0,side*.416),Vector3(.094,.864,.074),OAK,.011,r)
					b.block(r*Vector3(0,k*.374,side*.416),Vector3(.86,.094,.078),OAK,.013,r)
				b.block(r*Vector3(0,0,.419*side),Vector3(.1,1.014,.056),Color("ce975c"),.009,r*Basis(Vector3.BACK,PI/4))
		b.finish(box,"Packing")
	for p:Vector3 in [Vector3(-2.1,0,7.37),Vector3(-8.74,0,7.41),Vector3(-7.21,0,-4.36),Vector3(-1.76,0,-.58)]:
		var lamp:RigidBody3D = w.piece("lamp"+str(counter-7),"wood",p+Vector3.UP*1.47,Vector3(.29,2.94,.29),39.,21.)
		counter+=1
		var l := B.new()
		l.block(Vector3.ZERO,Vector3(.157,2.9,.157),Color("724225"),.022)
		for h:float in [-1.32,.83,1.45]:
			l.block(Vector3.UP*h,Vector3(.51,.18,.51),IRON,.047)
		l.block(Vector3.UP*1.59,Vector3(.24,.145,.24),Color("c89346"),.021)
		l.finish(lamp,"Lantern")
		var a := B.new()
		a.block(Vector3.UP*1.14,Vector3(.335,.52,.335),Color("ffdb80"),.054)
		a.finish(lamp,"Glass")
		var mat:StandardMaterial3D = lamp.get_node("Glass").material_override
		mat.emission_enabled = true
		mat.emission = Color("ff9f39")
		mat.emission_energy_multiplier = 2.
		var light := OmniLight3D.new()
		light.position.y = 1.1
		light.light_color = Color("ff953e")
		light.light_energy = 2.8
		light.omni_range = 4.9
		lamp.add_child(light)
	for i in 5:
		if i==1:
			continue
		var b := B.new()
		var body:RigidBody3D = w.piece("fence"+str(i),"wood",Vector3(-2.69-i*2.47,.43,9.68),Vector3(2.39,.86,.19),44.,19.)
		for x:float in [-1.1,1.1]:
			b.block(Vector3(x,0,0),Vector3(.134,1.03,.15),Color("654833"),.021)
		for h:float in [-.134,.26]:
			b.block(Vector3.UP*h,Vector3(2.32,.127,.104),OAK,.015)
		b.finish(body,"Fence")

func _actor(id:String,kind:String,foot:Vector3,angle:float) -> void:
	var body:RigidBody3D = w.piece(id,"person",foot+Vector3.UP*.89,Vector3(.575,1.74,.54),74.,54. if id=="hero" else 34.)
	var f := F.new()
	f.name = "Figure"
	body.add_child(f)
	f.build(kind)
	f.position.y = -.89
	body.rotation.y = angle
	if id!="hero":
		return
	var ring := MeshInstance3D.new()
	var mesh := TorusMesh.new()
	mesh.inner_radius = .66
	mesh.outer_radius = .723
	mesh.rings = 40
	ring.mesh = mesh
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color("ffdd68")
	mat.emission_enabled = true
	mat.emission = Color("ffc360")
	ring.material_override = mat
	ring.position.y = -.843
	body.add_child(ring)
