extends RefCounted
## Floor, joinery and removable wall sections. Room descriptions provide all geometry.
const K=preload("res://world/kit.gd")
const SIDES={"N":0.0,"E":-PI/2,"S":PI,"W":PI/2}
const PLANKS=["835039","884c32","71412c","996246","754635","935b40","805137","774533"]
const SLATE=["56616b","484d54","465560","3d444d","515e66","616366","49535c"]
var rng=RandomNumberGenerator.new()
var w:int
var h:int
var style:String
var walls={}
var platforms=[]
var land={}
var water=false
var grid:Node3D
var outside:bool
var stone:bool
var origin:=Vector3.ZERO
var interior={}

func at(cell,size=[1,1])->Vector3:
    return origin+Vector3(float(cell[0])+(float(size[0])-w)*.5,elevation(cell),float(cell[1])+(float(size[1])-h)*.5)

func elevation(cell):
    var y=.019 if water else .0
    if land.has("profile"):
        var z=int(cell[1])
        y=(land.profile[z]+land.profile[z+1])*.5
    for zone in platforms:
        if cell[0]>=zone.at[0] and cell[0]<zone.at[0]+zone.size[0] and cell[1]>=zone.at[1] and cell[1]<zone.at[1]+zone.size[1]:
            y=maxf(y,zone.height)
    return y

func place(e)->Vector3:
    var pos=at(e.at,e.get("size",[1,1]))
    if e.has("wall"):
        var depth=.34
        match str(e.model):
            "door","arch","window","portrait","shield","mirror","banner","lantern","cobweb": depth=.42
            "cabinet","desk": depth=.15
            "fireplace": depth=.19
            "stairs": depth=.04
            "bed","house": depth=0
        if e.model=="mirror":
            depth=.377
        pos-=Basis(Vector3.UP,SIDES[e.wall])*Vector3(0.,0.,depth)
    if e.has("offset"):
        pos+=Basis(Vector3.UP,direction(e))*K.vec(e.offset)
    return pos

func direction(e)->float:
    return float(SIDES.get(e.get("wall",""),0.))+deg_to_rad(float(e.get("yaw",0.)))

func choose(palette):
    return palette[rng.randi_range(0,palette.size()-1)]

func landscape(base,marks):
    var road=land.get("road",[0,0])
    var line=land.get("profile",[])
    for j in range(h):
        var z=j-(h-1)*.5
        var lo=0. if not line else float(line[j])
        var hi=0. if not line else float(line[j+1])
        var y=(lo+hi)*.5
        var rx=atan(lo-hi)
        var length=Vector2(1,lo-hi).length()
        var lower=minf(lo,hi)
        if lower>0:
            base.box(0,lower*.5-.06,z,w,lower+.06,1,"97603d")
        for i in range(w):
            var colors=land.get("road_colors",land.colors) if i>=road[0] and i<road[1] else land.colors
            var color=colors[(i*17+j*37+((i+j*13)*(i+5)%23))%colors.size()]
            base.box(i-(w-1)*.5,y-.049*length,z,1.001,.1,length+.002,color,"plain",0.,rx)
        for i in range(w+1):
            marks.box(i-w*.5,y+.024,z,.012,.006,length,"62482f99","film",0.,rx)
        marks.box(0,lo+.024,z-.5,w,.006,.012,"62482f99","film")
        if j==h-1:
            marks.box(0,hi+.024,z+.5,w,.006,.012,"62482f99","film")

func build(root:Node3D,room:Dictionary,entities:Array):
    w=int(room.size[0])
    h=int(room.size[1])
    rng.seed=hash(room.id)
    style=room.get("theme","manor")
    outside=style=="street"
    stone=style in ["stone","crypt","terrace","street"]
    platforms=room.get("terrain",{}).get("platforms",[])
    land=room.get("terrain",{}).get("land",{})
    water=room.get("terrain",{}).get("water",false)
    var base=K.new(root)
    base.box(0,-.30,0,w+.18,.37,h+.18,"201c20","wood")
    base.box(0,-.19,0,w+.24,.065,h+.24,"956939","metal")
    base.box(0,-.098,0,w+.18,.13,h+.18,"34262a","wood")
    base.box(0,-.433,0,w+.23,.066,h+.23,"553828","wood")
    grid=K.pivot(root)
    var marks=K.new(grid)
    if land:
        landscape(base,marks)
    elif stone:
        paving(base)
    else:
        parquet(base)
    for cx in [-1,1]:
        for cz in [-1,1]:
            var x=cx*(w*.5-.045)
            var z=cz*(h*.5-.045)
            base.box(x,-.258,z,.38,.39,.38,"85613d","metal")
            base.cyl(x,-.053,z,.15,.17,.098,"b38952","metal",8)
            base.cyl(x,-.537,z,.16,.11,.14,"6c4733","wood",8)
    if water:
        base.quad(0,.031,0,w-.058,h-.058,"water",-PI/2)
    for zone in platforms:
        var pos=at(zone.at,zone.size)
        var y=zone.height
        var u=zone.size[0]
        var v=zone.size[1]
        var tint=zone.get("color","625958")
        if zone.get("shape")=="octagon":
            for i in range(3):
                var r=minf(u,v)*.46-.121*i
                base.cyl(pos.x,y*(i+.5)/3,pos.z,r,r,y/3,tint if i%2==0 else "957854","plain",8)
            base.circle(pos.x,y+.016,pos.z,minf(u,v)*.34,.018,"ac8053","metal",true,8)
        else:
            base.box(pos.x,y*.425,pos.z,u,y*.85,v,tint)
            for i in range(int(u)):
                for j in range(int(v)):
                    base.box(pos.x+i-(u-1)*.5,y*.922,pos.z+j-(v-1)*.5,.983,y*.156,.983,tint)
    base.flush()
    if not land:
        for i in range(w+1):
            marks.box(i-w*.5,.042,0,.009,.004,h,"efdbb87d","film")
        for i in range(h+1):
            marks.box(0,.042,i-h*.5,w,.004,.009,"efdbb87d","film")
    for p in platforms:
        var loc=at(p.at,p.size)
        for i in range(int(p.size[0])+1):
            marks.box(loc.x+i-p.size[0]*.5,p.height+.022,loc.z,.009,.004,p.size[1],"efdbb87d","film")
        for j in range(int(p.size[1])+1):
            marks.box(loc.x,p.height+.022,loc.z+j-p.size[1]*.5,p.size[0],.004,.009,"efdbb87d","film")
    marks.flush()
    grid.visible=false
    if outside or land:
        return
    for dir in SIDES:
        var width=w if dir in ["N","S"] else h
        var depth=h if dir in ["N","S"] else w
        var doorways=[]
        for entity in entities:
            if entity.get("wall","")==dir and entity.get("kind","")=="door":
                doorways.append(int(entity.at[0]) if dir in ["N","S"] else int(entity.at[1]))
        var yaw=SIDES[dir]
        var origin=Basis(Vector3.UP,yaw)*Vector3(0.,0.,-depth*.5-.05)
        var side=K.pivot(root,origin,yaw)
        var surf=K.new(side)
        var trim=K.new(K.pivot(root,origin,yaw))
        var edges=room.get("corners",{}).get(dir,[0,0])
        var span=width-edges[0]-edges[1]
        var mid=(edges[0]-edges[1])*(-.5 if dir in ["S","W"] else .5)
        walls[dir]=side
        trim.box(0,.027,0,width+.18,.09,.17,"42291d" if not stone else "444147","wood")
        trim.box(0,.077,0,width+.18,.018,.096,"ad8951" if not stone else "756f64","metal")
        for j in range(width):
            var i=width-1-j if dir in ["S","W"] else j
            var u=j-width*.5+.5
            if i in doorways:
                trim.box(u,.086,.02,.93,.02,.21,"856641","metal")
                continue
            if i<edges[0] or i>=width-edges[1]:
                trim.box(u,.16,0,1,.3,.145,"482b22","wood")
                trim.box(u,.32,0,1,.031,.16,"bc965a","metal")
                continue
            if style=="terrace":
                railing(surf,u)
            elif stone:
                masonry(surf,u)
            elif style=="attic":
                rafters(surf,u,j)
            else:
                panel(surf,u,j)
        if style!="terrace":
            var t="746352" if stone else "492c24"
            surf.box(mid,2.45,0,span+.20,.123,.22,t,"wood")
            surf.box(mid,2.37,.078,span+.20,.039,.109,"b38755","metal")
            surf.box(mid,2.518,.01,span+.25,.035,.27,"775036" if not stone else "4b4946","wood")
            for s in [-1,1]:
                surf.box(mid+s*span*.5,1.22,.026,.144,2.43,.18,t,"wood")
                surf.box(mid+s*span*.5,2.31,.066,.23,.184,.22,t,"wood")
                surf.box(mid+s*span*.5,.15,.047,.23,.25,.25,t,"wood")
        surf.flush()
        trim.flush()

func cut(view:Vector3):
    for dir in walls:
        var inward=Basis(Vector3.UP,SIDES[dir])*Vector3(0,0,1)
        walls[dir].visible=inward.dot(view)>-.032
        walls[dir].scale.y=.16 if interior.has(dir) else 1.

func parquet(b):
    # Staggered boards, brass double inlay, dowels and corner marquetry.
    var rows=h*4
    var oil=.82 if style in ["dust","attic"] else 1.
    for i in rows:
        var z=-h*.5+(i+.5)*.25
        var x=-w*.5
        var start=true
        while x<w*.5-.005:
            var length=minf(w*.5-x, .61+float(i%3)*.601 if start else rng.randf_range(1.59,2.72))
            start=false
            var c=Color(choose(PLANKS))*Color(oil,oil,oil,1)
            b.box(x+length*.5,-.027,z,length-.008,.054,.244,c,"wood")
            if length>.35:
                for s in [-1,1]:
                    b.cyl(x+.043,.001,z+s*.061,.009,.01,.003,"442d25","metal",6)
            x+=length
    for s in [-1,1]:
        for delta in [.139,.205]:
            b.box(s*(w*.5-delta),.003,0,.013,.003,h-.28,"be9762","metal")
            b.box(0,.003,s*(h*.5-delta),w-.28,.003,.013,"be9762","metal")
        for t in [-1,1]:
            b.box(s*(w*.5-.21),.005,t*(h*.5-.21),.142,.004,.142,K.BRASS,"metal",PI/4)
        b.shadow(0,s*(h*.5-.075),w*1.75,.75)
        b.shadow(s*(w*.5-.075),0,.75,h*1.75)
    if style in ["attic","dust"]:
        for i in w*h:
            var x=rng.randf_range(-w*.47,w*.47)
            var z=rng.randf_range(-h*.47,h*.47)
            for j in range(4):
                b.box(x+rng.randf_range(-.21,.21),.003,z+rng.randf_range(-.24,.24),rng.randf_range(.012,.051),.004,.009,"b19d76","plain",rng.randf_range(0.,PI))

func paving(b):
    var unit=.25 if outside else .5
    var rows=int(h/unit)
    var length=unit*1.65
    for i in rows:
        var x=-w*.5
        var z=-h*.5+unit*(i+.5)
        while x<w*.5-.003:
            var size=minf(w*.5-x,rng.randf_range(length*.73,length*1.27))
            var col=Color(choose(SLATE))
            if outside:
                col=col.lerp(Color("242839"),.15+absf(x)*.042)
            if style=="crypt":
                col=col.lerp(Color("544b41"),.3)
            b.box(x+size*.5,-.057+rng.randf_range(-.009,.002),z,maxf(size-.016,.002),.112,unit-.015,col,"plain")
            x+=size
    if outside:
        for s in [-1,1]:
            for j in h*2:
                b.box(2.57*s,.001,j*.5-h*.5+.25,.21,.048,.49,choose(SLATE),"plain")
        for i in 180:
            var x=rng.randf_range(-2.4,2.46)
            var z=rng.randf_range(-5.8,5.9)
            if absf(x)>1.54 or i%6==0:
                b.ball(x,.008,z,.035,.008,.062,choose(["8e562d","976a35","b67734","623622"]),"plain",0.,rng.randf_range(-PI,PI))
        for j in range(7):
            b.ball(rng.randf_range(-2.4,2.46),.003,rng.randf_range(-5.7,5.8),.38,.007,.18,"7daab341","glass")

func panel(b,x,i):
    var wall="44534e" if style=="dust" else "3f5450"
    var inset="52625a" if style=="dust" else "4b645d"
    var dark="432c25"
    var accent="70452e"
    b.box(x,1.26,-.035,1.001,2.45,.15,wall)
    b.box(x,1.57,.045,.91,1.415,.024,inset)
    for s in [-1,1]:
        b.box(x+s*.451,1.57,.063,.013,1.37,.012,"9d8252","metal")
        b.box(x,1.57+s*.689,.063,.92,.014,.012,"9d8252","metal")
    # Damask diamonds are low contrast at table distance.
    for j in range(2):
        for k in range(3):
            var px=x-.218+j*.436
            var y=1.128+k*.438
            b.box(px,y,.06,.263,.263,.006,wall,"plain",0,0,PI/4)
            b.box(px,y,.065,.236,.236,.006,inset,"plain",0,0,PI/4)
            b.ball(px,y,.068,.018,.067,.005,"897856")
            for s in [-1,1]:
                b.ball(px+s*.034,y-.013,.069,.014,.043,.005,"897856","plain",-.72*s)
    b.box(x,.406,.044,1.,.806,.114,dark,"wood")
    for n in [-1,1]:
        var px=x+n*.232
        b.box(px,.423,.107,.426,.552,.032,accent,"wood")
        b.box(px,.423,.127,.378,.498,.022,dark,"wood")
        b.box(px,.423,.138,.31,.432,.02,"5a382a","wood")
    for y in [.124,.732,.791,2.296]:
        b.box(x,y,.113,1.014,.04,.106,accent,"wood")
    b.box(x,.78,.152,1.01,.018,.06,"c39656","metal")
    b.box(x-.5,1.24,.091,.06 if i%3 else .127,2.41,.113,dark,"wood")
    b.box(x-.5,1.47,.152,.016,1.68,.01,"98633a","metal")

func masonry(b,x):
    for i in range(7):
        var split=.31 if i%2 else .69
        for part in [0,1]:
            var u=split if part==0 else 1.-split
            var left=x-.5 if part==0 else x-.5+split
            b.box(left+u*.5,.188+i*.346,0,u-.012,.334,rng.randf_range(.155,.208),choose(SLATE))
    if int(x*2)%4==0:
        b.box(x-.5,1.21,.106,.213,2.46,.19,"484b4d")

func rafters(b,x,i):
    for n in range(9):
        b.box(x,.14+n*.27,0,.994,.264,.145,choose(PLANKS),"wood")
    b.box(x-.49,1.22,.09,.108,2.46,.124,K.WOOD,"wood")
    b.beam([x-.46,.05,.118],[x+.46,2.36,.118],.097,.076,K.WOOD)

func railing(b,x):
    b.box(x,.91,0,1,.111,.21,"87817a")
    for i in [-1,0,1]:
        b.cyl(x+i*.31,.43,0,.051,.061,.86,"938b7c")
        b.ball(x+i*.31,.38,0,.09,.23,.09,"78736e")
