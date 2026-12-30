extends RefCounted
## Painted tabletop miniatures. Body sockets live on a rotatable parent.
const K=preload("res://world/kit.gd")
const J=preload("res://world/joinery.gd")
const BR=K.BRASS
const GOLD=K.GOLD
const CREAM="ead5a7"
const MAIL="58616b"
const BOOT="402924"
const HAIR="322328"
const STEEL="a6b8bd"
const PALE="dcb590"
const CLOAK={"knight":"1e6669","scout":"4e7244","guard":"912f28","mage":"684d8b","villager":"374875","armor":"353843","statue":"716a64","ghoul":"4f5450","shade":"88c5c9"}
const RIMS=["67dbd2","a7d479","c3a6ff","f18d68"]

static func token(b,e):
    var rim="d45243" if e.kind=="foe" else RIMS[int(e.get("face",0))]
    if e.kind=="npc":
        rim="c5a16c"
    b.shadow(0,0,1.289,1.208,.022)
    b.cyl(0,.049,0,.391,.413,.061,"221e20","metal",32)
    b.cyl(0,.087,0,.369,.39,.031,rim,"glow",32)
    b.cyl(0,.11,0,.347,.371,.027,"44352c","metal",32)
    b.cyl(0,.13,0,.312,.345,.021,"4e5151","plain",28)
    b.circle(0,.135,0,.316,.009,BR,"metal",true,27)
    for a in range(8):
        b.cyl(.349*cos(a*PI/4),.133,.349*sin(a*PI/4),.019,.023,.012,GOLD,"metal",6)
    b.box(0,.128,.346,.068,.022,.068,rim,"glow",PI/4)

static func build(b,e):
    var m=e.model
    if m=="wolf":
        wolf(b,e)
        return
    if m in ["tendril","ooze"]:
        creep(b,m=="ooze")
        return
    if m=="shade":
        spectre(b)
        return
    var suit=m=="armor"
    var deadman=m=="ghoul"
    var stone=m=="statue"
    var child=m=="villager"
    var role=m=="knight" or m=="guard"
    var scout=m=="scout"
    var mage=m=="mage"
    var stout=m=="guard"
    var cloth=Color(e.get("hue",CLOAK.get(m,"536468")))
    if child and e.get("skin")=="brown":
        cloth=Color("623e2b")
    var skin="807b72" if stone else ("979d7e" if deadman else PALE)
    var hair="bebbbb" if mage else ("8c452b" if scout or stout else HAIR)
    var plate="373743" if suit and e.get("skin")=="black" else ("706960" if stone else "87939e")
    var trim="9a835f" if suit or stone else GOLD
    var metal="metal" if not stone else "plain"
    var armoured=suit or role or stone
    var foot=MAIL if suit else BOOT
    var broad=1.15 if stout else 1.
    var waist=.484 if stout else .519
    var shoulder=.839 if stout else .929
    var neck=shoulder+.055
    var head=neck+.163
    if stone:
        b.cyl(0,.112,0,.391,.443,.224,"5d5756","plain",8)
    for s in [-1,1]:
        var x=s*.118*broad
        var z=.057*s
        b.ball(x,.136,z+.059,.091,.077,.148,foot)
        b.rod([x,.132,z],[x-s*.019,.33,z-.026],.072,foot,metal if suit else "plain")
        b.cyl(x,.266,z,.082,.077,.032,trim if armoured else BOOT,metal,10)
        b.ball(x,.336,z,.086,.067,.089,plate if armoured else "51463f",metal)
        b.rod([x,.326,z],[x*.625,waist,0],.084,MAIL)
    if stone or mage or (child and e.get("skin")=="blue"):
        b.cyl(0,.358,0,.142,.263,.552,cloth,"plain",12)
        b.cyl(0,.118,0,.269,.27,.032,trim,metal,12)
    elif not deadman:
        b.cyl(0,waist-.022,0,.16,.223,.19,cloth,"plain",12)
        b.cyl(0,waist-.098,0,.221,.23,.033,trim,metal,12)
    if not suit and not deadman:
        for i in range(11):
            var x=.053*(i-5)
            var z=-.229+.084*absf(x)
            var color=Color(e.get("effects",{}).get("cloak",cloth)).lightened(.08 if i%2 else 0.)
            b.beam([x,.159+.018*cos(2*i),z-.075],[x*.74,shoulder,-.073],.089,.058,color,"plain")
            b.ball(x,.158,z-.075,.038,.05,.042,color)
    b.cyl(0,(waist+shoulder)*.5,0,.212*broad,.16,shoulder-waist,plate if armoured else cloth,metal if armoured else "plain",12)
    b.cyl(0,waist+.048,0,.189,.182,.089,BOOT,"plain",12)
    b.box(0,waist+.055,.19,.105,.069,.033,trim,metal)
    b.box(0,waist+.055,.213,.051,.031,.01,BOOT)
    b.ball(.155,waist,.079,.079,.073,.062,"80502b")
    if armoured:
        for i in range(3):
            b.cyl(0,waist+.13+i*.069,0,(.173+.018*i)*broad,(.193+.017*i)*broad,.061,plate,metal,12)
        b.rod([0,waist+.13,.184],[0,shoulder-.008,.222],.012,trim,metal)
    b.cyl(0,neck-.046,0,.124,.222,.099,cloth,"plain",14)
    b.cyl(0,neck+.008,0,.135,.174,.043,trim,metal,14)
    b.ball(.106,neck-.068,.174,.053,.053,.028,trim,metal)
    b.ball(.106,neck-.068,.195,.029,.029,.02,cloth)
    for s in [-1,1]:
        var x=s*.224*broad
        var elbow=Vector3(x+s*.069,shoulder-.204,.052)
        var palm=Vector3(x+s*.063,shoulder-.233,.294)
        if s==1 and (mage or role or suit or scout):
            palm=Vector3(.373,shoulder-.108,.233)
        if deadman:
            palm=Vector3(x,shoulder-.036,.504)
        if child:
            palm=Vector3(s*.088,shoulder-.144,.219)
        if stone:
            palm=Vector3(.335,1.009,.293) if s==1 else Vector3(-.13,.811,.216)
        b.rod([x,shoulder-.037,0],elbow,.072,cloth)
        b.ball(elbow.x,elbow.y,elbow.z,.086,.079,.091,plate if armoured else cloth,metal if armoured else "plain")
        b.rod(elbow,palm,.067,plate if armoured else BOOT,metal if armoured else "plain")
        b.rod(elbow.lerp(palm,.74),elbow.lerp(palm,.86),.071,trim,metal)
        b.ball(palm.x,palm.y,palm.z,.069,.073,.074,MAIL if armoured else skin)
        b.ball(x,shoulder-.043,0,.112,.097,.147,plate if armoured else cloth,metal if armoured else "plain")
        if armoured:
            b.cyl(x,shoulder-.091,0,.138,.148,.029,trim,metal,10)
    if suit and e.get("skin")=="bare":
        b.cyl(0,neck+.01,0,.118,.156,.066,MAIL,metal,12)
        b.cyl(0,neck+.045,0,.105,.105,.016,"101113","plain",12)
    elif suit or stout:
        b.cyl(0,head,0,.154,.15,.269,plate,metal,12)
        b.ball(0,head+.104,0,.153,.129,.157,plate,metal)
        b.cyl(0,head+.069,0,.177,.184,.048,trim,metal,12)
        b.box(0,head+.018,.147,.263,.046,.044,"12161b","plain")
        b.box(0,head-.006,.184,.041,.216,.046,trim,metal)
        for s in [-1,1]:
            if suit:
                for i in range(3):
                    b.box(s*(.042+i*.024),head-.069,.145,.012,.079,.025,"1b1618","plain",0.,0.,s*.104)
            else:
                b.ball(s*.072,head+.014,.167,.019,.014,.013,"a89669")
                for i in range(3):
                    b.ball(s*(.016+i*.046),head-.146,.12,.051,.179-i*.023,.086,"823e2a")
        if suit and e.get("skin")=="steel":
            for s in [-1,1]:
                b.cyl(.114*s,head+.195,0,0,.072,.198,plate,metal,5,0.,-.253*s)
            b.ball(0,head+.001,.187,.072,.051,.12,plate,metal)
    else:
        b.ball(0,head,0,.153,.189,.152,skin)
        b.ball(0,head-.029,.15,.03,.038,.031,skin)
        for s in [-1,1]:
            b.ball(.148*s,head-.009,-.01,.026,.052,.031,skin)
            b.ball(.065*s,head+.009,.14,.017,.018,.011,HAIR)
            b.rod([s*.035,head+.047,.15],[s*.091,head+.057,.125],.009,hair)
            b.ball(s*.083,head-.022,.114,.034,.015,.012,"c69178" if not stone else skin)
            if mage or scout:
                b.ball(s*.143,head-.066,.022,.046,.209,.064,hair)
                b.ball(s*.156,head+.019,-.003,.025,.109,.038,skin,"plain",-.468*s)
        b.rod([-.036,head-.081,.131],[.039,head-.079,.131],.007,"80524b")
        if not deadman:
            b.ball(0,head+.091,-.032,.18,.149,.172,hair)
            for i in range(9):
                var a=i*PI/8
                b.ball(.149*cos(a),head+.107+.034*sin(a),.102*sin(a),.057,.069,.063,hair,"plain",.51)
            if role:
                for i in range(9):
                    var y=absf(i-4)*.02
                    b.ball((i-4)*.029,head-.125+y,.097-y*.14,.034,.07,.065,HAIR)
                for s in [-1,1]:
                    b.ball(.042*s,head-.074,.146,.056,.019,.02,HAIR,"plain",-.34*s)
        if scout:
            b.ball(0,head+.094,-.066,.216,.236,.182,cloth)
            b.cyl(0,head+.311,-.097,.029,.166,.137,cloth,"plain",9)
    if role and e.get("shield",true):
        b.cyl(-.288,.729,.351,.27,.269,.075,BR,"metal",12,PI/2)
        b.cyl(-.288,.729,.398,.234,.236,.035,cloth,"plain",12,PI/2)
        b.rod([-.288,.564,.431],[-.288,.901,.431],.016,GOLD,"metal")
        for s in [-1,1]:
            b.beam([-.288,.82,.435],[-.288+.079*s,.74,.435],.037,.018,CREAM)
    if e.get("hand",{}):
        return
    if role:
        if not stout:
            b.rod([.39,.511,.221],[.397,1.203,.258],.026,"704228","wood")
            b.box(.397,1.169,.258,.283,.164,.144,MAIL,"metal")
            b.box(.397,1.172,.258,.081,.193,.157,BR,"metal")
            for s in [-1,1]:
                b.box(.397+s*.154,1.164,.258,.039,.198,.179,STEEL,"metal")
        else:
            b.rod([.399,.476,.249],[.399,.947,.249],.024,BOOT)
            b.box(.399,.889,.249,.314,.04,.051,BR,"metal")
            b.box(.399,1.235,.249,.086,.697,.046,STEEL,"metal")
            b.cyl(.399,1.626,.249,.004,.062,.126,STEEL,"metal",4)
    elif scout:
        for s in [-1,1]:
            b.rod([.391,.846,.254],[.391,.846+s*.357,.207],.023,K.OAK,"wood")
            b.rod([.391,.846+s*.357,.207],[.391,.846+s*.509,.094],.018,K.OAK,"wood")
        b.rod([.391,.326,.093],[.391,1.356,.093],.004,CREAM)
    elif mage or suit and e.get("skin") in ["steel","bare"]:
        b.rod([.384,.021,.23],[.384,1.54,.23],.023,K.OAK,"wood")
        if mage:
            b.circle(.384,1.51,.23,.106,.015,BR,"metal",false)
            b.ball(.384,1.51,.23,.053,.066,.051,"c6adff","glow")
        else:
            b.cyl(.384,1.602,.23,.0,.073,.334,MAIL,"metal",5)
    if child and e.get("skin")=="brown":
        b.ball(0,.802,.318,.124,.113,.115,"805236")
        b.ball(0,.637,.321,.099,.143,.096,"73452c")
        for s in [-1,1]:
            b.ball(.104*s,.886,.316,.051,.052,.051,"704028")
            b.ball(.041*s,.816,.419,.014,.012,.01,K.INK)

static func spectre(b):
    for i in range(11):
        var a=TAU*i/11
        var x=cos(a)*.17
        var z=sin(a)*.17
        var c=Color("82e3dcac") if i%2 else Color("b5d6e296")
        var tip=Vector3(x*1.39+.124,.082+.18*cos(a*4),z*1.38-.256)
        var waist=Vector3(.067+x*.833,.701,z*.731)
        b.rod(tip,waist,.063,c,"glass")
        b.rod(waist,[x,1.069,z],.07,c,"glass")
        b.rod(tip,tip+Vector3(.088,-.091,-.182),.023,"8bc3c169","mist")
    for s in [-1,1]:
        b.ball(s*.163,1.046,.021,.109,.107,.106,"b7e0e2a8","glass")
        b.rod([.166*s,1.059,.022],[s*.304,.973,.258],.071,"9cdeebb0","glass")
        b.rod([s*.304,.973,.258],[s*.279,1.186,.509],.043,"b3ddedbf","glass")
        for i in range(5):
            b.rod([s*.271,1.186,.509],[s*(.19+.038*i),1.297+.03*cos(i),.636],.013,"d4ffffc0","glass")
        b.ball(s*.151,1.162,-.056,.079,.331,.128,"69838ab7","glass",s*.165)
        b.ball(s*.059,1.277,.146,.033,.021,.013,"234155")
    b.ball(0,1.276,-.081,.202,.212,.184,"678692ad","glass")
    b.ball(0,1.254,.018,.138,.183,.144,"b9dbe2dd","glass")
    b.ball(0,1.191,.147,.031,.046,.009,"284751")
    K.lamp(b.root,Vector3(0,.731,0),Color("74f2eb"),.82,2.66)

static func wolf(b,e):
    var c="6b6e68" if e.get("skin")=="stone" else "545153"
    b.shadow(0,0,1.18,1.67)
    b.ball(0,.445,0,.192,.223,.426,c)
    b.ball(0,.62,.296,.187,.275,.208,c)
    b.ball(0,.817,.419,.186,.173,.212,c)
    b.ball(0,.773,.583,.114,.083,.17,"9b9283")
    b.ball(0,.8,.735,.062,.048,.034,K.INK)
    for s in [-1,1]:
        b.cyl(.129*s,.974,.368,0,.089,.229,c,"plain",5)
        b.ball(.087*s,.841,.574,.014,.013,.018,"d2a24f")
        for t in [-1,1]:
            b.cyl(.12*s,.231,.227*t,.061,.04,.422,c,"plain",7)
            b.ball(.12*s,.052,.227*t+.04,.052,.048,.082,c)
    b.rod([0,.51,-.288],[0,.354,-.628],.077,c)
    b.rod([0,.354,-.628],[0,.091,-.722],.054,c)

static func creep(b,slime):
    var colors=["72694f","817452","453926","436645","556140"]
    for n in range(14):
        var a=n*TAU/14.
        var p=Vector3(cos(a)*.197,.113,sin(a)*.197)
        var q=Vector3(.098,.631,.061)
        b.ball(p.x,.304,p.z,.198,.336,.203,colors[n%5])
        if slime:
            b.ball(p.x,.557,p.z,.153,.148,.134,colors[n%5])
        else:
            var tip=Vector3(cos(a)*.518,1.109+.262*sin(a*4),sin(a)*.526)
            b.rod(q,tip,.053,colors[n%5])
            b.rod(tip,tip+Vector3(.033,.194,.088),.039,colors[n%5])
