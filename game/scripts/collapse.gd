extends Node3D
## A short, non-blocking effect for one span. Ballistic masonry shares one
## draw call, and only intact bridge sections participate in navigation.
const Batch = preload("res://scripts/stonework.gd")
const Plan = preload("res://scripts/layout.gd")
const GRAVITY := 9.81
const WATER := -.55

class Shard:
	var origin: Vector3
	var size: Vector3
	var velocity: Vector3
	var spin: Vector3
	var delay: float
	var color: Color

var stones: Array[Shard] = []
var mesh := MultiMesh.new()
var rng := RandomNumberGenerator.new()
var elapsed := 0.0
var impact := 0.0
var spray: Array[CPUParticles3D] = []

func build(plan: Plan, index: int, underside: Callable) -> void:
	rng.seed = int(plan.spec.seed)+index
	var start := plan.segment_edge(index)
	var end := plan.segment_edge(index+1)
	var y := plan.high
	var w := plan.width*.5
	var columns := ceili((end-start)/.97)
	var rows := ceili(plan.width/.87)
	var dx := (end-start)/columns
	var dz := plan.width/rows
	for i in columns:
		var x := start+(i+.5)*dx
		var low: float = underside.call(x)
		var depth := y-.25-low
		for j in rows:
			var z := -w+(j+.5)*dz
			_block(Vector3(x,low+depth*.5,z),Vector3(dx,depth,dz),Color("#6b6965"))
			_block(Vector3(x,y-.125,z),Vector3(dx,.25,dz),Color("#928b84"))
		for side in [-1.,1.]:
			var z: float = side*(w-.13)
			_block(Vector3(x,y+.32,z),Vector3(dx,.64,.4),Color("#797a7b"))
			_block(Vector3(x,y+.72,z),Vector3(dx,.16,.53),Color("#baae97"))
	for i in 24:
		var size := rng.randf_range(.065,.21)
		_block(Vector3(rng.randf_range(start,end),y,rng.randf_range(-w,w)),
			Vector3(size,.76*size,.9*size),Color("#b4a58e"),true)

	var cube := Batch.new()
	cube.block(Vector3.ZERO,Vector3.ONE,Color.WHITE,.075)
	cube.tool.index()
	mesh.mesh = cube.tool.commit()
	mesh.transform_format = MultiMesh.TRANSFORM_3D
	mesh.use_colors = true
	mesh.instance_count = stones.size()
	for i in stones.size():
		mesh.set_instance_color(i,stones[i].color)
	var rubble := MultiMeshInstance3D.new()
	rubble.multimesh = mesh
	var stone := StandardMaterial3D.new()
	stone.vertex_color_use_as_albedo = true
	stone.vertex_color_is_srgb = true
	stone.roughness = .93
	rubble.material_override = stone
	add_child(rubble)
	_process(0.0)
	_cloud(Vector3((start+end)*.5,y,0),Vector3((end-start)*.5,.1,w),false)
	impact = sqrt(2*(y-WATER-.68)/GRAVITY)
	for side in [-1.,1.]:
		_cloud(Vector3((start+end)*.5,WATER,side*(w+.33)),Vector3((end-start)*.48,.03,.45),true)

func _block(center: Vector3, size: Vector3, tint: Color, chip := false) -> void:
	var shard := Shard.new()
	shard.origin = center
	shard.size = size
	shard.color = tint.darkened(rng.randf_range(0,.21))
	shard.delay = rng.randf_range(0,.105)
	var sign_z := signf(center.z-Plan.LOW_Z)
	# Split away from the narrow footway under the stone arch.
	var outward := clampf(2.1-absf(center.z-Plan.LOW_Z),.12,2.1)
	shard.velocity = Vector3(rng.randf_range(-.59,.59),rng.randf_range(-.72,.32),
		sign_z*(outward+rng.randf_range(.1,.84)))
	shard.spin = Vector3(rng.randf_range(-2.4,2.4),rng.randf_range(-1.,1.),rng.randf_range(-1.8,1.8))
	if chip:
		shard.velocity.x *= 3.
		shard.velocity.y = rng.randf_range(1.,2.7)
		shard.spin *= 4.
	stones.append(shard)

func _cloud(at: Vector3, extent: Vector3, water: bool) -> void:
	var particles := CPUParticles3D.new()
	particles.emitting = false
	particles.local_coords = true
	particles.one_shot = true
	particles.explosiveness = .92
	particles.amount = 26 if water else 45
	particles.lifetime = .48 if water else 1.04
	particles.position = at
	particles.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	particles.emission_box_extents = extent
	particles.direction = Vector3.UP
	particles.spread = 45
	particles.initial_velocity_min = 2.8 if water else .37
	particles.initial_velocity_max = 4.9 if water else 1.42
	particles.gravity = Vector3.DOWN*(GRAVITY if water else 1.1)
	particles.scale_amount_min = .27 if water else 1.25
	particles.scale_amount_max = .83 if water else 2.48
	var fade := Gradient.new()
	var tint := Color("#bcf5ff") if water else Color("#d0bfa4")
	fade.colors = PackedColorArray([Color(tint,.82 if water else .52),Color(tint,0.)])
	particles.color_ramp = fade
	var texture := GradientTexture2D.new()
	texture.width = 48
	texture.height = 48
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(.5,.5)
	texture.fill_to = Vector2(.5,1.)
	texture.gradient = Gradient.new()
	texture.gradient.colors = PackedColorArray([Color.WHITE,Color(1,1,1,0)])
	var mat := StandardMaterial3D.new()
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.vertex_color_use_as_albedo = true
	mat.vertex_color_is_srgb = true
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.albedo_texture = texture
	var puff := QuadMesh.new()
	puff.material = mat
	particles.mesh = puff
	particles.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(particles)
	if water:
		spray.append(particles)
	else:
		particles.emitting = true

func _process(delta: float) -> void:
	elapsed += delta
	if elapsed >= 1.5:
		queue_free()
		return
	if elapsed >= impact and not spray.is_empty():
		for splash in spray:
			splash.emitting = true
		spray.clear()
	for i in stones.size():
		var shard := stones[i]
		var t := maxf(0.,elapsed-shard.delay)
		var at := shard.origin+shard.velocity*t+Vector3.DOWN*(.5*GRAVITY*t*t)
		var shrink := clampf((1.5-elapsed)*6.,.001,1.)
		var spin := Basis.from_euler(shard.spin*t).scaled_local(shard.size*shrink)
		mesh.set_instance_transform(i,Transform3D(spin,at))
