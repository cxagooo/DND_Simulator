extends RefCounted
## Renderer registry. New mesh families are independent of action handling.
const K=preload("res://world/kit.gd")
const J=preload("res://world/joinery.gd")
const F=preload("res://world/furniture.gd")
const V=preload("res://world/village.gd")
const Person=preload("res://world/figures.gd")
const Track=preload("res://world/visual_track.gd")
const Carvings=preload("res://world/carvings.gd")
const PEOPLE=["knight","guard","mage","scout","armor","shade","ghoul","villager","statue","wolf","tendril","ooze"]
const W=K.WOOD
const D=K.INK
const A=K.OAK
const B=K.BRASS
const P=K.BONE

static func bounds(root:Node3D,travel=false)->AABB:
    var bb:AABB=root.get_meta("bounds",AABB())
    for c in root.get_children():
        if c is Node3D and not (c is MultiMeshInstance3D or c is Light3D):
            var local:AABB=bounds(c,travel)
            if not local.has_surface():
                continue
            var child:AABB=c.swept_bounds(local) if travel and c is Track else c.transform*local
            bb=bb.merge(child) if bb.has_surface() else child
    return bb

static func make(root,e,close=false):
    var model=e.model
    var mount=root
    var b=K.new(root)
    if model=="statue" and e.get("skin")=="ivory":
        Carvings.round_dance(b,close and e.get("variant")=="bones")
        b.flush()
    elif model in PEOPLE:
        if e.get("kind","") in ["player","foe","npc"] and not close:
            Person.token(b,e)
            b.flush()
        var figure=K.pivot(root,Vector3(0,.097 if not close else 0.,0))
        figure.name="Figure"
        mount=figure
        if e.get("prone",false) and not close:
            figure.rotation.z=1.36
            figure.position=Vector3(.47,.197,0)
            figure.scale=Vector3.ONE*.715
        var f=K.new(figure)
        Person.build(f,e)
        f.flush()
        if e.get("hand",{}):
            var item=e.hand
            var held=K.pivot(figure)
            var appearance=K.pivot(held)
            make(appearance,item,true)
            var dim=bounds(appearance)
            appearance.position=-dim.get_center()
            var scalar=clampf(.761/maxf(.079,dim.size.length()*.726),.078,1.11)
            held.scale=Vector3.ONE*scalar
            held.position=Vector3(.414,.927,.346)
            held.rotation=Vector3(-.23,.167,-.068)
        if e.get("effects",{}).get("light",false):
            K.lamp(root,Vector3(0,1.38,0),Color("ffde9e"),1.64,4.41)
    else:
        match model:
            "assembly": pass
            "portrait": J.painting(b,e,close)
            "mirror": J.looking_glass(b,e,close)
            "shield": J.shield(b)
            "helm":
                var plate=e.get("hue","87939e")
                b.shadow(0,0,.58,.58)
                b.cyl(0,.151,0,.162,.15,.269,plate,"metal",12)
                b.ball(0,.255,0,.153,.129,.157,plate,"metal")
                b.cyl(0,.219,0,.177,.184,.048,B,"metal",12)
                b.box(0,.169,.147,.263,.046,.044,"12161b")
                b.box(0,.144,.184,.041,.216,.046,B,"metal")
                for s in [-1,1]:
                    b.cyl(.114*s,.346,0,0,.072,.198,plate,"metal",5,0.,-.253*s)
                    for i in range(3):
                        b.box(s*(.043+i*.024),.08,.146,.012,.079,.025,"1b1618","plain",0.,0.,s*.104)
                b.ball(0,.152,.187,.072,.051,.12,plate,"metal")
            "window": J.window(b,e)
            "lantern": J.lantern(b,e.get("lit",false))
            "door": J.door(b,e,close)
            "arch": J.portal(b,false)
            "stairs": J.portal(b,true,e.get("name","").begins_with("向下"))
            "cobweb": J.cobweb(b)
            "chair": F.chair(b)
            "cabinet": F.cabinet(b,e,close)
            "chest": F.chest(b,e)
            "bed": F.bed(b,e)
            "desk": F.desk(b,e)
            "table": F.table(b,e)
            "piano": F.piano(b)
            "crib": F.crib(b,e)
            "fireplace": F.fire_place(b,e)
            "house": V.cottage(b,e)
            "tree": V.tree(b)
            "rug":
                b.box(0,.011,0,2.544,.017,3.774,"382527")
                b.quad(0,.023,0,2.516,3.752,"art:rug",-PI/2)
                for s in [-1,1]:
                    for i in range(62):
                        b.box((i-30.5)*.04,.013,s*1.915,.021,.014,.095+.02*sin(i*7.2),"c3a876")
            "candle": J.candle(b,0,0,0)
            "banner": banner(b,e,close)
            "tomb","pillar","fence","rock","well","basin","brazier": stonework(b,e)
            "shrub","boat","crate","barrel","cask","rack": cargo(b,model)
            _: trinket(b,model)
        b.flush()
    if e.get("parts",[]):
        compose(root,e.parts,close)
    if close and e.get("close_parts",[]):
        compose(root,e.close_parts,true)
    for track in e.get("visuals",[]):
        var layer=Track.new()
        mount.add_child(layer)
        layer.configure(track)
        compose(layer,track.parts,close)

static func compose(root,parts,close):
    var b=K.new(root)
    for p in parts:
        var at=K.vec(p.at)
        var angles=K.vec(p.get("rotate",[0,0,0]))*PI/180.
        var shape=p.shape
        var size=K.vec(p.get("size",[1,1,1]))
        var color=p.get("color","ffffff")
        var mat=p.get("material","plain")
        b.transform(at,angles.y,angles.x,angles.z)
        match shape:
            "mesh":
                var surface=SurfaceTool.new()
                surface.begin(Mesh.PRIMITIVE_TRIANGLES)
                surface.set_smooth_group(-1)
                # Godot and Three.js have opposite winding conventions.
                for j in range(0,p.vertices.size(),3):
                    for i in [0,2,1]:
                        surface.add_vertex(K.vec(p.vertices[j+i]))
                surface.generate_normals()
                var custom=MeshInstance3D.new()
                custom.mesh=surface.commit()
                custom.set_meta("bounds",custom.mesh.get_aabb())
                custom.transform=b.offset
                var paint=StandardMaterial3D.new()
                paint.albedo_color=Color(color)
                paint.cull_mode=BaseMaterial3D.CULL_DISABLED
                paint.metallic=.68 if mat=="metal" else 0.
                paint.roughness=.31 if mat=="metal" else .83
                if mat=="glow":
                    paint.emission_enabled=true
                    paint.emission=Color(color)
                custom.material_override=paint
                root.add_child(custom)
            "box":
                b.put("box",Vector3.ZERO,size,color,mat)
            "ball":
                b.put("ball",Vector3.ZERO,size*.5,color,mat)
            "cylinder":
                var type="c_18_%.3f_1.000"%float(p.get("taper",1.))
                b.put(type,Vector3.ZERO,Vector3(size.x*.5,size.y,size.z*.5),color,mat)
            "rod":
                b.offset=Transform3D.IDENTITY
                b.rod(at,K.vec(p.end),p.radius,color,mat)
            "light":
                K.lamp(root,at,Color(color),float(p.energy),float(p.radius))
            "model":
                var group=K.pivot(root)
                group.transform=b.offset
                group.scale=Vector3.ONE*float(p.get("scale",1.))
                make(group,{"model":p.model,"skin":p.get("skin","")},close)
            "picture":
                if FileAccess.file_exists("res://art/"+p.image+".png"):
                    b.quad(0,0,0,size.x,size.y,"art:"+p.image,0.,0.,Color(color))
                else:
                    b.box(0,0,0,size.x,size.y,.012,"804537","wood")
    b.flush()

static func banner(b,e,close):
    match e.get("skin",""):
        "sign":
            b.box(0,.921,-.187,.084,1.847,.095,D,"wood")
            b.rod([0,1.852,-.266],[0,1.852,.593],.033,B,"metal")
            b.rod([0,1.842,.251],[0,1.619,.251],.029,B,"metal")
            b.box(0,1.47,.235,.733,.494,.112,W,"wood")
            J.frame(b,0,1.47,.306,.721,.462,B,.027,.032)
            J.windmill(b,0,1.453,.346,.294)
        "carving","forest","hunt":
            b.box(0,1.318,.066,1.258,.924,.124,W,"wood")
            J.frame(b,0,1.318,.164,1.224,.918,A,.082,.057)
            for s in [-1,1]:
                var prev
                for i in range(26):
                    var x=(i-12.5)*.044
                    var p=Vector3(x,1.33+s*.17*sin(i*.311),.195)
                    if i:
                        b.rod(prev,p,.019,A,"wood")
                        if i%3==1:
                            J.ivy(b,p.x,p.y,.217,s*1.124,.152)
                    prev=p
            var variant=e.get("variant","") if close else ""
            if variant=="masks":
                Carvings.masks(b)
            Carvings.procession(b,e.skin,variant)
        _:
            b.box(0,1.329,.077,1.225,1.746,.049,K.RED)
            J.frame(b,0,1.329,.109,1.141,1.654,B,.025,.018)
            b.rod([-.804,2.188,.063],[.804,2.188,.063],.032,A)
            J.windmill(b,0,1.294,.138,.727)
            for j in range(24):
                b.cyl((j-11.5)*.05,.426,.08,.019,.013,.149,B,"metal",5)

static func cargo(b,m):
    b.shadow(0,0,1.357,1.291)
    match m:
        "shrub":
            for n in range(11):
                var a=n*TAU/11.
                b.ball(.283*sin(a),.214+.087*sin(n),.272*cos(a),.235,.257,.214,"435943")
        "boat":
            for i in range(7):
                b.box(0,.19+i*.066,0,1.317+i*.117,.078,.46+i*.069,A,"wood")
            b.box(0,.654,0,1.876,.047,.807,D)
            for i in [-1,1]:
                b.box(i*.454,.696,0,.202,.058,.864,A,"wood")
        "rack":
            for s in [-1,1]:
                for t in [-1,1]:
                    b.box(s*.464,.779,t*.266,.046,1.555,.049,D,"wood")
            for i in range(5):
                b.box(0,.107+i*.36,0,1.02,.051,.568,A,"wood")
        "crate":
            b.box(0,.414,0,.84,.826,.84,A,"wood")
            for s in [-1,1]:
                for j in [-1,1]:
                    b.box(0,.418+j*.366,s*.414,.86,.106,.062,W,"wood")
                    b.box(.383*j,.431,.423*s,.086,.831,.064,W,"wood")
                b.beam([-.363,.105,s*.433],[.367,.738,s*.433],.083,.062,W)
        _:
            b.cyl(0,.241,0,.387,.337,.459,A,"wood",14)
            b.cyl(0,.679,0,.337,.387,.444,A,"wood",14)
            for i in range(14):
                var a=i*TAU/14
                var x=cos(a)
                var z=sin(a)
                b.rod([x*.329,.059,z*.329],[x*.389,.452,z*.389],.013,D)
                b.rod([x*.389,.452,z*.389],[x*.333,.889,z*.333],.013,D)
            for y in [.096,.415,.808]:
                var r=.344+.063*sin(y*3.36)
                b.cyl(0,y,0,r,r,.051,K.IRON,"metal",14)
            b.cyl(0,.917,0,.323,.323,.022,"604331" if m=="cask" else "425d6a","metal",14)

static func stonework(b,e):
    var col="837c73"
    var m=e.model
    b.shadow(0,0,1.421,1.441)
    match m:
        "pillar":
            if e.get("skin")=="recess":
                b.box(0,1.044,-.046,.86,.911,.076,"232734")
                b.cyl(0,1.482,-.046,.421,.421,.076,"232734","plain",22,PI/2)
                for s in [-1,1]:
                    for i in range(4):
                        b.box(s*.414,.781+i*.201,.057,.133,.194,.218,col if i%2 else "6c6869")
                    b.box(s*.414,1.488,.086,.179,.087,.273,"998668")
                J.arch(b,0,1.509,.082,.407,.129,"726c64",true)
                J.windmill(b,0,1.472,.021,.268)
                return
            if e.get("skin")=="plinth":
                b.box(0,.312,0,.846,.557,.483,"595966")
                for y in [.058,.557,.626]:
                    b.box(0,y,0,.928,.091,.567,col if y!=.557 else "746756")
                b.box(0,.688,0,.786,.033,.469,"73343c")
                b.box(0,.311,.244,.443,.173,.02,"302d32","metal")
                J.frame(b,0,.31,.256,.39,.132,B,.018,.021,"metal")
                return
            b.cyl(0,1.219,0,.214,.255,2.441,"76726f")
            for y in [.121,2.343]:
                b.box(0,y,0,.756,.228,.771,col)
                b.cyl(0,.3 if y<1 else 2.167,0,.32,.34,.091,"666163")
        "tomb":
            var altar=e.get("skin")=="altar"
            for i in range(4):
                var span=.077 if i==1 else .018*i
                var x=.932+span
                var z=1.804+span
                b.box(0,.101+i*.197,0,z if altar else x,.192,x if altar else z,col if i%2 else "696262")
            if altar:
                b.cyl(0,.833,0,.37,.35,.056,"4b2627")
                for s in [-1,1]:
                    b.rod([.57*s,1.121,0],[.57*s,2.558,0],.018,K.IRON,"metal")
                    b.circle(.57*s,1.051,0,.102,.02,K.IRON,"metal",false,14)
            else:
                b.box(0,.807,-.237,.118,.028,.814,"403f3f")
                b.box(0,.81,-.347,.514,.029,.113,"403f3f")
        "well":
            for i in range(15):
                var a=i*TAU/15.
                b.box(.581*sin(a),.343,.581*cos(a),.254,.67,.207,col if i%2 else "6f6664","plain",a)
                b.box(.581*sin(a),.715,.581*cos(a),.274,.121,.248,"9d9381","plain",a)
            b.cyl(0,.201,0,.54,.549,.055,"142632")
            for s in [-1,1]:
                b.box(s*.678,1.153,0,.101,.914,.113,W,"wood")
            b.rod([-.772,1.436,0],[.843,1.436,0],.091,A)
            b.rod([0,1.436,0],[0,.187,0],.022,K.TRIM)
        "brazier":
            b.cyl(0,.336,0,.088,.19,.591,K.IRON,"metal",9)
            b.cyl(0,.622,0,.28,.111,.24,B,"metal",10)
            for i in range(7):
                b.ball(sin(i)*.114,.784,cos(i)*.127,.067,.109+.065*sin(i*3),.083,"ffc367","glow")
            K.lamp(b.root,Vector3(0,1,0),Color("f99454"),.7,2.8)
        "fence":
            for y in [.269,.657]:
                b.box(0,y,0,2.831,.137,.162,col)
            for i in range(8):
                b.box((i-3.5)*.372,.357,0,.132,.711,.146,"766b5c")
        "basin":
            b.box(0,.33,0,1.61,.45,1.162,"54474a","metal")
            b.box(0,.584,0,1.719,.096,1.231,"897669","metal")
            b.box(0,.631,0,1.51,.056,1.066,"4d494a","metal")
            for s in [-1,1]:
                for t in [-1,1]:
                    b.ball(s*.676,.084,t*.451,.121,.123,.088,B,"metal")
        _:
            for j in range(7):
                b.ball(sin(j)*.243,.091,cos(j)*.232,.146,.117+.071*cos(j*2),.16,col)

static func trinket(b,m):
    b.shadow(0,0,.814,.718,.021)
    match m:
        "apple":
            for s in [-1,1]:
                b.ball(.065*s,.156,0,.118,.142,.149,"af2921")
            b.rod([0,.232,0],[.052,.375,0],.014,W)
            b.ball(.112,.339,0,.083,.021,.053,"547342","plain",.36)
        "key":
            b.circle(-.144,.048,0,.078,.02,B,"metal",true,15)
            b.rod([-.081,.046,0],[.212,.046,0],.023,B,"metal")
            for x in [.139,.191]:
                b.box(x,.049,.042,.033,.042,.097,B,"metal")
        "coin":
            for i in range(8):
                b.cyl(.038*cos(i),.025+i*.033,.028*sin(i),.143,.143,.03,K.GOLD,"metal",18)
        "book":
            F.book(b,0,.003,0,.122,K.RED)
        "spoon":
            b.rod([0,.03,-.31],[0,.05,.145],.019,K.SILVER,"metal")
            b.box(0,.052,.121,.14,.022,.044,K.SILVER,"metal")
            for i in range(4):
                b.rod([(i-1.5)*.037,.049,.113],[(i-1.5)*.037,.079,.273],.01,K.SILVER,"metal")
        "crossbow":
            b.box(0,.086,0,.086,.089,.864,W,"wood")
            for x in [-.373,.373]:
                b.beam([x,.112,.117],[0,.112,.321],.04,.033,A)
                b.rod([x,.112,.117],[0,.151,-.176],.007,P)
        "rope":
            for i in range(5):
                b.circle(0,.04+i*.037,0,.256-i*.004,.027,"b5905b","plain",true,19)
        "scroll":
            b.cyl(0,.083,0,.082,.082,.537,P,"plain",14,0,PI/2)
            b.cyl(0,.083,0,.088,.088,.059,K.RED,"plain",14,0,PI/2)
        "sword","hammer":
            b.rod([0,.079,-.407],[0,.079,.184],.029,A)
            if m=="sword":
                b.box(0,.089,.119,.078,.046,.781,K.SILVER,"metal")
                b.box(0,.089,-.256,.288,.067,.059,B,"metal")
            else:
                b.box(0,.105,.187,.312,.195,.167,K.IRON,"metal")
        "broom":
            b.rod([0,.13,0],[.32,1.19,0],.023,A)
            for i in range(12):
                b.rod([sin(i)*.151,.03,cos(i)*.149],[.063,.328,0],.022,"a8895a")
            b.cyl(.046,.224,0,.077,.078,.052,D)
        "bottle":
            b.cyl(0,.18,0,.127,.146,.329,"33716b","metal")
            b.cyl(0,.369,0,.055,.125,.068,"33605c","metal")
            b.cyl(0,.46,0,.051,.049,.126,"40695c","metal")
            b.cyl(0,.536,0,.047,.046,.039,A,"wood")
            b.cyl(0,.206,0,.139,.143,.111,P)
        "harp","violin":
            b.beam([-.408,.101,0],[.557,.206,0],.156,.091,A)
            b.beam([.504,.161,0],[.259,1.387,0],.127,.14,A)
            b.beam([-.364,.12,0],[-.404,1.549,0],.091,.14,B,"metal")
            b.beam([-.401,1.51,0],[.272,1.341,0],.117,.12,A)
            for i in range(14):
                b.rod([-.32+i*.043,.147,0],[-.32+i*.043,1.48-i*.011,0],.006,K.GOLD)
        "bones","doll":
            var col=P if m=="bones" else "795734"
            b.ball(0,.171,-.234,.123,.136,.13,col)
            for s in [-1,1]:
                b.ball(s*.045,.243,-.134,.031,.033,.035,D)
                b.rod([0,.09,-.043],[s*.246,.084,.146],.023,col)
                b.rod([0,.09,.193],[s*.159,.058,.461],.026,col)
            b.rod([0,.116,-.171],[0,.09,.209],.042 if m=="bones" else .117,col)
            for i in range(5):
                b.rod([-.109,.134,-.028+i*.032],[.106,.134,-.028+i*.032],.014,col)
        "pack":
            b.box(0,.181,0,.52,.331,.3,A,"wood")
            b.box(0,.299,.151,.525,.176,.039,W,"wood")
            for s in [-1,1]:
                b.box(.149*s,.198,.144,.047,.339,.073,D)
                b.box(.149*s,.191,.193,.066,.043,.023,B,"metal")
        "bell":
            b.cyl(0,.201,0,.096,.263,.348,B,"metal")
            b.circle(0,.405,0,.062,.024,B,"metal",false,16)
        _:
            b.cyl(0,.068,0,.081,.173,.121,B,"metal",11)
            b.ball(0,.231,0,.141,.141,.141,"559194","metal")
