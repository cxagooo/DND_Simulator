extends Control
const T=preload("res://ui/theme.gd")
var state={}
var grid_rect:Rect2
var pitch=32.
var occupied=[]
var panels=[]
var hovered={}
var hover_item=-1
signal picked(id)
signal square(hit)

func label_room(room,items,origin):
    var w=int(room.size[0])
    var h=int(room.size[1])
    var font_size=mini(15,floori(minf(pitch*.55,(w-.5)*pitch/(room.name.length()+1))))
    if font_size<8:
        return
    var length=(room.name.length()+1)*font_size
    var start=(w*pitch-length)*.5
    var rows=range(h)
    rows.sort_custom(func(a,b):return abs(2*a+1-h)<abs(2*b+1-h))
    for row in rows:
        var empty=true
        for item in items:
            if item.get("room",state.room.id)!=room.id:
                continue
            var dims=item.get("size",[1,1])
            if item.at[1]<=row and item.at[1]+dims[1]>row and item.at[0]*pitch<start+length and (item.at[0]+dims[0])*pitch>start:
                empty=false
                break
        if empty:
            var point=origin+Vector2(start,(row+.5)*pitch)
            draw_rect(Rect2(point-Vector2(0,font_size*.68),Vector2(length,font_size*1.36)),Color("132021d9"))
            draw_string(T.font(),point+Vector2(0,font_size*.39),room.name,HORIZONTAL_ALIGNMENT_CENTER,length,font_size,Color(T.GOLD if room.id==state.room.id else "b9cec6"))
            break

func _draw():
    if not state:
        return
    var plan=state.get("floorplan",{})
    var rooms=plan.get("rooms",[state.room])
    var lo=Vector2(1e5,1e5)
    var hi=-lo
    var origins={}
    for room in rooms:
        var o=room.get("origin",[0,0])
        var v=Vector2(o[0],o[1])
        origins[room.id]=v
        lo=lo.min(v)
        hi=hi.max(v+Vector2(room.size[0],room.size[1]))
    var extent=hi-lo
    pitch=minf((size.x-36.)/extent.x,(size.y-36.)/extent.y)
    var base=(size-extent*pitch)*.5-lo*pitch
    grid_rect=Rect2(base+lo*pitch,extent*pitch)
    panels=[]
    var items=state.here+plan.get("others",[])
    for room in rooms:
        var w=int(room.size[0])
        var h=int(room.size[1])
        var span=Vector2(w,h)*pitch
        var origin=base+origins[room.id]*pitch
        panels.append([Rect2(origin,span),room])
        draw_rect(Rect2(origin,span),Color("1b2829" if room.id==state.room.id else "192428"))
        var terrain=room.get("terrain",{})
        var road=terrain.get("land",{}).get("road",[])
        if road:
            draw_rect(Rect2(origin+Vector2(road[0]*pitch,0),Vector2((road[1]-road[0])*pitch,span.y)),Color("50402e"))
        if terrain.has("land"):
            for platform in terrain.get("platforms",[]):
                var p=Vector2(platform.at[0],platform.at[1])
                draw_rect(Rect2(origin+p*pitch,Vector2(platform.size[0],platform.size[1])*pitch),Color("785039"))
        for xy in room.get("void",[]):
            draw_rect(Rect2(origin+Vector2(xy[0],xy[1])*pitch,Vector2.ONE*pitch),Color(T.DARK))
        for i in w:
            draw_line(origin+Vector2(pitch*i,0),origin+Vector2(pitch*i,span.y),Color("554f3f"),1.)
            if rooms.size()==1:
                draw_string(T.font(),origin+Vector2(pitch*i,-5),str(i+1),HORIZONTAL_ALIGNMENT_CENTER,pitch,11,Color(T.MUTED))
        for j in h:
            draw_line(origin+Vector2(0,pitch*j),origin+Vector2(span.x,pitch*j),Color("554f3f"),1.)
            if rooms.size()==1:
                draw_string(T.font(),origin+Vector2(-19,pitch*(j+.5)+4),str(j+1),HORIZONTAL_ALIGNMENT_CENTER,16,11,Color(T.MUTED))
        draw_rect(Rect2(origin,span),Color(T.BRONZE if room.id==state.room.id else "725e48"),false,2.)
        if hovered and hovered.room==room.id:
            draw_rect(Rect2(origin+Vector2(hovered.at[0],hovered.at[1])*pitch,Vector2.ONE*pitch),Color("51918785"))
        if rooms.size()>1:
            label_room(room,items,origin)
    for link in plan.get("links",[]):
        var pts=PackedVector2Array()
        for cell in link.cells:
            pts.append(base+(Vector2(cell[0],cell[1])+Vector2.ONE*.5)*pitch)
        draw_polyline(pts,Color("53756a"),pitch*.66,true)
        draw_polyline(pts,Color(T.TEAL),2.,true)
    occupied=[]
    for i in items.size():
        var e=items[i]
        var origin=base+origins[e.get("room",state.room.id)]*pitch
        var dims=e.get("size",[1,1])
        var a=Vector2(e.at[0],e.at[1])
        var box=Rect2(origin+a*pitch,Vector2(dims[0],dims[1])*pitch).grow(-minf(3,pitch*.10))
        var color=Color("5a5042" if e.block else "34514f")
        var fill=true
        if e.kind=="door":
            color=Color("5f705e" if e.get("open",false) else "8b6940")
        if e.kind=="player":
            color=Color(T.COLORS[int(e.face)])
        elif e.kind=="foe":
            color=Color(T.RED)
        if e.has("parent"):
            box=box.grow(-pitch*.157)
            box.position+=Vector2(pitch*.176,pitch*.176)
        if i==hover_item:
            color=color.lightened(.24)
        var pawn=e.kind in ["player","foe","npc"]
        if pawn:
            draw_circle(box.get_center(),box.size.x*.398,color,true,-1.,true)
            if state.me.id==e.id:
                draw_circle(box.get_center(),box.size.x*.462,Color(T.GOLD),false,1.8,true)
        else:
            draw_rect(box,color)
            draw_rect(box,Color(T.GOLD if i==hover_item else "877859"),false,1.3)
        var font_size=mini(17,maxi(10,int(pitch*.34)))
        var label=e.name.left(1) if pawn else str(i+1)
        if pitch<15 and not pawn:
            label=""
        draw_string(T.font(),Vector2(box.position.x,box.get_center().y+font_size*.384),label,HORIZONTAL_ALIGNMENT_CENTER,box.size.x,font_size,Color(T.INK if pawn and e.kind!="npc" else T.LIGHT))
        occupied.append([box,e])

func _gui_input(ev):
    if ev is InputEventMouseMotion or (ev is InputEventMouseButton and ev.pressed):
        hover_item=-1
        for i in occupied.size():
            if occupied[i][0].has_point(ev.position):
                hover_item=i
        hovered={}
        tooltip_text=occupied[hover_item][1].name if hover_item>=0 else ""
        if hover_item<0:
            for pair in panels:
                if not pair[0].has_point(ev.position):
                    continue
                var cell=((ev.position-pair[0].position)/pitch).floor()
                var at=[int(cell.x),int(cell.y)]
                if at not in pair[1].get("void",[]):
                    hovered={"id":"","room":pair[1].id,"at":at}
                    tooltip_text="%s · 第 %d 列第 %d 行"%[pair[1].name,at[0]+1,at[1]+1]
                    break
        mouse_default_cursor_shape=Control.CURSOR_POINTING_HAND if hover_item>=0 or hovered else Control.CURSOR_ARROW
        if ev is InputEventMouseButton and ev.button_index==MOUSE_BUTTON_LEFT:
            if hover_item>=0:
                picked.emit(occupied[hover_item][1].id)
            elif hovered:
                square.emit(hovered)
        queue_redraw()
