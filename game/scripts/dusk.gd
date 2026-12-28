extends Node3D
## Tabletop play. Read the local GM's latest scene snapshot, never player text.
const Figure = preload("res://scripts/figurine.gd")
const Garden = preload("res://scripts/dusk_garden.gd")
const Stream = preload("res://scripts/dusk_falls.gd")
const Chapel = preload("res://scripts/dusk_chapel.gd")
const Camp = preload("res://scripts/dusk_camp.gd")
const LOOK := Vector3(-1.12,1.21,-.45)
const TILT := .755
const YAW := .195
const SIZE := 23.75
const TURN := "res://../.local/dusk-turn.json"
const PHOTO := "res://../.local/dusk.png"
var camera := Camera3D.new()
var focus := LOOK
var tilt := TILT
var yaw := YAW
var hero: Figure
var badge := Control.new()

var revision := ""
var base_poses := {}
var scene_nodes := {}
var transition: Tween
var poll := 0.
var snapshot := false
var file := ProjectSettings.globalize_path(TURN).simplify_path()
var output := ProjectSettings.globalize_path(PHOTO).simplify_path()
var fall := preload("res://scripts/dusk_bell.gd").new()
var playing := false
var movie := false
var clock := 0.

func _ready() -> void:
	Engine.max_fps = 50
	get_window().title = "暮钟庭院"
	snapshot = "--photo" in OS.get_cmdline_user_args()
	if snapshot:
		get_window().size = Vector2i(1680,1050)
	_lighting()
	add_child(camera)
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.far = 160
	camera.size = SIZE
	camera.current = true
	_camera()
	var garden := Garden.new()
	_place(garden,"Courtyard",Vector3.ZERO)
	garden.plant()
	var falls := Stream.new()
	_place(falls,"Glen",Vector3.ZERO)
	falls.build()
	var chapel := Chapel.new()
	_place(chapel,"Chapel",Vector3(0,1.05,-8.7))
	chapel.build()
	var camp := Camp.new()
	_place(camp,"Camp",Vector3(8.2,0,1))
	camp.build()
	hero = _actor("Ranger","ranger",Vector3(.06,.049,9.25),-.175)
	_actor("Sentry","shield",Vector3(-2.98,.02,-3.41),3.43)
	_actor("Traveler","torch",Vector3(8.7,0,2.3),2.53)
	_cursor()
	_header()
	_place(fall,"BellStrike",Vector3.ZERO)
	fall.build(self)
	_index(self)
	movie = "--bell-film" in OS.get_cmdline_user_args()
	playing = movie or "--bell-live" in OS.get_cmdline_user_args()
	if playing:
		hero.rotation.y = 0.
		fall.prepare()
		fall.seek(0.)
		if not movie:
			clock = -.55
	else:
		_read_turn(true)
	if snapshot:
		_capture(true)

func _place(node:Node3D,id:String,at:Vector3) -> void:
	node.name = id
	add_child(node)
	node.position = at

func _actor(id:String,kind:String,at:Vector3,angle:float) -> Figure:
	var f := Figure.new()
	_place(f,id,at)
	f.build(kind)
	f.rotation.y = angle
	return f

func _cursor() -> void:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color("ffda78")
	mat.emission_enabled = true
	mat.emission = Color("ffbf35")
	mat.emission_energy_multiplier = .52
	for r:float in [.676,.765]:
		var ring := TorusMesh.new()
		ring.rings = 56
		ring.ring_segments = 5
		ring.inner_radius = r
		ring.outer_radius = r+(.014 if r<.7 else .037)
		var obj := MeshInstance3D.new()
		obj.mesh = ring
		obj.material_override = mat
		hero.add_child(obj)
		obj.position.y = .075
		obj.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var l := OmniLight3D.new()
	l.position = Vector3(0,1.3,.27)
	l.light_energy = .85
	l.light_color = Color("fff2c8")
	l.omni_range = 2.4
	hero.add_child(l)

func _lighting() -> void:
	var world := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("182f43")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("afc4fc")
	env.ambient_light_energy = .49
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.tonemap_white = 3.65
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_DEPTH
	env.fog_depth_begin = 65.
	env.fog_depth_end = 94.
	env.fog_depth_curve = 1.6
	env.fog_density = .88
	env.fog_light_color = Color("546e91")
	env.glow_enabled = true
	env.glow_intensity = .68
	env.glow_bloom = .075
	world.environment = env
	add_child(world)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color("ffcc9b")
	sun.light_energy = .82
	sun.rotation_degrees = Vector3(-36,128,0)
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 100
	sun.directional_shadow_split_1 = .6
	sun.shadow_bias = .052
	sun.shadow_normal_bias = 1.38
	add_child(sun)

func _header() -> void:
	var ui := CanvasLayer.new()
	add_child(ui)
	ui.add_child(badge)
	badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	badge.position = Vector2(28,24)
	var font := SystemFont.new()
	font.font_names = PackedStringArray(["Source Han Serif CN","Noto Serif CJK SC","Songti SC","Noto Sans CJK SC"])
	badge.draw.connect(func():
		var gold := Color("ebc07a")
		var icon := Vector2(33,33)
		var shape := PackedVector2Array([Vector2(0,10),Vector2(10,0),Vector2(205,0),Vector2(217,12),Vector2(217,54),Vector2(205,66),Vector2(10,66),Vector2(0,56)])
		badge.draw_colored_polygon(shape,Color("0b1a20ee"))
		shape.append(shape[0])
		badge.draw_polyline(shape,Color("bc9459"),1.2,true)
		badge.draw_arc(icon,21,0,TAU,48,Color("927750"),1.2,true)
		for i in 8:
			var v := Vector2.UP.rotated(PI*.25*i-yaw)
			var r := 23 if i==0 else (17 if i%2==0 else 12)
			badge.draw_colored_polygon(PackedVector2Array([icon+v*r,icon+v.orthogonal()*4,icon-v.orthogonal()*4]),gold if i==0 else Color("a27e4e"))
		badge.draw_circle(icon,3.8,Color("fff2c9"))
		badge.draw_string(font,Vector2(70,43),"暮钟庭院",HORIZONTAL_ALIGNMENT_LEFT,-1,31,Color("ffedcd"))
	)

func _camera() -> void:
	var d := Vector3(sin(yaw)*cos(tilt),sin(tilt),cos(yaw)*cos(tilt))
	camera.position = focus+d*68.
	camera.look_at(focus)
	badge.queue_redraw()

func _input(e:InputEvent) -> void:
	if snapshot or playing:
		return
	if e is InputEventMouseButton and e.pressed:
		if e.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]:
			camera.size = clampf(camera.size*(.895 if e.button_index==MOUSE_BUTTON_WHEEL_UP else 1.1173),5.,29.)
	elif e is InputEventMouseMotion:
		if e.button_mask&MOUSE_BUTTON_MASK_RIGHT:
			yaw -= e.relative.x*.006
			tilt = clampf(tilt+e.relative.y*.005,.36,1.5)
			_camera()
		elif e.button_mask&(MOUSE_BUTTON_MASK_MIDDLE|MOUSE_BUTTON_MASK_LEFT):
			_pan(-e.relative*camera.size/get_viewport().get_visible_rect().size.y)
	elif e is InputEventKey and e.pressed and not e.echo:
		if e.keycode==KEY_R:
			yaw = YAW
			tilt = TILT
			focus = LOOK
			camera.size = SIZE
			_camera()
		elif e.keycode==KEY_H:
			badge.visible = not badge.visible

func _pan(v:Vector2) -> void:
	var right := camera.global_basis.x
	focus += right*v.x+right.cross(Vector3.UP)*v.y
	focus = focus.clamp(Vector3(-14,-.2,-10),Vector3(13,6,11))
	_camera()

func _process(dt:float) -> void:
	if playing:
		var before := clock
		clock += dt if movie else minf(dt,.075)
		if before<0. and clock>=0.:
			var audio := AudioStreamPlayer.new()
			add_child(audio)
			var wav := ProjectSettings.globalize_path("res://../.local/bell_sfx.wav").simplify_path()
			if FileAccess.file_exists(wav):
				audio.stream = AudioStreamWAV.load_from_file(wav)
				audio.volume_db = -6
				audio.play()
		fall.seek(maxf(0.,clock))
		if not movie and clock>=fall.LENGTH:
			playing = false
			_read_turn(true)
		return
	if snapshot:
		return
	var v := Vector2(int(Input.is_key_pressed(KEY_D))-int(Input.is_key_pressed(KEY_A)),
		int(Input.is_key_pressed(KEY_S))-int(Input.is_key_pressed(KEY_W)))
	if v.length_squared()>0:
		_pan(v*dt*camera.size*.47)
	poll += dt
	if poll>.28:
		poll = 0.
		_read_turn(false)

func _index(parent:Node3D) -> void:
	for node in parent.get_children():
		if not node is Node3D or node is Camera3D or node is DirectionalLight3D:
			continue
		var id := str(get_path_to(node))
		scene_nodes[id] = node
		base_poses[id] = [node.transform,node.visible]
		_index(node)

func _xyz(a: Array) -> Vector3:
	return Vector3(a[0],a[1],a[2])

func _tuple(a:Variant) -> bool:
	if not a is Array or a.size()!=3:
		return false
	for v in a:
		if typeof(v) not in [TYPE_INT,TYPE_FLOAT] or not is_finite(v) or absf(v)>10000:
			return false
	return true

func _read_turn(initial:bool) -> void:
	if not FileAccess.file_exists(file):
		return
	var data := FileAccess.get_file_as_string(file)
	if data==revision:
		return
	var reader := JSON.new()
	if reader.parse(data)!=OK or not reader.data is Dictionary:
		return
	var state:Dictionary = reader.data
	if not state.get("pieces",{}) is Dictionary or not state.get("walk",[]) is Array:
		return
	for key in state.get("pieces",{}):
		if not scene_nodes.has(key) or not state.pieces[key] is Dictionary:
			return
		var piece:Dictionary = state.pieces[key]
		for prop in ["at","angles","scale"]:
			if piece.has(prop) and not _tuple(piece[prop]):
				return
		if not piece.get("visible",true) is bool:
			return
	for p in state.get("walk",[]):
		if not _tuple(p):
			return
	var previous := hero.position
	revision = data
	if transition:
		transition.kill()
	hero.set_walking(false)
	for key in scene_nodes:
		var target:Node3D = scene_nodes[key]
		if not is_instance_valid(target):
			continue
		var old:Array = base_poses[key]
		target.transform = old[0]
		target.visible = old[1]
	fall.restore(state.get("bell_fallen")==true)
	for key in state.get("pieces",{}):
		var target:Node3D = scene_nodes[key]
		if not is_instance_valid(target):
			continue
		var piece:Dictionary = state.get("pieces",{}).get(key,{})
		if piece.has("visible"):
			target.visible = piece.visible
		if piece.has("at"):
			target.position = _xyz(piece.at)
		if piece.has("angles"):
			target.rotation_degrees = _xyz(piece.angles)
		if piece.has("scale"):
			target.scale = _xyz(piece.scale)
	if state.get("view") is Array and state.view.size()==2:
		yaw = float(state.view[0])
		tilt = clampf(float(state.view[1]),.36,1.5)
	if _tuple(state.get("focus")):
		focus = _xyz(state.focus)
		camera.size = clampf(float(state.get("zoom",SIZE)),5.,29.)
		_camera()
	if initial or state.get("walk",[]).is_empty():
		if not initial:
			_capture(false)
		return
	var target := hero.position
	var facing := hero.rotation
	hero.position = previous
	hero.set_walking(true)
	transition = create_tween()
	var points:Array = state.walk.duplicate()
	points.append([target.x,target.y,target.z])
	for coords in points:
		var to := _xyz(coords)
		var diff := to-previous
		if diff.length()<.002:
			continue
		transition.tween_callback(hero.set_rotation.bind(Vector3(0,atan2(-diff.x,-diff.z),0)))
		transition.tween_property(hero,"position",to,diff.length()/3.58)
		previous = to
	transition.tween_callback(hero.set_walking.bind(false))
	transition.tween_callback(hero.set_rotation.bind(facing))
	transition.tween_callback(_capture.bind(false))

func _capture(done:bool) -> void:
	if DisplayServer.get_name()!="headless":
		for i in 5:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		var err := img.save_png(output)
		if err!=OK:
			push_error(error_string(err))
	if done:
		get_tree().quit()
