extends RefCounted
## Low relief, carved in the same timber as its substrate. Upper bodies have
## ordinary poses until the server sends an observation variant for this seat.
const K=preload("res://world/kit.gd")
const A="a77144"
const D="382519"
const W="774229"

static func round_dance(b,unveiled):
    var ivory="e6cca0"
    b.cyl(0,.071,0,.625,.693,.142,"775035","wood",32)
    b.cyl(0,.157,0,.605,.61,.033,"cb9a59","metal",32)
    b.cyl(0,.239,0,.511,.595,.134,"b59877","plain",32)
    b.cyl(0,.737,0,.074,.187,1.,ivory)
    b.ball(0,1.254,0,.13,.104,.13,"b79a65","metal")
    for i in range(8):
        var a=i*TAU/8.
        var bone=unveiled and i%3==0
        b.transform(Vector3(sin(a)*.401,0,cos(a)*.401),a)
        b.ball(0,1.026,.013,.092,.112,.084,ivory,"plain",.216*sin(a))
        b.rod([0,.612,0],[0,.987,0],.035,ivory)
        if bone:
            for s in [-1,1]:
                b.ball(.036*s,1.031,.087,.022,.022,.011,D)
            for row in range(4):
                b.circle(0,.732+.045*row,0,.067+.009*row,.011,ivory,"plain",true,12)
        else:
            b.ball(0,1.101,-.035,.109,.073,.11,"caa678")
            b.ball(0,.787,0,.084,.156,.076,ivory)
            b.cyl(0,.595,0,.055,.153,.22,ivory,"plain",10)
        for s in [-1,1]:
            b.rod([s*.016,.656,0],[s*.103,.336,s*.044],.018 if bone else .025,ivory)
            b.ball(s*.097,.329,s*.044,.048,.026,.029,ivory)
            b.rod([s*.032,.871,0],[s*.163,.785,-.024],.016 if bone else .024,ivory)
            b.ball(s*.163,.785,-.024,.026,.028,.021,ivory)
    b.offset=Transform3D.IDENTITY

static func dance(b,x,grip):
    for s in [-1,1]:
        var u=x+s*.098
        var v=x-s*.098
        b.ball(u,1.513,.124,.043,.052,.025,A,"wood",.32*s)
        b.ball(u+s*.018,1.539,.118,.05,.042,.022,W,"wood")
        b.rod([u,1.49,.132],[u+s*.024,1.417,.131],.017,A,"wood")
        b.ball(u+s*.012,1.403,.121,.042,.085,.022,A,"wood",-.235*s)
        # A flaring skirt with individually turned pleats.
        for j in range(-4,5):
            b.beam([u+s*.018+j*.006,1.361,.132],[u+s*.042+j*.029,1.16+j*j*.003,.113],.04,.019,A if j%2 else "95613a")
        for j in range(2):
            b.rod([u+s*.009,1.188,.122],[u+s*(.067+j*.079),1.118,.126],.015,A,"wood")
        b.rod([u,1.443,.136],[u+s*.089,1.482,.134],.018,A,"wood")
        b.rod([u+s*.089,1.482,.134],[u+s*.143,1.56,.132],.014,A,"wood")
        b.ball(u+s*.148,1.572,.132,.014,.024,.011,A,"wood",-.39*s)
        var elbow=Vector3(x,1.405+s*.037,.154+s*.015)
        var wrist=Vector3(v+s*.034,1.466 if grip else 1.442,.16)
        b.rod([u,1.437,.142],elbow,.017,A,"wood")
        b.rod(elbow,wrist,.014,A,"wood")
        b.ball(wrist.x,wrist.y,.159,.028,.021,.013,A,"wood")
        if grip:
            for j in range(4):
                var y=1.457+j*.008
                b.rod([v+s*.035,y,.17],[v-s*.012,y+.007,.162],.0031,"c8915d","wood",6)
            b.rod([u-s*.029,1.516,.151],[u-s*.003,1.528,.151],.003,D,"wood")
            b.ball(u-s*.018,1.493,.151,.01,.013,.006,D,"wood")
    for s in [-1,1]:
        b.circle(x+s*.141,.54,.133,.115,.012,A,"wood",false,23)
        b.box(x+s*.141,.54,.13,.115,.115,.032,W,"wood",0,0,PI/4)
        b.ball(x+s*.141,.54,.153,.028,.032,.014,A,"wood")

static func masks(b):
    for j in range(3):
        var x=(j-1)*.352
        var y=1.35-.087*cos(j*PI)
        b.ball(x,y,.201,.088,.119,.045,"986038","wood")
        for s in [-1,1]:
            b.ball(x+s*.039,y+.033,.245,.022,.013,.008,D,"wood",s*.385)
            b.ball(x+s*.039,y+.033,.249,.009,.008,.007,A,"wood")
            b.ball(x+s*.041,y+.056,.24,.039,.011,.013,A,"wood",s*.385)
            b.rod([x+s*.021,y-.009,.242],[x+s*.046,y-.045,.241],.004,W,"wood")
        b.ball(x,y+.003,.251,.016,.034,.017,A,"wood")
        b.ball(x,y-.053,.239,.036,.027,.012,D,"wood")
        var prev=Vector3(x,y-.053,.255)
        for i in range(1,21):
            var p=Vector3(x+sin(i*.345)*.045,y-.054-.011*i,.263)
            b.rod(prev,p,.01,"b37b44","wood")
            prev=p
        b.ball(prev.x,prev.y,.266,.02,.022,.011,A,"wood")
        for s in [-1,1]:
            b.ball(prev.x+s*.01,prev.y,.277,.004,.005,.004,D)

static func stag(b,x,y,z,span,color):
    for s in [-1,1]:
        var pts=[[0,0],[.21,.12],[.32,.263],[.375,.396],[.369,.49]]
        for i in range(4):
            var p=pts[i]
            var q=pts[i+1]
            b.rod([x+s*p[0]*span,y+p[1]*span,z],[x+s*q[0]*span,y+q[1]*span,z],(.031-i*.005)*span,color,"wood")
            if i<3:
                var dx=[.03,.109,.198][i]
                b.rod([x+s*q[0]*span,y+q[1]*span,z],[x+s*dx*span,y+(q[1]+.131)*span,z+.032*span],.014*span,color,"wood")
        b.ball(x+s*.089*span,y-.017*span,z,.09*span,.034*span,.025*span,color,"wood",s*.47)
    b.ball(x,y-.074*span,z,.075*span,.148*span,.05*span,color,"wood")
    b.ball(x,y-.181*span,z+.038*span,.051*span,.042*span,.038*span,color,"wood")

static func procession(b,skin,variant):
    if skin=="hunt":
        for j in range(2):
            var x=-.359+j*.424
            b.ball(x,1.39,.225,.121,.06,.026,A,"wood",.13)
            b.rod([x+.074,1.39,.231],[x+.132,1.492,.233],.035,A,"wood")
            stag(b,x+.147,1.515,.247,.325,A)
            for s in [-1,1]:
                b.rod([x+s*.081,1.38,.238],[x+s*.156,1.276,.235],.011,A,"wood")
    if variant in ["flee","lost"]:
        for j in range(3):
            var x=-.23+j*.275
            var y=1.26-.103*sin(j*1.8) if variant=="flee" else 1.53-.079*cos(j*2.7)
            var moving=variant=="flee"
            var spread=.051 if moving else .012
            b.ball(x,y,.247,.022,.026,.016,A,"wood")
            b.ball(x,y-.063,.248,.023,.048,.013,A,"wood",-.24 if moving else 0.)
            for s in [-1,1]:
                b.rod([x,y-.042,.247],[x+s*spread*1.42,y-.067+s*spread,.246],.008,A,"wood")
                b.rod([x,y-.102,.25],[x-.024+s*spread,y-.178,.249],.009,A,"wood")
            if not moving:
                b.rod([x,y+.027,.241],[x,1.734,.161],.003,A,"wood")
