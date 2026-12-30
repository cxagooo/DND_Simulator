extends RefCounted
const K=preload("res://world/kit.gd")
const J=preload("res://world/joinery.gd")
const D="352a2a"
const BEAM="3f312c"
const TILE="383944"
const SLATE="484957"

static func cottage(b,e):
    var manor=e.get("skin")=="high"
    var inn=e.get("skin")=="inn"
    var plaster="815448" if manor else ("8a7960" if inn else "70665a")
    var w=3.87 if manor else 3.696
    var h=4.72 if manor else (3.53 if inn else 3.163)
    var peak=1.724 if manor else 1.388
    var floors=3 if manor else 2
    b.shadow(0,0,w*1.68,5.)
    b.box(0,h*.5,0,w,h,2.81,plaster,"wood")
    b.box(0,.267,0,w+.057,.54,2.852,"515059")
    for x in [-1,1]:
        var v=x*w*.5
        b.box(v,h*.5,1.389,.135,h+.094,.133,BEAM,"wood")
        b.box(v,h*.5,-1.398,.151,h,.145,BEAM,"wood")
        for i in range(4):
            var z=i*.694-1.044
            b.box(v,h*.5,z,.083,h,.098,BEAM,"wood")
        for level in range(1,floors+1):
            b.box(v,level*h/floors,0,.143,.14,2.884,BEAM,"wood")
            if level<floors:
                b.beam([v,(level-1)*h/floors,-.979],[v,level*h/floors,-.392],.08,.098,BEAM)
    for i in range(floors):
        var y=i*h/floors
        b.box(0,y+.098,1.432,w+.061,.126,.162,D,"wood")
        for sx in [-1,1]:
            b.box(.66*sx,y+.81,1.452,.087,1.599,.128,BEAM,"wood")
            b.beam([.69*sx,y+.17,1.431],[1.832*sx,y+h/floors-.105,1.431],.081,.073,BEAM)
        for j in range(-1,2):
            var x=j*1.267
            if i==0 and j==0:
                entry(b,manor)
                continue
            var u=y+.819
            var lit=inn and i==1 and j==1
            b.box(x,u,1.491,.78,1.043,.176,BEAM,"wood")
            b.box(x,u,1.589,.652,.906,.033,"dea263" if lit else "202733","glow")
            for n in range(2):
                b.box(x,u+.259-.425*n,1.632,.715,.046,.043,BEAM,"wood")
            b.box(x,u,1.615,.056,.945,.042,D,"wood")
            b.box(x,u-.532,1.55,.911,.082,.242,BEAM,"wood")
            if not manor and not lit:
                for n in range(3):
                    b.box(x,u-.32+n*.267,1.681,.839,.135,.042,"6b4e3a","wood",0,0,-.167+.11*n)
            elif manor:
                for side in [-1,1]:
                    b.box(x+side*.4,u,1.588,.135,.958,.072,"3e332f","wood")
                    b.box(x+side*.4,u+.245,1.636,.161,.037,.041,K.IRON,"metal")
        if i==2:
            b.box(0,y+.065,1.802,1.879,.144,.854,"71665b")
            for j in range(11):
                b.cyl((j-5)*.169,y+.397,2.189,.025,.033,.553,K.IRON,"metal",6)
            b.box(0,y+.683,2.183,1.913,.073,.083,D,"wood")
    b.box(0,h,0,w+.206,.179,3.153,D,"wood")
    for n in range(14):
        var t=n/14.
        b.box(0,h+peak*t,0,w*(1.-t),peak/12.,2.787,plaster,"wood")
    for s in [-1,1]:
        var slope=atan2(peak+.147,w*.5+.19)
        var run=Vector2(w*.5+.19,peak+.147).length()
        for i in range(12):
            var t=i/11.
            var x=s*(w*.5+.19)*(1.-t)
            var y=h+t*(peak+.147)-.038
            var color="3d3e4a" if i%2 else "424450"
            b.box(x,y,0,run*.122,.107,3.442,color,"wood",0.,0.,-s*slope)
            for j in range(10):
                var z=(j-4.5)*.333
                b.box(x+s*.051,y+.046,z,run*.098,.033,.324,color,"plain",0.,0.,-s*slope)
        b.rod([0,h+peak+.203,-1.758],[0,h+peak+.203,1.748],.072,BEAM,"wood")
        b.beam([0,h+peak+.082,1.71],[s*(w*.5+.209),h-.06,1.71],.163,.148,BEAM)
        b.beam([0,h+peak,1.446],[s*.63,h+.112,1.446],.109,.137,BEAM)
    b.box(0,h+peak+.119,0,.206,.158,3.559,D,"wood")
    b.box(0,h+peak*.413,1.458,.129,peak*.968,.148,BEAM,"wood")
    b.box(-w*.294,h+peak*.51,-.583,.5,peak*1.261,.494,"765745","wood")
    b.box(-w*.294,h+peak*1.121,-.583,.604,.107,.604,"594537","wood")
    if manor:
        for s in [-1,1]:
            b.box(s*.609,.801,1.864,.13,1.592,.13,BEAM,"wood")
            b.box(s*.609,.151,1.864,.26,.302,.267,"82786c")
            b.beam([s*.826,1.594,1.969],[0,2.132,1.969],.114,1.064,BEAM)
        b.cyl(0,1.726,2.063,.147,.155,.036,K.BRASS,"metal",12,PI/2)
    if inn:
        b.rod([.656,1.535,1.526],[.66,1.535,2.215],.036,K.IRON,"metal")
        b.box(.661,1.186,2.01,.079,.473,.536,"805634","wood")

static func entry(b,manor):
    b.box(0,.811,1.473,1.147,1.476,.142,D,"wood")
    if not manor:
        for i in range(7):
            b.box((i-3)*.134,.751,1.59,.121,1.327,.085,"70543c","wood")
        for y in [.26,1.241]:
            b.box(0,y,1.687,.991,.077,.026,K.IRON,"metal")
        b.ball(.333,.714,1.742,.048,.048,.046,K.BRASS,"metal")

static func tree(b):
    var rng=RandomNumberGenerator.new()
    rng.seed=45
    b.shadow(0,0,1.512,1.231)
    b.cyl(0,.544,0,.101,.198,1.101,"41332a","wood",8)
    for i in range(7):
        var a=i*TAU/7
        b.rod([0,.258,0],[cos(a)*.424,.044,sin(a)*.394],.059,D,"wood",6)
        var p=Vector3(0,.544+.122*i,0)
        var q=p+Vector3(.367*cos(a),.631,.367*sin(a))
        b.rod(p,q,.085,D,"wood",7)
        for j in range(3):
            var t=a+rng.randf_range(-1.3,1.3)
            var d=q+Vector3(cos(t)*.43,rng.randf_range(.414,.933),sin(t)*.478)
            b.rod(q,d,.041,D,"wood",6)
            for n in range(3):
                var s=t+rng.randf_range(-1.,1.)
                b.rod(d,d+Vector3(.231*cos(s),rng.randf_range(.177,.691),.234*sin(s)),.013,BEAM,"wood",5)
