extends RefCounted
const K=preload("res://world/kit.gd")
const J=preload("res://world/joinery.gd")
const Carvings=preload("res://world/carvings.gd")
const D="35221e"
const W="603a2a"
const A="945c37"
const B=K.BRASS
const C="99363a"
const P="efe0bd"

static func leg(b,x,z,y,h,r):
    b.cyl(x,y+h*.5,z,r,r*.67,h,W,"wood",9)
    b.cyl(x,y+.078*h,z,r*.824,r*.97,h*.156,D,"wood",9)
    b.ball(x,y+h*.22,z,r*1.169,h*.089,r*1.169,A,"wood")
    b.ball(x,y+h*.73,z,r*1.214,h*.114,r*1.214,A,"wood")
    b.cyl(x,y+.86*h,z,r*1.174,r*1.17,.036,B,"metal")

static func bed(b,e):
    var simple=e.get("skin")=="simple"
    var w=.947 if simple else 1.87
    var l=1.798 if simple else 2.52
    var x=w*.5-.062
    var z=l*.5-.066
    var h=1.913 if not simple else .79
    b.shadow(0,0,w*1.46,l*1.366)
    b.box(0,.255,0,w,.156,l,D,"wood")
    b.box(0,.326,0,w+.056,.061,l+.056,A,"wood")
    b.box(0,.435,0,w-.087,.175,l-.108,"d4be99")
    b.box(0,.648,-z,w-.022,.726,.101,W,"wood")
    J.frame(b,0,.785,-z+.06,w-.34,.365,A,.04,.03)
    b.box(0,.996,-z,w+.096,.09,.16,A,"wood")
    for i in range(9):
        var t=i-4
        b.ball(t*w*.089,1.03,-z,.094,.19-.031*absf(t),.078,W,"wood")
    for s in [-1,1]:
        for t in [-1,1]:
            b.cyl(s*x,h*.51,z*t,.038,.074,h,D,"wood",10)
            for y in [.087,.31,.61,h-.062]:
                b.cyl(s*x,y,t*z,.079,.079,.045,A,"wood",10)
                b.cyl(s*x,y+.022,t*z,.082,.082,.014,B,"metal",10)
            b.ball(s*x,h+.063,t*z,.074,.109,.074,B,"metal")
        b.box(s*x,.272,0,.084,.091,l-.3,A,"wood")
        if not simple:
            b.rod([s*x,h,-z],[s*x,h,z],.032,B,"metal")
            b.rod([-x,h,s*z],[x,h,s*z],.032,B,"metal")
            # Tied-back curtains. The canopy is open to preserve the overhead view.
            for n in range(6):
                var dz=-z+.08+n*.078
                var color=["581c29","722232","8a3038","a53b45","862430","681727"][n]
                b.rod([s*(x+.035),.34,dz],[s*x,.948,-z+.123+n*.017],.071,color)
                b.rod([s*x,.948,-z+.123+n*.017],[s*x,h,dz-.043],.075,color)
            b.cyl(s*x,.953,-z+.17,.135,.132,.053,B,"metal")
            for i in range(13):
                var f=i/12.
                var p=-z+2*z*f
                var d=.198+.04*cos(f*TAU*2)
                b.ball(s*x,h-.032,p,.079,d,.143,"852e34" if i%2 else "722032")
                b.ball(s*x,h-d-.031,p,.023,.029,.03,B,"metal")
            b.ball(s*.409,.579,-z+.407,.398,.142,.227,P,"plain",-.04*s,-.093*s)
            b.ball(s*.409,.612,-z+.426,.296,.125,.174,"f2e7d1")
    if simple:
        b.ball(0,.573,-z+.307,.338,.119,.194,P)
    var width=w-.058
    var length=l*.614
    var col="857c73" if simple else "7f2534"
    b.box(0,.529,l*.132,width,.098,length,col)
    for i in range(12):
        var u=(i-5.5)*width/12.
        b.ball(u,.568,l*.132,width*.052,.035+.008*sin(i*2),length*.502,"9a3442" if not simple else "928a7d")
    for s in [-1,1]:
        b.box(s*width*.5,.431,l*.132,.061,.317,length,col)
        if not simple:
            b.box(s*(width*.5-.091),.604,l*.132,.018,.011,length-.056,K.GOLD,"metal")
            b.box(s*(width*.5-.14),.604,l*.132,.009,.011,length-.056,B,"metal")
    for v in [l*.355,l*.382]:
        b.box(0,.608,v,width-.128,.016,.017,B,"metal")
    if not simple:
        for i in range(15):
            b.box((i-7)*.106,.614,l*.323,.035,.013,.036,B,"metal",PI/4)
        b.box(0,.604,l*-.148,width+.022,.062,.234,"c69e7b")
        b.box(0,.642,l*-.144,width-.088,.016,.021,K.GOLD,"metal")

static func desk(b,e):
    var night=e.get("skin")=="night"
    var w=.969 if night else (1.821 if e.has("size") else 1.19)
    var h=.627 if night else .716
    b.shadow(0,0,w*1.84,1.08)
    for s in [-1,1]:
        for t in [-1,1]:
            leg(b,s*(w*.5-.098),t*.242,0,h,.049)
    b.box(0,h-.15,0,w-.121,.197,.532,D,"wood")
    b.box(0,h,0,w,.068,.688,A,"wood")
    b.box(0,h-.053,0,w-.038,.043,.64,W,"wood")
    var z=.14 if e.get("open",false) else 0.
    b.box(0,h-.149,z,w-.17,.131,.569,A,"wood")
    b.box(0,h-.149,z+.286,w-.237,.094,.034,W,"wood")
    b.ball(0,h-.147,z+.323,.034,.034,.029,B,"metal")
    if night:
        J.candle(b,-.207,h+.05,0,.189)
        book(b,.125,h+.043,.031,.34,C)
    else:
        for i in range(3):
            book(b,-w*.29,h+.038+i*.079,-.095,i*.124,["416556",C,"8a592b"][i])
        b.box(0,h+.039,.073,.377,.013,.265,K.BONE,"plain",.13)
        J.candle(b,w*.312,h+.045,-.089,.247)

static func book(b,x,y,z,a,c):
    b.box(x,y+.042,z,.258,.055,.181,"dcc79e","plain",a)
    for h in [.011,.077]:
        b.box(x,y+h,z,.268,.013,.192,c,"plain",a)

static func cabinet(b,e,close=false):
    var w=1.726 if e.has("size") else 1.078
    var h=1.69
    var u=w*.5
    b.shadow(0,0,w*1.57,1.226)
    b.box(0,.941,-.258,w,h,.086,D,"wood")
    for s in [-1,1]:
        b.box(s*(u-.05),.945,0,.104,h,.59,W,"wood")
        b.box(s*(u-.063),.982,.309,.072,h-.217,.061,A,"wood")
        b.box(s*(u-.063),.982,.349,.014,h-.238,.023,B,"metal")
        for t in [-1,1]:
            b.ball(s*(u-.143),.067,.196*t,.065,.071,.065,A,"wood")
    for row in [[.151,.041,.109,W],[.215,.083,.039,A],[1.767,.087,.15,W],[1.873,.151,.069,A],[1.916,.178,.034,D]]:
        b.box(0,row[0],0,w+row[1],row[2],.611+row[1],row[3],"wood")
    b.box(0,1.797,.34,w+.043,.024,.052,B,"metal")
    for i in [1,2,3]:
        b.box(0,i*.381+.192,0,w-.128,.043,.559,A,"wood")
    if e.get("skin")=="books":
        for i in range(4):
            for j in range(14):
                var x=-u+.154+j*(w-.298)/13
                var size=.279+.045*sin(12.42*i+7.2*j)
                var c=[C,D,"406260","8c6233","753b2c"][(i+j*3)%5]
                if i==2 and j==6 and close and e.get("variant")=="hinge":
                    b.box(x,1.12,.179,.086,.268,.247,C,"wood",0,.462)
                    b.box(x,1.152,.339,.078,.022,.015,B,"metal",0,.462)
                    b.rod([x,1.269,.265],[x,1.269,-.162],.017,K.IRON,"metal")
                    b.ball(x,1.269,.265,.022,.022,.014,B,"metal")
                    continue
                b.box(x,.238+i*.381+size*.5,.107,.086,size,.247,c)
                b.box(x,.309+i*.381,.241,.075,.018,.018,B,"metal")
        return
    for i in range(9):
        var x=(i-4)*.067
        b.ball(x,1.919,.042,.055,.103-.29*absf(x),.056,A,"wood",-.148*i)
    b.flush()
    for s in [-1,1]:
        var base=K.pivot(b.root,Vector3(s*(u-.119),0,.291),1.31*s if e.get("open",false) else 0.)
        base.name="LeafL" if s<0 else "LeafR"
        var door=K.new(base)
        var span=u-.132
        var x=-s*span*.5
        door.box(x,.974,0,span,1.454,.062,W,"wood")
        for r in [[.551,.402],[1.213,.733]]:
            J.frame(door,x,r[0],.048,span-.106,r[1],A,.036,.046)
            door.box(x,r[0],.036,span-.166,r[1]-.067,.024,D,"wood")
            door.box(x,r[0],.053,span-.218,r[1]-.139,.026,"704127","wood")
        var v=-s*(span-.069)
        door.ball(v,1.015,.093,.033,.044,.028,B,"metal")
        door.circle(v,.966,.124,.045,.011,B,"metal",false,12)
        door.flush()

static func chest(b,e):
    b.shadow(0,0,1.49,1.09)
    b.box(0,.077,0,.892,.121,.566,D,"wood")
    for i in range(3):
        for s in [-1,1]:
            b.box(0,.145+i*.1,s*.27,.932,.093,.052,A if i%2 else W,"wood")
            b.box(.454*s,.145+i*.1,0,.037,.093,.522,A,"wood")
    for x in [-.362,.362]:
        b.box(x,.213,0,.066,.392,.622,K.IRON,"metal")
        for y in [.087,.36]:
            b.ball(x,y,.317,.016,.016,.01,B,"metal")
    b.box(0,.365,.307,.116,.144,.042,B,"metal")
    b.flush()
    var lid=K.pivot(b.root,Vector3(0,.391,-.278))
    lid.name="Lid"
    lid.rotation.x=-1.41 if e.get("open",false) else 0.
    var trim=K.new(lid)
    trim.box(0,.052,.28,.972,.123,.609,W,"wood")
    for x in [-.372,.372]:
        trim.box(x,.059,.28,.071,.143,.631,K.IRON,"metal")
    trim.flush()

static func chair(b):
    b.shadow(0,0,1.,1.)
    for s in [-1,1]:
        for t in [-1,1]:
            leg(b,s*.215,t*.193,0,.425,.038)
        b.box(s*.215,.74,-.21,.055,.668,.072,W,"wood")
        b.ball(s*.215,1.112,-.21,.043,.071,.043,B,"metal")
    b.box(0,.406,0,.528,.087,.507,A,"wood")
    b.box(0,.469,0,.487,.062,.462,C)
    b.box(0,.873,-.201,.473,.319,.069,W,"wood")
    b.box(0,.875,-.16,.33,.267,.053,C)

static func table(b,e):
    var w=float(e.get("size",[1,1])[0])-.127
    b.shadow(0,0,w*1.37,1.451)
    for s in [-1,1]:
        for t in [-1,1]:
            leg(b,s*(w*.5-.126),t*.289,0,.723,.059)
    b.box(0,.636,0,w-.16,.122,.69,D,"wood")
    for i in range(4):
        b.box(0,.743,(i-1.5)*.213,w,.112,.209,A if i%2 else "805136","wood")
    if e.get("skin")=="feast":
        b.box(0,.806,0,w-.032,.017,.321,C)
        for j in [1,2,3]:
            for s in [-1,1]:
                b.cyl(j-2,.812,s*.271,.138,.121,.029,"ede2bf")
                b.cyl(j-2,.833,s*.271,.121,.121,.008,"b7afa1","metal")
                b.cyl(j-1.777,.901,s*.212,.063,.047,.152,K.SILVER,"metal")
            J.candle(b,j-2,.821,0,.24)
        for side in [-1,1]:
            b.cyl(side*2.,.83,0,.168,.138,.033,"e8e2d1")
            J.candle(b,side*1.594,.808,0)
    elif e.get("skin")=="prep":
        b.box(.139,.827,.029,.835,.056,.523,"b57f51","wood",-.096)
        for i in range(9):
            b.box(.023+i*.034,.857,.061,.006,.002,.18+.107*cos(i*2.01),"845134","wood",-.46)
        b.box(.317,.887,.028,.296,.062,.014,K.SILVER,"metal",.48)
        b.rod([.182,.911,.098],[.017,.923,.184],.021,D,"wood")
        b.rod([-.244,.857,-.284],[.444,.857,-.284],.032,W,"wood")
        b.rod([-.123,.857,-.284],[.323,.857,-.284],.054,"b7895a","wood")
        for n in range(2):
            var u=.808+n*.321
            var z=.18-n*.32
            b.cyl(u,.864,z,.145,.076,.126,"bd8057")
            b.cyl(u,.929,z,.129,.127,.009,"81533b")
            b.circle(u,.929,z,.142,.009,P)
        for i in range(3):
            var r=.248-i*.04
            var height=.936+i*.095
            b.cyl(-.881,height,0,r,r*.91,.246,"b7653c","metal")
            b.cyl(-.881,height+.125,0,r*.925,r*.925,.012,"512e24","metal")
            b.circle(-.881,height+.119,0,r,.012,"edaa6a","metal")
            for s in [-1,1]:
                b.circle(-.881+s*r,height+.081,0,.059,.012,B,"metal")
    elif e.get("skin")=="gaming":
        b.box(0,.807,0,w-.047,.017,.796,"345d46")
        for j in range(7):
            var a=j*1.98
            b.box(.351*sin(a),.824+j*.002,.178*cos(a),.109,.011,.154,P,"plain",a)
            b.box(.351*sin(a),.831+j*.002,.178*cos(a),.038,.004,.039,C if j%2 else D,"plain",a+.737)
        for s in [-1,1]:
            b.cyl(.687*s,.911,-.186*s,.082,.056,.184,A,"wood")
            b.cyl(.687*s,1.004,-.186*s,.069,.068,.01,D)
            b.circle(.687*s,1.004,-.186*s,.077,.006,B,"metal")
    elif w<2:
        J.candle(b,0,.799,0)

static func fire_place(b,e):
    var w=1.72 if e.has("size") else 1.24
    var x=w*.5-.144
    var st="877669"
    b.shadow(0,.32,w*1.444,1.27)
    b.box(0,.09,.16,w+.24,.148,.759,"746455")
    b.box(0,.544,-.132,w,.928,.163,"191616")
    for s in [-1,1]:
        for i in range(5):
            b.box(x*s,.178+i*.162,.032,.267,.155,.48,st)
        for y in [.201,.837]:
            b.box(x*s,y,.032,.317,.067,.496,"aa8b6a")
        b.cyl(x*s,.501,.272,.055,.061,.617,"897059","wood",9)
        J.candle(b,s*x,1.072,.089,.128)
    b.box(0,.899,.044,w,.154,.519,"7e6755")
    b.box(0,1.004,.034,w+.203,.112,.641,"a2896d")
    b.box(0,.942,.321,w+.139,.026,.063,W,"wood")
    for i in range(5):
        b.rod([-.384,.173,.042*i],[.374,.184,.062*i],.068,D,"wood")
        b.box((i-2)*.133,.277,.317,.022,.341,.046,K.IRON,"metal")
    if e.get("skin")=="oven":
        b.rod([-.617,.779,.133],[.617,.779,.133],.023,K.IRON,"metal")
        b.circle(0,.619,.133,.185,.014,K.IRON,"metal",false,16,0.,PI)
        b.ball(0,.473,.133,.225,.15,.199,"37353b","metal")
        b.cyl(0,.587,.133,.207,.207,.037,"4b4948","metal")
        b.cyl(0,.616,.133,.192,.19,.018,"211f1f")
        b.rod([-.859,1.975,-.04],[.859,1.975,-.04],.016,B,"metal")
        for i in range(-2,3):
            var u=i*.318
            var y=1.493+.081*sin(i*2.122)
            var r=.138 if i%2==0 else .102
            b.circle(u,1.964,.011,.038,.011,B,"metal",false,12)
            b.rod([u,1.94,.011],[u,y,.011],.021,K.IRON,"metal")
            b.cyl(u,y,.045,r,r*.859,.092,"b46438","metal",18,PI/2)
            b.cyl(u,y,.083,r*.87,r*.87,.024,"844027","metal",18,PI/2)
            b.circle(u,y,.09,r,.01,"f2b778","metal",false,22)
    elif e.get("skin")=="antlers":
        b.box(0,1.667,-.058,.365,.365,.086,W,"wood",0,0,PI/4)
        Carvings.stag(b,0,1.654,.009,1.19,"caa777")
        b.rod([.812,.14,.384],[.876,.827,.274],.013,K.IRON,"metal")
        b.rod([.922,.14,.382],[.876,.827,.274],.013,K.IRON,"metal")
        b.circle(.876,.834,.274,.041,.011,B,"metal",false,13)

static func crib(b,e):
    b.shadow(0,0,1.527,1.478)
    b.box(0,.377,0,1.125,.132,.669,D,"wood")
    b.ball(0,.488,.056,.312,.123,.241,P)
    for i in range(-3,4):
        b.ball(i*.077,.497,.044,.083,.135-i*i*.004,.224-i*i*.006,"ece1cb" if i%2 else "d0bea9","plain",-.224)
    for s in [-1,1]:
        for t in [-1,1]:
            leg(b,.512*s,.291*t,.08,.844,.052)
        for n in range(11):
            b.rod([.091*(n-5),.396,s*.274],[.091*(n-5),.842,s*.274],.017,A)
        b.box(0,.841,s*.274,1.08,.045,.052,W,"wood")
        if s==-1:
            b.rod([-.562,.366,0],[-.562,1.55,0],.029,B,"metal")
            b.rod([-.562,1.55,0],[.227,1.55,0],.029,B,"metal")
        for i in range(8):
            var z=s*.391
            var x=-.612+i*.119
            if e.get("open",false):
                var gathered=-.538+i*.028
                b.rod([x,1.553,0],[gathered,.912,z*.668],.066,"242229b9","glass")
                b.rod([gathered,.912,z*.668],[gathered-.124,.131,z],.041,"302830cf","glass")
                continue
            b.rod([x,1.553,0],[x,.774,z],.093,"242229a2","glass")
            b.rod([x,.774,z],[x,.147,z*1.06],.076,"302830bc","glass")

static func piano(b):
    b.shadow(0,0,3.,2.)
    for s in [-1,1]:
        for t in [-1,1]:
            leg(b,s*1.09,t*.59,0,.85,.07)
    b.box(0,.872,0,2.604,.211,1.497,D,"wood")
    b.box(0,1.264,-.593,2.518,.7,.126,W,"wood",0,1.062)
    for i in range(28):
        var x=(i-13.5)*.081
        b.box(x,1.014,.402,.078,.037,.562,P)
        if i%7 not in [2,6]:
            b.box(x+.041,1.044,.288,.033,.04,.308,"121116")
        b.rod([x,1.003,.201],[x,1.429,-.837],.006,B,"metal")
    for s in [-1,1]:
        J.candle(b,s*1.155,.971,-.06)
