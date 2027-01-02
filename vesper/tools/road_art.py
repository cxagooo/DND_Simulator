"""Painted miniatures for the Black Road. All dimensions in five-foot squares.

Export only Vesper geometry. Neither renderer needs adventure-specific code.
"""
from math import cos, sin, pi
from random import Random

BRASS,WOOD,DARK,IRON,CREAM,RED,BLUE="cc9642","93542c","4d3027","45404a","ffe2a4","a8372c","197778"
SIDES=(-1,1)


def xyz(v):
    return [round(f,4) for f in v]


def part(shape,at,c,mat="plain",rot=None,**attrs):
    result=dict(shape=shape,at=xyz(at),color=c,**attrs)
    if mat!="plain":
        result["material"]=mat
    if rot:
        result["rotate"]=xyz(rot)
    return result


def box(at,dims,c,mat="plain",rot=None):
    return part("box",at,c,mat,rot,size=xyz(dims))


def ball(at,dims,c,mat="plain",rot=None):
    return part("ball",at,c,mat,rot,size=xyz(dims))


def cyl(at,diam,h,c,taper=1,mat="plain",rot=None):
    return part("cylinder",at,c,mat,rot,size=xyz((diam,h,diam)),taper=taper)


def rod(a,b,r,c=WOOD,mat="wood"):
    return part("rod",a,c,mat,end=xyz(b),radius=r)


def lamp(x,y,z,r=4):
    return part("light",(x,y,z),"ffad55",energy=2.6,radius=r)


def mesh(vertices,c):
    return part("mesh",(0,0,0),c,vertices=list(map(xyz,vertices)))


def quad(a,b,c,d,color):
    return mesh([a,b,c,a,c,d],color)


def track(parts,period=None,poses=None):
    data={"parts":parts}
    if poses:
        data.update(poses=poses,period=period)
    return data


def caravan():
    # Canvas wagon. Wheel rims, hubs, two drawbars and brass fittings.
    p=[box((0,.62,0),(1.56,.23,2.45),DARK,"wood")]
    for side in SIDES:
        p.append(rod((side*.41,.44,.92),(side*.41,.55,1.67),.052))
        for end in SIDES:
            z=end*.79
            p.extend([cyl((side*.84,.394,z),.78,.119,IRON,1,"metal",(0,0,90)),
                      cyl((side*.911,.394,z),.677,.038,WOOD,1,"wood",(0,0,90)),
                      cyl((side*.974,.394,z),.174,.15,BRASS,1,"metal",(0,0,90))])
            for j in range(4):
                p.append(box((side*.946,.394,z),(.059,.067,.675),DARK,"wood",(j*45,0,0)))
        for j in range(3):
            p.append(box((side*.745,.782+j*.127,0),(.12,.112,2.49),WOOD,"wood"))
            p.append(box((0,.782+j*.127,side*1.174),(1.4,.112,.11),WOOD,"wood"))
        for z in (-1.09,0,1.09):
            p.append(box((side*.825,.91,z),(.064,.46,.085),BRASS,"metal"))
    for j in range(10):
        a,b=j*pi/10,(j+1)*pi/10
        def arc(t,z):return (.84*cos(t),1.126+.78*sin(t),z)
        p.append(quad(arc(a,-1.29),arc(b,-1.29),arc(b,1.29),arc(a,1.29),CREAM if j%2 else "e5be81"))
        for z in (-1.29,-.64,.64,1.29):
            p.append(rod(arc(a,z),arc(b,z),.026,DARK))
    for z in (-1.15,0,1.15):
        p.append(box((0,1.04,z),(1.27,.64,.5),"71402a","wood"))
    return p


def camel():
    hide="b87337"
    p=[ball((0,1.03,-.12),(.71,.78,1.35),hide),
       ball((0,1.36,-.29),(.59,.59,.67),"a46230"),
       rod((0,1.07,.335),(0,1.59,.605),.167,hide,"plain"),
       ball((0,1.6,.592),(.304,.509,.33),hide),
       ball((0,1.855,.732),(.365,.381,.547),"c88647"),
       ball((0,1.809,.95),(.292,.242,.268),"dfa862"),
       rod((0,1.775,.87),(0,1.775,1.071),.019,DARK),
       box((0,1.364,-.256),(.77,.079,.779),RED),
       rod((0,1.719,.559),(0,1.75,.89),.133,"b87233","plain"),
       rod((0,1.17,-.67),(.1,.66,-.88),.034,DARK)]
    for s in SIDES:
        p.extend([ball((s*.132,2.042,.62),(.096,.194,.106),hide,rot=(0,0,-s*23)),
                  ball((s*.164,1.91,.81),(.047,.064,.073),"251910"),
                  rod((s*.15,1.84,.88),(s*.155,1.713,.64),.014,RED),
                  rod((s*.152,1.718,.661),(s*.34,1.12,.24),.012,RED),
                  box((s*.344,1.158,-.226),(.088,.5,.735),BLUE),
                  box((s*.391,1.056,-.226),(.034,.053,.746),BRASS),
                  ball((s*.394,1.123,-.24),(.15,.342,.33),WOOD)])
        for z in (-.54,.285):
            j=z+s*.064
            p.extend([ball((s*.195,.787,z),(.259,.495,.29),hide),
                      rod((s*.193,.88,z),(s*.208,.415,j),.081,hide,"plain"),
                      ball((s*.212,.413,j),(.17,.156,.155),"a56233"),
                      rod((s*.212,.412,j),(s*.213,.088,j+.061),.057,hide,"plain"),
                      ball((s*.214,.08,j+.085),(.178,.151,.26),DARK)])
    return p


def palm():
    p=[]
    for j in range(10):
        p.append(cyl((.15*sin(j*.27),.159+j*.294,0),.362-j*.015,.34,WOOD if j%2 else "a36837",.79))
    leaves=[[],[],[]]
    for i in range(13):
        ang=2.4*i
        reach=1.6-.036*i
        def leaf(a,b,h):
            return [.08+a*cos(ang)-b*sin(ang),h,a*sin(ang)+b*cos(ang)]
        start=leaf(0,0,2.97)
        end=leaf(reach,0,2.13+.113*i)
        ridge=leaf(reach*.49,0,3.16+i*.051)
        for s in SIDES:
            edge=leaf(reach*.44,s*.221,3+i*.049)
            leaves[(i+(s==1))%3].extend([start,edge,ridge,ridge,edge,end])
    for vertices,c in zip(leaves,["2b694a","44895b","8cab4c"]):
        p.append(mesh(vertices,c))
    for i in range(6):
        p.append(ball((.08+.194*cos(i),2.89,.194*sin(i)),(.241,.302,.252),"a74422"))
    return p


def oasis():
    p=[ball((0,-.16,0),(5.91,.58,4.25),"9da675"),
       ball((0,-.108,0),(5.32,.54,3.75),"369694"),
       ball((.21,-.094,.033),(4.74,.561,3.36),"247579")]
    rng=Random(188)
    for j in range(27):
        a=j*2*pi/27
        r=rng.uniform(.35,.82)
        x,z=2.74*cos(a),2*sin(a)
        p.append(ball((x,.093,z),(r,r*.61,r*.91),rng.choice(["b8794b","9b5740","deac64"])))
        if j%4==0:
            for k in range(4):
                p.append(rod((x,.138,z),(x+rng.uniform(-.28,.28),rng.uniform(.4,.91),z+rng.uniform(-.18,.18)),.03,"8b9c43","plain"))
    for j in range(9):
        p.append(ball((1.65*cos(j*2.1),.187,sin(j*.7)),(.37+.18*sin(j),.02,.041),"90ded0","glow"))
    return p


def tent():
    # Cut away the near half of the canopy, leaving the gathering visible.
    p=[box((0,.034,0),(7.88,.056,5.99),"a33d29"),box((0,.077,0),(7.51,.04,5.71),"e5b15f"),
       box((0,.101,0),(7.37,.032,5.56),"843329")]
    for s in SIDES:
        for z in (-2.91,2.91):
            x=s*3.86
            p.extend([cyl((x,1.46,z),.147,2.98,DARK),ball((x,3.007,z),(.254,.351,.254),BRASS,"metal"),
                      rod((x,2.77,z),(x+s*.767,0,z),.023,WOOD),
                      cyl((x,2.71,z),.212,.089,BRASS,mat="metal")])
        p.append(rod((s*3.86,2.77,-2.91),(s*3.86,2.77,2.91),.069))
        for i in range(8):
            z=-2.483+i*.705
            p.append(box((s*3.84,1.474,z),(.053,2.548,.731),BLUE if i%2 else "17515b"))
            p.append(box((s*3.66,.13,z),(.25,.024,.25),BRASS,rot=(0,45,0)))
    for j in range(12):
        x=-3.92+j*.655
        p.append(box((x+.326,1.46,-2.93),(.675,2.717,.063),"9c3628" if j%2 else "c55832"))
        def edge(u,z):return (u,2.664+(4-abs(u))*.295,z)
        p.append(quad(edge(x,-3.21),edge(x+.658,-3.21),edge(x+.658,-1.57),edge(x,-1.57),CREAM if j%2 else RED))
        p.append(rod(edge(x,-1.574),edge(x+.657,-1.574),.042,BRASS))
        p.append(mesh([(x,2.78,2.89),(x+.65,2.78,2.89),(x+.325,2.353,2.94)],[RED,CREAM,BLUE][j%3]))
    p.append(rod((-3.91,2.79,2.898),(3.91,2.79,2.898),.028,DARK))
    for x in (-3.19,3.19):
        p.extend([rod((x,2.78,2.9),(x,2.096,2.9),.017),cyl((x,2.047,2.9),.238,.309,"ffab3a",mat="glow"),
                  cyl((x,2.222,2.9),.34,.133,BRASS,.18,"metal"),lamp(x,1.94,2.9,3)])
    return p


def stall():
    p=[box((0,.399,0),(3.43,.794,1.183),DARK,"wood")]
    for j in range(9):
        x=-1.65+j*.4125
        p.append(box((x,1.985,0),(.415,.102,1.906),BLUE if j%2 else CREAM,rot=(12,0,0)))
        p.append(ball((x,1.755,.91),(.412,.465,.166),BLUE if j%2 else CREAM))
        p.append(ball((x,.903,.047),(.34,.35,.74),[RED,BRASS,"c78645"][j%3]))
    for s in SIDES:
        p.append(rod((1.66*s,0,.21),(1.66*s,1.954,.21),.062))
    return p


def feast():
    p=[cyl((0,.419,0),1.72,.112,WOOD,mat="wood"),cyl((0,.221,0),.68,.419,DARK,.61,"wood")]
    for j in range(5):
        x,z=.553*cos(j*1.257),.553*sin(j*1.257)
        p.append(cyl((x,.49,z),.383,.024,BRASS,mat="metal"))
        for k in range(5):
            p.append(ball((x+.105*cos(k*1.28),.541,z+.105*sin(k*1.28)),(.092,.107,.126),
                          ["847838","cd9045","aa4627","93412f","513023"][j]))
    p.extend([ball((0,.677,0),(.34,.412,.34),BLUE),cyl((0,.873,0),.169,.197,BLUE),
              rod((0,.758,.111),(0,.86,.246),.044,BRASS,"metal")])
    return p


def hsing():
    p=[ball((0,.154,0),(.68,.337,.512),BRASS),ball((.18,.334,.15),(.32,.286,.32),"ffbc46"),
       ball((.22,.291,.301),(.246,.123,.208),"ffc86a")]
    for s in SIDES:
        x=.173+s*.11
        p.extend([ball((x,.352,.258),(.063,.067,.047),"f2edd8"),
                  rod((x,.405,.122),(x+s*.051,.547,.033),.034,CREAM,"plain"),
                  mesh([(s*.073,.212,.146),(s*.411,.487,-.102),(s*.308,.208,-.26),
                        (s*.308,.208,-.26),(s*.411,.487,-.102),(s*.486,.224,-.31)],"d87921"),
                  rod((s*.073,.212,.146),(s*.411,.487,-.102),.02,BRASS,"metal")])
    for i in range(13):
        p.append(ball((.394*cos(2.96+.291*i),.11,.28*sin(2.96+.291*i)),(.208-i*.01,)*3,BRASS))
    return p


def statue():
    p=[cyl((0,.088,0),.82,.164,WOOD),cyl((0,.196,0),.69,.062,BRASS),
       cyl((0,.511,0),.613,.644,"c5793e",.56,"wood")]
    for j in range(3):
        a=j*2*pi/3
        x,z=.175*sin(a),.175*cos(a)
        p.extend([ball((x,.796,z),(.24,.335,.24),"dc9956"),
                  cyl((x,.944,z),.267,.077,BRASS,.79,"metal"),
                  rod((x,.72,z),(x*2,.44,z*2),.043,WOOD)])
    return p


def cloud_palace():
    p=[]
    for i in range(18):
        p.append(ball((3.66*cos(i*2.4),.11*sin(i),1.298*sin(i*2.4)),(2.31,1.18+.42*cos(i),1.927),
                      ["ebe7d5","c1d4dd","dce5df"][i%3]))
    for i,(x,z,h) in enumerate([(-2.26,.49,1.54),(0,-.69,3.38),(1.68,.09,2.56),(.056,.877,1.659),(-1.44,-.91,2.305),(2.47,-.69,1.525)]):
        p.extend([cyl((x,h*.5,z),.854,h,"f7e2bb"),cyl((x,h,z),.939,.149,BRASS,mat="metal"),
                  cyl((x,h+.47,z),1.044,.933,BLUE,.02),
                  rod((x,h+.805,z),(x,h+1.366,z),.017,BRASS,"metal"),
                  mesh([(x,h+1.37,z),(x+.679,h+1.23,z),(x,h+1.111,z)],RED)])
        for side in SIDES:
            p.append(box((x+side*.132,h-.429,z+.399),(.121,.371,.067),"254767"))
    return p


def sandfront():
    rng=Random(765)
    dust=[]
    for i in range(58):
        y=rng.uniform(.216,3.46)
        dust.append(ball((rng.uniform(-7.4,7.4),y,rng.uniform(-.5,.64)),(rng.uniform(1.4,3.02),rng.uniform(1,2.52),1.98),
                         rng.choice(["c38449","d89751","ac6336","edb366"])))
    gusts=[]
    for i in range(44):
        x,y,z=rng.uniform(-7,7),rng.uniform(.141,4),rng.uniform(.88,2.237)
        gusts.append(rod((x,y,z),(x+.21,y+.162,z+rng.uniform(.189,1.613)),.018,"ffc57e","glow"))
    return [track(dust,5,[dict(at=[-.35,0,0]),dict(at=[.35,.201,.44])]),
            track(gusts,1.87,[dict(at=[-.6,.12,0]),dict(at=[.32,0,1.14]),dict(at=[.82,.34,0])])]


def archway():
    p=[box((0,2.698,0),(2,.66,1.998),"9a6951")]
    for s in SIDES:
        p.append(box((s*.951,1.08,0),(.121,2.16,2),"715752"))
    for i in range(9):
        a=pi*i/8
        p.append(box((.947*cos(a),1.649+.784*sin(a),.921),(.338,.366,.322),"d6a769",rot=(0,0,i*22.5)))
    return p


def grille():
    p=[box((x*.228,1.198,0),(.109,2.325,.194),DARK,"wood") for x in range(-4,5)]
    for y in (.378,1.018,1.709,2.12):
        p.append(box((0,y,.037),(1.97,.138,.269),IRON,"metal"))
        for x in (-.674,0,.674):
            p.append(ball((x,y,.172),(.064,.073,.068),BRASS,"metal"))
    return p


def standard():
    p=[rod((0,0,0),(0,3.07,0),.047,DARK),rod((-.807,2.864,0),(.807,2.864,0),.033,BRASS,"metal"),
       box((0,2.055,.081),(1.436,1.578,.059),"60252b"),ball((0,2.19,.142),(.737,.653,.073),CREAM),
       box((0,1.918,.128),(.462,.281,.095),CREAM)]
    for s in SIDES:
        p.append(ball((s*.152,2.196,.182),(.172,.103,.048),DARK,rot=(0,0,s*23)))
        p.append(mesh([(s*.224,1.81,.206),(s*.328,1.921,.206),(s*.46,1.554,.206)],CREAM))
    return p


def log():
    p=[cyl((0,.403,0),.708,3.735,DARK,mat="wood",rot=(0,0,90))]
    for s in SIDES:
        p.append(cyl((s*1.882,.403,0),.604,.051,"d9a762",rot=(0,0,90)))
    for i in range(9):
        a=i*2.39
        p.append(rod((i*.38-1.52,.405,0),(i*.38-1.52,.41+.576*cos(a),.576*sin(a)),.06,IRON,"metal"))
    return p


def hawk():
    p=[ball((0,0,0),(.192,.241,.649),DARK),ball((0,.071,.31),(.21,.249,.279),RED),
       rod((0,.063,.372),(0,-.052,.568),.042,BRASS,"metal")]
    for s in SIDES:
        for j in range(6):
            p.append(mesh([(0,0,.147),(s*(.972-j*.085),.224,.233-j*.125),(.06*s,0,-.271)],RED if j%2 else "642521"))
    return p


def designs():
    d={k:[track(fn())] for k,fn in {
        "wagon":caravan,"camel":camel,"pavilion":tent,"pool":oasis,"market":stall,
        "refreshments":feast,"triune":statue,"portico":archway,"grille":grille,
        "standard":standard,"spikes":log}.items()}
    d["dragon"]=[track(hsing(),3.7,[dict(scale=.97),dict(at=[0,.022,0],scale=1.025)])]
    d["palace"]=[track(cloud_palace(),8,[dict(at=[-.66,0,0]),dict(at=[.62,.18,.031])])]
    d["sandfront"]=sandfront()
    d["hawk"]=[track(hawk(),4,[dict(at=[-.96,0,0],rotate=[0,0,13]),dict(at=[.98,.4,0],rotate=[0,0,-14])])]
    return d


def pine(seed):
    colors=(["355546","417555","639356"],["295448","357360","558456"])[seed%2]
    p=[rod((0,0,0),(0,2.46,0),.113,DARK)]
    for j,c in enumerate(colors):
        p.append(cyl((0,1.321+j*.649,0),1.877-.365*j,1.817,c,.034))
    return p


def dunes(seed,w,h):
    """Border dunes and small wind ripples, in room-local coordinates."""
    rng=Random(seed)
    groups=[]
    for side in SIDES:
        p=[]
        for i in range(h*2):
            x=side*rng.uniform(-.54,1.31)
            z=rng.uniform(-h*.46,h*.46)
            colors=["7f7479","877a77","9c8481"] if h==20 else ["d89345","e3ac68","cb8241","e6b769"]
            p.append(ball((x,-.112,z),(rng.uniform(1,3.25),rng.uniform(.32,.79),rng.uniform(1.41,4.44)),rng.choice(colors)))
        for i in range(62):
            x=side*rng.uniform(.22,min(6,w*.35))
            z=rng.uniform(-h*.483,h*.483)
            p.append(box((x,.015,z),(rng.uniform(.1,.898),.017,.027),"c78449" if i%2 else "f4cc84",rot=(0,14,0)))
        groups.append(dict(at=[0 if side==1 else w-1,h//2],model="assembly",parts=p))
    return groups


def shelter():
    # Sandstone watchtower and crenellations.
    p=[box((0,1.5,0),(2.92,3,2.97),"a76b47"),box((0,3.09,0),(3.23,.229,3.22),"62412f")]
    for s in SIDES:
        for t in SIDES:
            p.append(rod((s*1.27,3,t*1.26),(s*1.27,4.78,t*1.26),.085))
        for j in range(4):
            p.append(box((s*1.468,.49+.653*j,0),(.098,.108,2.93),"dda964"))
        p.append(box((s*.69,2.19,1.49),(.21,.68,.086),"392d2d"))
    for j in range(8):
        p.append(box((j*.401-1.42,4.65,0),(.405,.186,3.69),RED if j%2 else "dfad65",rot=(7,0,0)))
    return p


def campfire():
    p=[cyl((0,.071,0),1.13,.12,"633926"),lamp(0,.83,0,7)]
    for i in range(12):
        p.append(ball((.561*sin(i*.524),.136,.561*cos(i*.524)),(.321,.268,.342),"584039" if i%2 else "865540"))
        p.append(rod((.411*sin(i),.19,.411*cos(i)),(.11*sin(i),.676,.11*cos(i)),.058,DARK))
    return p


def shrine():
    p=[box((0,.143,0),(5.8,.27,4.841),"806347"),box((0,.307,0),(5.42,.071,4.556),"b38250","wood"),
       box((0,1.519,-2.12),(5.377,2.473,.211),DARK,"wood")]
    for s in SIDES:
        p.append(box((s*1.489,3.367,-1.433),(3.486,.187,2.389),"2b5964",rot=(0,0,-s*26)))
        p.append(box((s*2.59,1.523,-.37),(.334,2.485,3.71),WOOD,"wood"))
        p.append(rod((s*2.537,.39,2),(s*2.537,2.799,2),.128))
        p.append(rod((s*2.544,2.79,2),(0,4.01,2),.128))
        p.append(rod((s*.69,1.233,-1.864),(-s*.68,2.46,-1.864),.075,BRASS))
        p.append(box((-s*.658,2.482,-1.793),(.487,.44,.152),"c0c1ac","metal",(0,0,s*38)))
        p.append(lamp(s*1.946,1.393,.308))
    p.extend([box((0,.59,-.67),(2.43,.48,.955),"897364"),
              box((0,.866,-.67),(2.576,.127,1.14),CREAM)])
    return p


def bracers():
    p=[]
    for s in SIDES:
        p.append(cyl((s*.166,.226,0),.296,.422,"825131",.81,"metal"))
        for j in range(3):
            p.append(cyl((s*.166,.055+.169*j,0),.302-.02*j,.028,BRASS,mat="metal"))
        for j in range(6):
            a,b=j*pi/3,(j+1)*pi/3
            p.append(rod((s*.166+.088*sin(a),.224+.102*cos(a),.137),
                         (s*.166+.088*sin(b),.224+.102*cos(b),.137),.012,"79c7c2","metal"))
    return p


def headwrap():
    return [ball((0,1.302,-.018),(.489,.241,.465),CREAM),
            ball((0,1.378,-.025),(.414,.179,.393),"f0cc8b"),
            box((0,1.288,.211),(.318,.061,.083),RED,rot=(0,0,7)),
            ball((0,1.318,.249),(.091,.112,.067),BLUE,"metal")]


def raider():
    p=[]
    for s in SIDES:
        p.append(mesh([(s*.1,1.21,.039),(s*.45,1.409,-.093),(s*.137,1.056,-.036)],"848a43"))
        p.append(ball((s*.09,1.192,.17),(.072,.043,.069),"e2aa38"))
    return p
