extends RefCounted
## House fittings and close inspection pieces are constructed from the same parts.
const K=preload("res://world/kit.gd")
const Carvings=preload("res://world/carvings.gd")
const G=K.GOLD
const B=K.BRASS
const W=K.WOOD
const D="38211c"
const A="91603b"

static func frame(b,x,y,z,w,h,c,band,depth,mt="wood"):
    for s in [-1,1]:
        b.box(x+s*w*.5,y,z,band,h+band,depth,c,mt)
        b.box(x,y+s*h*.5,z,w,band,depth,c,mt)

static func painting(b,e,close):
    var family=e.get("skin")=="family" or e.get("id","")=="family"
    var y=1.363
    if e.has("offset") and not close:
        y=.83
    var w=1.47 if family else .904
    var h=.98 if family else 1.13
    var old=e.get("ruined",false) or e.get("skin")=="soot"
    var loose=e.get("skin")=="canvas" and not close
    if e.get("skin")!="empty":
        b.box(0,y,0,w if loose else w+.24,h if loose else h+.24,.064,D,"wood")
        b.quad(0,y,.04,w,h,"art:family" if family else "art:ancestor",0.,0.,Color("81614f") if old else Color.WHITE)
    if loose:
        return
    for row in [[.024,.052,.035,"dbb260"],[.064,.041,.062,"85522a"],[.097,.056,.075,"b48239"],[.144,.041,.073,"63391f"],[.179,.046,.084,"dab468"],[.219,.041,.052,"39291d"]]:
        frame(b,0,y,row[2],w+row[0],h+row[0],row[3],row[1],.056,"metal")
    for s in [-1,1]:
        for j in range(17):
            var t=(j/16.-.5)
            b.ball(s*(w*.5+.05),y+t*h,.103,.014,.018,.011,G,"metal")
            b.ball(t*w,y+s*(h*.5+.05),.103,.017,.014,.011,G,"metal")
        for t in [-1,1]:
            var x=s*(w+.088)*.5
            var z=y+t*(h+.088)*.5
            b.box(x,z,.107,.091,.091,.026,B,"metal",0,0,PI/4)
            for i in range(8):
                b.ball(x+.054*cos(PI*i/4.),z+.054*sin(PI*i/4.),.123,.018,.032,.013,G,"metal",PI*i/4.-PI/2)
            b.ball(x,z,.143,.032,.032,.017,"966128","metal")
    for t in range(9):
        var x=(t-4)*.047
        b.ball(x,y+h*.5+.134,.102,.032,.119-absf(x)*.51,.021,B,"metal",-.35*(t-4))
    b.ball(0,y+h*.5+.145,.132,.047,.074,.027,G,"metal")
    if old:
        for i in range(13):
            var x=(i-6)*.077
            var size=(.12+.072*cos(i*1.726))*(2 if e.get("ruined",false) else 1)
            b.ball(x,y-h*.5+.067,.121,.08,size,.017,D)

static func carved_eye(b,x,y,z,r):
    # Unpainted wood. The outer silhouette stays the size of a berry.
    b.ball(x,y,z,r*1.06,r*.92,.72*r,"754522","wood")
    b.ball(x,y,z+.16*r,r,.70*r,.69*r,"c48b53","wood")
    b.cyl(x,y,z+.848*r,.531*r,.531*r,.044*r,"6e422a","wood",24,PI/2)
    for i in range(19):
        var d=Vector3(cos(i*TAU/19.),sin(i*TAU/19.),0.)
        var center=Vector3(x,y,z+.878*r)
        b.rod(center+r*.24*d,center+r*.49*d,.027*r,"b78954","wood",5)
    b.cyl(x,y,z+.901*r,.246*r,.246*r,.025*r,"211515","wood",19,PI/2)
    b.ball(x-r*.081,y+r*.105,z+.95*r,.057*r,.051*r,.02*r,"ae8458","metal")
    for s in [-1,1]:
        var last
        for i in range(11):
            var a=i*.1
            var p=Vector3(x+r*(a*2.-1.),y+r*.62*sin(a*PI)*s,z+r*(.43+.24*sin(a*PI)))
            if i>0:
                b.rod(last,p,.103*r,"5f361f","wood")
            last=p

static func ivy(b,x,y,z,a,span):
    var center=Vector3(x,y,z)
    var leaf=Vector3(cos(a),sin(a),.05)
    var across=Vector3(-leaf.y,leaf.x,0.)
    for i in [-1,0,1]:
        var d=leaf+.48*i*across
        var tip=center+d*span*(1.-absf(i)*.38)
        var c=(center+tip)*.5
        b.ball(c.x,c.y,c.z,span*.194,c.distance_to(tip),span*.134,["91613b","a3764a","774728"][i+1],"wood",atan2(d.y,d.x)-PI/2)
        b.rod(center+Vector3(0,0,.013),tip+Vector3(0,0,.008),.0045,"c99a5e","wood",5)
    b.rod(center-leaf*.021,center+leaf*.091,.006,A,"wood")

static func looking_glass(b,e,close):
    var y=1.053
    b.box(0,y,-.015,1.073,1.957,.079,"32221e","wood")
    b.quad(0,y,.028,.745,1.616,"mirror")
    frame(b,0,y,.046,.753,1.617,"c8a05d",.023,.034,"metal")
    frame(b,0,y,.049,.802,1.661,"503323",.041,.059)
    frame(b,0,y,.058,.957,1.821,"614029",.164,.073)
    frame(b,0,y,.087,1.096,1.972,A,.043,.077)
    frame(b,0,y,.098,1.139,2.026,"35211d",.023,.044)
    for s in [-1,1]:
        var last
        for i in range(57):
            var t=i/56.
            var a=TAU*3.5*t
            var pos=Vector3(s*(.47+.051*sin(a)),.19+t*1.76,.137)
            if i:
                b.rod(last,pos,.018,"976037","wood")
                b.rod(last+Vector3(0,0,.012),pos+Vector3(0,0,.012),.007,"c78e58","wood")
            if i%5==2:
                var ang=PI*.5+s*1.227*(-1 if i%10==2 else 1)
                ivy(b,pos.x,pos.y,pos.z+.017,ang,.116)
            last=pos
        for row in range(4):
            var cy=.383+row*.439
            var cx=s*(.495-.025*(row%2))
            for j in range(5):
                var x=cx+[0.,-.048,.045,-.025,.028][j]
                var v=cy+[0.,.055,.064,.109,-.053][j]
                var r=.049 if not j else .034
                if close and e.get("variant","")=="carved" and j==0 and (row==2 or (s==1 and row==3)):
                    carved_eye(b,x,v,.187,r*1.08)
                else:
                    b.ball(x,v,.178 if not j else .153,r,r,r,"ac7043" if not j else "875232","wood")
                    b.ball(x+.007,v+.005,(.178 if not j else .153)+r*.96,.006,.006,.006,"502b1c")
        for j in range(11):
            var x=(j-5)*.079
            ivy(b,x,y+s*.914,.128,1.03 if j%2 else -1.03,.105)
            b.ball(x,y+s*.924,.156,.032,.032,.031,A,"wood")
        b.ball(.26*s,2.103,.066,.073,.205,.049,"795030","wood",s*1.286)
        b.ball(.13*s,2.15,.065,.048,.129,.042,A,"wood",s*1.21)
        b.circle(.186*s,2.116,.132,.078,.016,B,"metal",false,21,-.7,4.42)
    b.box(0,2.166,.089,.155,.155,.087,"82552e","wood",0,0,PI/4)
    b.ball(0,2.174,.148,.047,.062,.029,"c59456","metal")

static func windmill(b,x,y,z,size):
    b.box(x,y-size*.125,z,size*.36,size*.51,size*.048,G,"metal")
    b.cyl(x,y+size*.183,z,size*.02,size*.259,size*.265,G,"metal",4)
    for i in range(4):
        var a=PI/4+i*PI*.5
        var d=Vector3(cos(a),sin(a),0)*size
        var p=Vector3(x,y+size*.118,z+.029)
        b.rod(p,p+d*.617,size*.023,G,"metal")
        b.beam(p+d*.26+Vector3(0,0,.011),p+d*.599+Vector3(0,0,.011),size*.12,size*.044,G,"metal")
    b.ball(x,y+size*.118,z+.048,size*.089,size*.089,size*.061,B,"metal")

static func shield(b):
    b.cyl(0,1.327,.062,.491,.51,.097,B,"metal",9,PI/2)
    b.cyl(0,1.327,.122,.447,.466,.049,"802124","plain",9,PI/2)
    windmill(b,0,1.281,.167,.578)
    for i in range(9):
        var a=i*TAU/9
        b.ball(.473*sin(a),1.327+.473*cos(a),.127,.027,.027,.018,G,"metal")

static func arch(b,x,y,z,r,width,c,stone=false):
    for j in range(15):
        var a=j*PI/15.
        var u=(j+1)*PI/15.
        var p=Vector3(x+r*cos(a),y+r*sin(a),z)
        var q=Vector3(x+r*cos(u),y+r*sin(u),z)
        b.beam(p,p.lerp(q,.973 if stone else 1.05),width,.142,c if j!=7 else K.TRIM,"plain" if stone else "wood")

static func window(b,e):
    var y=1.281
    var broken=e.get("skin","")=="boarded"
    b.box(0,y,.013,1.167,1.851,.105,D,"wood")
    b.box(0,y,.091,.99,1.595,.060,"708e9c" if broken else "b8d9d9","glow")
    var col="492f27"
    frame(b,0,y,.165,1.039,1.768,col,.096,.139)
    frame(b,0,y,.236,1.056,1.806,K.TRIM,.021,.027,"metal")
    for i in [-1,1]:
        var x=i*.25
        for j in range(3):
            var p=y-.502+j*.52
            for signum in [-1,1]:
                b.beam([x-.238,p-signum*.23,.133],[x+.238,p+signum*.23,.133],.016,.016,"62818a","metal")
            b.box(x,p,.151,.092,.092,.024,"7399a0","plain",0,0,PI/4)
    b.box(0,y,.173,.053,1.598,.12,col,"wood")
    for j in [-1,1]:
        b.box(0,y+j*.26,.156,1.01,.051,.08,col,"wood")
    b.box(0,.348,.138,1.402,.094,.369,K.OAK,"wood")
    b.box(0,.293,.109,1.266,.03,.306,D,"wood")
    if broken:
        for n in range(3):
            b.box(0,.77+n*.39,.286,1.33,.245,.069,A,"wood",0,0,(-.164 if n==1 else .117))
        return
    b.rod([-.812,2.182,.337],[.812,2.182,.337],.035,B,"metal")
    for s in [-1,1]:
        b.ball(.824*s,2.182,.337,.064,.062,.064,G,"metal")
        for i in range(5):
            var x=s*(.398+.066*i)
            var shade=["582832","702939","89313c","632832","72202e"][i]
            var low=[s*(.481+.052*i),.274,.318+.02*cos(i*2)]
            var tie=[s*(.577+.021*i),1.014,.36+.029*sin(i*1.9)]
            b.rod(low,tie,.089,shade)
            b.rod(tie,[x,2.158,.334+.028*cos(i*2)],.096,shade)
            b.ball(x,2.104,.371,.139,.189,.104,shade)
        b.cyl(s*.616,1.014,.354,.139,.147,.063,B,"metal")
        b.rod([s*.616,1.04,.503],[s*.575,.816,.523],.013,B,"metal")
        b.cyl(s*.575,.78,.523,.013,.044,.093,G,"metal")

static func candle(b,x,y,z,h=.22,lit=true):
    b.cyl(x,y+.016,z,.09,.099,.039,B,"metal")
    b.cyl(x,y+.073,z,.022,.041,.088,B,"metal")
    b.cyl(x,y+.134,z,.076,.043,.035,G,"metal")
    b.cyl(x,y+.147+h*.5,z,.039,.046,h,K.WAX)
    b.rod([x,y+.15+h,z],[x,y+.188+h,z],.006,D)
    if lit:
        b.ball(x,y+.216+h,z,.027,.069,.026,"ffb94f","glow",-.07)
        b.ball(x,y+.194+h,z+.011,.018,.042,.019,"fffbda","glow")

static func lantern(b,lit):
    b.box(0,1.632,.046,.116,.3,.11,K.IRON,"metal")
    b.rod([0,1.72,.06],[0,1.862,.267],.03,B,"metal")
    b.rod([0,1.862,.267],[0,1.81,.379],.025,B,"metal")
    b.circle(0,1.785,.38,.061,.012,B,"metal",false,14)
    b.cyl(0,1.662,.38,.045,.188,.141,K.IRON,"metal",6)
    b.cyl(0,1.376,.38,.177,.113,.077,B,"metal",6)
    b.cyl(0,1.512,.38,.147,.14,.217,"ffd890" if lit else "674f3c","glow" if lit else "metal",6)
    for i in range(6):
        var a=i*TAU/6
        b.cyl(.146*sin(a),1.508,.38+.146*cos(a),.014,.014,.236,K.IRON,"metal",6)
    if lit:
        K.lamp(b.root,Vector3(0,1.481,.65),Color("ffb559"),1.34,3.)

static func cobweb(b):
    var origin=Vector3(0,2.438,.024)
    for s in [1,-1]:
        var last:Array=[]
        for i in range(6):
            var a=i*PI/12.
            var line=Vector3(s*cos(a),-sin(a),.221)
            b.rod(origin,origin+line*(.45+.11*cos(i*2)),.003,"cec8ac93","glass",4)
            var pts=[]
            for j in range(1,5):
                var p=origin+line*(.086*j)
                pts.append(p)
                if i:
                    b.rod(last[j-1],p,.003,"cec8ac89","glass",4)
            last=pts

static func door(b,e,close=false):
    var iron=e.get("skin")=="iron"
    var glass=e.get("skin")=="glass"
    var opened=e.get("open",false)
    var wide=glass or iron
    var w=1.24 if wide else .90
    var r=w*.5
    var frame_c="55555c" if iron else W
    var edge_c="766e63" if iron else A
    if opened:
        b.box(0,.046,-.178,w,.079,.59,"4b382d","wood")
        for s in [-1,1]:
            b.beam([0,.095,-.31],[s*.129,.095,-.172],.024,.021,"e5b873","glow")
    b.box(0,2.21,-.057,w+.20,.437,.16,frame_c,"wood")
    b.box(0,2.166,.024,w+.13,.184,.079,edge_c,"wood")
    b.box(0,2.026,.05,w+.291,.111,.172,frame_c,"wood")
    b.box(0,1.946,.057,w+.238,.031,.161,B,"metal")
    for s in [-1,1]:
        b.box((r+.054)*s,.978,0,.13,1.948,.223,frame_c,"wood")
        b.box((r+.054)*s,1.09,.118,.031,1.576,.034,edge_c,"wood")
        b.box((r+.054)*s,.128,0,.193,.256,.264,edge_c,"wood")
        b.box((r+.054)*s,1.892,0,.186,.098,.317,edge_c,"wood")
    b.box(0,2.162,.131,.138,.138,.066,B,"metal",0,0,PI/4)
    if iron:
        b.cyl(0,2.163,.184,.048,.058,.045,D,"metal",8,PI/2)
    b.flush()
    for s in ([-1,1] if wide else [-1]):
        var side=K.pivot(b.root,Vector3(r*s,0,0))
        side.name="LeafL" if s<0 else "LeafR"
        side.rotation.y=(-1.23 if s==-1 else 1.23) if opened else 0.
        var leaf=K.new(side)
        var width=w*.5 if wide else w
        var x=-s*width*.5
        if iron:
            for i in range(5):
                var u=(.053+i*width*.208)*-s
                leaf.box(u,1.,0,.03,1.821,.035,K.IRON,"metal")
                leaf.cyl(u,1.847,0,.004,.055,.161,B,"metal",5)
                leaf.ball(u,1.537,0,.043,.046,.041,B,"metal")
            for y in [.254,1.017,1.587]:
                leaf.box(x,y,0,width,.056,.065,K.IRON,"metal")
            leaf.circle(x,1.277,0,width*.366,.018,B,"metal",false,21)
        else:
            leaf.box(x,.984,0,width-.015,1.859,.081,D,"wood")
            for n in range(6):
                leaf.box(x+(n-2.5)*width/6.,.985,.044,width/6.-.009,1.811,.029,"70412b" if n%2 else "7b4c30","wood")
            for y in [.523,1.351]:
                if glass:
                    leaf.box(x,y,.069,width-.156,.703,.043,"90a4a4","glow")
                    for n in range(3):
                        leaf.box(x,y+(n-1)*.217,.098,.155,.155,.027,["b28b46","5d8d8f","8b3e3b"][n],"plain",0,0,PI/4)
                    leaf.box(x,y,.108,.015,.733,.039,B,"metal")
                else:
                    leaf.box(x,y,.076,width-.267,.535,.035,W,"wood")
                frame(leaf,x,y,.089,width-.164,.715,A,.046,.061)
                frame(leaf,x,y,.121,width-.209,.669,"bc965e",.014,.016,"metal")
            if e.get("skin")=="dance":
                Carvings.dance(leaf,x,close and e.get("variant")=="grip")
            for y in [.212,1.763]:
                leaf.box(-s*.147,y,.141,.282,.045,.023,K.IRON,"metal")
                leaf.ball(-s*.218,y,.161,.016,.016,.009,B,"metal")
        var handle=-s*(width-.086)
        leaf.box(handle,.955,.144,.093,.18,.029,B,"metal")
        leaf.ball(handle,.984,.184,.051,.047,.044,G,"metal")
        leaf.cyl(handle,.911,.164,.014,.014,.014,D,"plain",8,PI/2)
        leaf.flush()

static func portal(b,stair,down=false):
    for s in [-1,1]:
        b.box(s*.518,.803,0,.157,1.606,.227,"50464a")
        for i in range(6):
            b.box(s*.519,.129+i*.252,.082,.185,.24,.279,["706b69","645f5f","726860"][i%3])
        b.box(s*.523,1.482,.076,.277,.139,.333,"837566")
    arch(b,0,1.565,.103,.515,.185,"7b7064",true)
    if stair:
        for i in range(7):
            var y=.055+.108*i
            var z=.438-i*.185
            b.box(0,y*.5,z,.934,y,.192,"743637" if not down else "693936")
            b.box(0,y,z,.956,.039,.195,"9c5043")
            b.box(0,y-.012,z+.087,.979,.014,.028,B,"metal")
            b.cyl(.43,y+.241,z,.018,.021,.468,K.IRON,"metal")
            b.ball(.43,y+.49,z,.031,.031,.031,G,"metal")
        b.rod([.43,.524,.519],[.43,1.232,-.716],.029,B,"metal")
        b.cyl(-.427,.942,-.486,.055,.069,1.882,D,"wood")
        b.ball(-.427,1.904,-.486,.105,.105,.105,B,"metal")
    else:
        b.box(0,.039,.058,.944,.079,.439,"7b7768")
    for s in [-1,1]:
        b.beam([0,.089,.022],[s*.128,.089,.19],.027,.024,"ffeab7","glow")
