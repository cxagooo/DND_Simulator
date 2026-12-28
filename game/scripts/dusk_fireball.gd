extends Node3D
## Time-addressable fire spell. All motion, including the turbulence, uses seek().
const IMPACT := 0.95
const END := 2.60
const UP := Vector3.UP
var _origin: Vector3
var _target: Vector3
var _axis: Vector3
var _side: Vector3
var _lift: Vector3
var _fire: MultiMesh
var _embers: MultiMesh
var _flame_shader: ShaderMaterial
var _ring: MeshInstance3D
var _ring_material: StandardMaterial3D
var _light: OmniLight3D
var _cloud_count := 0
var _spark_count := 0

# March through each oriented ellipsoid in its own coordinates. The ray stops
# at opaque scenery, so even a large plume wraps around the tower and roof.
const VOLUME := """
shader_type spatial;
render_mode unshaded, cull_back, depth_draw_never, fog_disabled;
uniform float clock;
uniform sampler2D field : repeat_enable, filter_linear;
uniform sampler2D scene_depth : hint_depth_texture, repeat_disable, filter_nearest;
varying vec3 front;
varying vec3 travel;
varying vec4 params;
void vertex() {
	front = VERTEX;
	vec3 v = (MODELVIEW_MATRIX * vec4(VERTEX,1.0)).xyz;
	vec3 ray = PROJECTION_MATRIX[3][3] > 0.5 ? vec3(0.,0.,-1.) : v/(-v.z);
	travel = inverse(mat3(MODELVIEW_MATRIX)) * ray;
	params = INSTANCE_CUSTOM;
}
float noise3(vec3 p) {
	vec3 base = floor(p);
	vec3 f = fract(p);
	f = f*f*(3.-2.*f);
	vec2 uv = base.xy + f.xy + vec2(37.,19.) * base.z + 0.5;
	float a = textureLod(field,uv/128.,0.).r;
	float b = textureLod(field,(uv+vec2(37.,19.))/128.,0.).r;
	return mix(a,b,f.z);
}
void fragment() {
	vec3 dir = normalize(travel);
	float b = dot(front,dir);
	float disc = b*b + 1. - dot(front,front);
	if (disc <= 0.) {discard;}
	float r = sqrt(disc);
	float z = textureLod(scene_depth, SCREEN_UV, 0.).r;
	#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
		z = 2. * z - 1.;
	#endif
	vec4 depth = INV_PROJECTION_MATRIX * vec4(SCREEN_UV*2.-1.,z,1.);
	float opaque = (VERTEX.z - depth.z/depth.w) * length(travel);
	float step_len = (min(opaque, r-b) - (-r-b)) / 8.;
	if (step_len <= 0.) {discard;}
	vec3 p = front + dir * (-r-b + 0.5*step_len);
	float heat = params.x;
	float seed = params.z * 63.;
	float swirl = clock * mix(0.91,3.3,params.w) + seed;
	vec3 result = vec3(0.);
	float density = 0.;
	for (int i=0; i<8; i++) {
		vec3 q = p * 2.7 + vec3(seed, -swirl, seed*0.43);
		float n = noise3(q + 0.41*sin(q.zxy+swirl));
		n = 0.64*n + 0.36*noise3(q*2.43 + n*1.87 + vec3(0.,-swirl,0.));
		float rad = length(p);
		float v = 0.62 - rad + 1.2*(n-0.46);
		float body = smoothstep(-0.09,0.24,v)*(1.-smoothstep(0.77,1.,rad));
		float temp = heat*(0.46+0.85*v+0.27*n);
		vec3 smoke = mix(vec3(0.031,0.026,0.034),vec3(0.19,0.155,0.147),n);
		vec3 flame = mix(vec3(0.56,0.017,0.002),vec3(2.65,0.29,0.008),smoothstep(0.22,0.64,temp));
		flame = mix(flame,vec3(4.6,2.07,0.16),smoothstep(0.62,0.96,temp));
		flame = mix(flame,vec3(6.4,5.5,3.6),smoothstep(0.97,1.32,temp));
		vec3 color = mix(smoke,flame,smoothstep(0.11,0.32,temp));
		float a = (1.-exp(-body*step_len*3.9))*(1.-density);
		result += color * a;
		density += a;
		p += dir * step_len;
	}
	ALBEDO = result / max(0.001,density);
	ALPHA = density * params.y;
}
"""


func build(start: Vector3, hit: Vector3) -> void:
	for child in get_children():
		child.free()
	_origin = start
	_target = hit
	_axis = (hit - start).normalized()
	_side = _axis.cross(UP).normalized()
	if _side.is_zero_approx():
		_side = Vector3.RIGHT
	_lift = _side.cross(_axis).normalized()
	var random := RandomNumberGenerator.new()
	random.seed = 14265
	var samples := PackedByteArray()
	samples.resize(128*128)
	for i in samples.size():
		samples[i] = random.randi() % 256
	var field := Image.create_from_data(128, 128, false, Image.FORMAT_R8, samples)
	_flame_shader = ShaderMaterial.new()
	_flame_shader.shader = Shader.new()
	_flame_shader.shader.code = VOLUME
	_flame_shader.set_shader_parameter("field", ImageTexture.create_from_image(field))
	var box := BoxMesh.new()
	box.size = Vector3.ONE * 2.0
	_fire = _batch("FireAndSmoke", box, _flame_shader, 48, true)
	var spark := SphereMesh.new()
	spark.radial_segments = 5
	spark.rings = 2
	var gold := StandardMaterial3D.new()
	gold.vertex_color_use_as_albedo = true
	gold.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	gold.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	gold.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	gold.albedo_color = Color(3.0, 2.0, 1.0)
	gold.render_priority = 2
	_embers = _batch("BallisticSparks", spark, gold, 192, false)
	var torus := TorusMesh.new()
	torus.inner_radius = 0.98
	torus.outer_radius = 1.0
	torus.rings = 72
	torus.ring_segments = 6
	_ring_material = StandardMaterial3D.new()
	_ring_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_ring_material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_ring = MeshInstance3D.new()
	_ring.name = "PressureWave"
	_ring.mesh = torus
	_ring.material_override = _ring_material
	_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_ring)
	_light = OmniLight3D.new()
	_light.name = "Firelight"
	_light.light_color = Color("#ff8935")
	_light.omni_attenuation = 1.35
	add_child(_light)
	seek(-1.0)


func _batch(label: String, mesh: Mesh, material: Material, capacity: int, volume: bool) -> MultiMesh:
	var batch := MultiMesh.new()
	batch.transform_format = MultiMesh.TRANSFORM_3D
	batch.use_custom_data = volume
	batch.use_colors = not volume
	batch.mesh = mesh
	batch.instance_count = capacity
	batch.visible_instance_count = 0
	var item := MultiMeshInstance3D.new()
	item.name = label
	item.multimesh = batch
	item.material_override = material
	item.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(item)
	return batch


func _puff(at: Vector3, direction: Vector3, radius: Vector3, heat: float, opacity: float, seed: float) -> void:
	if opacity < 0.002:
		return
	var axes := Basis(Quaternion(UP, direction.normalized())) * Basis.from_scale(radius)
	_fire.set_instance_transform(_cloud_count, Transform3D(axes, at))
	_fire.set_instance_custom_data(_cloud_count, Color(heat, opacity, seed, clampf(heat, 0, 1)))
	_cloud_count += 1


func _spark(at: Vector3, velocity: Vector3, radius: float, life: float) -> void:
	if life <= 0.0 or life >= 1.0 or at.y < 0.08:
		return
	var size := Vector3(radius, clampf(velocity.length()*0.026, 0.09, 0.41), radius)
	var axes := Basis(Quaternion(UP, velocity.normalized())) * Basis.from_scale(size)
	_embers.set_instance_transform(_spark_count, Transform3D(axes, at))
	_embers.set_instance_color(_spark_count, Color(1.0, 0.82-life*0.7, 0.14, 1.0-life*life))
	_spark_count += 1


func _arc(t: float) -> Vector3:
	var f := t/IMPACT
	return _origin.lerp(_target, f) + UP * (2.35*f*(1.0-f))


func _bolt(t: float) -> void:
	# Each tongue follows the past flight path, gently turning around its axis.
	for i in range(13, -1, -1):
		var f := i / 13.0
		var born := t - f * 0.267
		if born < 0.0 or born > IMPACT:
			continue
		var a := 6.75*f - 13.0*t
		var drift := (_side*cos(a)+_lift*sin(a)) * f * 0.41
		var radius := lerpf(0.71, 0.19, f)
		var fade := (1.0-f*f) * (1.0-smoothstep(IMPACT, IMPACT+0.18, t))
		_puff(_arc(born)+drift, _axis, Vector3(radius, radius*1.48, radius),
			1.16 - f*0.9, fade, i*0.074)
	for i in 48:
		var age := fposmod(t + i*0.1273, 0.405)
		var born := t-age
		if born < 0.0 or born > IMPACT:
			continue
		var out := _side*cos(i*2.4) + _lift*sin(i*2.4)
		var v := _axis*(2.0+float(i%7)) + out*(1.0+float(i%9)*0.32)
		_spark(_arc(born) + out*0.25 + v*age - UP*(4.9*age*age), v-UP*(9.8*age),
			0.033+0.011*(i%3), age/0.405)


func _eruption(dt: float) -> void:
	var center := _target - _axis*0.28
	# Cool outer billows first, then the hot inner lobes. Buoyancy lifts smoke
	# away from the bell while radial drag slows the initial burst.
	for i in 22:
		var angle := i*2.39996
		var axis_component := (i+0.5)/11.0-1.0
		var ray := (_side*cos(angle)+_lift*sin(angle))*sqrt(1.0-axis_component*axis_component)-_axis*axis_component
		var age := dt-0.013*(i%6)
		if age < 0.0:
			continue
		var growth := 1.0-exp(-age*10.5)
		var reach := 1.47+0.11*(i%7)
		var heat := (0.67+0.068*(i%5))*(1.0-smoothstep(0.055,0.40+0.043*(i%4),age))
		var alpha := lerpf(0.93,0.245,smoothstep(0.16,0.57,age)) * (1.0-smoothstep(0.54,1.56,age))
		var roll := _side*sin(angle+age*4.0)+_lift*cos(angle+age*3.0)
		var at := center + ray*reach*growth + roll*(0.49*age) + UP*age*(0.88+age*0.72)
		var r := (0.32+0.82*growth+0.18*age)*(0.86+0.07*(i%4))
		_puff(at, ray+UP*(age*0.46), Vector3(r,r*1.27,r), heat, alpha, i*0.042)
	var flash := 1.0-smoothstep(0.035,0.29,dt)
	_puff(center - _axis*0.26, UP, Vector3.ONE*(1.28+dt*3.8), 1.28, flash, 0.09)
	for i in 128:
		var age := dt-0.009*(i%11)
		var angle := i*2.39996
		var ray := (_side*cos(angle)+_lift*sin(angle) - _axis*(0.27+0.67*sin(i*3.7))).normalized()
		var speed := 3.2 + float((i*13)%31)*0.365
		var v := ray*speed + UP*1.1
		var drag := exp(-2.35*age)
		var at := center + v*((1.0-drag)/2.35) - UP*4.9*age*age
		_spark(at, v*drag - UP*9.8*age, 0.036+0.008*(i%4), age/(0.35+0.081*(i%15)))


func seek(t: float) -> void:
	visible = t >= 0.0 and t < END
	if not visible:
		return
	_cloud_count = 0
	_spark_count = 0
	_flame_shader.set_shader_parameter("clock", t)
	var dt := t-IMPACT
	if dt < 0.41:
		_bolt(t)
	if dt >= 0.0:
		_eruption(dt)
	_fire.visible_instance_count = _cloud_count
	_embers.visible_instance_count = _spark_count
	_ring.visible = dt >= 0.0 and dt < 0.33
	if _ring.visible:
		var f := dt / 0.33
		var radius := 0.82+3.18*(1.-pow(1.-f,2.))
		_ring.transform = Transform3D(Basis(Quaternion(UP,-_axis)).scaled(Vector3.ONE*radius),_target-_axis*0.55)
		_ring_material.albedo_color = Color(1.0,0.57,0.22,0.37*(1.0-f)*(1.0-f))
	_light.position = _arc(minf(t,IMPACT)) - _axis*(1.1 if dt>=0 else 0.14)
	_light.omni_range = 8.8 if dt>=0 else 4.8
	_light.light_energy = 6.5+sin(t*54.) if dt<0 else 27.0*exp(-dt*5.6)
