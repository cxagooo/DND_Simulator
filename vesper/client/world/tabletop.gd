extends Node3D
## Read-only projection of the active seat. Camera, hit testing and animation
## never determine the success, route or visibility of an action.
const K=preload("res://world/kit.gd")
const Floor=preload("res://world/floor.gd")
const Models=preload("res://world/pieces.gd")
const Threshold=preload("res://world/threshold.gd")
const Velvet=preload("res://world/velvet.gdshader")
var cam:Camera3D
var env:Environment
var key:DirectionalLight3D
var backdrop:ColorRect
var board:Node3D
var transient:Node3D
var house
var area={}
var nodes={}
var records={}
var stage
var centre_motion
var framing=1.0
var old_events=0
var selected=""
var self_id=""
var hover=""
var focus=""
var exhibit:Node3D
var exhibit_bounds:AABB
var exhibit_pan:=Vector3.ZERO
var exhibit_zoom:=1.0
var exhibit_angle:=0.0
var exhibit_pitch:=.066
var pitch:=.61
var yaw:=.52
var aim_yaw:=.52
var target:=Vector3.ZERO
var zoom:=1.0
var zoom_aim:=1.0
var grid:=false
var show_labels:=false
var tray_width:=375.
var hud_scale:=1.
var cursor:Node3D
var rings={}
var splashes=[]
var hover_pos=[]
var region_layer
var region_data=[]
var floor_preview=[]
var preview_key=""
var command_tween={}
var glow:OmniLight3D
var fires=[]
var ambient_dust:CPUParticles3D
var seconds=0.0
var is_ready=false
var inspect_close=false

func _ready():
    var layer=CanvasLayer.new()
    layer.layer=-10
    add_child(layer)
    backdrop=ColorRect.new()
    var shader=ShaderMaterial.new()
    shader.shader=Velvet
    backdrop.material=shader
    backdrop.mouse_filter=Control.MOUSE_FILTER_IGNORE
    layer.add_child(backdrop)
    backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var world=WorldEnvironment.new()
    env=Environment.new()
    env.background_mode=Environment.BG_CANVAS
    env.background_canvas_max_layer=-1
    env.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color=Color("ccd7eb")
    env.ambient_light_energy=.67
    env.reflected_light_source=Environment.REFLECTION_SOURCE_DISABLED
    world.environment=env
    add_child(world)
    cam=Camera3D.new()
    cam.projection=Camera3D.PROJECTION_ORTHOGONAL
    cam.keep_aspect=Camera3D.KEEP_HEIGHT
    cam.near=.07
    cam.far=150.
    add_child(cam)
    cam.current=true
    key=DirectionalLight3D.new()
    key.light_color=Color("ffe2b9")
    key.light_energy=.79
    key.light_specular=.59
    key.shadow_enabled=true
    key.directional_shadow_mode=DirectionalLight3D.SHADOW_ORTHOGONAL
    key.directional_shadow_max_distance=45.
    key.shadow_bias=.086
    key.shadow_normal_bias=1.26
    add_child(key)
    key.position=Vector3(3.,8.,3.)
    key.look_at(Vector3.ZERO,Vector3.UP)
    var fill=DirectionalLight3D.new()
    fill.light_color=Color("a1c9e7")
    fill.light_energy=.38
    fill.light_specular=.33
    add_child(fill)
    fill.position=Vector3(-6.,3.,-8.)
    fill.look_at(Vector3.ZERO,Vector3.UP)

func build(room,here,plan):
    if board:
        board.hide()
        board.queue_free()
    board=K.pivot(self)
    transient=K.pivot(board)
    region_data=[]
    region_layer=null
    area=room.duplicate(true)
    nodes.clear()
    records.clear()
    rings.clear()
    if centre_motion and centre_motion.is_valid():
        centre_motion.kill()
    fires.clear()
    command_tween.clear()
    cursor=null
    preview_key=""
    selected=""
    hover=""
    close_detail()
    stage=Floor.new()
    stage.sync(board,room,plan,here)
    house=stage.sections[room.id].house
    stage.set_grid(grid)
    glow=K.lamp(board,Vector3.ZERO,Color("ffc284"),.57,5.92)
    motes()
    home(true)

func ambience(room):
    var sky=house.outside
    var brightness=float(room.get("energy",1.))
    env.ambient_light_energy=(.46 if not sky else .43)*brightness
    key.light_energy=.79*brightness
    env.ambient_light_color=Color("aebdca") if house.stone else Color("adb8cc")
    key.light_color=Color("b1c0df") if sky else Color("d6d1bd")
    if room.has("tint"):
        key.light_color=Color(room.tint)
    glow.light_color=Color("7ba5de") if sky else Color("ffc284")
    glow.position=house.origin+Vector3(.72,2.76,1.7)
    ambient_dust.position=house.origin+Vector3.UP*.653

func motes():
    ambient_dust=CPUParticles3D.new()
    ambient_dust.amount=60
    ambient_dust.lifetime=9.64
    ambient_dust.preprocess=7.79
    ambient_dust.direction=Vector3(0,1,0)
    ambient_dust.gravity=Vector3.ZERO
    ambient_dust.spread=37.
    ambient_dust.initial_velocity_min=.035
    ambient_dust.initial_velocity_max=.139
    ambient_dust.emission_shape=CPUParticles3D.EMISSION_SHAPE_BOX
    ambient_dust.emission_box_extents=Vector3(house.w*.427,.581,house.h*.421)
    ambient_dust.scale_amount_min=.005
    ambient_dust.scale_amount_max=.012
    var mesh=SphereMesh.new()
    mesh.radial_segments=5
    mesh.rings=3
    var mat=StandardMaterial3D.new()
    mat.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
    mat.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
    mat.albedo_color=Color("f7d1888f")
    mesh.material=mat
    ambient_dust.mesh=mesh
    board.add_child(ambient_dust)
    ambient_dust.position.y=.653

func home(snap=false):
    if not area:
        return
    aim_yaw=deg_to_rad(float(area.get("angle",29)))
    if snap:
        yaw=aim_yaw
    pitch=.57 if house.outside else .603
    if house.land.has("pitch"):
        pitch=deg_to_rad(float(house.land.pitch))
    frame_rooms(true)
    zoom_aim=1.
    if snap:
        zoom=zoom_aim
    adjust()

func frame_rooms(snap=false):
    if centre_motion and centre_motion.is_valid():
        centre_motion.kill()
    var span=stage.high-stage.low
    var mid=(stage.high+stage.low)*.5
    var delta=mid-house.origin
    if stage.sections.size()>4:
        delta=delta.limit_length(maxf(house.w,house.h)*.58)
    var aim=house.origin+delta+Vector3.UP*(2.24 if house.outside and not stage.outside_open else .978)
    if house.land.has("skyline"):
        aim.y=house.land.skyline*.5
    framing=clampf((span.x+span.z)/float(house.w+house.h),1.,1.61)
    if snap:
        target=aim
    else:
        centre_motion=create_tween()
        centre_motion.tween_property(self,"target",aim,.64).set_trans(Tween.TRANS_SINE)

func fitted()->float:
    var screen=get_viewport().get_visible_rect().size
    var l=absf(sin(yaw))
    var r=absf(cos(yaw))
    var bx=house.w*r+house.h*l
    var by=(house.h*r+house.w*l)*sin(pitch)+cos(pitch)*(2.76 if not house.outside else 4.28)
    if house.land.has("skyline"):
        by=(house.h*r+house.w*l)*sin(pitch)+cos(pitch)*house.land.skyline
    if house.outside:
        bx=8.23*r+10.67*l
        by=(10.65*r+8.1*l)*sin(pitch)+4.319
    var avail=maxf(.567,1.-(tray_width+128.)/screen.x)
    if stage.sections.size()>1 and stage.sections.size()<=4:
        var mid=(stage.high+stage.low)*.5+Vector3.UP*.978
        var right=Vector3(cos(yaw),0,-sin(yaw))
        var vertical=Vector3(-sin(yaw)*sin(pitch),cos(pitch),-cos(yaw)*sin(pitch))
        var fit=1.
        for section in stage.sections.values():
            var owner=section.house
            var height=owner.land.get("skyline",5.6 if owner.outside else 2.71)
            var d=owner.origin+Vector3.UP*(height*.5)-mid
            var radii=Vector3(owner.w,height,owner.h)*.5
            var width=absf(d.dot(right))+radii.dot(right.abs())
            var tall=absf(d.dot(vertical))+radii.dot(vertical.abs())
            fit=maxf(fit,maxf((width*2+.68)*screen.y/(avail*screen.x),(tall*2+.56)*1.287))
        return fit
    return framing*maxf((bx+.85)*screen.y/(avail*screen.x),by*(1.392 if house.outside else 1.328))

func adjust():
    if not area:
        return
    var screen=get_viewport().get_visible_rect().size
    var centre=(screen.x-tray_width+97.)*.5
    if focus:
        var dim=exhibit_bounds.size
        var height=maxf(maxf(dim.y,dim.x*.91),dim.z*.996)
        var span=maxf(.21,height*1.592/exhibit_zoom)
        cam.size=span
        var ang=exhibit_angle
        var elev=exhibit_pitch
        var view=Vector3(sin(ang)*cos(elev),sin(elev),cos(ang)*cos(elev))
        cam.position=exhibit_pan+view*16.
        cam.look_at(exhibit_pan)
        cam.h_offset=(tray_width-320.)*.5*span/screen.y
        cam.v_offset=span*.015
        return
    var dir=Vector3(sin(yaw)*cos(pitch),sin(pitch),cos(yaw)*cos(pitch))
    cam.size=fitted()/zoom
    cam.position=target+dir*52.
    cam.look_at(target)
    cam.h_offset=(screen.x*.5-centre)*cam.size/screen.y
    cam.v_offset=-cam.size*.032
    key.position=Vector3(sin(yaw-.7)*4.,7.,cos(yaw-.7)*4.)
    key.look_at(Vector3.ZERO,Vector3.UP)
    backdrop.material.set_shader_parameter("centre",centre/screen.x)
    stage.cut(dir)
    for id in nodes:
        var d=records[id]
        var wall=d.get("wall","")
        var owner_room=stage.room_for(d,area.id)
        if wall in owner_room.walls and d.model in ["door","arch","stairs"]:
            var model=nodes[id].get_node("Art")
            # A near-side doorway becomes a low threshold. The route remains selectable.
            var near=not owner_room.walls[wall].visible
            model.scale.y=float(d.get("scale",1))*(.368 if near else 1.)
            model.rotation.y=PI if near else 0.

func orbit(delta:Vector2):
    if focus:
        exhibit_angle-=delta.x*.009
        exhibit_pitch=clampf(exhibit_pitch+delta.y*.008,-.46,1.34)
    else:
        aim_yaw-=delta.x*.007
        yaw=aim_yaw
        pitch=clampf(pitch+delta.y*.005,.29,1.44)
    adjust()

func pan(delta:Vector2):
    var diff=cam.size/get_viewport().get_visible_rect().size.y
    var axis=cam.global_basis
    if focus:
        exhibit_pan+=(-axis.x*delta.x+axis.y*delta.y)*diff
    else:
        var off=-axis.x*delta.x+Vector3(axis.y.x,0,axis.y.z)*delta.y/maxf(.25,sin(pitch))
        target+=off*diff
        target.x=clampf(target.x,stage.low.x,stage.high.x)
        target.z=clampf(target.z,stage.low.z,stage.high.z)
    adjust()

func magnify(step:float):
    if focus:
        exhibit_zoom=clampf(exhibit_zoom*step,.76,8.)
        adjust()
    else:
        zoom_aim=clampf(zoom_aim*step,.34,4.5)

func detail(e):
    close_detail()
    focus=e.id
    board.hide()
    exhibit=K.pivot(self)
    if e.get("through",false):
        Threshold.build(exhibit,e)
    else:
        Models.make(exhibit,e,true)
    # An opened container is also a useful close-up of its current contents.
    # Keep uninspected items at their ordinary level of detail.
    if e.kind=="container" and e.get("open",false):
        for child in records.values():
            if child.get("parent","")==e.id and child.get("socket","")=="shelf":
                var part=K.pivot(exhibit,shelf_at(e,child))
                part.scale=Vector3.ONE*shelf_scale(e,child)
                Models.make(part,child)
    exhibit_bounds=Models.bounds(exhibit,true)
    exhibit.position=-exhibit_bounds.get_center()
    exhibit_angle=0.
    exhibit_pitch=.056 if e.model in ["portrait","mirror","banner","shield"] else .31
    exhibit_zoom=1.
    if e.get("through",false):
        exhibit_angle=.98
        exhibit_pitch=.493
        exhibit_zoom=1.231
    exhibit_pan=Vector3.ZERO
    key.position=Vector3(-2.,4.,6.)
    key.look_at(Vector3.ZERO)
    K.lamp(exhibit,exhibit_bounds.get_center()+Vector3(.6,.3,1.4),Color("ffd8ab"),.54,3.1)
    adjust()

func detail_focus():
    if not focus:
        return
    if exhibit_zoom>2.:
        exhibit_zoom=1.
        exhibit_pan=Vector3.ZERO
    else:
        exhibit_angle=0.
        exhibit_pitch=.01
        exhibit_zoom=3.85
        exhibit_pan=Vector3(.37,1.301,.046)-exhibit_bounds.get_center()
    adjust()

func close_detail():
    if exhibit:
        exhibit.hide()
        exhibit.queue_free()
        exhibit=null
    focus=""
    if board:
        board.show()

func signature(e):
    var raw={}
    for k in ["kind","model","face","wall","size","scale","open","skin","prone","dead","hue","fire","lit","ruined","effects","parent","socket","shelf_index","shelf_count","offset","parts","hand","shield","visuals"]:
        if e.has(k):
            raw[k]=e[k]
    return hash(raw)

func shelf_at(container,item):
    var i=int(item.get("shelf_index",0))
    var count=int(item.get("shelf_count",1))
    if container.model=="cabinet":
        var columns=ceili(count/4.)
        var width=1.35 if container.has("size") else .84
        return Vector3(width*((floori(i/4.)+.5)/columns-.5),.233+(i%4)*.381,.095)
    if container.model=="desk":
        return Vector3(((i+.5)/count-.5)*.684,.595,.47)
    return Vector3(((i+.5)/count-.5)*.76,.239,.028)

func shelf_scale(container,item):
    var count=int(item.get("shelf_count",1))
    var space=.793 if container.model=="cabinet" else clampf(1.3/count,.32,.773)
    return space*float(item.get("scale",1.))

func socket_pose(e,parent):
    var pt=parent.position
    var key=e.get("socket","")
    var vec=Vector3(0,.85,0)
    match key:
        "hand": vec=Vector3(.369,.961,.292)
        "head": vec=Vector3(0,1.483,0)
        "shelf": vec=shelf_at(records[e.parent],e)*float(records[e.parent].get("scale",1.))
        "table": vec=stage.room_for(e,area.id).at(e.at)-pt+Vector3(0,.817,0)
        "nostril": vec=Vector3(.036,1.228,.159)
        "muzzle": vec=Vector3(0,.604,.705)
        "back": vec=Vector3(0,.922,-.227)
    return pt+parent.basis*vec

func set_pose(root,e):
    var player=e.get("kind") in ["player","npc","foe"]
    var section=stage.room_for(e,area.id)
    root.position=section.place(e)
    root.rotation=Vector3(0,section.direction(e),0)
    if player and not e.has("yaw"):
        root.rotation.y=deg_to_rad(float(area.get("angle",25)))-.36
    if e.get("parent","") in nodes:
        root.position=socket_pose(e,nodes[e.parent])
    var model=root.get_node("Art")
    model.scale=Vector3.ONE*float(e.get("scale",1.))
    if e.model in ["portrait","shield","banner"] and not e.has("wall"):
        # Rolled/carried art placed on the floor, facing up.
        var local=Models.bounds(model)
        model.rotation.x=-PI/2
        model.position=Vector3(0,.095,local.get_center().y*.435)
        model.scale=Vector3.ONE*.435
    if e.get("socket","")=="shelf":
        var container=records[e.parent]
        model.scale=Vector3.ONE*shelf_scale(container,e)*float(container.get("scale",1.))
        root.rotation.y=nodes[e.parent].rotation.y

func make_entity(e,previous):
    var root=K.pivot(board)
    root.name="Piece_"+e.id
    var art=K.pivot(root)
    art.name="Art"
    art.scale=Vector3.ONE*float(e.get("scale",1.))
    Models.make(art,e)
    set_pose(root,e)
    root.set_meta("hit",Models.bounds(art))
    if e.get("fire"):
        burning(root,e)
    if previous and previous.get("open",false)!=e.get("open",false):
        for child in art.get_children():
            if not child is Node3D or child.name not in ["LeafL","LeafR","Lid"]:
                continue
            var axis="rotation:x" if child.name=="Lid" else "rotation:y"
            var angle=child.rotation.x if child.name=="Lid" else child.rotation.y
            var signum=-1 if child.name in ["LeafL","Lid"] else 1
            child.set_indexed(axis,0. if angle else signum*1.3)
            child.create_tween().tween_property(child,axis,angle,.278).set_trans(Tween.TRANS_SINE)
    return root

func update_view(state):
    var plan=state.get("floorplan",{})
    var items=state.here+plan.get("others",[])
    var changed=not area or self_id!=state.me.id or stage.layer!=plan.get("level",state.room.id)
    var crossed=not changed and area.id!=state.room.id
    self_id=state.me.id
    if changed:
        build(state.room,items,plan)
        old_events=0
    else:
        var prior_key=stage.layout_key
        var span=fitted()/zoom
        stage.sync(board,state.room,plan,items)
        stage.set_grid(grid)
        area=state.room.duplicate(true)
        house=stage.sections[area.id].house
        if (crossed and stage.sections.size()>4) or prior_key!=stage.layout_key:
            frame_rooms()
            zoom=fitted()/span
            preview([])
            region_data=null
    ambience(state.room)
    items=stage.drawn(items)
    update_zones(state.get("zones",[])+plan.get("zones",[]))
    var by_id={}
    for item in items:
        by_id[item.id]=item
    var fresh=[]
    var routes={}
    for event in state.events:
        if old_events and int(event.n)>old_events:
            fresh.append(event)
            if event.has("actor"):
                var steps=[]
                if event.get("level","")==stage.layer and event.has("map_path"):
                    for cell in event.map_path:
                        steps.append(stage.surface(cell))
                elif not event.has("level") and event.has("path") and not crossed:
                    for cell in event.path:
                        steps.append(house.at(cell))
                if steps:
                    if not routes.has(event.actor):
                        routes[event.actor]=[]
                    routes[event.actor].append_array(steps)
    if state.events:
        old_events=int(state.events.back().n)
    for id in nodes.keys():
        if id not in by_id:
            if focus==id:
                close_detail()
            if selected==id:
                selected=""
            nodes[id].hide()
            nodes[id].queue_free()
            nodes.erase(id)
            records.erase(id)
            if rings.has(id):
                rings.erase(id)
    for pass_id in [0,1]:
        for e in items:
            if int(e.has("parent"))!=pass_id:
                continue
            var prior=records.get(e.id,{})
            var old=nodes.get(e.id)
            records[e.id]=e
            var remake=not old or signature(e)!=signature(prior)
            if remake:
                var root=make_entity(e,prior)
                nodes[e.id]=root
                if old:
                    root.position=old.position
                    old.hide()
                    old.queue_free()
                    rings.erase(e.id)
            if e.id in routes and old and not changed:
                if e.has("size"):
                    var shift=Vector3((e.size[0]-1)*.5,0,(e.size[1]-1)*.5)
                    for index in range(routes[e.id].size()):
                        routes[e.id][index]+=shift
                routes[e.id][-1]=stage.room_for(e,area.id).place(e)
                animate_path(e.id,routes[e.id])
            elif remake or crossed or e.at!=prior.get("at",[]) or e.get("room","")!=prior.get("room","") or e.get("parent") or e.get("wall")!=prior.get("wall") or e.get("yaw")!=prior.get("yaw"):
                set_pose(nodes[e.id],e)
            if e.model=="house" and e.get("skin","")=="high":
                nodes[e.id].visible=not stage.outside_open
    for event in fresh:
        animate_event(event)
    highlights()
    is_ready=true
    adjust()

func highlight(id,on):
    if not nodes.has(id):
        return
    if not on:
        if rings.has(id):
            rings[id].hide()
        return
    if not rings.has(id):
        var ring=K.pivot(nodes[id])
        var b=K.new(ring)
        var e=records[id]
        var c="f5cf83" if e.kind!="foe" else "ff735d"
        var sz=e.get("size",[1,1])
        var radius=maxf(.344,minf(.573,.398*maxf(sz[0],sz[1])))
        var y=.051
        if e.kind in ["player","foe","npc"]:
            radius=.476
        for i in range(4):
            var a=PI*i*.5
            b.circle(0,y,0,radius,.012,c,"glow",true,11,a+.163,a+1.416)
            b.box(cos(a)*radius,y,sin(a)*radius,.064,.01,.064,c,"glow",PI/4)
        b.flush()
        rings[id]=ring
    rings[id].show()

func highlights():
    for id in rings.keys():
        if id not in [selected,hover]:
            highlight(id,false)
    if selected:
        highlight(selected,true)
    if hover:
        highlight(hover,true)

func pick(screen:Vector2)->Dictionary:
    if focus or not area:
        return {}
    var origin=cam.project_ray_origin(screen)
    var dir=cam.project_ray_normal(screen)
    var location=stage.pick(origin,dir,area.id)
    var ids=[]
    for id in nodes:
        if not nodes[id].visible:
            continue
        var art=nodes[id].get_node("Art")
        var tx=art.global_transform.affine_inverse()
        var bb:AABB=nodes[id].get_meta("hit")
        if records[id].has("pick_box"):
            var region=records[id].pick_box
            var extents=K.vec(region.size)
            bb=AABB(K.vec(region.at)-extents*.5,extents)
        var local=bb.grow(.059).intersects_ray(tx*origin,tx.basis*dir)
        if local!=null:
            var d=origin.distance_to(art.global_transform*local)
            if records[id].get("parent",""):
                d-=.62
            ids.append([d,id])
    ids.sort()
    var out={"id":ids[0][1] if ids else "","stack":ids.map(func(a): return a[1]),"at":[]}
    out.at=location.get("at",[])
    out.room=location.get("room",area.id)
    if not out.id and location.get("id"):
        out.id=location.id
        out.stack=[out.id]
    return out

func update_zones(zones):
    if zones==region_data:
        return
    region_data=zones.duplicate(true)
    if is_instance_valid(region_layer):
        region_layer.hide()
        region_layer.queue_free()
    region_layer=K.pivot(board)
    for z in zones:
        var origin=stage.room_for(z,area.id).at(z.at)
        var radius=float(z.radius)/5.
        var b=K.new(K.pivot(region_layer,origin))
        if z.kind=="fog":
            for i in range(5):
                b.quad(0,.105+i*.232,0,radius*2.61,radius*2.61,"fog",-PI/2,.71*i)
        elif z.kind=="light":
            K.lamp(region_layer,origin+Vector3.UP*1.7,Color(z.color),1.78,radius*1.37)
        var tint=Color(z.color,.47)
        b.circle(0,.083,0,radius,.02,tint,"mist",true,64)
        b.circle(0,.094,0,.23,.018,tint,"mist",true,17)
        b.flush()

func preview_radius(at,radius,room_id=""):
    preview([])
    var section=stage.sections[room_id if room_id in stage.sections else area.id]
    cursor=K.pivot(transient,section.house.at(at))
    preview_key="radius"
    var b=K.new(cursor)
    b.circle(0,.107,0,radius/5.,.022,"96dac6","glow",true,48)
    b.circle(0,.087,0,.38,.022,"96dac6","glow",true,23)
    b.cyl(0,.081,0,radius/5.,radius/5.,.005,"73cacf27","film",48)
    b.flush()

func preview(at,path=[],room_id="",map_path=[]):
    var preview_id=room_id+str(at)+str(path)+str(map_path)
    if preview_id==preview_key or not board:
        return
    preview_key=preview_id
    if cursor:
        cursor.hide()
        cursor.queue_free()
        cursor=null
    if not at:
        return
    cursor=K.pivot(transient)
    var b=K.new(cursor)
    var col="71dfcf"
    var curr=stage.sections[room_id if room_id in stage.sections else area.id].house.at(at)+Vector3.UP*.064
    b.box(curr.x,curr.y-.022,curr.z,.92,.009,.92,Color(col,.132),"film")
    for s in [-1,1]:
        for t in [-1,1]:
            b.box(curr.x+s*.343,curr.y,curr.z+t*.451,.241,.018,.022,col,"glow")
            b.box(curr.x+s*.451,curr.y,curr.z+t*.343,.022,.018,.241,col,"glow")
    if (path or map_path) and nodes.has(self_id):
        var pos=nodes[self_id].position+Vector3.UP*.058
        for step in (map_path if map_path else path):
            var dest=(stage.surface(step) if map_path else house.at(step))+Vector3.UP*.058
            for n in range(4):
                var d=pos.lerp(dest,(n+1)/4.)
                b.cyl(d.x,d.y,d.z,.027,.027,.009,col,"glow",7)
            pos=dest
    b.flush()

func animate_path(id,path):
    var root=nodes[id]
    if command_tween.has(id) and command_tween[id].is_valid():
        command_tween[id].kill()
    var motion=root.create_tween()
    command_tween[id]=motion
    var prev=root.position
    var dt=minf(.156,1.6/path.size())
    for spot in path:
        var angle=atan2(spot.x-prev.x,spot.z-prev.z)
        motion.tween_property(root,"rotation:y",angle,dt*.33)
        motion.parallel().tween_property(root,"position",spot,dt)
        var art=root.get_node("Art")
        motion.parallel().tween_property(art,"position:y",.047,dt*.5)
        motion.parallel().tween_property(art,"position:y",0.,dt*.5).set_delay(dt*.5)
        prev=spot

func animate_event(event):
    if event.kind=="camera":
        var lens=event.camera
        target=house.at(lens.at)+Vector3.UP*.68
        aim_yaw=deg_to_rad(float(lens.get("yaw",rad_to_deg(yaw))))
        pitch=deg_to_rad(float(lens.get("pitch",rad_to_deg(pitch))))
        zoom_aim=float(lens.get("zoom",1.47))
        grid=lens.get("grid",grid)
        stage.set_grid(grid)
        adjust()
    if event.kind=="pin":
        wave(house.at(event.at),"f4d59a",2.41)
    var fx=event.get("fx","")
    var actor=nodes.get(event.get("actor",""))
    var t=nodes.get(event.get("target",""))
    if fx=="heal" and actor:
        wave(t.position if t else actor.position,"88e19d")
    if not t:
        return
    if fx=="water":
        wave(t.position,"8edcf8")
    if not actor or fx not in ["flame","bolt","shoot","attack","spark","missile","miss","slash"]:
        return
    var start=actor.position+Vector3.UP*.91
    var end=t.position+Vector3.UP*.746
    var color={"flame":"ffe79c","miss":"aaa18c","spark":"fc692e","missile":"9d9cfc","bolt":"b1f7ff"}.get(fx,"faad87")
    var melee=fx in ["attack","slash"] or (fx=="miss" and start.distance_to(end)<1.6)
    var target_angle=atan2(end.x-start.x,end.z-start.z)
    var art=actor.get_node("Art")
    actor.rotation.y=target_angle
    if melee:
        var tween=art.create_tween()
        tween.tween_property(art,"position:z",.378,.123)
        tween.tween_property(art,"position:z",0.,.196)
    if fx=="flame":
        start=end+Vector3.UP*2.873
    var spell=K.pivot(transient,start)
    var kit=K.new(spell)
    kit.ball(0,0,0,.087,.207 if fx=="flame" else .087,.087,color,"glow")
    kit.ball(0,0,0,.166,.371 if fx=="flame" else .176,.166,Color(color,.38),"mist")
    kit.flush()
    K.lamp(spell,Vector3.ZERO,Color(color),2.,2.)
    var trail=spell.create_tween()
    trail.tween_property(spell,"position",end,.274)
    trail.tween_property(spell,"scale",Vector3.ONE*2.31,.134)
    trail.tween_property(spell,"scale",Vector3.ONE*.01,.22)
    trail.tween_callback(spell.queue_free)
    wave(t.position,color)

func wave(where:Vector3,col:String,life=1.):
    var hoop=K.pivot(transient,where)
    var b=K.new(hoop)
    for i in range(3):
        b.circle(0,.068+i*.054,0,.448-.117*i,.012,Color(col,.8-.153*i),"mist")
    b.flush()
    hoop.scale=Vector3.ONE*.271
    var tween=hoop.create_tween()
    for n in range(2):
        tween.tween_property(hoop,"scale",Vector3.ONE*2.116,life*.411)
        tween.tween_property(hoop,"scale",Vector3.ONE*.125,life*.089)
    tween.tween_callback(hoop.queue_free)

func burning(parent,e):
    var y=1.162 if e.model=="portrait" else .554
    var fire=K.pivot(parent,Vector3(0,y,.367))
    var b=K.new(fire)
    var stage=int(e.fire)
    for i in range(10+stage*4):
        var x=.44*sin(i*18.813)
        var z=.109*cos(i*3.16)
        var h=.121+.103*stage+.171*sin(i*2.015)
        b.ball(x,.76*h,z,.082,h,.087,"fc8930ac","mist",.217*sin(i*7.))
        b.ball(x,.49*h,z+.032,.051,.741*h,.047,"ffdd68","glow")
    b.flush()
    fires.append([fire,K.lamp(fire,Vector3(0,.508,.116),Color("ff7022"),2.76,3.55)])

func _process(dt):
    if not is_ready:
        return
    seconds+=dt
    if (centre_motion and centre_motion.is_running()) or absf(angle_difference(yaw,aim_yaw))>.001 or absf(zoom-zoom_aim)>.001:
        yaw=lerp_angle(yaw,aim_yaw,1.-exp(-dt*10.))
        zoom=lerpf(zoom,zoom_aim,1.-exp(-dt*12.))
        adjust()
    glow.light_energy=.57*(.973+.031*sin(seconds*4.91)+.018*sin(seconds*12.04))
    for row in fires:
        if is_instance_valid(row[0]):
            row[0].scale.y=.872+.145*sin(seconds*11.5)+.084*sin(seconds*21.343)
            row[0].rotation.z=.062*sin(seconds*8.313)
            row[1].light_energy=2.32+.449*sin(seconds*11.176)
    for id in records:
        if records[id].model=="shade":
            nodes[id].get_node("Art").position.y=.077+.074*sin(seconds*2.14)
        var parent=records[id].get("parent","")
        if parent in nodes:
            nodes[id].position=socket_pose(records[id],nodes[parent])
