extends RefCounted
## Batch architectural details into a single indexed mesh for each moving part.
var tool := SurfaceTool.new()
var count := 0

func _init() -> void:
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)

func face(a: Vector3, b: Vector3, c: Vector3, d: Vector3, n: Vector3, color: Color) -> void:
	tool.set_normal(n)
	tool.set_color(color)
	if (b-a).cross(c-a).dot(n) > 0:
		var tmp := b
		b = d
		d = tmp
	for v in [a,b,c,a,c,d]:
		tool.add_vertex(v)
	count += 1

func block(pos: Vector3, size: Vector3, tint: Color, bevel := 0.0, rot := Basis.IDENTITY) -> void:
	var a := size.x/2
	var h := size.y/2
	var b := size.z/2
	var k := minf(bevel, minf(h*.65, minf(a,b)*.55))
	var top := [Vector3(-a+k,h,-b+k),Vector3(a-k,h,-b+k),Vector3(a-k,h,b-k),Vector3(-a+k,h,b-k)]
	var side := [Vector3(-a,h-k,-b), Vector3(a,h-k,-b), Vector3(a,h-k,b), Vector3(-a,h-k,b)]
	var low := [Vector3(-a,-h,-b), Vector3(a,-h,-b), Vector3(a,-h,b), Vector3(-a,-h,b)]
	for i in 4:
		top[i] = pos + rot*top[i]
		side[i] = pos + rot*side[i]
		low[i] = pos + rot*low[i]
	var up := rot*Vector3.UP
	face(top[0],top[1],top[2],top[3],up,tint)
	face(low[0],low[1],low[2],low[3],-up,tint)
	for i in 4:
		var j := (i+1)%4
		var n: Vector3 = rot*[Vector3.FORWARD,Vector3.RIGHT,Vector3.BACK,Vector3.LEFT][i]
		face(side[i],side[j],low[j],low[i],n,tint)
		if k > 0:
			face(side[i],side[j],top[j],top[i],(up+n).normalized(),tint.lightened(.06))

func beam(a: Vector3, b: Vector3, width: float, c: Color) -> void:
	var v := b-a
	block((a+b)*.5, Vector3(width,v.length(),width), c,0,Basis(Quaternion(Vector3.UP,v.normalized())))

func finish(parent: Node3D, label: String) -> void:
	if count == 0:
		return
	tool.index()
	var obj := MeshInstance3D.new()
	obj.name = label
	obj.mesh = tool.commit()
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.vertex_color_is_srgb = true
	mat.roughness = .87
	obj.material_override = mat
	parent.add_child(obj)
