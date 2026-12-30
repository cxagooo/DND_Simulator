extends Control
## Breadth-first schematic over witnessed exits. Shapes have no implied dimensions.
const T=preload("res://ui/theme.gd")
signal picked(id)
const W=186.
const H=67.
const DX=202.
const DY=113.
var spots={}
var chart={}
var origin=""
var selected_path=[]
var hovered=""

func layout(places,here):
    chart=places
    origin=here
    var levels=[]
    var isolated=[]
    var widest=1
    for id in places:
        var n=places[id].path.size()
        if n==0:
            isolated.append(id)
            continue
        while levels.size()<n:
            levels.append([])
        levels[n-1].append(id)
        widest=maxi(widest,levels[n-1].size())
    if isolated:
        levels.append(isolated)
        widest=maxi(widest,isolated.size())
    spots.clear()
    var width=maxf(1005.,widest*DX+15)
    custom_minimum_size=Vector2(width,maxf(462.,levels.size()*DY+15))
    for i in levels.size():
        var ids=levels[i]
        for j in ids.size():
            var x=width*.5+float(j-(ids.size()-1)*.5)*DX
            var y=54.+i*DY
            spots[ids[j]]=Rect2(x-W*.5,y-H*.5,W,H)
    queue_redraw()

func highlight(path):
    selected_path=path
    queue_redraw()

func _draw():
    var passed={}
    draw_rect(Rect2(Vector2.ZERO,size),Color("0e181bfd"))
    for a in spots:
        var from=spots[a].get_center()
        for link in chart[a].links:
            var b=link.place
            if b in passed or b not in spots:
                continue
            var to=spots[b].get_center()
            var active=a in selected_path and b in selected_path and absi(selected_path.find(a)-selected_path.find(b))==1
            var c=Color(T.TEAL if active else "69583d")
            var line=2.3 if active else 1.55
            var d=signf(to.y-from.y)
            var start=from+Vector2.DOWN*(H*.5*d if d else H*.5)
            var end=to-Vector2.DOWN*(H*.5*d if d else -H*.5)
            var mid=(start.y+end.y)*.5 if d else start.y+13.
            var points=PackedVector2Array([start,Vector2(start.x,mid),Vector2(end.x,mid),end])
            draw_polyline(points,c,line,true)
            draw_circle(Vector2((from.x+to.x)*.5,mid),3.6,c,true,-1,true)
        passed[a]=true
    for id in spots:
        var room=chart[id]
        var box=spots[id]
        var selected=id in selected_path
        var me=id==origin
        var edge=T.GOLD if me or id==hovered else (T.TEAL if selected else "6c5b46")
        var fill="342e27" if me else ("1b3637" if selected else "172328")
        draw_style_box(T.box(fill,edge,6,2 if id==hovered else 1),box)
        var x=box.position
        var prefix=room.floor+("    ·   所在地" if me else "")
        var total=room.team.size()
        draw_string(T.font(),x+Vector2(11,23),prefix,HORIZONTAL_ALIGNMENT_LEFT,W-24,13,Color(edge if selected or me else T.MUTED))
        draw_string(T.font(true),x+Vector2(11,52),room.name,HORIZONTAL_ALIGNMENT_LEFT,W-36,18,Color(T.WHITE))
        for j in total:
            draw_circle(box.end-Vector2(14+j*10,15),3.2,Color(T.TEAL),true,-1,true)

func _gui_input(event):
    if event is InputEventMouseMotion:
        hovered=""
        for id in spots:
            if spots[id].has_point(event.position):
                hovered=id
        mouse_default_cursor_shape=Control.CURSOR_POINTING_HAND if hovered else Control.CURSOR_ARROW
        tooltip_text=""
        if hovered:
            tooltip_text=chart[hovered].name
            if chart[hovered].team:
                tooltip_text+="    ·    "+"、".join(chart[hovered].team)
        queue_redraw()
    elif event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_LEFT and event.pressed:
        for id in spots:
            if spots[id].has_point(event.position):
                picked.emit(id)
                break
