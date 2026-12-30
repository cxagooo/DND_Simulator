extends RefCounted
## Batched solids. A kit is a transformable part. +Z faces the viewer.
const Water=preload("res://world/water.gdshader")
const Mist=preload("res://world/fog.gdshader")
const Timber=preload("res://world/timber.gdshader")
const Shadow=preload("res://world/shadow.gdshader")
const Glass=preload("res://world/glass.gdshader")
const INK="281b18"
const WOOD="593528"
const OAK="875238"
const TRIM="b78251"
const BRASS="c59449"
const GOLD="f0c579"
const IRON="3a4349"
const SILVER="a9aaa0"
const BONE="e0cca2"
const RED="772d2e"
const TEAL="29625e"
const WAX="f7dfaf"
# Dev-time geometry export. No effect during a game.
static var geometry_sink:Callable
static var meshes:Dictionary={}
static var materials:Dictionary={}
static var textures:Dictionary={}
var root:Node3D
var groups:Dictionary={}
var offset=Transform3D.IDENTITY

func _init(parent:Node3D):
    root=parent

static func texture(key:String) -> Texture2D:
    if not textures.has(key):
        var src=Image.load_from_file("res://art/"+key+".png")
        if src==null:
            push_error("Missing art/"+key+".png")
            return null
        src.generate_mipmaps()
        textures[key]=ImageTexture.create_from_image(src)
    return textures[key]

static func model(kind:String) -> Mesh:
    if meshes.has(kind):
        return meshes[kind]
    var mesh:Mesh
    if kind=="box":
        mesh=BoxMesh.new()
    elif kind=="ball":
        var ball=SphereMesh.new()
        ball.radius=1
        ball.height=2
        ball.radial_segments=14
        ball.rings=7
        mesh=ball
    elif kind=="quad":
        mesh=QuadMesh.new()
    elif kind.begins_with("c"):
        var cyl=CylinderMesh.new()
        var parts=kind.split("_")
        cyl.radial_segments=int(parts[1])
        cyl.top_radius=float(parts[2])
        cyl.bottom_radius=float(parts[3])
        cyl.height=1
        cyl.rings=1
        mesh=cyl
    meshes[kind]=mesh
    return mesh

static func material(mt:String) -> Material:
    if materials.has(mt):
        return materials[mt]
    var mat:Material
    if mt in ["wood","mirror","shadow","fog","water"]:
        var sh=ShaderMaterial.new()
        sh.shader={"wood":Timber,"mirror":Glass,"shadow":Shadow,"fog":Mist,"water":Water}[mt]
        mat=sh
    else:
        var m=StandardMaterial3D.new()
        m.vertex_color_use_as_albedo=true
        m.vertex_color_is_srgb=true
        m.roughness=.83
        m.metallic_specular=.34
        if mt=="metal":
            m.roughness=.34
            m.metallic=.54
        if mt in ["glow","film","mist"]:
            m.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
        if mt in ["film","mist","glass"]:
            m.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
            m.cull_mode=BaseMaterial3D.CULL_DISABLED
            m.render_priority=2 if mt=="film" else 0
        if mt.begins_with("art:"):
            m.albedo_texture=texture(mt.get_slice(":",1))
            m.texture_filter=BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
            m.cull_mode=BaseMaterial3D.CULL_DISABLED
            m.metallic_specular=.09
        mat=m
    materials[mt]=mat
    return mat

static func vec(p)->Vector3:
    if p is Vector3:
        return p
    return Vector3(p[0],p[1],p[2])

static func colour(c)->Color:
    return c if c is Color else Color(c)

static func pivot(parent:Node3D,where:=Vector3.ZERO,yaw:=0.0)->Node3D:
    var p=Node3D.new()
    parent.add_child(p)
    p.position=where
    p.rotation.y=yaw
    return p

static func lamp(parent:Node3D,pos:Vector3,c:Color,power:float,radius:float)->OmniLight3D:
    var light=OmniLight3D.new()
    parent.add_child(light)
    light.position=pos
    light.light_color=c
    light.light_energy=power
    light.omni_range=radius
    light.omni_attenuation=1.12
    light.light_specular=.54
    return light

func transform(at:Vector3,ry=0.0,rx=0.0,rz=0.0):
    offset=Transform3D(Basis.from_euler(Vector3(rx,ry,rz)),at)

func put(kind:String,p:Vector3,size:Vector3,c,mat:String="plain",basis:=Basis.IDENTITY):
    if size.x==0 or size.y==0 or size.z==0:
        return
    var key=kind+"|"+mat
    if not groups.has(key):
        groups[key]=[]
    groups[key].append([offset*Transform3D(basis.scaled_local(size),p),colour(c)])

func box(x,y,z,sx,sy,sz,c,mat="plain",ry=0.0,rx=0.0,rz=0.0):
    put("box",Vector3(x,y,z),Vector3(sx,sy,sz),c,mat,Basis.from_euler(Vector3(rx,ry,rz)))

func ball(x,y,z,rx,ry,rz,c,mat="plain",roll=0.0,yaw=0.0):
    put("ball",Vector3(x,y,z),Vector3(rx,ry,rz),c,mat,Basis.from_euler(Vector3(0,yaw,roll)))

func cyl(x,y,z,top,base,h,c,mat="plain",sides=16,rx=0.0,rz=0.0):
    var r=maxf(top,base)
    if r<=0:
        return
    var key="c_%d_%.3f_%.3f"%[sides,top/r,base/r]
    put(key,Vector3(x,y,z),Vector3(r,h,r),c,mat,Basis.from_euler(Vector3(rx,0,rz)))

func rod(a,b,r,c,mat="plain",sides=8):
    var p=vec(a)
    var q=vec(b)
    var d=q-p
    if d.length_squared()<0.0000001:
        return
    put("c_%d_1.000_1.000"%sides,(p+q)*.5,Vector3(r,d.length(),r),c,mat,Basis(Quaternion(Vector3.UP,d.normalized())))

func beam(a,b,width,depth,c,mat="wood"):
    var p=vec(a)
    var q=vec(b)
    var d=q-p
    if d.length_squared()>0.0000001:
        put("box",(q+p)*.5,Vector3(width,d.length(),depth),c,mat,Basis(Quaternion(Vector3.UP,d.normalized())))

func quad(x,y,z,w,h,mat,rx=0.0,ry=0.0,tint=Color.WHITE):
    put("quad",Vector3(x,y,z),Vector3(w,h,1),tint,mat,Basis.from_euler(Vector3(rx,ry,0)))

func shadow(x,z,w,h,y=.009):
    quad(x,y,z,w,h,"shadow",-PI/2)

func circle(x,y,z,radius,r,c,mat="plain",horizontal=true,segments=32,start=0.,end=TAU):
    var prev
    for j in range(segments+1):
        var a=lerpf(start,end,float(j)/segments)
        var d=radius*sin(a)
        var v=Vector3(x+radius*cos(a),y if horizontal else y+d,z+d if horizontal else z)
        if j>0:
            rod(prev,v,r,c,mat)
        prev=v

func flush():
    if geometry_sink.is_valid():
        geometry_sink.call(root,groups)
        groups.clear()
        return
    for key in groups:
        var kind=key.get_slice("|",0)
        var mt=key.get_slice("|",1)
        var rows=groups[key]
        var inst=MultiMeshInstance3D.new()
        var mesh=MultiMesh.new()
        mesh.transform_format=MultiMesh.TRANSFORM_3D
        mesh.use_colors=true
        mesh.mesh=model(kind)
        mesh.instance_count=rows.size()
        var bounds:AABB=root.get_meta("bounds",AABB())
        var unit=AABB(Vector3(-.5,-.5,-.5),Vector3.ONE)
        if kind=="ball":
            unit=AABB(-Vector3.ONE,Vector3.ONE*2)
        elif kind=="quad":
            unit=AABB(Vector3(-.5,-.5,-.003),Vector3(1,1,.006))
        elif kind.begins_with("c"):
            unit=AABB(Vector3(-1,-.5,-1),Vector3(2,1,2))
        for i in rows.size():
            mesh.set_instance_transform(i,rows[i][0])
            mesh.set_instance_color(i,rows[i][1])
            if mt!="shadow":
                var part:AABB=rows[i][0]*unit
                bounds=bounds.merge(part) if bounds.has_volume() else part
        root.set_meta("bounds",bounds)
        inst.multimesh=mesh
        inst.material_override=material(mt)
        if mt in ["glow","glass","shadow","mist","film"] or kind=="quad":
            inst.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        root.add_child(inst)
    groups.clear()
