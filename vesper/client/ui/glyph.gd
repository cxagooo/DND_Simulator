extends Control
## Simple vector icons in a 24 × 24 coordinate system; no installed icon font.
const T=preload("res://ui/theme.gd")
const K=preload("res://world/kit.gd")
var icon="star"
var ink=Color(T.GOLD)
var thickness=1.56
var field=-1
var portrait_art=""
var angle=0.
var highlighted=false

static func add(p:Node,k:String,x,y,sz,col=T.GOLD,stroke=1.5):
    var g=load("res://ui/glyph.gd").new()
    g.icon=k
    g.mouse_filter=Control.MOUSE_FILTER_IGNORE
    g.ink=K.colour(col)
    g.thickness=stroke
    return T.put(g,p,x,y,sz,sz)

static func portrait(p:Node,index,x,y,sz,active=true,art=""):
    var g=add(p,"portrait",x,y,sz)
    g.field=int(index)
    if art in ["elaine","meo","giff"]:
        g.portrait_art=art
        g.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
    g.highlighted=active
    return g

static func tool(parent,k,x,y,sz,act,tip="",kind="ghost",color=T.GOLD,scale_factor=.52):
    var b=T.button(parent,"",x,y,sz,sz,act,kind,14,tip)
    var span=sz*scale_factor
    add(b,k,(sz-span)*.5,(sz-span)*.5,span,color)
    return b

func series(pts)->PackedVector2Array:
    var points=PackedVector2Array()
    for i in range(0,pts.size(),2):
        points.append(Vector2(pts[i],pts[i+1]))
    return points

func line(pts,t=0.,col=null):
    draw_polyline(series(pts),ink if col==null else col,thickness if t==0 else t,true)

func poly(pts,col=null):
    draw_colored_polygon(series(pts),ink if col==null else col)

func circ(x=12.,y=12.,r=10.,t=0.,a=0.,z=TAU,col=null):
    draw_arc(Vector2(x,y),r,a,z,48,ink if col==null else col,thickness if not t else t,true)

func dot(x,y,r,col=null):
    draw_circle(Vector2(x,y),r,ink if col==null else col,true,-1.,true)

func _draw():
    var scale_factor=size.x/24.
    draw_set_transform(Vector2.ZERO,0.,Vector2.ONE*scale_factor)
    match icon:
        "charm":
            line([12,21,3,13,2,8,4,5,8,4,12,7,16,4,20,5,22,8,21,13,12,21])
            line([12,9,13,12,16,13,13,14,12,17,11,14,8,13,11,12,12,9])
        "blink":
            circ(12,12,10,0,2.17,4.11)
            circ(12,12,10,0,-.97,.97)
            line([7,9,11,12,7,15])
            line([13,8,18,12,13,16])
        "frost":
            for i in 6:
                var a=Vector2.from_angle(i*PI/3-PI/2)
                var o=Vector2(12,12)
                draw_line(o,o+a*10,ink,thickness,true)
                for dir in [-1,1]:
                    draw_line(o+a*5,o+a*8+a.orthogonal()*3*dir,ink,thickness,true)
        "search":
            circ(10,10,7)
            line([15,15,22,22])
            line([7,10,13,10])
            line([10,7,10,13])
        "fist":
            line([4,13,4,7,8,7,8,4,12,4,12,3,16,3,16,6,20,6,20,16,16,21,8,21,4,17,4,11,13,11,13,14,9,14])
            for x in [8,12,16]:
                line([x,11,x,6])
        "smite":
            line([3,21,19,5])
            line([10,18,6,14])
            line([11,16,21,7,21,3,17,3,8,13])
            line([4,2,4,9])
            line([1,6,7,6])
            line([18,15,18,22])
            line([14,19,22,19])
        "spear":
            line([2,22,15,9,13,7,22,2,17,11,15,9])
            line([7,14,10,17])
        "key":
            circ(16,8,6)
            dot(18,6,1.3)
            line([14,14,6,22,2,22,2,17,5,16,6,13,9,12,10,10])
        "paw":
            line([6,17,9,12,12,11,15,12,18,17,18,20,15,21,12,20,9,21,6,20,6,17])
            for pos in [[5,9],[11,5],[18,8]]:
                circ(pos[0],pos[1],2.3)
        "pistol":
            line([2,6,21,6,21,10,11,10,8,19,3,19,6,11,2,10,2,6])
            line([10,14,14,14,15,10])
            line([5,6,4,3])
            line([17,6,17,4])
        "mic":
            circ(12,5,3,0,PI,TAU)
            line([9,5,9,11])
            line([15,5,15,11])
            circ(12,11,3,0,0,PI)
            circ(12,11,7,0,0,PI)
            line([12,18,12,22])
            line([8,22,16,22])
        "cloud":
            line([5,14,3,13,2,10,4,7,7,7,8,4,11,3,15,4,17,8,20,8,22,10,22,13,20,14])
            line([7,13,17,13])
            line([3,17,20,17])
            line([8,21,16,21])
        "portrait":
            dot(12,12,11.92,Color("14181b"))
            circ(12,12,11.66,.44,0,TAU,Color(T.GOLD if highlighted else T.BRONZE))
            var points=PackedVector2Array()
            var uv=PackedVector2Array()
            var off=Vector2(.25+(field%2)*.5,.25+(field/2)*.5)
            var radius=.241
            if portrait_art:
                off=Vector2(.47,.41) if portrait_art=="elaine" else Vector2(.5,.5)
                radius=.405 if portrait_art=="elaine" else .499
            for i in range(56):
                var v=Vector2.from_angle(TAU*i/56.)
                points.append(Vector2(12,12)+v*10.73)
                uv.append(off+v*radius)
            draw_colored_polygon(points,Color.WHITE,uv,K.texture(portrait_art if portrait_art else "faces"))
            circ(12,12,10.83,.23,0,TAU,Color(T.BRONZE))
        "rose":
            var fade=Color(ink,ink.a*.58)
            circ(12,12,10.06,.23)
            circ(12,12,8.72,.16)
            for i in range(32):
                var v=Vector2.from_angle(TAU*i/32.)
                draw_line(Vector2(12,12)+v*8.8,Vector2(12,12)+v*(9.7 if i%4==0 else 9.28),ink,.186,true)
            draw_set_transform(size*.5,angle,Vector2.ONE*scale_factor)
            for i in range(8):
                var d=Vector2.from_angle(PI*i/4.)
                var n=d.orthogonal()
                var r=6.85 if i%2 else 9.82
                var tint=Color(T.RED) if i==6 and highlighted else ink
                draw_colored_polygon(PackedVector2Array([d*r,d*1.58+n*1.58,Vector2.ZERO]),Color(tint,tint.a*.79))
                draw_colored_polygon(PackedVector2Array([d*r,d*1.58-n*1.58,Vector2.ZERO]),Color(tint,tint.a*.29))
                draw_polyline(PackedVector2Array([d*1.58-n*1.58,d*r,d*1.58+n*1.58]),tint,.16,true)
            circ(0,0,1.23,.29,0,TAU,fade)
            dot(0,0,.562,ink)
        "crest":
            circ(12,12,10.8,.63,.55,2.59)
            circ(12,12,10.8,.63,3.69,5.733)
            line([12,1,22,12,12,23,2,12,12,1],.81)
            for i in range(4):
                draw_set_transform(size*.5,PI*.5*i+PI/4,Vector2.ONE*scale_factor)
                poly([0,0,.54,-7.5,2.42,-7.5,1.83,-3.08,.441,-3.08,.441,0])
            dot(0,0,.923)
        "star":
            poly([12,1,14.1,9.8,22,12,14.1,14.2,12,23,9.9,14.2,2,12,9.9,9.8])
            for s in [-1,1]:
                for t in [-1,1]:
                    dot(12+6*s,12+6*t,.89)
        "armor":
            line([4,4,8,2,12,6,16,2,20,4,22,10,18,11,17,20,12,22,7,20,6,11,2,10,4,4])
            line([6,11,6,7])
            line([18,11,18,7])
            line([7,15,12,17,17,15])
            line([8,8,12,11,16,8])
        "helm":
            circ(12,10,8,0,PI,TAU)
            line([4,10,6,21,10,19,10,13,5,10,12,12,19,10,14,13,14,19,18,21,20,10])
            line([12,2,12,9])
        "ring":
            circ(12,15,7)
            line([7,5,9,2,15,2,17,5,12,10,7,5,17,5])
        "neck":
            line([3,3,6,11,12,14,18,11,21,3])
            line([12,14,16,18,12,22,8,18,12,14])
        "cloak":
            line([8,8,9,3,12,2,15,3,16,8,21,21,12,19,3,21,8,8,12,12,16,8])
            line([9,20,12,12,15,20])
        "belt":
            line([2,7,22,7,22,17,2,17,2,7])
            line([9,6,15,6,15,18,9,18,9,6])
            line([12,12,16,12])
        "hammer":
            line([5,19,14,9,16,11,7,21,5,21,5,19])
            line([11,8,16,3,22,9,17,14,11,8])
        "sword":
            line([7,15,17,3,22,2,21,7,9,17])
            line([19,5,8,16],1.)
            line([3,11,13,21,14,19])
            line([7,17,3,21],2.39)
            dot(3,21,1.78)
        "bolt":
            line([14,1,4,14,11,14,9,23,20,9,13,9,14,1])
            poly([13,4,6,13,12,13,10,20,18,10,12,10])
        "flame":
            line([12,2,13,6,11,10,8,12,7,9,4,13,4,17,7,21,11,22,15,22,19,19,20,14,19,11,17,8,16,11,15,6,12,2])
            poly([12,12,9,17,10,20,12,22,15,20,16,18,14,17])
        "heart":
            line([12,21,3,12,2,8,4,5,7,4,10,5,12,7,14,5,17,4,20,5,22,8,21,12,12,21])
            line([9,12,15,12],2.)
            line([12,9,12,15],2.)
        "bag":
            line([4,10,5,6,8,4,16,4,19,6,20,10,20,20,18,22,6,22,4,20,4,10])
            line([9,4,10,1.5,14,1.5,15,4])
            line([4,9,8,12,16,12,20,9])
            line([7,21,7,16,17,16,17,21])
            dot(12,12,1.75)
            line([4,13,1.8,14,1.8,19,4,19])
            line([20,13,22.2,14,22.2,19,20,19])
        "boot":
            line([6,2,17,4,14,13,21,17,22,20,19,21,12,21,9,19,9,21,3,21,3,16,6,9,6,2])
            line([6,6,16,8,13,10,10,9])
            line([4,17,9,17,13,19,21,19])
        "camp":
            line([4,20,15,3])
            line([9,3,20,20])
            line([2,20,22,20])
            line([9,20,12,14,15,20])
            line([4,4,4,10])
            line([1,7,7,7])
            dot(20,6,1.)
        "sun":
            circ(12,12,5)
            for i in range(8):
                var v=Vector2.from_angle(i*PI*.25)
                draw_line(Vector2(12,12)+v*7,Vector2(12,12)+v*10.8,ink,thickness,true)
        "moon":
            circ(12,12,9.47,1.7,-.079,4.73)
            circ(19,5,8.,1.6,1.244,3.458)
            dot(17,6,1.314)
        "dice":
            line([12,1.4,21.4,6.8,21.4,17.3,12,22.6,2.6,17.3,2.6,6.8,12,1.4])
            line([12,4.6,5.9,16.4,18.1,16.4,12,4.6],1.31)
            line([2.6,6.8,12,4.6,21.4,6.8,18.1,16.4,12,22.6,5.9,16.4,2.6,6.8],1.)
            line([2.6,17.3,5.9,16.4],1.)
            line([21.4,17.3,18.1,16.4],1.)
            line([12,1.4,12,4.6],1.)
        "grid":
            line([3,3,21,3,21,21,3,21,3,3])
            for j in [9,15]:
                line([3,j,21,j])
                line([j,3,j,21])
        "map":
            line([2,5,8,2,16,5,22,2,22,19,16,22,8,19,2,22,2,5])
            line([8,2,8,19])
            line([16,5,16,22])
        "eye":
            line([1,12,5,7,9,5,15,5,19,7,23,12,19,17,15,19,9,19,5,17,1,12])
            circ(12,12,3.99)
            dot(12,12,1.5)
        "book":
            line([12,6,8,4,2,4,2,19,8,19,12,21,16,19,22,19,22,4,16,4,12,6,12,21])
            for y in [8,11,14]:
                line([5,y,9,y+1],1.124)
                line([15,y+1,19,y],1.124)
        "chat":
            line([5,3,19,3,22,6,22,15,19,18,10,18,5,22,5,18,2,15,2,6,5,3])
            for j in [7,12,17]:
                dot(j,11,1.16)
        "send":
            line([2,9,22,2,15,22,11,13,2,9])
            line([11,13,22,2])
        "pin":
            circ(12,9,7.,1.72,2.516,6.909)
            line([6.3,13,12,22,17.7,13])
            circ(12,9,2.21)
        "door":
            line([4,22,4,3,18,3,18,22])
            line([4,22,13,19,13,1.5,4,3])
            line([2,22,22,22])
            dot(10,12,1.)
        "shield":
            line([12,2,21,5,20,14,17,18,12,22,7,18,4,14,3,5,12,2])
            line([12,5,12,18])
        "hand":
            line([4,13,4,7,6,6,8,8,8,4,10,3,12,5,12,2,14,2,16,5,16,4,19,5,20,15,16,21,9,21,3,16,2,13,4,13,8,15])
        "water":
            line([12,2,19,13,19,17,15,21,9,21,5,17,5,13,12,2])
            line([8,15,10,18,13,18])
        "party":
            circ(10,7,4.)
            circ(10,22,7.,1.75,PI,TAU)
            circ(16,8,3.,1.5,4.712,7.854)
            circ(15,21,6.,1.5,4.99,6.283)
        "bow":
            circ(4,20,17.,1.9,-PI*.5,0.)
            line([4,3,21,20],1.2)
            line([3,21,20,4,16,5,19,8,20,4])
        "next":
            line([5,4,15,12,5,20,5,4])
            line([19,4,19,20],2.)
        "arrow":
            line([3,12,21,12,14,5])
            line([21,12,14,19])
        "close":
            line([5,5,19,19])
            line([19,5,5,19])
        "home":
            circ(12,12,7.5)
            for s in [-1,1]:
                line([12,12+s*4,12,12+s*11])
                line([12+s*4,12,12+s*11,12])
        "time":
            circ(12,12,9.64)
            line([12,5,12,12,17,15])
        "left","right":
            var v=1 if icon=="right" else -1
            line([12-4*v,4,12+4*v,12,12-4*v,20],2.)
        "more":
            for x in [4,12,20]:
                poly([x-2.7,12,x,9.3,x+2.7,12,x,14.7])
        "down":
            line([5,8,12,15,19,8])
        "up":
            line([5,16,12,9,19,16])
        "help":
            circ(12,12,10.)
            circ(12,9,3.4,1.65,-PI,1.6)
            line([12,12,12,14])
            dot(12,17.5,1.)
        "plus":
            line([5,12,19,12])
            line([12,5,12,19])
