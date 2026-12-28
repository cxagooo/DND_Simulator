extends Node3D
const Collapse = preload("res://scripts/collapse.gd")
const Batch = preload("res://scripts/stonework.gd")
const Plan = preload("res://scripts/layout.gd")
const WATER = preload("res://scripts/river.gdshader")
const ASH := Color("#888383")
const STONE := Color("#78797a")
const LIGHT := Color("#baae97")
const MOSS := Color("#72824b")
const WOOD := Color("#986442")
const IRON := Color("#343539")
const GOLD := Color("#c68741")

var map: Plan
var h: float
var w: float
var y: float
var rng := RandomNumberGenerator.new()
var rock := Batch.new()
var span := Batch.new()
var planks := Batch.new()
var upper := Node3D.new()
var crossing := Node3D.new()
var grate := Node3D.new()
var gate_physics: CollisionShape3D
var cross_physics: CollisionShape3D
var gate_tween: Tween
var world_body := StaticBody3D.new()
var segments: Array[StaticBody3D] = []
var fractures: Array[Node3D] = []
var transient := Node3D.new()

func build(value: Plan) -> void:
	map = value
	h = map.half
	w = map.width/2
	y = map.high
	rng.seed = int(map.spec.seed)
	upper.name = "StoneBridge"
	crossing.name = "Walkway"
	grate.name = "Portcullis"
	add_child(upper)
	add_child(crossing)
	add_child(world_body)
	upper.add_child(grate)
	_terrain()
	_piers()
	_arch(-h,map.segment_edge(0),span,world_body)
	_paving(-h,map.segment_edge(0),span,world_body)
	_arch(map.segment_edge(5),h,span,world_body)
	_paving(map.segment_edge(5),h,span,world_body)
	transient.name = "Transient"
	upper.add_child(transient)
	for i in 5:
		var body := StaticBody3D.new()
		body.name = "Segment%d" % i
		upper.add_child(body)
		segments.append(body)
		var piece := Batch.new()
		var start := map.segment_edge(i)
		var end := map.segment_edge(i+1)
		_arch(start,end,piece,body)
		_paving(start,end,piece,body)
		piece.finish(body,"Masonry%d" % i)
		_fracture(start,1.0)
		_fracture(end,-1.0)
	_docks()
	_gate()
	rock.finish(self,"BanksAndStairs")
	span.finish(upper,"Masonry")
	planks.finish(crossing,"Timber")
	set_gate(false)
	set_breaks(false)
	set_crossing()

func vary(c: Color, amount := .13) -> Color:
	var t := rng.randf_range(-amount,amount)
	return c.lightened(t) if t>0 else c.darkened(-t*1.3)

func collider(at: Vector3, size: Vector3, roll := 0.0, body: StaticBody3D = world_body) -> CollisionShape3D:
	var shape := BoxShape3D.new()
	shape.size = size
	var obj := CollisionShape3D.new()
	obj.shape = shape
	obj.position = at
	obj.rotation.z = roll
	body.add_child(obj)
	return obj

func _terrain() -> void:
	var mesh := PlaneMesh.new()
	mesh.size = Vector2(2*h+1,140)
	mesh.subdivide_width = 36
	mesh.subdivide_depth = 280
	var water := MeshInstance3D.new()
	var mat := ShaderMaterial.new()
	mat.shader = WATER
	water.mesh = mesh
	water.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	water.material_override = mat
	water.position.y = -.55
	add_child(water)
	rock.block(Vector3(0,-1.4,0),Vector3(h*2+1,1.31,21.99),Color("#135063"))
	for s in [-1.0,1.0]:
		# Weathered ashlar retaining wall and uneven riverbank.
		for row in int(ceil((y+.65)/.61)):
			for i in 18:
				var z := (i-8.5)*1.21 + (row%2)*.35
				var tint := STONE.lerp(Color("#41483c"),rng.randf()*.7)
				rock.block(Vector3(s*(h+.03),y-.36-row*.61,z),Vector3(rng.randf_range(.25,.5),.61,1.21),vary(tint),.045)

func _intrados(x: float, radius: float) -> float:
	var t := x/radius
	var drop := 1.0 - sqrt(maxf(0.0,1.0-t*t))
	var raw := y-.74 - (y-1.25)*drop
	# Clear a standing character anywhere above the wooden path.
	if absf(x) < map.pier+1.15:
		return maxf(2.15,raw)
	return raw

# Subdivide by angle so the steep lower voussoirs keep a smooth silhouette.
# Force the end vertices onto the same planes as the route and deck edges.
func _arch(left: float, right: float, piece: Batch, body: StaticBody3D) -> void:
	var radius := h-1.8
	left = maxf(left,-radius)
	right = minf(right,radius)
	var start := acos(-left/radius)
	var stop := acos(-right/radius)
	var top := y-.28
	var steps := ceili((stop-start)*radius*3/PI)
	if left<0 and right>0:
		steps |= 1
	var x0 := left
	for i in steps:
		var x1 := right if i+1==steps else -radius*cos(lerpf(start,stop,(i+1.0)/steps))
		var y0 := _intrados(x0,radius)
		var y1 := _intrados(x1,radius)
		var norm := Vector3(y1-y0,x0-x1,0).normalized()
		piece.face(Vector3(x0,y0,-w),Vector3(x0,y0,w),Vector3(x1,y1,w),Vector3(x1,y1,-w),norm,vary(STONE))
		for s in [-1.,1.]:
			var z: float = s*w
			var n := Vector3(0,0,s)
			piece.face(Vector3(x0,y0,z),Vector3(x1,y1,z),Vector3(x1,top,z),Vector3(x0,top,z),n,vary(Color("#656665")))
			var gap := minf(.012,(x1-x0)/9)
			var a := Vector3(x0+gap,y0,z*1.025)
			var b := Vector3(x1-gap,y1,z*1.025)
			var band := Vector3.UP*(.55 if x0<0 and x1>0 else .37)
			piece.face(a,b,b+band,a+band,n,vary(LIGHT,.14))
			piece.face(a,b,Vector3(x1,y1,z),Vector3(x0,y0,z),norm,ASH)
		# A trapezoidal prism matches the sloped underside under each arch stone.
		var points := PackedVector3Array()
		for z in [-w,w]:
			points.append_array([Vector3(x0,y0,z),Vector3(x1,y1,z),Vector3(x1,top,z),Vector3(x0,top,z)])
		var hull := ConvexPolygonShape3D.new()
		hull.points = points
		var shape := CollisionShape3D.new()
		shape.shape = hull
		body.add_child(shape)
		x0 = x1
	for x in [left,right]:
		var bottom := _intrados(x,radius)
		piece.face(Vector3(x,bottom,-w),Vector3(x,bottom,w),Vector3(x,top,w),Vector3(x,top,-w),
			Vector3.LEFT if x==left else Vector3.RIGHT,Color("#514d49"))

func _piers() -> void:
	for s in [-1.,1.]:
		var core := Vector3(s*(h-.87),y/2-.55,0)
		span.block(core, Vector3(1.82,y+.78,w*2+.05),STONE)
		collider(core,Vector3(1.82,y+.78,w*2+.05))
		for i in int((y+1)/.54):
			span.block(Vector3(s*(h-.88),y-.55-i*.54,0),Vector3(1.89,.54,2*w+.19),vary(STONE),.045)
		span.block(Vector3(s*(h-.88),.03,0),Vector3(2.24,.58,w*2+.52),ASH,.09)

func _paving(left: float, right: float, piece: Batch, body: StaticBody3D) -> void:
	var length := right-left
	var mid := (left+right)*.5
	piece.block(Vector3(mid,y-.35,0),Vector3(length,.22,w*2+.22),ASH,.042)
	collider(Vector3(mid,y-.23,0),Vector3(length,.46,w*2),0,body)
	var rows := ceili(w*2/.50)
	var depth := 2*w/rows
	for j in rows:
		var z := -w+(j+.5)*depth
		var x := left
		while x<right-.001:
			var size := rng.randf_range(.61,1.21)
			if x + size > right-.45:
				size = right-x
			var color := vary(ASH,.1)
			if absf(z)>w-1 and rng.randf()<.3:
				color = color.lerp(MOSS,.36)
			piece.block(Vector3(x+size/2,y-.13,z),Vector3(size,.26,depth),color,.021)
			x += size
	var n := ceili(length/.98)
	var len := length/n
	for s in [-1.,1.]:
		var z: float = s*(w-.13)
		for i in n:
			var x := left+(i+.5)*len
			piece.block(Vector3(x,y+.17,z),Vector3(len,.34,.4),vary(STONE),.027)
			var broken := rng.randf()<.12
			if not broken:
				piece.block(Vector3(x,y+.5,z),Vector3(len,.32,.41),vary(STONE),.025)
			var top := .42 if broken else .74
			collider(Vector3(x,y+(top+.08)/2,z),Vector3(len,top+.08,.41),0,body)
			piece.block(Vector3(x,y+top,z),Vector3(len,.16,.53),vary(LIGHT),.035)
			if rng.randf() < .4:
				piece.block(Vector3(x+.04,y+top+.082,z),Vector3(len*.69,.06,.39),vary(MOSS),.02)
		for f in [-.92,-.42,.42,.92]:
			var x: float = h*f
			if x<left or x>=right or absf(x-map.door)<1.4:
				continue
			x = clampf(x,left+.39,right-.39)
			collider(Vector3(x,y+.555,z),Vector3(.65,1.11,.59),0,body)
			piece.block(Vector3(x,y+.5,z),Vector3(.64,1.0,.59),vary(ASH),.06)
			piece.block(Vector3(x,y+1.03,z),Vector3(.77,.16,.72),LIGHT,.035)
			if absf(f)>.8 or (f<0 and s<0) or (f>0 and s>0):
				_lamp(Vector3(x,y+1.12,z),piece,upper if body==world_body else body)

func _lamp(at: Vector3, piece: Batch, parent: Node3D) -> void:
	var flame := MeshInstance3D.new()
	var m := BoxMesh.new()
	m.size = Vector3(.23,.43,.23)
	flame.mesh = m
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("#ffcc73")
	mat.emission_enabled = true
	mat.emission = Color("#ff981e")
	mat.emission_energy_multiplier = 3.5
	flame.material_override = mat
	parent.add_child(flame)
	flame.position = at+Vector3.UP*.33
	var light := OmniLight3D.new()
	light.light_color = Color("#ff9e46")
	light.omni_range = 4.8
	light.light_energy = 2.5
	parent.add_child(light)
	light.position = at+Vector3.UP*.51
	for x in [-.14,.14]:
		for z in [-.14,.14]:
			piece.block(at+Vector3(x,.32,z),Vector3(.047,.54,.047),IRON)
	piece.block(at+Vector3.UP*.065,Vector3(.41,.13,.41),IRON,.03)
	piece.block(at+Vector3.UP*.59,Vector3(.45,.15,.45),IRON,.068)
	piece.block(at+Vector3.UP*.71,Vector3(.13,.14,.13),GOLD,.04)

func _docks() -> void:
	var k := map.run
	var t := map.STAIR_Z
	var f := map.LOW_Z
	var a := map.pier
	for s in [-1.,1.]:
		var n := ceili(y/.235)
		for i in n:
			var x: float = s*(h-(i+.5)*k/n)
			var top := y-i*y/n
			rock.block(Vector3(x,top*.5-.34,t),Vector3(k/n,top+.68,2.25),vary(STONE),.025)
			rock.block(Vector3(x,top-.06,t),Vector3(k/n+.046,.13,2.31),vary(LIGHT),.02)
			for edge in [-1.,1.]:
				rock.block(Vector3(x,top+.1,t+edge*1.065),Vector3(k/n,.21,.19),vary(ASH),.022)
		var angle: float = atan2(y,k)*s
		var at := Vector3(s*(h-k*.5),y/2,t)-Vector3(-sin(angle),cos(angle),0)*.12
		collider(at,Vector3(Vector2(k,y).length(),.24,2.25),angle)
		var center := Vector3(s*a,-.115,(t+f)*.5)
		collider(center,Vector3(2,.23,t-f+2))
		for i in 24:
			var z := f-1+(i+.5)*(t-f+2)/24
			rock.block(Vector3(s*a,-.095,z),Vector3(2,.19,(t-f+2)/24),vary(WOOD,.16),.017)
		for edge in [-.86,.86]:
			var px: float = s*a+edge
			rock.block(Vector3(px,-.25,center.z),Vector3(.19,.19,t-f+2),WOOD.darkened(.27))
			for i in 4:
				var z := f-.9+i*(t-f+1.8)/3
				if (i==0 and edge*s < 0) or (i==3 and edge*s>0):
					continue
				rock.block(Vector3(px,-.33,z),Vector3(.18,1.55,.18),WOOD.darkened(.2),.02)
				rock.block(Vector3(px,.31,z),Vector3(.20,.08,.20),IRON)
	var length := (a-1)*2
	var count := ceili(length/.29)
	for i in count:
		planks.block(Vector3((i+.5)*length/count-length*.5,-.09,f),Vector3(length/count,.18,2),vary(WOOD,.17),.017)
	for s in [-.84,.84]:
		planks.block(Vector3(0,-.22,f+s),Vector3(length,.21,.2),WOOD.darkened(.2))
		for i in ceili(length/2.4):
			var x := -length/2+(i+.5)*length/ceili(length/2.4)
			planks.block(Vector3(x,-.29,f+s),Vector3(.17,1.4,.17),WOOD.darkened(.15),.02)
			planks.block(Vector3(x,.31,f+s),Vector3(.19,.08,.19),GOLD)
	cross_physics = collider(Vector3(0,-.1,f),Vector3(length,.2,2))

func _gate() -> void:
	var x := map.door
	var bars := Batch.new()
	grate.position = Vector3(x,y,0)
	for s in [-1.,1.]:
		var z: float = s*(w-.43)
		collider(Vector3(x,y+1.7,z),Vector3(1.1,3.4,.91))
		for i in 8:
			span.block(Vector3(x,y+.22+.44*i,z),Vector3(1.08,.44,.86),vary(STONE),.039)
		for r in [.17,2.98,3.59]:
			span.block(Vector3(x,y+r,z),Vector3(1.27,.25,1.09),LIGHT,.045)
		span.block(Vector3(x,y+3.98,z),Vector3(1.02,.64,.93),STONE,.07)
		span.block(Vector3(x,y+4.36,z),Vector3(1.25,.2,1.12),LIGHT,.04)
		_lamp(Vector3(x,y+4.47,z),span,upper)
	span.block(Vector3(x,y+3.25,0),Vector3(1,.43,w*2),ASH,.06)
	span.block(Vector3(x,y+3.62,0),Vector3(1.14,.18,w*2+.11),LIGHT,.04)
	span.block(Vector3(x,y+3.25,0),Vector3(1.12,.72,.71),GOLD,.04,Basis(Vector3.RIGHT,PI/4))
	var gap := w-.81
	var n := ceili(gap*2/.29)
	for i in n+1:
		var z := lerpf(-gap,gap,float(i)/n)
		bars.block(Vector3(0,1.54,z),Vector3(.115,3.08,.115),IRON)
		bars.block(Vector3(0,.1,z),Vector3(.15,.19,.14),GOLD,.055)
	for k in [.53,1.91,2.82]:
		bars.block(Vector3(0,k,0),Vector3(.21,.16,gap*2+.08),WOOD.darkened(.37))
		for z in [-gap*.75,0,gap*.75]:
			bars.block(Vector3(0,k,z),Vector3(.25,.093,.09),GOLD)
	bars.finish(grate,"IronBars")
	gate_physics = collider(Vector3(x,y+1.54,0),Vector3(.26,3.08,gap*2))

func set_gate(animate := true) -> void:
	gate_physics.set_deferred("disabled",map.gate_open)
	var target := y+(3.04 if map.gate_open else 0.)
	var sy := .01 if map.gate_open else 1.
	if gate_tween:
		gate_tween.kill()
	if not animate:
		grate.position.y = target
		grate.scale.y = sy
		grate.visible = not map.gate_open
		return
	grate.visible = true
	gate_tween = create_tween()
	gate_tween.tween_property(grate,"position:y",target,.42).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN_OUT)
	gate_tween.parallel().tween_property(grate,"scale:y",sy,.42).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN_OUT)
	gate_tween.tween_callback(func(): grate.visible = not map.gate_open)

func set_crossing() -> void:
	crossing.visible = map.intact
	cross_physics.set_deferred("disabled",not map.intact)

# A rough cross section appears only where a surviving span borders a gap.
# Adding another break in the middle never leaves a free-floating scar.
func _fracture(x: float, outward: float) -> void:
	var face := Node3D.new()
	face.name = "Fracture%d" % fractures.size()
	upper.add_child(face)
	fractures.append(face)
	var stone := Batch.new()
	var low := _intrados(x,h-1.8)
	var rows := ceili((y-low)/.38)
	var rise := (y-low)/rows
	for j in rows:
		var z := -w
		while z<w-.001:
			var depth := rng.randf_range(.34,.82)
			if z+depth>w-.2:
				depth = w-z
			var length := rng.randf_range(.08,.27)
			var at := Vector3(x-outward*.028,low+(j+.5)*rise,z+.5*depth)
			stone.block(at,Vector3(length,rise-.012,depth-.008),vary(ASH,.17),.046)
			z += depth
	for i in 13:
		var at := Vector3(x-outward*rng.randf_range(.09,.52),y,rng.randf_range(-w+.38,w-.38))
		var size := rng.randf_range(.055,.23)
		stone.block(at,Vector3(size,size*.67,size*.79),vary(LIGHT,.26),.02,
			Basis.from_euler(Vector3(.24,rng.randf()*TAU,.41)))
	stone.finish(face,"FracturedStone")

func set_breaks(animate: bool = true) -> void:
	var gaps: Array = map.edits.breaks
	for i in segments.size():
		var piece := segments[i]
		var gone := i in gaps
		fractures[2*i].visible = gone and i-1 not in gaps
		fractures[2*i+1].visible = gone and i+1 not in gaps
		var label := "Fall%d" % i
		var previous := transient.get_node_or_null(label)
		if previous and (not gone or not animate):
			previous.free()
		if piece.visible == (not gone):
			continue
		piece.visible = not gone
		for child in piece.get_children():
			if child is CollisionShape3D:
				child.set_deferred("disabled",gone)
		if gone and animate:
			var fall := Collapse.new()
			fall.name = label
			transient.add_child(fall)
			fall.build(map,i,_intrados.bind(h-1.8))
