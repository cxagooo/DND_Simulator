"""Build the independent, editable first adventure. No renderer or game dependency.

The JSON is the module. Regenerate it only after editing this authoring source.
"""
import json
from pathlib import Path

rooms={}
things={}
def room(key,title,floor,size,intro,theme="manor",angle=30,light="dim"):
    rooms[key]=dict(id=key,name=title,floor=floor,theme=theme,size=size,intro=intro,angle=angle,light=light,decor=[])

def decor(place,model,x,z,**kw):
    rooms[place]["decor"].append(dict(model=model,at=[x,z],**kw))

def item(place,key,name,model,x,z,desc,kind="prop",**kw):
    assert key not in things
    d=dict(id=key,name=name,model=model,kind=kind,room=place,at=[x,z],desc=desc,**kw)
    if kind in ("container","prop") and model not in ("window","mirror","portrait","rug","shield","lantern","banner"):
        d.setdefault("block",True)
    things[key]=d
    return d

def loot(container,key,name,model,desc,**kw):
    assert key not in things
    things[key]=dict(id=key,name=name,kind="item",inside=container,model=model,desc=desc,**kw)

def note(text,to="$room"):
    return dict(op="note",text=text,to=to)

def once(key,*ops):
    return dict(op="once",key=key,ops=ops)

def command(label,*ops,**kw):
    return dict(label=label,ops=ops,**kw)

def edit(key,**kv):
    return dict(op="edit",id=key,set=kv)

def clue(key,dc,text,*ops,**extra):
    return dict(key=key,dc=dc,text=text,ops=ops,**extra)

def entity(key,name,model,hp,ac,hit,dmg,desc,**args):
    return dict(id=key,name=name,model=model,hp=hp,maximum=hp,ac=ac,hit=hit,kind="foe",damage=dmg,desc=desc,**args)

def ambush(key,*enemies):
    return once(key,*[dict(op="spawn_near",entity=v) for v in enemies],dict(op="fight",room="$room"))

def wall_pos(place,side,at):
    w,h=rooms[place]["size"]
    return {"N":(at,0),"E":(w-1,at),"S":(at,h-1),"W":(0,at)}[side]

def link(a,side,i,b,back,j,front="木门",rear="木门",*,model="door",opened=False,style="",locked=None,hide=False,both=False,info=None):
    k=a+"_"+b
    t=b+"_"+a
    for u,v,place,wall,n,name,hidden in ((k,t,a,side,i,front,hide),(t,k,b,back,j,rear,both)):
        d=item(place,u,name,model,*wall_pos(place,wall,n),info if u==k and info else
               {"door":"深色木料，门把手磨得发亮。","stairs":"石阶在阴影里转了个弯。","arch":"拱顶下的光线暗了些。"}[model],
               kind="door",wall=wall,pair=v,open=opened,hidden=hidden)
        if locked:
            d.update(locked=True,key=locked,ac=15,durability=12)
        if style:
            d.update(skin=style)
    return things[k]

def stairs(a,w,i,b,v,j,down=False):
    return link(a,w,i,b,v,j,*((("向下的石梯","向上的石梯") if down else ("向上的石梯","向下的石梯"))),model="stairs",opened=True)

def arch(a,w,i,b,v,j,label="石拱门"):
    return link(a,w,i,b,v,j,label,"石拱门",model="arch",opened=True)

def lamp(place,key,x,z,wall):
    item(place,key,"黄铜壁灯","lantern",x,z,"黄铜罩下的灯芯浸着油。",wall=wall,use="lamp",lit=False)

def window(place,w,i,**opts):
    decor(place,"window",*wall_pos(place,w,i),wall=w,**opts)

def carpet(place,x,z,s=1,yaw=0):
    decor(place,"rug",x,z,scale=s,yaw=yaw)

# 0 · Barovian village. The children are thirty feet away from seat one.
room("street","雾中的村街","巴洛维亚",(12,12),
     "碎石路在脚下变成湿滑的石街。前方约三十尺，一个男孩抱着布偶抽泣，女孩正弯腰哄他。雾从身后漫了上来。","street",-36)
for x in list(range(3))+list(range(9,12)):
    rooms["street"].setdefault("void",[]).extend([[x,z] for z in range(12)])
rooms["street"]["void"].extend([[x,z] for x in range(3,9) for z in range(2)])
for x,z,style,side in [(1,1,"shut","W"),(1,5,"inn","W"),(1,9,"shut","W"),(10,0,"shut","E"),(10,4,"high","E"),(10,9,"shut","E"),(5,0,"shut","N")]:
    if style!="high":
        decor("street","house",x,z,wall=side,skin=style)
for x,z in [(2,3),(9,2),(9,7),(2,11),(8,1)]:
    decor("street","tree",x,z,scale=1 if z!=11 else .73)
decor("street","crate",3,8)
decor("street","cask",3,7)
rooms["street"]["void"]+=[[3,8],[3,7]]
item("street","sign","酒馆招牌","banner",3,6,"一只铁钩吊着染黑的招牌。每刮一阵风，它就磕一下墙。",wall="W",skin="sign")
gone=once("depart",dict(op="remove",id="rose"),dict(op="remove",id="thorn"),note("两个孩子连同布偶一同消失，哭声突然停了。石面上什么也没留下。"))
talk=command("蹲下询问",once("heard",note("「楼下有个怪物。」女孩向高窄的砖宅一指，声音发颤，「我们还有个小弟弟……他还在三楼的婴儿房里。」")))
force_inside=command("动手强行带这个孩子入屋（含抱、扛、拖，不含劝说）",gone,
                     dm_only=True,cost="action",scope="scene",confirm=True,when={"depart":False})
item("street","rose","年长的女孩","villager",5,4,"她一手搭在弟弟肩头，抬眼望你。","npc",scale=.81,skin="blue",commands=dict(ask=talk,force_inside=force_inside),on=dict(attack=[gone]))
item("street","thorn","抱布偶的男孩","villager",4,4,"那团旧布偶被他箍得变了形。","npc",scale=.63,skin="brown",commands=dict(ask=talk,force_inside=force_inside),on=dict(attack=[gone]))
item("street","facade","高窄的砖宅","house",8,4,"铁门后有两盏悬灯。黑漆漆的窗户上方，三楼的阳台连着一对彩玻璃门。",wall="E",skin="high",block=False,offset=[0,0,-2])
room("porch","门廊","一层",(5,4),"门廊的石板上凝着冷雾。铁门和厚橡木门之间，头顶悬着两盏油灯。","stone")
room("foyer","纹章前厅","一层",(5,6),"木地板光洁。墙上挂着几幅历代肖像和一面红底金色风车盾。深处是两扇镶嵌彩玻璃的门。",angle=-36)
gate=link("street","E",4,"porch","S",2,"铁栅门","临街铁门",style="iron",info="砖宅的铁栅门虚掩，门廊中两盏灯都没亮。")
gate["at"]=[8,4]
gate["offset"]=[0,0,.78]
gate["on"]=dict(open=[note("铁铰链发出一声尖响。门内没有动静。")])
lamp("porch","porchlight",0,1,"W")
lamp("porch","porchlight2",4,1,"E")
outer=link("porch","N",2,"foyer","S",2,"橡木外门","橡木外门")
outer["on"]=dict(enter=[dict(op="if",key="depart",then=[],**{"else":[once("fog",edit("rose",hidden=True),edit("thorn",hidden=True))]})])
item("foyer","elder","「老祖宗」肖像","portrait",4,1,"画中老人的银须分作两绺，领口有一枚金质风车别针。",wall="E",skin="elder",portable=True,seconds=180,
     detail="厚厚的清漆有细密的冰裂纹。老人双唇紧抿。画布周围一圈细钉，可以慢慢拆下来。",
     commands=dict(show=command("展示画像",dict(op="perceive",id="$actor",range=20,remember=True,
                text="画布在半空展开。老人留着两绺银须，领口别着一枚小风车。"),
                scope="held",cost="free",confirm=True,seconds=2)),
     on=dict(take=[once("unframed",note("你逐一松开细钉，把画布卷好收进背包。钉眼边有些撕口，人像完好。"),
         edit("elder",seconds=4,skin="canvas",detail="厚清漆上有细密的冰裂纹。画布边缘的钉眼有几处撕裂，老人的脸依然完好。"),
         dict(op="spawn",entity=dict(id="oldframe",name="空画框",model="portrait",skin="empty",room="foyer",at=[4,1],wall="E",desc="一圈露出木色的细孔。")))]))
item("foyer","heraldry","红底风车盾","shield",4,3,"四片金色风叶下是一座磨坊。",wall="E",portable=True)
item("foyer","ancestors","家族群像","portrait",4,4,"高领、绸缎与几双相似的眼睛。",wall="E",skin="family",scale=.74,portable=True)
carpet("foyer",2,2,.82)
window("foyer","W",2)
decor("foyer","desk",0,4,wall="W",scale=.8)
lamp("foyer","halllamp",0,1,"W")
room("hall","红石大厅","一层",(8,8),"墙板一路刻满花与藤。壁炉冷透了，红色大理石旋梯绕向楼上。几扇门通向宅子的两翼。")
link("foyer","N",2,"hall","S",4,"彩玻璃双开门","通往前厅的门",style="glass")
item("hall","panel","藤蔓护墙板","banner",1,0,"藤叶一直攀到顶线。",wall="N",skin="carving",
     clues=[clue("vine",12,"翻卷的叶背下藏有几张扭曲的脸，小蛇正从它们嘴里探出来。",variant="masks")])
item("hall","hearth","壁炉","fireplace",5,0,"炉膛干净得近乎反常。",wall="N",size=[2,1])
item("hall","hanger","衣帽橱","cabinet",7,6,"双门橱镶着细铜条。","container",wall="E")
loot("hanger","cape","黑斗篷","pack","黑呢料，沾着很淡的松木味。",use="wear",hue="211e26")
loot("hanger","hat","高筒礼帽","relic","缎带系在左侧。")
lamp("hall","halllight",0,4,"W")
carpet("hall",4,4,1.23)
window("hall","E",2)
room("hunt","狩猎室","一层",(8,7),"三只狼标本围着皮椅和小圆桌。壁炉上挂着鹿角，帷幔下有两只柜子。")
link("hall","W",6,"hunt","E",4)
for n,(x,z,yaw) in enumerate([(1,0,36),(0,2,80),(6,0,-33)]):
    item("hunt","wolf"+str(n),"狼标本","wolf",x,z,"灰黑皮毛，玻璃眼睛。",yaw=yaw)
item("hunt","locker","带锁的枪柜","cabinet",5,6,"黑铁锁扣。锁舌卡在两块木头之间。","container",wall="S",locked=True,ac=19,durability=5,
     on={"break":[edit("locker",commands={},name="木制枪柜",desc="黑铁锁扣已经断裂。"),
                  dict(op="spawn",entity=dict(id="iron_scrap",kind="item",name="断锁",model="key",at=[5,5],room="hunt"))]},
     commands=dict(pry=command("用银叉撬锁",dict(op="check",to="$actor",label="力量 · 撬锁（叉柄短，劣势）",expr="1d20+2",mode=-1,dc=15,
                        target="locker",success="锁舌弹开了。",failure="叉齿弯曲，锁没有动。",
                        pass_ops=[edit("locker",locked=False,commands={})],fail_ops=[edit("fork",name="弯曲的银叉"),edit("locker",commands={})]),
                        items=["fork"],cost="action",seconds=6)))
for i,name in enumerate(("重弩","轻弩","手弩")):
    loot("locker","bow"+str(i),name,"crossbow","保养良好，木柄泛着油光。",weapon_spec={
        "ranged":True,"damage":["1d10+1","1d8+1","1d6+1"][i],"range":[100,80,30][i],"hit":3,"ammo":"quarrel","two_handed":i!=2})
loot("locker","quiver","弩矢","pack","用细麻绳捆好的弩矢。",tag="quarrel",count=60)
item("hunt","denbar","酒柜","cabinet",7,1,"胡桃木嵌板。","container",wall="E")
loot("denbar","wine","葡萄酒","bottle","封蜡已开。")
item("hunt","cards","牌桌","table",3,3,"绿绒桌布上摆着木杯，几张背扣的纸牌还没有收走。",size=[2,1],skin="gaming")
for x,z,y in [(3,2,0),(3,4,180),(2,3,90),(5,3,-90)]:
    decor("hunt","chair",x,z,yaw=y)
window("hunt","W",4)
carpet("hunt",3,3,.9,90)
def antler_hat():
    # Use the existing hat and the client's standard head socket, even on old clients.
    parts=[dict(shape="cylinder",at=[0,y,0],size=[width,height,width],color=tint)
           for y,width,height,tint in [(.01,.53,.026,"191c22"),(.16,.342,.29,"232633"),
                                      (.069,.351,.073,"752f36"),(.31,.354,.018,"363846")]]
    parts.append(dict(shape="box",at=[-.174,.069,0],size=[.023,.056,.081],material="metal",color="cd9e55"))
    for side in (-1,1):
        beam=[[side*x,y,z] for x,y,z in [(.14,.067,0),(.29,.14,-.02),(.413,.29,-.06),(.48,.443,-.05)]]
        for i in range(3):
            parts.append(dict(shape="rod",at=beam[i],end=beam[i+1],radius=.026-.006*i,color="bd9265"))
            parts.append(dict(shape="rod",at=beam[i+1],end=[side*(.244+i*.084),.30+.132*i,.049],
                              radius=.014-.002*i,color="e5c592"))
    return parts

wear_hat=command("戴上鹿角礼帽",dict(op="attach",id="hat",to="$actor",socket="head"),
                 note("鹿角礼帽戴在头上了。"),scope="carried")
decorate_hat=command("取下壁炉上方的鹿角，装在自己的高筒礼帽上戴好",
    edit("denfire",skin="bare",name="壁炉",desc="壁炉上方的挂钩空了。炉边放着一把火钳。",
         parts=[dict(shape="rod",at=[.82,.1,.35],end=[.87,.84,.28],radius=.018,material="metal",color="474342"),
                dict(shape="rod",at=[.94,.1,.35],end=[.87,.84,.28],radius=.018,material="metal",color="474342")]),
    dict(op="set_room",id="hunt",set=dict(intro=rooms["hunt"]["intro"].replace("挂着鹿角","只剩一只空挂钩"))),
    edit("hat",model="assembly",name="鹿角高筒礼帽",desc="一对鹿角用礼帽的缎带固定在两侧。",
         parts=antler_hat(),commands=dict(wear_hat=wear_hat)),
    dict(op="attach",id="hat",to="$actor",socket="head"),
    dict(op="flag",key="antlers_taken",value=True),
    note("从壁炉上方取下的鹿角用缎带系在原来的高筒礼帽上，帽子已经戴好。"),
    dm_only=True,confirm=True,cost="action",scope="scene",items=["hat"],when={"antlers_taken":False})
item("hunt","denfire","挂鹿角的壁炉","fireplace",3,0,"炉边放着一把火钳。",wall="N",size=[2,1],skin="antlers",
     commands=dict(decorate_hat=decorate_hat))
room("kitchen","厨房","一层",(7,6),"铜锅映着灰天。炉旁有一长排操作台，墙边放着水桶。食品储藏柜的门留了条缝。",angle=-29)
room("dining","长桌餐厅","一层",(9,7),"厚重的红帘挡住了天光。八把高背椅围着长桌，水晶杯和银器整齐排开，盘子却都是空的。")
link("hall","E",4,"dining","W",4)
link("hall","E",1,"kitchen","W",1,"短廊的门","通往大厅的门")
link("dining","N",7,"kitchen","S",5)
item("dining","feast","橡木长桌","table",2,3,"桌上摆着八套餐具。玻璃杯里一滴水也没有。",size=[5,1],skin="feast")
for x in (3,4,5):
    for z in (2,4):
        decor("dining","chair",x,z,yaw=0 if z==2 else 180)
        rooms["dining"].setdefault("void",[]).append([x,z])
for x in (1,7):
    decor("dining","chair",x,3,yaw=90 if x==1 else -90)
item("dining","fork","餐厅银叉","spoon",2,3,"四根细长的叉齿映得出人影。","item",parent="feast",socket="table")
item("dining","hanging","猎狼挂毯","banner",8,2,"猎人披着狼皮围赶兽群。",wall="E")
item("dining","frieze","林鹿浮雕","banner",1,0,"鹿群在林间奔跑。",skin="hunt",wall="N",clues=[clue("prey",12,"被树叶挡住的猎物里，有赤脚奔逃的人。",variant="flee")])
window("dining","N",3)
window("dining","N",5)
carpet("dining",4,3,1.55,90)
item("kitchen","pantry","食品储藏柜","cabinet",6,1,"木板后透出一股甜香。","container",wall="E")
loot("pantry","apple","红苹果","apple","外皮光滑，闻起来很新鲜。",detail="果香只在表皮，果肉尝起来如同湿纸。",use="food")
loot("pantry","bread","面包","relic","漂亮的褐色外皮，尝起来却毫无滋味。",use="food")
item("kitchen","bench","操作台","table",2,2,"刀痕纵横，台面很宽。",size=[3,1],skin="prep")
item("kitchen","tap","清水桶","barrel",1,0,"一桶清水，边上挂着木勺。",use="refill")
item("kitchen","oven","炉台","fireplace",3,0,"铁锅悬在炉架上。",wall="N",size=[2,1],skin="oven")
item("kitchen","lift","传菜梯","cabinet",6,4,"绳子绕过滑轮，狭窄的木箱通往上层。",wall="E")
things["bench"]["commands"]={"feed":command("给画中人喂苹果",note("苹果抵在上唇，画布轻轻一弯。你把「老祖宗」重新卷好，收回自己的背包。"),
            dict(op="give",id="elder",to="$actor"),
            edit("elder",detail="老人的胡须下留着一点苹果汁。画布已晾干，钉眼边缘有几处小小的裂口。"),
            dict(op="memory",id="elder",text="在厨房操作台上喂过苹果，画布随即卷好，由喂苹果的人收回背包。"),
            dict(op="flag",key="fed",value=True),items=["apple","elder"],when={"fed":False},seconds=15)}
window("kitchen","W",4)
for n in range(3):
    wolf="wolf"+str(n)
    things[wolf]["commands"]={"bite":command("把苹果塞进狼嘴",dict(op="attach",id="apple",to=wolf,socket="muzzle"),
             note("苹果被两枚尖牙夹稳了。"),items=["apple"])}

# 6–10 · the quieter second floor
room("upper","家族画廊","二层",(9,7),"红阶尽头是壁炉和一幅全家福。四副狼首盔甲分列两侧。几道门上雕着起舞的年轻人。",angle=26)
stairs("hall","N",3,"upper","S",4)
item("upper","upperfire","大壁炉","fireplace",3,0,"石台上方悬着一幅画。",size=[3,1],wall="N")
item("upper","family","木框全家福","portrait",4,0,"一家五口，背景里有一座小小的磨坊。",wall="N",skin="family",offset=[0,.829,0.1],scale=1.108,fuel=True,
     detail="两个微笑的孩子像极了村口的姐弟。男子抱着襁褓，女子却侧眼瞥着婴儿，神情轻蔑。")
for i,(x,z,yaw) in enumerate([(0,1,78),(0,5,103),(8,1,-67),(8,5,-99)]):
    tag="suit"+str(i)
    item("upper",tag,"狼首板甲","armor",x,z,"狼头盔松松搁在颈甲上，手甲握着一支长矛。",skin="steel",yaw=yaw,ac=15,durability=1,
         on={"break":[edit(tag,skin="bare",name="无盔板甲",desc="领口里面空荡荡的。长矛还立着。"),
             dict(op="spawn_near",anchor=tag,entity=dict(id=tag+"_helm",kind="item",name="狼头盔",model="helm",room="upper",desc="头盔边缘有一处凹陷。")),
             note("金属撞击声在大厅里回荡，狼头盔滚落在地。")]})
for x in [2,6]:
    lamp("upper","wick"+str(x),x,0,"N")
window("upper","S",2)
window("upper","S",6)
carpet("upper",4,3,1.2)
room("servants","仆人房","二层",(6,5),"两张窄床铺着灰毯，床脚各有一只箱子。墙角拉绳通往楼下。")
room("study","书房","二层",(8,7),"房里弥漫着皮革和干墨的味道。桃花心木书桌旁有一把高背椅，满墙的书脊反射微光。")
room("archive","夹室","二层",(5,5),"狭窄的夹室里弥漫着旧纸的酸味。敞开的木箱上压着一副披甲的枯骨。","attic")
room("music","音乐厅","二层",(8,6),"一架大键琴立在铺着彩毯的角落。窗帘旁，壁炉架上的舞者被刻在一段象牙里。",angle=-38)
for r,side,n in (("servants","W",2),("study","E",3),("music","W",4)):
    d=link("upper",side,n,r,"E" if side=="W" else "W",3,"雕花木门","画廊的门",info="旋转的舞者裙角相接。")
    d["skin"]="dance"
    d["clues"]=[clue("dancers",12,"舞者看似搀扶彼此，手指却深深掐进了对方的脖子。",variant="grip")]
for n,x in enumerate((1,4)):
    item("servants","cot"+str(n),"窄床","bed",x,0,"灰毯上没有睡过的压痕。",size=[1,2],skin="simple")
    item("servants","case"+str(n),"床脚箱","chest",x,2,"没有锁。","container",scale=.75)
window("servants","N",3)
item("study","bureau","书桌抽屉","desk",3,3,"上面压着一盏油灯和几张信纸。","container",size=[2,1])
loot("bureau","brass","黄铜钥匙","key","把手上刻着一只小小的风车。")
loot("bureau","paper","信纸","scroll","纸角压着红色蜡封。")
decor("study","chair",4,2)
carpet("study",3,3,1.17,90)
item("study","shelf","高书架","cabinet",5,0,"皮革书脊上压着褪色的金字。",wall="N",skin="books",size=[2,1],opaque=True,
     clues=[clue("spine",13,"一本红色书脊背后连着铁杆，架子与墙间露出窄缝。",dict(op="discover",id="study_archive"),skill="调查",variant="hinge")])
link("study","N",4,"archive","S",2,"书架后的门","活动书架",hide=True)
item("study","studyfire","壁炉","fireplace",7,3,"落地钟滴答走动。",wall="E")
for x in (1,2):
    window("study","N",x)
item("archive","skeleton","枯骨","bones",2,2,"肋骨间还插着几枚断掉的飞镖。",block=False)
item("archive","letters","铁箍木箱","chest",2,1,"箱盖上的机关似乎已经触发。","container")
loot("letters","deed","房契和遗嘱","scroll","杜尔斯特夫妇把宅子、风车和土地留给了萝丝与索恩。")
loot("letters","letter","封蜡信函","scroll","信中人讥讽夫妇献上的生命，拒绝了他们的效忠。",on=dict(take=[dict(op="reveal_all",id="attic_helix"),note("信封里夹着一张草图，标出了阁楼一处向下的暗梯。","$actor")]))
loot("letters","leather","皮革封套","book","一册夹着抄本的黑色皮书。")
item("music","keys","大键琴","piano",4,1,"一排泛黄的琴键。",size=[3,2],commands=dict(press=command("按下一枚键",note("琴槌撞上松弦，木壳里响起一记干涩的嗡鸣。"))))
decor("music","fireplace",7,3,wall="E")
window("music","E",1)
window("music","E",5)
item("music","ivory","象牙舞者","statue",7,3,"一圈旋转的少年少女。",scale=.46,skin="ivory",wall="E",offset=[0,1.06,.166],clues=[clue("ivory",12,"在舞者中间，几具细小的骷髅也手牵着手。",variant="bones")])
item("music","harp","立式竖琴","harp",2,1,"金色琴弦上没有灰。")
for x in [1,3,6]:
    window("music","S",x)
carpet("music",4,3,1.1,90)

# 11–15 · top floor
room("landing","落灰的平台","三层",(8,7),"石梯上最后一级沾满了灰。墙边立着一副黑甲。蛛网从门顶垂到花纹繁复的护墙板上。","dust")
stairs("upper","N",7,"landing","S",4)
item("landing","black","黑色板甲","armor",4,2,"一副积满尘土的全身甲，双手空空。",skin="black",hp=33,maximum=33,ac=18,hit=4,damage="1d6+2",swings=2,init=0,speed=25,dex=0,
     on={k:[once("stir",note("铁指一根接一根握紧，黑甲猛然抬头！"),dict(op="alert",id="black"))] for k in ("near","attack","inspect")})
item("landing","relief","森林浮雕","banner",1,0,"浮雕画着茂密的林地。",wall="N",skin="forest",
     clues=[clue("wood",12,"树枝间吊着小小的身影。",variant="lost"),clue("joint",15,"墙上有一条竖直的缝。",dict(op="discover",id="landing_attic"),
         close_parts=[dict(shape="box",at=[.425,1.319,.233],size=[.006,.817,.016],color="31221d")])])
window("landing","E",4)
room("suite","主卧","三层",(8,7),"暗红帷幔下有一张大床。门边的柜子已经蒙尘，墙上悬着褪色的绣毯。","dust")
room("bath","盥洗室","三层",(5,5),"浴盆和炉具都结着蛛网。铜管里听不到水声。","dust")
room("store","储物间","三层",(4,5),"架上摆着折好的床单、毯子和几块干裂的肥皂。正对门靠着一把扫帚。","dust")
room("bedroom","西侧卧室","三层",(8,6),"床头两边各有一张小桌。衣柜旁挂着穿衣镜，北墙并排开着彩玻璃门和一扇木门。斜照的微光里，浮尘缓缓落下。","dust",135)
room("nursery","婴儿房","三层",(5,5),"罩布从婴儿床的顶架垂下来，一直落到地上。","dust")
room("balcony","临街阳台","三层",(7,4),"冷雾打湿了石栏。三层楼下，街道只剩一条暗线。","terrace")
link("landing","E",2,"suite","W",4)
link("landing","S",1,"bath","N",2)
link("landing","N",3,"store","S",2)
link("landing","W",2,"bedroom","E",3)
link("suite","N",5,"balcony","E",1,"彩玻璃门","东侧玻璃门",style="glass")
link("bedroom","N",3,"balcony","W",1,"彩玻璃双开门","西侧玻璃门",style="glass")
item("suite","bigbed","华盖床","bed",2,0,"帷幔已褪成棕红色。",size=[3,3])
item("suite","jewels","首饰匣","chest",6,4,"匣面嵌有银丝。","container",scale=.62)
loot("jewels","necklace","黄玉项链","relic","抛光的黄玉，细金链。")
loot("jewels","ring","白金指环","coin","内圈有一道刻痕。",count=3)
item("suite","linen","衣柜","cabinet",7,2,"柜门变了形。","container",wall="E")
window("suite","N",1)
window("suite","S",6)
carpet("suite",3,4,1.05,90)
item("bath","tub","铁脚浴盆","basin",0,2,"干涸，盆底有锈斑。",size=[2,2])
item("bath","bathfire","小炉子","brazier",4,3,"只剩碳灰。")
window("bath","W",1)
item("store","broom","旧扫帚","broom",2,0,"干硬的扫帚枝上绕着长长的蛛丝。",hp=17,maximum=17,ac=15,hit=5,init=3,dex=3,damage="1d4+3",swings=2,
     on={k:[once("sweep",note("扫帚从墙边弹了起来，横着拍向你。"),dict(op="alert",id="broom"))] for k in ("near","inspect","attack")})
item("store","laundry","床单架","cabinet",0,1,"折好的床单和几块肥皂。","container",wall="W")
loot("laundry","sheet","床单","pack","一抖就落下厚厚的灰。")
# Wall space deliberately reserved for inspection. No cues on failed or distant observation.
item("bedroom","bed","旧四柱床","bed",0,2,"四根雕花床柱托着褪色的床幔。床铺落满灰尘。",size=[3,2],wall="W",fuel=True,
     detail="褥子已经塌陷，枕边留着窄窄一道未褪的绣边。床底只有断裂的木屑。")
for i,z in enumerate([1,4]):
    item("bedroom","stand"+str(i),"床头小桌","desk",0,z,"窄小抽屉里积了薄尘。","container",wall="W",scale=.79,skin="night")
item("bedroom","wardrobe","木衣柜","cabinet",2,5,"黄铜拉环垂在门板上，门缝里挂着蛛丝。","container",size=[2,1],wall="S",opaque=True,
     exterior="厚木板嵌在榫槽里。铜拉环上有一层很薄的灰。",detail="柜里只有灰尘和蛛网。底板严丝合缝。")
item("bedroom","mirror","穿衣镜","mirror",5,5,"深色木框上缠着常春藤和一串串浆果。",wall="S",
     detail="玻璃蒙着薄雾。叶片压在一起，边缘的漆已经磨白。",
     clues=[clue("berries",12,"有几颗并不是浆果。木雕师连虹膜的细线和瞳孔都刻了出来。",variant="carved",focus="rim",range=10),
            clue("draft",15,"镜后漏出一丝凉风，旁边有一枚凹进去的搭扣。",dict(op="discover",id="bedroom_attic"))])
lamp("bedroom","sconce",0,0,"W")
window("bedroom","W",5)
window("bedroom","N",1)
carpet("bedroom",4,3,1.11)
decor("bedroom","cobweb",7,5,wall="E")
decor("bedroom","cobweb",0,0,wall="N")
ghost=entity("shade","苍白的女子","shade",22,12,4,"3d6","她的手伸向你，目光却越过了你的肩。",init=2,dex=2,speed=50,phase=True,drain=True,
             resist=["weapon","lightning","thunder","fire","cold","acid"],immune=["necrotic","poison"])
nursery=link("bedroom","N",6,"nursery","S",2,"单扇木门","卧室门",info="木板收缩，门框下透出一道黑缝。")
nursery.update(on=dict(open=[once("silence",note("木门转开。身侧忽然浮现出一个年轻女子，她惊恐地伸手抓来。"),
            dict(op="spawn_near",entity=ghost),dict(op="fight",room="$room"))]))
item("nursery","cradle","婴儿床","crib",2,2,"一层黑纱，一层裹布。","container",detail="裹布叠成了婴儿的形状，里面空空如也。")
window("nursery","N",1)
item("balcony","rail","石栏","fence",2,0,"街口已被雾填满。",size=[3,1])

# 16–21 · attic and the way below
room("attic","阁楼走廊","阁楼",(9,6),"风从屋瓦下穿过，吹动蜘蛛网。走廊尽头的一扇木门挂着黄铜锁。","attic")
room("spare","空客房","阁楼",(5,5),"床边的摇椅里坐着一个穿旧裙子的瓷偶。","attic")
room("trunks","旧家具间","阁楼",(7,6),"白布罩着笨重的家具。靠墙的皮箱上留着一圈水渍。","attic")
room("loft","阁楼小卧室","阁楼",(5,5),"这里没有人住的迹象，墙角叠着两床薄被。","attic")
room("children","儿童卧室","阁楼",(7,6),"两张矮床旁，地板上蜷着两副小小的遗骨。一只残破的布偶夹在它们中间。","attic")
room("helix","狭窄旋梯","暗道",(4,5),"木墙内夹着一道狭窄的螺旋楼梯。它向下越过一层又一层，空气越来越潮。","stone")
link("landing","N",6,"attic","S",6,"护墙板后的门","下楼的窄门",hide=True)
link("bedroom","S",6,"attic","S",2,"镜侧暗扣","下楼的夹门",hide=True)
link("attic","W",1,"spare","E",1)
link("attic","N",2,"trunks","S",2)
link("attic","E",2,"loft","W",2)
link("attic","N",6,"children","S",3,"上锁的木门","走廊门",locked="brass")
link("attic","W",4,"helix","E",1,"窄墙门","通往阁楼的门",hide=True)
for n,r in enumerate(("spare","loft")):
    item(r,"lowbed"+str(n),"窄床","bed",1,0,"床脚生了霉斑。",size=[1,2],skin="simple")
    window(r,"N",3)
    decor(r,"cobweb",0,0,wall="W")
item("spare","porcelain","瓷偶","doll",3,2,"一只眼睛已经掉了，眼眶里爬着几根蛛丝。","item")
item("trunks","trunk","旧皮箱","chest",4,1,"霉点沿着箱盖爬了一圈。","container")
loot("trunk","bundle","裹布里的遗骸","bones","裹布上有干涸的暗色痕迹，骨头上有多处刀痕。")
for x,z in [(0,1),(2,3),(6,4),(1,1)]:
    item("trunks","junk%d%d"%(x,z),"旧家具","crate",x,z,"在这堆木料里找不到完好的东西。")
for i,x in enumerate((1,5)):
    item("children","little"+str(i),"小床","bed",x,0,"薄被已经硬得像纸。",size=[1,2],skin="simple")
    item("children","child"+str(i),"小小的遗骨","bones",x+(-1 if i else 1),3,"旧衣服上绣着一个名字。","item",detail=("索恩" if i else "萝丝")+"。衣服里只剩脆弱的骨头。")
item("children","dollhouse","袖珍宅邸","house",3,1,"精细得惊人的砖宅模型，连门廊都与这栋楼一模一样。",scale=.32,skin="high",
     clues=[clue("stairs",15,"模型的墙板可以打开。阁楼西边和卧室镜旁都画着窄梯。",dict(op="reveal_all",id="attic_helix"),
                 dict(op="reveal_all",id="bedroom_attic"),dict(op="reveal_all",id="landing_attic"),skill="调查")],
     on={"inspect":[once("hello",note("窗下传来男孩的抽泣声。「别碰我们的东西……」两个孩子站在床边。"),
            dict(op="spawn",entity=dict(id="guest1",kind="npc",name="女孩的影子",model="villager",skin="blue",at=[0,2],scale=.75,desc="她握紧了弟弟的手。",commands=dict(ask=command("问起怪物",note("她怯生生指向西边。「爸爸妈妈从阁楼西墙后面的楼梯下去。他们没有再来开门。」"),dict(op="reveal_all",id="attic_helix"))))),
            dict(op="spawn",entity=dict(id="guest2",kind="npc",name="男孩的影子",model="villager",skin="brown",at=[6,2],scale=.65,desc="他似乎很怕被留下。")))]})
item("children","toys","玩具箱","chest",5,4,"里面堆满了小玩具。","container")
loot("toys","toy","布偶","doll","缝了两枚纽扣作眼睛。")
decor("attic","cobweb",8,5,wall="S")
decor("attic","cobweb",0,0,wall="W")
carpet("attic",4,3,.85,90)

# 22–38 · selected connected spaces below ground. Sub-areas share a board.
def under(k,title,desc,w=7,h=6,lower=False):
    room(k,title,"地下二层" if lower else "地下一层",(w,h),desc,"crypt")
under("vault","地窖梯口","地面变成夯土。石壁后回荡着低沉的吟唱，像从脚底传来。")
under("crypt","家族墓室","六扇凿刻粗糙的石门围出一间低矮的墓室。门楣上有些名字还能辨认。",9,7)
under("bunks","铺位走廊","石窟两边掏出了几排潮湿的壁龛，铺着散发霉味的草垫。")
under("wellroom","井室","黑色的井口旁垂着一根旧绳。五间小寝室里各放着一只箱子。",9,8)
under("passage","低矮通道","前方地面上积着一层薄土。阴冷的穿堂风贴着靴子掠过。",5,8)
under("mess","地下食堂","长桌和石凳之间散着啃过的骨头。南侧的洞口矮得要弯腰。",8,7)
under("cave","石缝","洞壁上有一层油亮的黏液。缝隙深处偶尔传来砂石滚动的声响。",5,5)
under("crossing","地下岔路","隧道在此交汇，四周的泥土松动，空气里带着腐臭。",8,8)
under("descent","湿滑的石阶","水沿石阶的边缘往下流。越往下，吟唱的字句就越清楚。",5,5)
under("shrine","石像大厅","披着斗篷的男人手托水晶球。一头狼蹲在脚边。",9,7)
under("hatch","木梯尽头","一架木梯通向头顶的石板。凉气从石板边缘漏下来。",4,5)
under("den","地下起居室","吊灯下摆着朽坏的椅子。北墙有一扇平整得出奇的门。")
under("master","地底寝室","墙上悬着一幅赤色图案，床边的旧木箱没有锁。",7,7)
under("relics","圣物廊","两排小龛里陈列着形形色色的旧物。十五尺外，水面映着一道铁栅。",9,7,True)
under("prison","囚室","铁链从墙上垂到地上，有一副脚镣旁还靠着一具枯骨。",7,6,True)
under("port","铁闸前","齐膝的黑水淹没了地面。铁闸后有一条石堤。",5,5,True)
under("ritual","水中祭坛","阴冷的水池围着一座石台。几条锁链悬在石台上方，四周的墙上凿着高大的壁龛。",10,9,True)
rooms["ritual"].update(terrain=dict(water=True,platforms=[
    dict(at=[0,0],size=[10,1],height=.18),dict(at=[0,8],size=[10,1],height=.18),
    dict(at=[0,1],size=[1,7],height=.18),dict(at=[9,1],size=[1,7],height=.18),
    dict(at=[3,3],size=[4,4],shape="octagon",height=.424,color="786457")]),energy=.61,tint="96abcc",fog=.41)
rooms["port"].update(terrain=dict(water=True),energy=.72)
rooms["ritual"]["terrain"]["platforms"][-1]["at"]=[3,2]
for x,z in ((2,1),(7,1),(4,8),(9,6),(0,4)):
    decor("ritual","brazier",x,z,scale=.83)
for i in range(5):
    decor("ritual","rock",1+(i%2),4+i%3,scale=.82)
decor("shrine","brazier",2,1)
decor("shrine","brazier",6,1)
for x,z in ((1,0),(4,0),(7,0),(0,4),(7,5)):
    decor("wellroom","cobweb",x,z,wall="N" if z==0 else "W")
for i,x in enumerate([1,6,7]):
    decor("wellroom","bed",x,2 if i<2 else 5,skin="simple",scale=.79)
for x in (2,4,6):
    decor("bunks","bones",x,1,scale=.78)
for k,r in rooms.items():
    if r["theme"]=="crypt":
        r.setdefault("tint","a6b5c4")
        r.setdefault("energy",.71)
        if k not in ["ritual","port"]:
            decor(k,"cobweb",0,0,wall="W")
stairs("helix","S",2,"vault","N",3,True)["on"]=dict(enter=[once("below",dict(op="milestone",level=2))])
arch("vault","W",3,"crypt","E",3)
arch("vault","E",3,"bunks","W",2)
arch("vault","S",3,"passage","N",2)
arch("bunks","S",3,"wellroom","N",3)
arch("wellroom","W",4,"passage","E",3)
arch("wellroom","S",6,"mess","N",5)
arch("mess","S",5,"cave","N",2)
arch("mess","W",3,"crossing","E",3)
arch("passage","S",2,"crossing","N",3)
arch("crossing","S",3,"descent","N",2)
arch("crossing","W",4,"shrine","E",3)
arch("shrine","N",3,"hatch","S",2)
link("hatch","N",1,"hunt","S",2,"头顶的活板门","地毯下的活板门",style="hatch",both=True)["on"]=dict(open=[dict(op="reveal_all",id="hunt_hatch")])
arch("shrine","W",3,"den","E",3)
link("den","N",3,"master","S",3)
stairs("descent","S",2,"relics","N",4,True)
arch("relics","W",3,"prison","E",2)
arch("relics","S",4,"port","N",2)
link("port","S",2,"ritual","N",6,"沉重的铁闸","铁闸",style="iron",locked="wheel")
link("prison","S",2,"ritual","N",2,"石板门","石板门",hide=True,both=True)
for i,name in enumerate(("无名","瓦尔特","古斯塔夫","伊丽莎白","萝丝","索恩")):
    tid="tomb"+str(i)
    d=item("crypt",tid,name+"墓穴","tomb",[1,4,7][i%3],0 if i<3 else 5,"灰石盖板上的刻痕磨损严重。","container",size=[1,2])
    if i>=4:
        child_id="child"+str(i-4)
        d["commands"]=dict(bury=command("安放遗骨",dict(op="remove",id=child_id),note("凉意散去。仿佛有个孩子在耳边轻轻叹了一口气。"),items=[child_id]))
    if i==3:
        d["on"]=dict(open=[ambush("swarm",entity("swarm","虫群","ooze",11,12,3,"2d4","一团黑色的东西在石面流动。",scale=.6))])
for i,x in enumerate((0,2,4,6)):
    item("bunks","pallet"+str(i),"草铺","bed",x,0,"草席一碰就碎。",size=[1,2],skin="simple")
item("wellroom","well","水井","well",4,3,"井绳放下去很久才触到水。",use="refill",size=[2,2])
for i,(x,z,name,m) in enumerate([(1,1,"一袋银币","coin"),(6,1,"三颗苔藓玛瑙","relic"),(1,6,"黑皮眼罩","pack"),(7,6,"象牙梳","relic"),(7,3,"镀银短剑","sword")]):
    k="chest"+str(i)
    item("wellroom",k,"铁锁箱","chest",x,z,"锁体锈蚀。","container",locked=True,ac=12,durability=6)
    loot(k,"belonging"+str(i),name,m,"一件被遗忘的私人物品。",**({"weapon_spec":{"hit":4,"damage":"1d6+2","element":"silver"}} if m=="sword" else {}))
item("passage","mud","松土","rock",2,5,"地上有层细土。",block=False,scale=.3,radius=0,clues=[clue("pit",15,"尘土下是薄木板，正中是一个深坑。",dict(op="flag",key="pit",value=True))],
     on={"near":[dict(op="if",key="pit",then=[note("你避开了坑口。","$actor")],**{"else":[once("pit",dict(op="check",to="$actor",label="地面塌陷 · 敏捷豁免",dc=10,expr="1d20+1",required=True,success="你滚到坑边，抓住突出的石块。",failure="你擦过木刺，重重撞在坑底。",fail_ops=[dict(op="harm",id="$actor",expr="2d10")]))]})]})
item("mess","darktable","沾着污迹的桌子","table",2,3,"深深浅浅的刀痕纵横交错。",size=[4,1])
for i,x in enumerate((1,3,6)):
    decor("mess","bones",x,2+(i%2)*2)
things["mess_cave"]["on"]=dict(enter=[ambush("coil",entity("coil","石色蠕虫","tendril",27,14,4,"2d6+2","带钩的肢体从石缝中舒展开来。",resist=["weapon"]))])
item("crossing","gravel","松动的地面","rock",3,3,"土里混着细碎的白色石片。",block=False,scale=.48,radius=5,on=dict(near=[ambush("claws",*[entity("ghoul"+str(i),"食尸鬼","ghoul",22,12,4,"2d4+2","带泥的手指上长着黑色指甲。",dex=2) for i in range(4)])]))
item("shrine","lord","高大的石像","statue",4,2,"苍白石料的指缝间托着一颗烟色水晶球。",size=[2,1])
item("shrine","stonewolf","狼像","wolf",3,2,"石制，正仰望身旁的男人。",skin="stone")
item("shrine","orb","水晶球","relic",4,2,"冰冷的烟色水晶。","item",parent="lord",socket="hand",on=dict(take=[ambush("shadows",*[entity("shadow"+str(i),"黑影","shade",16,12,4,"2d6+2","影子贴着地面向你滑动。",phase=True,skin="black") for i in range(5)])]))
item("den","council","小桌","table",2,2,"积了一层白灰。",size=[2,1])
for x in (1,4):
    decor("den","chair",x,2,yaw=90)
things["den_master"]["on"]=dict(open=[ambush("glue",entity("mimic","变形怪","ooze",58,12,5,"1d8+3","门框突然长出一圈利齿。"))])
item("master","double","朽坏的双人床","bed",1,0,"床脚的木头已经发黑。",size=[2,3])
item("master","prize","旧木箱","chest",5,1,"一床破毯子盖着箱盖。","container",on=dict(open=[ambush("couple",*[entity("host"+str(i),"爬出墙壁的死者","ghoul",36,13,5,"2d8+3","残存的衣角绣着金线。") for i in range(2)])]))
loot("prize","medicine","治疗药水","bottle","红色药液里飘着微光。",count=4,use="potion")
loot("prize","spellbook","法术书","book","书脊蒙着黄皮。")
for i,(name,m) in enumerate(zip(("干枯的手","骨刀","青蛙标本","黑羽毛","蝙蝠皮","木偶","干瘪的心脏","铜铃","细小的头骨","布袋","漆黑的匣子","毛发项链","盘起的绳结"),
                                     ("bones","sword","relic","relic","pack","doll","relic","bell","bones","pack","chest","relic","rope"))):
    wall="W" if i<6 else "E"
    x,z=wall_pos("relics",wall,(i+(i>=3)) if i<6 else i-6)
    decor("relics","pillar",x,z,wall=wall,skin="recess",cut=True)
    decor("relics","pillar",x,z,wall=wall,skin="plinth",offset=[0,0,.279])
    rooms["relics"].setdefault("void",[]).append([x,z])
    item("relics","relic"+str(i),name,m,x,z,"陈列在一个浅浅的石龛里。","item",wall=wall,scale=.55,offset=[0,.707,.284])
item("prison","chains","一段松垮的锁链","rope",2,4,"链环碰在墙面上发出空响。",block=False,
     clues=[clue("prisonwall",15,"墙缝里有个小小的把手。",dict(op="reveal_all",id="prison_ritual"),dict(op="reveal_all",id="ritual_prison"))])
item("prison","remains","带镣铐的遗骨","bones",5,5,"一枚金戒指挂在指骨上。",commands=dict(ring=command("取下戒指",once("ring",dict(op="gift",entity=dict(id="gold",model="coin",name="金戒指",kind="item",desc="戒指内侧有细小的齿痕。"))))))
item("port","winch","绞盘","cask",4,2,"泡水的麻绳连着铁闸。",commands=dict(wind=command("转动绞盘",edit("port_ritual",locked=False,open=True),edit("ritual_port",locked=False),note("铁闸被提了起来。"),seconds=12)))
for i,(x,z) in enumerate(((2,2),(7,2),(2,6),(7,6))):
    item("ritual","pillar"+str(i),"石柱","pillar",x,z,"表面平滑，石柱高处有一圈发黑的凹痕。",opaque=True)
for i,x in enumerate((2,6)):
    decor("ritual","brazier",x,7)
mound=entity("heap","蠕动的腐堆","tendril",136,15,7,"2d8+4","潮湿的藤蔓和腐木挤成了巨大的躯体。",swings=2,immune=["lightning"],resist=["cold","fire"],speed=20,dex=-1,scale=1.48,
     on={"defeat":[note("壁龛里的黑影消失了，吟唱戛然而止。","team")]})
item("ritual","altar","石砌祭坛","tomb",4,4,"八角石台上遍布褐色污迹。",size=[2,1],skin="altar",
     on={"near":[once("dais",note("十三道黑影出现在四周的壁龛，同时低吟起来。「必须有一个人死。」"))]},
     commands=dict(refuse=command("拒绝要求，走下石台",dict(op="flag",key="defied",value=True),dict(op="flag",key="free",value=True),note("黑影齐声呼唤一个名字。西侧的腐木开始蠕动。"),ambush("awaken",mound),when={"free":False},confirm=True),
              consider=command("向主持人宣告仪式",dict(op="action",text="我想在祭坛上举行仪式。先问我具体打算怎么做。"),when={"free":False})))
for key,e in list(things.items()):
    if e["kind"]!="door":
        continue
    origin=e["room"]
    dest=things[e["pair"]]["room"]
    if dest=="street":
        e.setdefault("on",{}).setdefault("enter",[]).append(dict(op="if",key="free",
            then=[dict(op="exit_party",text="最后一个人迈出铁门。雾向街道两旁退去，身后的宅子又恢复了寂静。",level=3)],
            **{"else":[note("雾把四周的去路都封住了。")]}))
    elif rooms[dest]["floor"] in ("一层","二层","三层","阁楼") and e["model"]=="door":
        e.setdefault("on",{}).setdefault("enter",[]).append(dict(op="if",key="defied",then=[
            dict(op="check",label="逃离 · 越过摆动的利刃",to="$actor",expr="1d20+1",dc=15,required=True,seconds=0,
                 success="你穿过了刀刃间的空隙。",failure="锋刃从身侧划过。",fail_ops=[dict(op="harm",id="$actor",expr="2d10")])]))
    if e.get("hidden"):
        things[e["pair"]].setdefault("on",{}).setdefault("enter",[]).insert(0,dict(op="discover",id=key))

gear=[dict(name="火绒盒",model="pack",tag="tinder",desc="打火石、一片钢和一团干绒。"),
      dict(name="水袋 · 满",model="bottle",tag="water",desc="皮革水袋，能装一整袋水。"),
      dict(name="麻绳",model="rope",desc="五十尺长的麻绳。"),
      dict(name="火把",model="brazier",count=10,use="torch",desc="点燃后可提供一小时照明。"),
      dict(name="口粮",model="pack",count=10,use="food",desc="腌肉和干粮。"),
      dict(name="金币",model="coin",count=10,desc="旅行用的钱币。")]
def opening(room,pos,**kw):
    return dict(room=room,at=list(pos),gear=gear,by_role={
        "0":[dict(name="轻弩",model="crossbow",desc="双手射击，射程 80 尺。先卸下盾牌再使用。",
                  weapon_spec=dict(ranged=True,hit=3,range=80,damage="1d8+1",ammo="quarrel",two_handed=True)),
             dict(name="弩矢",model="pack",desc="带黑色尾羽的弩矢。",count=20,tag="quarrel"),
             dict(name="丝绳",model="rope",desc="水手随身携带的五十尺丝绳。"),
             dict(name="幸运石",model="rock",desc="海水磨圆的石头。")]},**kw)
starts=dict(main=opening("street",(5,10)),
            foyer=opening("foyer",(2,4)),
            gallery=opening("upper",(4,4)),
            bedroom=opening("bedroom",(6,3),time=957,carry=["elder","fork"],patch={
                "elder":{"seconds":4,"skin":"canvas","detail":"老人嘴边残留着一点苹果汁。画布已经干了，重新卷好放回了包里。"},
                "fork":{"name":"弯曲的银叉"},"landing_bedroom":{"open":True},"bedroom_landing":{"open":True}},
                intro="独立试玩 · 你站在西侧卧室里。床边有两张小桌，衣柜旁悬着穿衣镜。北墙的两扇门都关着。"),
            cellar=opening("vault",(3,2)))
# A separate branch recreates known state just before the bedroom search. It never
# imports a journal, injects a roll, forces a trigger or rewrites a finished table.
from copy import deepcopy
branch=deepcopy(starts["bedroom"])
branch.update(intro="重返第一日 · 15:57。楼下的火已经熄了。你从敞开的门走进西侧卧室，冷光照在落灰的床幔和深色衣柜上。北墙两扇门都关着。",
              flags=dict(depart=True,fed=True,unframed=True,stir=True),worn="cape",
              first_stats={"0":dict(hp=4,slots=0,wrath=1)},first_items=[dict(tag="water",set=dict(name="水袋 · 空",empty=True))])
branch["carry"].extend(["cape","bow0","bow1","bow2","quiver"])
branch["crossings"]=["street_porch","porch_foyer","foyer_hall","hall_dining","dining_kitchen","kitchen_hall",
                     "hall_hunt","hall_upper","upper_landing","landing_store","landing_bedroom"]
branch["patch"].update(rose=dict(removed=True),thorn=dict(removed=True),black=dict(removed=True),
    apple=dict(inside=None,parent="wolf2",room="hunt",at=[6,0],socket="muzzle"),
    ancestors=dict(wall=None,parent="bench",room="kitchen",at=[2,2],socket="table"),
    heraldry=dict(wall=None),family=dict(skin="soot",ruined=True,desc="画面焦黑。湿木纹间还沾着几滴水。"),
    suit0=dict(skin="bare",name="无盔板甲",durability=None,desc="领口里面空荡荡的。"),
    locker=dict(locked=False,durability=None,commands={},name="木制枪柜",desc="黑铁锁扣已经断裂。",open=True),
    hanger=dict(open=True),pantry=dict(open=True),denbar=dict(open=True),
    hat=dict(inside=None,parent="hanger",socket="shelf",room="hall",at=[7,6]),
    bread=dict(inside=None,parent="pantry",socket="shelf",room="kitchen",at=[6,1]),
    wine=dict(inside=None,parent="denbar",socket="shelf",room="hunt",at=[7,1]))
branch["add"]=[dict(model="helm",id="suit0_helm",name="狼头盔",kind="item",room="upper",at=[2,2]),
               dict(model="key",id="iron_scrap",name="断锁",kind="item",at=[5,5],room="hunt"),
               dict(model="portrait",id="oldframe",name="空画框",kind="prop",skin="empty",room="foyer",at=[4,1],wall="E"),
               dict(model="helm",id="black_scrap",name="散落的黑甲",kind="prop",block=False,room="landing",at=[4,4],hue="3b3b44",
                    desc="一地散落的甲片，颈甲已经裂开。")]
for lamp_id in ("porchlight","porchlight2","wick2","wick6"):
    branch["patch"][lamp_id]={"lit":True}
for door_id in ("street_porch","porch_foyer","foyer_hall","hall_kitchen","hall_dining","dining_kitchen","hall_hunt","landing_store"):
    for k in (door_id,things[door_id]["pair"]):
        branch["patch"][k]={"open":True}
starts["reprise"]=branch
for key,title,summary in [
    ("main","雾中的村街","从故事开头出发。石街上，一对姐弟站在雾前，男孩怀里紧紧攥着布偶。"),
    ("reprise","重返 15:57","回到西侧卧室。首席牧师生命 4/10，法术位已空，画布还在包里。接下来重新投骰。"),
    ("bedroom","西侧卧室","独立试玩。满状态进入三层卧室，两扇门依然关着，行囊里已有那幅画。"),
    ("foyer","纹章前厅","从宅邸的第一层开始。镜框般的金色花边围着一排沉默的面孔。"),
    ("gallery","家族画廊","红石阶向上盘旋，壁炉上挂着一幅全家福。适合尝试光源、火势和物件互动。"),
    ("cellar","地窖梯口","跳至地下一层。石壁后传来低沉的吟唱，三处拱门都朝着暗处敞开。")]:
    starts[key].update(name=title,summary=summary)
starts={k:starts[k] for k in ("main","reprise","bedroom","foyer","gallery","cellar")}
module=dict(version=1,id="death_house",title="死亡之屋",default="main",starts=starts,rooms=list(rooms.values()),things=list(things.values()),
            meta=dict(instructions="阴冷的哥特式调查。不要暗示哪件寻常陈设有问题。出现遭遇时以规则引擎的时机为准。尊重物件去向。角色不知幕后真相。主持人可依实况处理未预置的物理互动、谈判、祭坛选择与逃生危险。"))
if __name__=="__main__":
    path=Path(__file__).resolve().parents[1]/"modules"/"death_house.json"
    path.write_text(json.dumps(module,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(len(rooms),"rooms ·",len(things),"entities ·",len(starts),"starts")
