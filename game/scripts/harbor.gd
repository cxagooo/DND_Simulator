extends Node3D
## Independent real-time tabletop. Input is data only; no executable payloads.
const Q = preload("res://scripts/harbor_quay.gd")
const Batch = preload("res://scripts/stonework.gd")
const Fire = preload("res://scripts/dusk_fireball.gd")
const Path = preload("res://scripts/harbor_path.gd")
const View = preload("res://scripts/harbor_view.gd")
const FUEL := ["wood","rope","cloth","ship"]
const WATER := -1.
const FLOW := .58 # m/s along +Z, matching the moving texture in river.gdshader
const FOG_RADIUS := 6.096
var fog:Node3D
var fog_owner := ""
var fog_remaining := 0.
var removing := {}
var quay := Q.new()
var view := View.new()
var bodies := {}
var items := {}
var env := ProjectSettings.globalize_path("res://../.local/harbor").simplify_path()
var tick := 0.
var saved_in := -1.
var burn_time := 0.
var key := ""
var event := {}
var fly := 0.
var fx := Fire.new()
var route := PackedVector3Array()
var mover := ""
var jumping := {}
var climbing := {}
var casts := {}
const TWIG_TIP := Vector3(.68,.225,.024)
var twig_motion := {}
var destination := Vector3.ZERO
var replan := .0
var flames := {}
var frost := {}
var camera_shot := false
var now := 0.
var tests := false
var next_photo := -1.
var coolant := {}
var seq := 0
var rng := RandomNumberGenerator.new()

func _ready() -> void:
	Engine.max_fps = 60
	get_window().title = "赤帆港"
	var args := OS.get_cmdline_user_args()
	camera_shot = "--photo" in args
	tests = tests or "--lab" in args or camera_shot
	if tests:
		env += "-lab"
	DirAccess.make_dir_recursive_absolute(env)
	if camera_shot:
		get_window().size = Vector2i(1680,1050)
	add_child(view)
	view.setup()
	add_child(quay)
	quay.build(self)
	for module in ["land","ship","trade"]:
		var node:Node3D = load("res://scripts/harbor_"+module+".gd").new()
		add_child(node)
		node.build(self)
	_twig()
	add_child(fx)
	fx.build(Vector3.UP,Vector3.BACK)
	fx.seek(-1.)
	if not tests:
		_restore()
	_write("ready",{"process":OS.get_process_id(),"items":bodies.size()})
	_inventory()
	if camera_shot:
		for i in 8:
			await get_tree().process_frame
		_photo(true)

func _twig() -> void:
	var obj := piece("branch","wood",Vector3(-1.55,3.32,13.35),Vector3(.87,.095,.105),.34,4.,true,"tree")
	var b := Batch.new()
	b.beam(Vector3(-.446,-.04,0),Vector3(.41,.04,0),.081,Color("955225"))
	b.beam(Vector3(.08,0.,0),Vector3(.31,.19,.024),.046,Color("ad7539"))
	b.beam(Vector3(.30,.185,.024),Vector3(.53,.185,.024),.022,Color("89522c"))
	b.beam(Vector3(.52,.185,.024),TWIG_TIP,.009,Color("844629"))
	b.block(Vector3(-.45,-.04,0),Vector3(.026,.076,.082),Color("eed599"))
	for i in 4:
		b.block(Vector3(.3+.063*i,.16 if i<2 else .052,(-1 if i%2 else 1)*.054),Vector3(.15,.048,.11),Color("b7b22d") if i%2 else Color("8aa32a"),.016,Basis(Vector3.UP,i*1.16))
	b.finish(obj,"Twig")
	obj.linear_damp_mode = RigidBody3D.DAMP_MODE_REPLACE
	obj.linear_damp = 0.
	obj.body_entered.connect(_impact.bind("branch"))
	for person in ["hero","watch","sailor"]:
		bodies[person].get_node("Figure").process_priority = -1

func _attach_twig(who:String,part:String) -> void:
	var obj:RigidBody3D = bodies.branch
	var old:String = items.branch.support
	if old in bodies and items[old].kind=="person":
		obj.remove_collision_exception_with(bodies[old])
	obj.linear_velocity = Vector3.ZERO
	obj.angular_velocity = Vector3.ZERO
	obj.freeze = true
	obj.add_collision_exception_with(bodies[who])
	items.branch.support = who
	items.branch.socket = part
	twig_motion = {"start":obj.transform,"age":0.}

func _twig_pose(dt:float) -> void:
	var owner:String = items.branch.support
	if owner not in ["hero","watch","sailor"] or items.branch.gone:
		return
	var holder:RigidBody3D = bodies[owner]
	var figure = holder.get_node("Figure")
	var nose:bool = items.branch.get("socket","")=="nostril"
	var pose := Transform3D(holder.basis,holder.to_global(Vector3(.45,.13,-.36)))
	if nose:
		var anchor:Transform3D = figure.nostril_transform()
		var stem := Vector3(.11,.16,1.).normalized()
		var side := stem.cross(Vector3.UP).normalized()
		var orientation := Basis(stem,side.cross(stem),side)
		pose = anchor*Transform3D(orientation,Vector3(0,.003,.002)-orientation*TWIG_TIP)
	if not twig_motion.is_empty():
		twig_motion.age += dt
		var weight := smoothstep(0.,.51,twig_motion.age)
		pose = twig_motion.start.interpolate_with(pose,weight)
		if weight>=1.:
			twig_motion.clear()
			if nose:
				figure.flinch()
			_dirty()
	bodies.branch.transform = pose

func _impact(other:Node,id:String) -> void:
	if id not in casts:
		return
	var obj:RigidBody3D = bodies[id]
	var part := "surface"
	if str(other.name) in items and items[str(other.name)].kind=="person":
		part = "helmet" if obj.position.y-other.position.y>.5 else "body"
		_look(other,bodies[casts[id]].position)
	casts.erase(id)
	_write("impact",{"item":id,"object":str(other.name),"at":_vect(obj.position),"part":part})
	_impact_photo()
	_dirty()

func _impact_photo() -> void:
	if DisplayServer.get_name()=="headless":
		return
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(env.path_join("contact.png"))

func piece(id:String,kind:String,pos:Vector3,size:Vector3,mass_kg:float,hp:float,anchored:bool=true,support:String="") -> RigidBody3D:
	assert(not bodies.has(id))
	var obj := RigidBody3D.new()
	obj.name = id
	obj.mass = mass_kg
	obj.freeze = anchored
	obj.position = pos
	var mat := PhysicsMaterial.new()
	mat.friction = .76
	mat.bounce = .083
	obj.physics_material_override = mat
	obj.contact_monitor = true
	obj.max_contacts_reported = 5
	obj.continuous_cd = not anchored
	var collision := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	collision.shape = shape
	obj.add_child(collision)
	add_child(obj)
	bodies[id] = obj
	items[id] = {"kind":kind,"hp":hp,"max":hp,"size":size,"support":support,"fire":0.,"cold":false,"gone":false}
	return obj

func _target(v:Variant) -> Variant:
	if v is String and v in bodies and not items[v].gone:
		return bodies[v].position
	if v is Array and v.size()==3:
		for n in v:
			if typeof(n) not in [TYPE_FLOAT,TYPE_INT] or not is_finite(n) or absf(n)>90.:
				return null
		return Vector3(v[0],v[1],v[2])
	return null

func _dist(id:String,p:Vector3) -> float:
	var h:Vector3 = items[id].size*.5
	return (abs(bodies[id].to_local(p))-h).max(Vector3.ZERO).length()

func _drop(id:String,force:Vector3) -> void:
	jumping.erase(id)
	var obj:RigidBody3D = bodies[id]
	var d:Dictionary = items[id]
	if id=="branch":
		twig_motion.clear()
		d.erase("socket")
	d.support = ""
	obj.freeze = false
	obj.continuous_cd = true
	obj.sleeping = false
	obj.apply_central_impulse(force*minf(obj.mass,100.))
	obj.apply_torque_impulse(Vector3(.09,.01,.14)*minf(obj.mass,40.)*force.length())
	for other in items:
		if items[other].support==id and not items[other].gone:
			_drop(other,force*.5)

func _smash(id:String,dir:Vector3,quiet:=false) -> void:
	var d:Dictionary = items[id]
	var obj:RigidBody3D = bodies[id]
	if d.gone:
		return
	d.gone = true
	d.hp = 0.
	_extinguish(id)
	if d.kind=="person":
		_drop(id,dir*1.3)
		return
	obj.visible = false
	obj.freeze = true
	obj.collision_layer = 0
	obj.collision_mask = 0
	if quiet:
		return
	replan = 0.
	if id.begins_with("pier") or id in ["gangway","hull"] or d.kind=="ice":
		for person in ["hero","watch","sailor"]:
			var underfoot:Vector3 = obj.to_local(bodies[person].position-Vector3.UP*.89)
			if absf(underfoot.x)<d.size.x*.5 and absf(underfoot.z)<d.size.z*.5 and absf(underfoot.y-d.size.y*.5)<.28:
				_drop(person,Vector3.ZERO)
				if mover==person:
					route.clear()
	_scatter(obj,d,dir)
	for other in items:
		if items[other].support==id and not items[other].gone:
			_drop(other,dir*.28)

func _scatter(body:RigidBody3D,d:Dictionary,dir:Vector3) -> void:
	var tint:Color = {"cloth":Color("bd3720"),"glass":Color("90e9fa"),"stone":Color("958881"),"ice":Color("84efff")}.get(d.kind,Color("a56e3e"))
	var dimension:Vector3 = d.size
	for i in clampi(ceili(dimension.length()*3.1),6,19):
		var shard := RigidBody3D.new()
		shard.mass = .54
		shard.collision_layer = 2
		shard.collision_mask = 1
		var shape := BoxShape3D.new()
		var r := rng.randf_range(.12,.32)
		shape.size = Vector3(r*.49,r,r*1.84).min(dimension*.75)
		var c := CollisionShape3D.new()
		c.shape = shape
		shard.add_child(c)
		var b := Batch.new()
		b.block(Vector3.ZERO,shape.size,tint.darkened(rng.randf()*.39),.012)
		b.finish(shard,"Splinter")
		shard.transform = body.transform
		shard.position += body.basis*(Vector3(rng.randf()-.5,rng.randf()-.5,rng.randf()-.5)*dimension*.84)
		add_child(shard)
		shard.linear_velocity = Vector3(rng.randf_range(-2.7,2.7),rng.randf_range(.35,3.9),rng.randf_range(-2.7,2.7))+dir*1.15
		shard.angular_velocity = Vector3(3,4,5)*rng.randf_range(-2.,2.)
		var tw := create_tween()
		tw.tween_interval(6.+rng.randf()*2.)
		tw.tween_callback(shard.queue_free)

func _hurt(id:String,amount:float,dir:Vector3) -> void:
	var d:Dictionary = items[id]
	if d.gone:
		return
	d.hp -= amount*(1.55 if d.cold else 1.)
	if d.hp<=0.:
		_smash(id,dir)

func _ignite(id:String) -> void:
	var d:Dictionary = items[id]
	if d.gone or d.kind not in FUEL or id in flames or d.cold:
		return
	d.fire = 5.5
	var obj:RigidBody3D = bodies[id]
	var node := Node3D.new()
	obj.add_child(node)
	flames[id] = node
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color("ff9a22")
	mat.emission_enabled = true
	mat.emission = Color("f64d09")
	mat.emission_energy_multiplier = 2.4
	var size:Vector3 = d.size
	var n := clampi(ceili(size.length()*4),5,32)
	for k in n:
		var m := MeshInstance3D.new()
		var g := SphereMesh.new()
		g.radius = .147
		g.height = .54
		g.rings = 3
		g.radial_segments = 5
		m.mesh = g
		m.material_override = mat
		m.position = Vector3(rng.randf_range(-.5,.5)*size.x,rng.randf_range(-.22,.53)*size.y,.49*size.z)
		node.add_child(m)
	var l := OmniLight3D.new()
	l.light_energy = 3.
	l.light_color = Color("ff6f13")
	l.omni_range = 4.
	l.position.z = size.z*.5
	node.add_child(l)

func _extinguish(id:String) -> void:
	items[id].fire = 0.
	if flames.has(id):
		flames[id].queue_free()
		flames.erase(id)

func _cold(id:String,flag:bool) -> void:
	items[id].cold = flag
	if flag:
		_extinguish(id)
		if frost.has(id):
			return
		var n := MeshInstance3D.new()
		var b := BoxMesh.new()
		b.size = items[id].size+Vector3.ONE*.055
		n.mesh = b
		var mat := StandardMaterial3D.new()
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.albedo_color = Color(.31,.85,1.,.49)
		n.material_override = mat
		bodies[id].add_child(n)
		frost[id] = n
	elif frost.has(id):
		frost[id].queue_free()
		frost.erase(id)

func _burn() -> void:
	for id in flames.keys():
		var d:Dictionary = items[id]
		d.fire -= .25
		if d.fire<=0. or bodies[id].position.y<-.89:
			_extinguish(id)
			continue
		_hurt(id,1.,Vector3.UP*.25)
		if d.fire>3.4 and d.fire<=3.65 and not d.gone:
			for near in items:
				if near!=id and _dist(near,bodies[id].position)<.76:
					_ignite(near)

func _splash(at:Vector3,ice:bool) -> void:
	var glow := OmniLight3D.new()
	add_child(glow)
	glow.position = at+Vector3.UP*.75
	glow.light_color = Color("72ffff") if ice else Color("ffb14a")
	glow.light_energy = 8.
	glow.omni_range = 6.
	var pulse := create_tween()
	pulse.tween_property(glow,"light_energy",0.,.49)
	pulse.tween_callback(glow.queue_free)
	for i in 22:
		var n := MeshInstance3D.new()
		var box := BoxMesh.new()
		box.size = Vector3(.11,.14,.11)
		n.mesh = box
		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_color = Color("9ffcff") if ice else Color("ffc64b")
		n.material_override = mat
		n.position = at
		add_child(n)
		var t := create_tween()
		t.tween_property(n,"position",at+Vector3(rng.randf_range(-1.4,1.4),rng.randf_range(.25,2.13),rng.randf_range(-1.4,1.4)),rng.randf_range(.29,.68)).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		t.tween_callback(n.queue_free)

func _blast(at:Vector3,mode:String,primary:String) -> void:
	var radius := 3.64 if mode=="fire" else 2.57
	if mode!="fire":
		_splash(at,mode in ["ice","water","bolt"])
	for id in bodies.keys():
		if items[id].gone:
			continue
		var obj:RigidBody3D = bodies[id]
		var dist := _dist(id,at)
		if dist>radius:
			continue
		var r := 1.-dist/radius
		var dir := (obj.position-at+Vector3(0,.7,.02)).normalized()
		if mode=="ice" or mode=="water":
			_cold(id,mode=="ice")
			_extinguish(id)
			continue
		if mode=="fire":
			if items[id].cold:
				_cold(id,false)
				r *= .5
			_hurt(id,r*(48. if id==primary else 32.),dir)
			_ignite(id)
		elif mode=="bolt":
			_hurt(id,65. if id==primary else 12.*r,dir)
		if not obj.freeze:
			obj.apply_central_impulse(dir*minf(obj.mass,90.)*4.3*r)
	if mode=="ice" and at.x>-.8 and at.y<.8:
		_ice(at)
	_dirty()

func _ice(at:Vector3) -> void:
	var id := "ice"+str(seq)
	seq += 1
	var block := piece(id,"ice",Vector3(at.x,-.945,at.z),Vector3(3.5,.35,3.5),134,23)
	var b := Batch.new()
	b.block(Vector3.ZERO,Vector3(3.5,.35,3.5),Color("72dada"),.11)
	for i in 18:
		b.block(Vector3(rng.randf_range(-1.6,1.6),.178,rng.randf_range(-1.6,1.6)),Vector3(.22,.008,.05),Color("bbfaff"),0.,Basis(Vector3.UP,rng.randf()*TAU))
	b.finish(block,"Floe")

func _dirty() -> void:
	saved_in = .32
	next_photo = 1.42

func _clear_fog() -> void:
	if is_instance_valid(fog):
		fog.queue_free()
	fog = null
	fog_owner = ""
	fog_remaining = 0.

func _fog_at(foot:Vector3,owner:String,remaining:=3600.) -> void:
	_clear_fog()
	fog = load("res://scripts/harbor_fog.gd").new()
	fog.position = foot
	fog_owner = owner
	fog_remaining = remaining
	add_child(fog)
	if DisplayServer.get_name()!="headless":
		fog.setup(FOG_RADIUS)

func _obscured(p:Vector3) -> bool:
	return fog!=null and fog.position.distance_squared_to(p)<=FOG_RADIUS*FOG_RADIUS

func _gear(at:Vector3) -> void:
	var figure = bodies.watch.get_node("Figure")
	figure.set_underdressed(true)
	var pile := piece("watch_gear","equipment",at,Vector3(1.19,.44,.87),21.,25.)
	var model:Node3D = figure.make_gear_pile()
	pile.add_child(model)
	model.position.y = -.22

func _can_remove(who:String,id:String) -> bool:
	if id!="watch" or who==id or "watch_gear" in items:
		return false
	var a:RigidBody3D = bodies[who]
	var target:RigidBody3D = bodies[id]
	return (a.freeze and target.freeze and not items[id].gone and not items[who].gone
		and a.position.distance_to(target.position)<=1.45
		and _obscured(a.position) and _obscured(target.position))

func _remove_step(dt:float) -> void:
	if removing.is_empty():
		return
	var who:String = removing.who
	if not _can_remove(who,"watch"):
		removing.clear()
		return
	removing.time -= dt
	if removing.time>0.:
		return
	removing.clear()
	var watch:RigidBody3D = bodies.watch
	var side := -1. if bodies[who].position.x>watch.position.x else 1.
	var landing := watch.position+Vector3(side*1.14,-.67,.28)
	_gear(landing)
	var pile:RigidBody3D = bodies.watch_gear
	var model:Node3D = pile.get_child(1)
	var tween := model.create_tween()
	tween.tween_property(model,"position",model.position,.42).from(watch.position-landing).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	_look(watch,bodies[who].position)
	_dirty()

func _vect(v:Vector3) -> Array:
	return [snappedf(v.x,.001),snappedf(v.y,.001),snappedf(v.z,.001)]

func _write(name:String,data:Dictionary) -> void:
	var dest := env.path_join(name+".json")
	var f := FileAccess.open(dest+".part",FileAccess.WRITE)
	if not f:
		return
	f.store_string(JSON.stringify(data))
	f.close()
	DirAccess.rename_absolute(dest+".part",dest)

func _inventory() -> Dictionary:
	var out := {}
	for id in items:
		var obj:RigidBody3D = bodies[id]
		var d:Dictionary = items[id]
		out[id] = {"at":_vect(obj.position),"rot":_vect(obj.rotation),"kind":d.kind,"hp":d.hp,
			"cold":d.cold,"fire":d.fire,"fixed":obj.freeze,"support":d.support,"gone":d.gone}
		if d.kind=="person":
			out[id].obscured = _obscured(obj.position)
	out.watch.outfit = "underwear" if "watch_gear" in items else "uniform"
	if items.branch.has("socket"):
		out.branch.socket = items.branch.socket
	_write("inventory",out)
	return out

func _save() -> void:
	if tests:
		return
	var h := []
	for v:Vector2i in quay.pits:
		h.append([v.x,v.y,quay.pits[v]])
	var state := {"v":1,"objects":_inventory(),"pits":h,"key":key}
	if fog!=null:
		state.fog = {"at":_vect(fog.position),"owner":fog_owner,"remaining":fog_remaining}
	_write("world",state)

func _restore() -> void:
	var path := env.path_join("world.json")
	if not FileAccess.file_exists(path):
		return
	var state:Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not state is Dictionary or state.get("v")!=1:
		return
	key = state.get("key","")
	if state.has("fog"):
		var a:Array = state.fog.at
		_fog_at(Vector3(a[0],a[1],a[2]),state.fog.owner,state.fog.remaining)
	for h in state.pits:
		quay.dig(Vector3(h[0],0,h[1]),int(h[2]))
	for id in state.objects:
		var e:Dictionary = state.objects[id]
		if id=="watch_gear" and id not in items:
			_gear(Vector3(e.at[0],e.at[1],e.at[2]))
		if not id in bodies and e.kind=="ice":
			seq = int(id.trim_prefix("ice"))
			_ice(Vector3(e.at[0],e.at[1],e.at[2]))
		if id not in items:
			continue
		var obj:RigidBody3D = bodies[id]
		obj.position = Vector3(e.at[0],e.at[1],e.at[2])
		obj.rotation = Vector3(e.rot[0],e.rot[1],e.rot[2])
		obj.freeze = e.fixed
		items[id].hp = e.hp
		items[id].support = e.support
		if id=="branch" and e.has("socket") and e.support in bodies:
			items.branch.socket = e.socket
			obj.add_collision_exception_with(bodies[e.support])
		if e.gone:
			_smash(id,Vector3.ZERO,true)
		elif e.cold:
			_cold(id,true)
		elif e.fire>0:
			_ignite(id)
			items[id].fire = e.fire

func _notification(what:int) -> void:
	if what==NOTIFICATION_WM_CLOSE_REQUEST and not tests:
		_save()

func _photo(done:=false) -> void:
	if DisplayServer.get_name()=="headless":
		return
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	if img.save_png(env.path_join("capture.png"))==OK:
		DirAccess.rename_absolute(env.path_join("capture.png"),env.path_join("scene.png"))
	if done:
		get_tree().quit()

func _poll() -> void:
	var path := env.path_join("command.json")
	if not FileAccess.file_exists(path):
		return
	var data:Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary or not data.get("key") is String or key==data.key:
		return
	key = data.key
	var start := Time.get_ticks_usec()
	var elapsed := Time.get_unix_time_from_system()-float(data.get("sent",0))
	var result := "stale" if elapsed>12. else execute(data)
	var receipt := {"key":key,"result":result,"received_ms":snappedf(1000.*elapsed,.01),"engine_ms":snappedf((Time.get_ticks_usec()-start)/1000.,.01)}
	_write("ack",receipt)
	if DisplayServer.get_name()!="headless":
		_report_frame(receipt,float(data.get("sent",0)))
	_inventory()

func _report_frame(receipt:Dictionary,sent:float) -> void:
	await RenderingServer.frame_post_draw
	receipt.frame_ms = snappedf(1000.*(Time.get_unix_time_from_system()-sent),.01)
	_write("frame",receipt)

func _look(obj:RigidBody3D,p:Vector3) -> void:
	var d := p-obj.position
	if absf(d.x)+absf(d.z)>.02:
		obj.rotation.y = atan2(-d.x,-d.z)

func execute(data:Dictionary) -> String:
	var mode:String = data.get("mode","")
	var who:String = data.get("actor","hero")
	var name_or_pos:Variant = data.get("target",who)
	var id:String = name_or_pos if name_or_pos is String else ""
	var target:Variant = _target(name_or_pos)
	if mode in ["snap","home"]:
		if mode=="home":
			view.home()
		next_photo = .04
		return "ok"
	if target==null or not bodies.has(who) or items[who].kind!="person":
		return "unknown or missing"
	var p:Vector3 = target
	var actor:RigidBody3D = bodies[who]
	var toward:Variant = _target(data.get("to"))
	var dir := (p-actor.position).normalized()
	var power := clampf(float(data.get("power",0)),0.,500.)
	match mode:
		"detail":
			view.detail(p,power if power>0 else 1.6)
			next_photo = .06
			return "ok"
		"view":
			view.show_at(p,power if power>0 else 12.)
			next_photo = .06
			return "ok"
		"fog":
			if p.distance_to(actor.position)>36.576 or items[who].gone:
				return "out of range"
			_look(actor,p)
			if id!="" and items[id].kind=="person":
				p.y -= .89
			_fog_at(p,who)
			actor.get_node("Figure").reach()
		"ungear":
			if not removing.is_empty() or mover==who or not _can_remove(who,id):
				return "need a nearby equipped guard and fog cover"
			_look(actor,p)
			removing = {"time":1.,"who":who}
			actor.get_node("Figure").reach()
		"fire":
			if not event.is_empty():
				return "casting"
			_look(actor,p)
			var origin := actor.position+Vector3.UP*.53+actor.basis.x*.33
			var aim := p
			if id!="":
				var edge:Vector3 = items[id].size*.5
				var local:Vector3 = bodies[id].to_local(origin)
				var ratio := (local/edge).abs()
				aim = bodies[id].to_global(local/maxf(1.,ratio[ratio.max_axis_index()]))
			event = {"id":id,"aim":aim}
			fly = 0.
			fx._origin = origin
			fx._target = aim
			fx._axis = (aim-origin).normalized()
			if fx._axis.is_zero_approx():
				fx._axis = Vector3.FORWARD
			fx._side = fx._axis.cross(Vector3.UP).normalized()
			if fx._side.is_zero_approx():
				fx._side = Vector3.RIGHT
			fx._lift = fx._side.cross(fx._axis).normalized()
			fx.seek(0.)
		"ice","bolt","water","gust":
			_look(actor,p)
			if mode=="gust" and _obscured(p):
				_clear_fog()
			_blast(p,mode,id)
		"go":
			if who in climbing or who in jumping or items[who].support!="":
				return "not on ground"
			var planned:PackedVector3Array = Path.find(self,who,p)
			if planned.is_empty():
				return "unreachable"
			if mover!="":
				bodies[mover].get_node("Figure").set_walking(false)
			route = planned
			items[who].support = ""
			mover = who
			destination = p
			replan = .38
			actor.get_node("Figure").set_walking(true)
		"descend":
			if items[who].support!="perch" or who in climbing or who in jumping or mover==who:
				return "not on tree"
			var bottom:Vector3 = bodies.tree.position+Vector3(0,0,-.94)
			var ray := PhysicsRayQueryParameters3D.create(bottom+Vector3.UP,bottom-Vector3.UP*2.)
			var hit := get_world_3d().direct_space_state.intersect_ray(ray)
			if hit.is_empty() or not hit.collider is StaticBody3D:
				return "no foothold"
			_look(actor,bodies.tree.position)
			items[who].support = ""
			climbing[who] = {"start":actor.position,"end":hit.position+Vector3.UP*.89,"id":"","age":0.}
			actor.get_node("Figure").reach()
			actor.get_node("Figure").set_walking(true)
		"climb":
			if id=="" or not bodies[id].freeze or who in climbing or who in jumping or _dist(id,actor.position)>2.7:
				return "out of reach"
			var top:Vector3 = p+Vector3.UP*(items[id].size.y*.5+.89)
			_look(actor,p)
			items[who].support = ""
			climbing[who] = {"start":actor.position,"end":top,"id":id,"age":0.}
			actor.get_node("Figure").set_walking(true)
		"pickup":
			if id!="branch" or not twig_motion.is_empty() or mover==who or id in casts:
				return "not available"
			if items.branch.support!="" and items.branch.get("socket","")!="nostril":
				return "not loose"
			if _dist(id,actor.position)>1.45 or not actor.freeze or items[who].gone:
				return "out of reach"
			_look(actor,p)
			actor.get_node("Figure").reach()
			_attach_twig(who,"hand")
		"nose":
			if id!="branch" or items.branch.support!=who or items.branch.get("socket","hand")!="hand" or not twig_motion.is_empty():
				return "not held"
			if data.get("to")!="watch" or toward==null or who=="watch" or mover!="" or items[who].gone:
				return "target required"
			var guard:RigidBody3D = bodies.watch
			if not guard.freeze or not actor.freeze or actor.position.distance_to(guard.position)>1.5:
				return "out of reach"
			_look(actor,guard.position)
			_look(guard,actor.position)
			actor.get_node("Figure").reach()
			_attach_twig("watch","nostril")
		"pluck":
			if id=="" or not bodies[id].freeze or items[id].support=="" or items[id].kind!="wood" or bodies[id].mass>3. or _dist(id,actor.position)>1.55:
				return "out of reach"
			items[id].support = who
			bodies[id].add_collision_exception_with(actor)
			bodies[id].position = actor.position+actor.basis*Vector3(.45,.13,-.36)
		"lob":
			if id=="" or items[id].support!=who or toward==null or items[id].get("socket","hand")!="hand":
				return "not held"
			var aim:Vector3 = toward
			if data.to is String:
				aim.y += items[data.to].size.y*.5+items[id].size.y*.5
			_look(actor,aim)
			var projectile:RigidBody3D = bodies[id]
			var from := actor.position+actor.basis*Vector3(.31,.58,-.64)
			var t := clampf(from.distance_to(aim)/11.6,.48,2.)
			var g := float(ProjectSettings.get_setting("physics/3d/default_gravity"))
			var v := (aim-from)/t+Vector3.UP*(.5*g*(t+1./Engine.physics_ticks_per_second))
			if v.length()>16.:
				return "too far"
			projectile.position = from
			projectile.rotation = Vector3.ZERO
			_drop(id,Vector3.ZERO)
			projectile.linear_velocity = v
			projectile.angular_velocity = Vector3(0,4.,0)
			casts[id] = who
			actor.get_node("Figure").set_walking(true)
			get_tree().create_timer(.36).timeout.connect(actor.get_node("Figure").set_walking.bind(false))
		"jump":
			if who in jumping or items[who].gone:
				return "not ready"
			var goal := p
			if id!="":
				goal += bodies[id].basis.y*items[id].size.y*.5
			var offset := goal-(actor.position-Vector3.UP*.89)
			var flight := clampf(Vector2(offset.x,offset.z).length()/6.8,.61,.99)
			if id!="":
				offset += bodies[id].linear_velocity*flight
			var vel := offset/flight+Vector3.UP*(4.905*flight)
			if vel.y>6.6 or Vector2(vel.x,vel.z).length()>7.6:
				return "out of range"
			if mover==who:
				mover = ""
				route.clear()
			_look(actor,goal)
			actor.freeze = true
			actor.freeze_mode = RigidBody3D.FREEZE_MODE_KINEMATIC
			actor.get_node("Figure").set_walking(true)
			items[who].support = ""
			jumping[who] = vel
		"face":
			_look(actor,p)
		"dig","fill":
			var cell := Vector2i(floori(p.x),floori(p.z))
			var depth := int(quay.pits.get(cell,0))+(1 if mode=="dig" else -1)
			if not quay.dig(p,depth):
				return "invalid terrain"
			for body_id in bodies:
				var standing:RigidBody3D = bodies[body_id]
				if Vector2i(floori(standing.position.x),floori(standing.position.z))==cell:
					if items[body_id].kind=="person":
						standing.position.y = .89-depth*.83
					elif not standing.freeze:
						standing.sleeping = false
			_splash(p,false)
		"cut","hit","ignite","throw","place","push","drop","break":
			if id=="":
				return "object required"
			var obj:RigidBody3D = bodies[id]
			_look(actor,p)
			match mode:
				"ignite":
					_ignite(id)
				"hit","cut","break":
					_splash(p,false)
					_hurt(id,power if power>0 else (999 if mode=="break" else (22 if mode=="cut" else 16)),dir)
				"drop":
					_drop(id,Vector3.ZERO)
				"push":
					var push:Vector3 = toward-p if toward!=null else dir
					_drop(id,push.normalized()*(power if power>0 else 5.)+Vector3.UP*1.2)
				"place","throw":
					if toward==null:
						return "destination required"
					var dest:Vector3 = toward
					if data.to is String:
						dest.y += items[data.to].size.y*.5
					dest.y += items[id].size.y*.5+.07
					_drop(id,Vector3.ZERO)
					if mode=="place":
						obj.position = dest
						obj.linear_velocity = Vector3.ZERO
						obj.angular_velocity = Vector3.ZERO
					else:
						var t := clampf(p.distance_to(dest)/8.,.63,2.24)
						obj.linear_velocity = (dest-p)/t+Vector3.UP*(4.905*t)
						obj.angular_velocity = Vector3(.92,1.87,1.31)
		_:
			return "unknown action"
	_dirty()
	return "ok"

func _current(at: Vector3) -> Vector3:
	# The current eases into sheltered water at the southern edge of the port.
	var speed := FLOW*(1.-smoothstep(9.,16.,at.z))
	return Vector3(0.,0.,speed)

func _jump_step(dt:float) -> void:
	for who in ["hero","watch","sailor"]:
		var actor:RigidBody3D = bodies[who]
		var on:String = items[who].support
		if on!="" and on in bodies and not items[on].gone and actor.freeze:
			actor.position = bodies[on].position+bodies[on].basis.y*(items[on].size.y*.5)+Vector3.UP*.89
		if who not in jumping:
			continue
		var v:Vector3 = jumping[who]
		var step := v*dt+Vector3.DOWN*(4.905*dt*dt)
		jumping[who] = v+Vector3.DOWN*9.81*dt
		var foot := actor.position-Vector3.UP*.89
		var ray := PhysicsRayQueryParameters3D.create(foot+Vector3.UP*.045,foot+step-Vector3.UP*.04,1,[actor.get_rid()])
		var hit := get_world_3d().direct_space_state.intersect_ray(ray)
		if step.y<0. and not hit.is_empty() and hit.normal.y>.63:
			var surface = hit.collider
			actor.position = hit.position+Vector3.UP*.89
			if surface is RigidBody3D and str(surface.name) in items:
				items[who].support = str(surface.name)
				if not surface.freeze:
					surface.apply_central_impulse(Vector3.DOWN*actor.mass*.67)
			jumping.erase(who)
			actor.get_node("Figure").set_walking(false)
			_dirty()
			next_photo = .42
		elif foot.y<WATER and step.y<0.:
			actor.get_node("Figure").set_walking(false)
			_drop(who,Vector3.ZERO)
			actor.linear_velocity = v
		else:
			actor.position += step

func _physics_process(dt:float) -> void:
	now += dt
	if fog!=null:
		fog_remaining -= dt
		if fog_remaining<=0. or items[fog_owner].gone:
			_clear_fog()
			_dirty()
	_remove_step(dt)
	for who in climbing.keys():
		var c:Dictionary = climbing[who]
		var a:RigidBody3D = bodies[who]
		c.age += dt
		a.position = c.start.lerp(c.end,smoothstep(.0,1.22,c.age))
		if c.age>=1.22:
			items[who].support = c.id
			climbing.erase(who)
			a.get_node("Figure").set_walking(false)
			_dirty()
			next_photo = .15
	_jump_step(dt)
	_twig_pose(dt)
	if not event.is_empty():
		fly += dt*1.42
		fx.seek(fly)
		if fly>=Fire.IMPACT and not event.has("hit"):
			event.hit = true
			_blast(event.aim,"fire",event.id)
		if fly>=Fire.END:
			event.clear()
	if mover!="":
		var obj:RigidBody3D = bodies[mover]
		replan -= dt
		if replan<=0. and not route.is_empty() and obj.freeze and obj.position.distance_to(route[-1])>.43:
			route = Path.find(self,mover,destination)
			replan = .38
		if route.size() and not items[mover].gone:
			_look(obj,route[0])
			obj.position = obj.position.move_toward(route[0],dt*4.6)
			if obj.position.distance_to(route[0])<.001:
				route.remove_at(0)
		else:
			obj.get_node("Figure").set_walking(false)
			mover = ""
			_dirty()
			next_photo = .14
	for id in bodies:
		var obj:RigidBody3D = bodies[id]
		if obj.freeze:
			continue
		if obj.position.y<WATER+.17 and obj.position.x>-.98:
			var flow := _current(obj.position)
			if obj.sleeping and flow.length_squared()<.001:
				continue
			var submerged_before := coolant.has(id)
			var sink := clampf(WATER+.17-obj.position.y,0.,2.)
			var buoy := 24. if items[id].kind in FUEL else 5.
			var force := Vector3.UP*(sink*buoy)+(flow-obj.linear_velocity)*minf(4.,sink*6.)
			obj.apply_central_force(force*obj.mass)
			obj.angular_velocity *= .976
			if saved_in<0. and obj.linear_velocity.length_squared()>.001:
				saved_in = .75
			if not submerged_before:
				coolant[id] = true
				_extinguish(id)
				_splash(obj.position,true)
		elif coolant.has(id):
			coolant.erase(id)
		if obj.position.y< -6.:
			obj.freeze = true
			obj.visible = false
			items[id].gone = true
	burn_time += dt
	if burn_time>.25:
		burn_time = 0.
		_burn()

func _process(dt:float) -> void:
	if items.branch.get("socket","")=="nostril" and twig_motion.is_empty():
		_twig_pose(0.)
	tick += dt
	if tick>=.023 and not camera_shot:
		tick = .0
		_poll()
	for id in flames:
		var i := 0
		for part in flames[id].get_children():
			if part is MeshInstance3D:
				part.scale = Vector3.ONE*(1.26+sin(now*11.+i*7.2)*.42)
				part.scale.y *= 1.48+.54*cos(now*16.+i)
				i += 1
	if saved_in>=0.:
		saved_in -= dt
		if saved_in<0. and jumping.is_empty() and climbing.is_empty():
			_save()
			if not flames.is_empty() or not event.is_empty() or mover!="":
				saved_in = .69
	if next_photo>=0.:
		next_photo -= dt
		if next_photo<0. and mover=="":
			_inventory()
			_save()
			_photo()
