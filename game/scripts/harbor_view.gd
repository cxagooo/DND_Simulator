extends Node3D
const LOOK := Vector3(-1.9,1.82,-.1)
const TILT := .738
const YAW := .192
const SIZE := 23.4
var camera := Camera3D.new()
var focus := LOOK
var tilt := TILT
var yaw := YAW
var badge := Control.new()
var snapshot := false

func setup() -> void:
	_lighting()
	add_child(camera)
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.far = 160
	camera.size = SIZE
	camera.current = true
	_camera()
	_header()

func _lighting() -> void:
	var world := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("182f43")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("cbdbff")
	env.ambient_light_energy = .57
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
	sun.light_color = Color("ffdeb2")
	sun.light_energy = 1.3
	sun.rotation_degrees = Vector3(-44,142,0)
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
		badge.draw_string(font,Vector2(78,43),"赤帆港",HORIZONTAL_ALIGNMENT_LEFT,-1,31,Color("ffedcd"))
	)

func _camera() -> void:
	var d := Vector3(sin(yaw)*cos(tilt),sin(tilt),cos(yaw)*cos(tilt))
	camera.position = focus+d*68.
	camera.look_at(focus)
	badge.queue_redraw()

func _input(e:InputEvent) -> void:
	if snapshot :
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


func detail(point:Vector3, size:float) -> void:
	focus = point
	camera.size = clampf(size,.65,5.)
	tilt = .31
	yaw = .22
	_camera()

func show_at(point:Vector3, size:float) -> void:
	if tilt<.36:
		tilt = TILT
		yaw = YAW
	focus = point
	camera.size = clampf(size,5.,32.)
	_camera()

func home() -> void:
	yaw = YAW
	tilt = TILT
	show_at(LOOK,SIZE)

func _process(dt:float) -> void:
	var v := Vector2(int(Input.is_key_pressed(KEY_D))-int(Input.is_key_pressed(KEY_A)),int(Input.is_key_pressed(KEY_S))-int(Input.is_key_pressed(KEY_W)))
	if v.length_squared()>0:
		_pan(v*dt*camera.size*.47)
