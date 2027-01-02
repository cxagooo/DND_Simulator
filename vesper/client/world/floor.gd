extends RefCounted
## A single board per floor. Static room sections survive movement through a door.
const House=preload("res://world/house.gd")
const K=preload("res://world/kit.gd")
const Models=preload("res://world/pieces.gd")
var sections={}
var links=[]
var bridges
var base=Vector3.ZERO
var low=Vector3.ZERO
var high=Vector3.ZERO
var layer=""
var outside_open=false
var layout_key=0

func world(xz):
    return Vector3(xz[0],0,xz[1])-base

func surface(xz):
    for section in sections.values():
        var r=section.info
        var origin=r.get("origin",[0,0])
        var at=[int(xz[0]-origin[0]),int(xz[1]-origin[1])]
        if at[0]>=0 and at[0]<r.size[0] and at[1]>=0 and at[1]<r.size[1] and at not in r.get("void",[]):
            return section.house.at(at)
    return world(xz)

func centre(room):
    var cell=room.get("origin",[0,0])
    return Vector3(cell[0]+(room.size[0]-1)*.5,0,cell[1]+(room.size[1]-1)*.5)

func room_for(item,primary):
    return sections.get(item.get("room",primary),sections[primary]).house

func set_grid(enabled):
    for part in sections.values():
        part.house.grid.visible=enabled

func mist(root):
    # Thin layers of ground fog leave the route readable.
    var b=K.new(root)
    for s in [-1,1]:
        for j in range(4):
            b.quad(.25*j-.5,.175+.16*j,s*(6.11-j*.184),12.216,3.827,"fog",-1.17)
            b.quad(s*(4.83-.182*j),.28+j*.257,-.68,6.358,12.57,"fog",-1.39)
    var rng=RandomNumberGenerator.new()
    rng.seed=321
    for i in range(12):
        var x=rng.randf_range(-4.,4.)
        b.ball(x,.26+rng.randf_range(-.12,.34),5.86+rng.randf_range(-.04,.521),1.85,.53,.63,"97aecc10","mist")
    for i in range(10):
        b.ball(rng.randf_range(-3.,3.),.739,-4.771,1.588,.91,.75,"74849210","mist")
    b.flush()

func build_section(board,r,doors):
    var pos=centre(r)-base
    var root=K.pivot(board,pos)
    var part=House.new()
    part.build(root,r,doors)
    var extra=[]
    for d in r.get("decor",[]):
        var n=K.pivot(root,part.place(d),part.direction(d))
        n.scale=Vector3.ONE*float(d.get("scale",1.))
        Models.make(n,d)
        if part.outside and d.model=="house":
            var plinth=K.pivot(root,n.position,part.direction(d))
            n.set_meta("sill",plinth)
            plinth.scale=n.scale
            var base_kit=K.new(plinth)
            base_kit.box(0,.075,0,3.72,.18,2.88,"35363b")
            for row in range(11):
                base_kit.box(0,.16,(row-5)*.246,3.56,.048,.234,"5a4033" if row%2 else "4a3329","wood")
            for s in [-1,1]:
                base_kit.box(s*1.78,.203,0,.151,.128,2.87,"69646a")
                base_kit.box(0,.203,s*1.36,3.65,.128,.154,"69646a")
                for t in [-1,1]:
                    base_kit.box(s*1.78,.306,t*1.36,.195,.292,.195,"543325","wood")
            base_kit.flush()
        if d.model in ["house","window","tree","cobweb"] or d.get("cut",false):
            extra.append([n,d])
    part.origin=pos
    # Each section gets one local pool of light. No light data crosses a closed door.
    if part.outside:
        K.lamp(root,Vector3(1.861,1.451,-1.628),Color("ffba6c"),1.74,4.211)
        K.lamp(root,Vector3(-2.16,1.46,2.685),Color("f7b374"),1.19,3.631)
        mist(root)
    elif not part.land:
        K.lamp(root,Vector3(-part.w*.22,1.89,part.h*.21),Color("ffb469"),.91,4.15)
        K.lamp(root,Vector3(part.w*.21,1.82,-part.h*.28),Color("92c0d9"),.76,4.12)
    if r.get("fog",0)>0:
        var haze=K.new(root)
        for i in range(int(ceil(float(r.fog)*5.))):
            haze.quad(0,.205+i*.137,0,part.w*1.31,part.h*1.34,"fog",-PI/2)
        haze.flush()
    return {"house":part,"root":root,"extra":extra,"info":r}

func sync(board,room,plan,items):
    var rooms=plan.get("rooms",[room])
    var joins=plan.get("links",[])
    if sections.is_empty():
        layer=plan.get("level",room.id)
        base=centre(rooms[0])
    var keep={}
    var doors={}
    for r in rooms:
        keep[r.id]=true
        doors[r.id]=[]
    for e in items:
        if e.kind=="door":
            doors[e.get("room",room.id)].append({"kind":"door","wall":e.get("wall",""),"at":e.at})
    for link in joins:
        doors[link.b].append({"kind":"door","wall":link.reverse,"at":link.far})
    low=Vector3(1e5,0,1e5)
    high=-low
    outside_open=false
    var signatures=[]
    for r in rooms:
        doors[r.id].sort_custom(func(a,b):return str([a.wall,a.at])<str([b.wall,b.at]))
        var signature=hash([r.id,r.size,r.get("origin",[]),r.get("decor",[]),r.get("terrain",{}),r.get("theme",""),r.get("fog",0),doors[r.id],r.get("corners",{})])
        signatures.append(signature)
        var old=sections.get(r.id,{})
        if not old or old.signature!=signature:
            if old:
                old.root.hide()
                old.root.queue_free()
            sections[r.id]=build_section(board,r,doors[r.id])
            sections[r.id].signature=signature
        var part=sections[r.id].house
        part.interior.clear()
        outside_open=outside_open or (part.outside and rooms.size()>1)
        var radius=Vector3(part.w*.5,0,part.h*.5)
        low=low.min(part.origin-radius)
        high=high.max(part.origin+radius)
    for id in sections.keys():
        if not keep.has(id):
            sections[id].root.hide()
            sections[id].root.queue_free()
            sections.erase(id)
    for link in joins:
        sections[link.a].house.interior[link.side]=true
        sections[link.b].house.interior[link.reverse]=true
        for xy in link.cells:
            low=low.min(world(xy)-Vector3(.5,0,.5))
            high=high.max(world(xy)+Vector3(.5,0,.5))
    if joins!=links:
        links=joins.duplicate(true)
        corridors(board)
    signatures.sort()
    layout_key=hash(signatures)

func drawn(items):
    var mounts={}
    for link in links:
        if link.has("fixture"):
            mounts[link.door]=link.fixture
    var result=[]
    for item in items:
        if not mounts.has(item.id):
            result.append(item)
            continue
        var e=item.duplicate()
        for field in ["skin","offset","size","scale","yaw"]:
            e.erase(field)
        e.merge(mounts[e.id],true)
        result.append(e)
    return result

func corridors(board):
    if is_instance_valid(bridges):
        bridges.hide()
        bridges.queue_free()
    bridges=K.pivot(board)
    var b=K.new(bridges)
    for link in links:
        for i in range(1,link.cells.size()-1):
            var cell=link.cells[i]
            var pos=world(cell)
            var a=world(link.cells[i-1])-pos
            var c=world(link.cells[i+1])-pos
            b.box(pos.x,-.158,pos.z,1.002,.318,1.002,"332a25","wood")
            for j in range(4):
                b.box(pos.x,.008,pos.z+(j-1.5)*.25,.992,.025,.244,"866046" if j%2 else "78523e","wood")
            for d in [Vector3.RIGHT,Vector3.LEFT,Vector3.FORWARD,Vector3.BACK]:
                if d==a or d==c:
                    continue
                var q=pos+d*.483
                var width=.085 if d.x else 1.008
                var depth=.085 if d.z else 1.008
                b.box(q.x,.157,q.z,width,.311,depth,"482b22","wood")
                b.box(q.x,.317,q.z,width+.014,.031,depth+.014,"bc965a","metal")
    b.flush()

func cut(view):
    for row in sections.values():
        var house=row.house
        house.cut(view)
        for pair in row.extra:
            var d=pair[1]
            var wall=d.get("wall","")
            if wall in house.walls:
                pair[0].visible=house.walls[wall].visible and not house.interior.has(wall)
            elif d.model=="house":
                var inward=Basis(Vector3.UP,House.SIDES.get(wall,0.))*Vector3.BACK
                pair[0].visible=not house.interior.has(wall) and (inward.dot(view)>-.079 or (d.at[1]<=2 and wall=="W"))
                if pair[0].has_meta("sill"):
                    pair[0].get_meta("sill").visible=house.interior.has(wall)

func pick(origin,ray,primary):
    var pos=Plane(Vector3.UP,0.).intersects_ray(origin,ray)
    if pos==null:
        return {}
    var closest=INF
    var result={}
    for name in sections:
        var section=sections[name]
        var h=section.house
        var hit=pos
        if h.land.has("profile"):
            hit=null
            var line=h.land.profile
            for j in range(h.h):
                var edge=h.origin.z-h.h*.5+j
                var normal=Vector3(0,1,line[j]-line[j+1]).normalized()
                var point=Plane(normal,Vector3(0,line[j],edge)).intersects_ray(origin,ray)
                if point!=null and point.z>=edge and point.z<edge+1 and (hit==null or point.y>hit.y):
                    hit=point
        for platform in h.platforms:
            var raised=Plane(Vector3.UP,float(platform.height)).intersects_ray(origin,ray)
            var ctr=h.at(platform.at,platform.size)
            if raised!=null and absf(raised.x-ctr.x)<=float(platform.size[0])*.5 and absf(raised.z-ctr.z)<=float(platform.size[1])*.5:
                hit=raised
        if hit==null:
            continue
        var at=[floori(hit.x-h.origin.x+h.w*.5),floori(hit.z-h.origin.z+h.h*.5)]
        if at[0]>=0 and at[0]<h.w and at[1]>=0 and at[1]<h.h and at not in section.info.get("void",[]):
            if origin.distance_to(hit)<closest:
                result={"at":at,"room":name}
                closest=origin.distance_to(hit)
    if not result:
        for link in links:
            for cell in link.cells:
                var delta=world(cell)-pos
                if absf(delta.x)<.5 and absf(delta.z)<.5:
                    return {"id":link.door,"at":[],"room":primary}
    return result
