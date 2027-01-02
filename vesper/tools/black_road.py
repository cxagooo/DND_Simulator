"""Rebuild the standalone DDAL05-02 board and public performance notes."""
from pathlib import Path
import json
import sys
from random import Random

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools import road_art as art
from tools import road_party
from server.tools import validate

MODULE=ROOT/"modules"/"black_road.json"
VOICES=ROOT/"modules"/"voices"/"black_road.json"
SAND=["e1ac68","e6b46d","e0aa64","dfa765","e9b971"]
TRAIL=["b67a46","ad7042","b87c49","bc824a"]
EARTH=["8a6b4f","816346","947454","886548"]
GRASS=["637040","748247","6a793e","77894d"]
OPENING="帐外有人吆喝着给骆驼上鞍。一个留着两撇长胡子的半精灵把水壶推过矮桌。肩头那条金鳞小龙嗅了嗅空气，翻了个身，又睡了。半精灵压低声音。“阿扎姆。四个钟头后我得动身。先说说，你们谁走过沙漠？”"
SITES={
    "oasis":("维尔希尔绿洲","商站","商队在绿洲补给。见面地点在条纹大帐下，远处传来驼铃。",20,16,14,4.7),
    "camp":("月下营地","埃诺奥克","四周沙丘在月色下泛白，风一停，连火堆里木头的爆裂声都格外清楚。",16,20,12,3.1),
    "road":("黑路 · 会车","埃诺奥克","迎面有一行人走来，风把他们斗篷的下摆吹向一边。",16,22,11,3.7),
    "gale":("黑路 · 云影","埃诺奥克","一阵风扯紧骆驼的缰绳。地平线上的白云在迅速变大，云上露出了旗杆和塔尖。",16,22,11,8.7),
    "gate":("峡谷关卡","沙漠西缘","两侧岩壁之间横着一道城墙。垛口上盔甲林立，一面破旗正被风扯得猎猎作响。",16,20,4,8.8),
    "ridge":("灰峰山麓","灰峰山脉","路从两道碎石坡之间直向上爬。车辙一路延伸到坡顶，消失在树林里。",16,20,9,10.4),
    "parnast":("帕纳斯特","镇口","屋檐下挂着成捆的干草。有人闻声走到窗前，隔着木窗打量从沙漠里来的客人。",20,18,16,5.6),
}
# x,z refer to the north-west (top-left) footprint corner, even when facing back.
# Wagon pairs and animals face inward on the original camp plate.
STOPS={
    "oasis":([(2,12),(6,12),(11,12),(15,12)],[5,3],[5,6]),
    "camp":([(3,4),(9,4),(3,11),(9,11)],[8,9],[7,11]),
    "road":([(4,9),(10,9),(4,16),(10,16)],[7,7],[8,8]),
    "gale":([(4,9),(10,9),(4,16),(10,16)],[7,8],[8,9]),
    "gate":([(4,12),(8,12),(10,15),(6,17)],[8,9],[7,10]),
    "ridge":([(4,17),(10,17),(1,17),(13,17)],[7,17],[8,18]),
    "parnast":([(3,10),(14,10),(3,15),(14,15)],[9,8],[10,9]),
}


def formation(room):
    wagons,azam,player=STOPS[room]
    marks={"azam":azam+[15]}
    for i,(x,z) in enumerate(wagons):
        inward=room=="camp" and i<2
        yaw=0 if inward else 180
        marks[f"cart{i+1}"]=[x,z,yaw]
        for j in range(2):
            cx,cz=x+j,z+(3 if inward else -2)
            # At the bottleneck and foot of the slope, livestock are unhitched.
            if room=="gate":
                cx,cz=[(4,10),(5,10),(8,10),(9,10),(2,10),(3,10),(6,15),(7,15)][i*2+j]
            if room=="ridge":
                cx,cz=x+j,15
            marks[f"camel{i*2+j+1}"]=[cx,cz,yaw]
        if i:
            marks[f"driver{i}"]=[x-1 if x>7 else x+2,z+1,15]
    for i,(dx,dz) in enumerate([(0,0),(-1,0),(0,1),(-1,1),(1,0),(1,1),(0,-1)],1):
        marks[f"p{i}"]=[player[0]+dx,player[1]+dz]
    if room=="gate":
        marks.update(driver1=[9,15,15],driver2=[9,16,15],driver3=[8,18,15])
        for i,(x,z) in enumerate([(7,10),(6,10),(7,11),(6,11),(7,12),(6,12),(7,13)],1):
            marks[f"p{i}"]=[x,z]
    if room=="ridge":
        marks.update(driver1=[12,17,15],driver2=[3,18,15],driver3=[12,19,15],p7=[9,17])
    if room=="camp":
        marks["p6"]=[6,10]
    if room=="gale":
        marks["p6"]=[8,11]
    return dict(room=room,marks=marks)


def setting(k):
    name,floor,intro,w,h,angle,height=SITES[k]
    land=dict(colors=SAND,road=[5,11],road_colors=["d0995e","d29c5e","d6a166"],skyline=height)
    r=dict(id=k,name=name,floor=floor,map_level=k,size=[w,h],theme="wilds",intro=intro,angle=angle,
           terrain=dict(land=land),decor=[],light="bright",energy=1.06,tint="ffe4b5")
    if k in ("camp","gale","road"):
        r["decor"]=art.dunes(h,w,h)
    if k=="camp":
        r.update(light="dim",energy=.47,tint="8da9ff")
        land.update(colors=["96868a","9f8e8b","a49590"],road_colors=["978383","9d8885"])
    if k=="gale":
        r.update(energy=.84,tint="fed19a")
    if k=="oasis":
        land.update(road=[8,11])
        for x,z,s in [(12,2,1.15),(18,1,1.31),(15,5,.82),(1,7,.82),(9,2,1.14),(18,10,1.11)]:
            r["decor"].append(dict(model="assembly",at=[x,z],scale=s,parts=art.palm()))
    if k=="gate":
        land.update(road=[6,10],colors=["b7774a","c7834b","cd9558"],up="W",pitch=57)
        # Plate 29. West is up. The eastern notch and southern dogleg are not doors.
        boundaries=[(0,4,4,12),(4,8,6,12),(8,10,2,12),(10,12,2,10),
                    (12,14,4,10),(14,16,4,14),(16,18,6,12),(18,20,4,9)]
        platforms=[]
        rng=Random(908)
        for a,b,left,right in boundaries:
            for x,width in ((0,left),(right,16-right)):
                platforms.append(dict(at=[x,a],height=8,size=[width,b-a],color="ba7146"))
                # Horizontal seams are mineral strata. Keep the playing surface flat.
                p=[]
                for i in range(7):
                    p.append(art.box((0,-.39-i*1.102,0),(width+.076,.112+rng.random()*.32,b-a+.079),
                                     rng.choice(["bc794a","d99b60","a95635","c08754"])))
                for i in range(width*2):
                    u=rng.uniform(-.4,.4)*width
                    v=rng.uniform(-.36,.36)*(b-a)
                    s=rng.uniform(.32,1.31)
                    p.append(art.box((u,.06,v),(s,.43*s,s*.86),rng.choice(["ba6b41","ce8a54","de9c61"]),rot=(9,i*22,11)))
                r["decor"].append(dict(at=[x,a],size=[width,b-a],model="assembly",parts=p))
        for x in (6,10):
            platforms.append(dict(at=[x,6],size=[2,2],height=3,color="95634c"))
        r["terrain"]["platforms"]=platforms
    if k=="ridge":
        # Four level rows, fourteen on a 1:2 incline, two level at the foot.
        land.update(colors=EARTH,road=[6,10],road_colors=TRAIL,up="W",profile=[min(7,max(0,(18-i)*.5)) for i in range(21)])
        rng=Random(908)
        for x in range(16):
            if 6<=x<10:
                continue
            for z in (0,2):
                r["decor"].append(dict(model="assembly",at=[x,z],parts=art.pine(x+z),scale=round(rng.uniform(.62,1.08),2),yaw=rng.randrange(180)))
            for z in range(4,18):
                if rng.random()<.38:
                    r["decor"].append(dict(model=rng.choice(["rock","shrub"]),at=[x,z],
                                           scale=round(rng.uniform(.31,.9),2),yaw=rng.randrange(180)))
    if k=="parnast":
        land.update(colors=GRASS,road_colors=TRAIL,road=[7,13])
        for x,z,s in [(17,3,1.24),(1,3,.7),(2,7,.81),(17,8,.72)]:
            r["decor"].append(dict(model="house",at=[x,z],scale=s))
        for x,z in [(1,1),(4,4),(15,1),(12,6),(18,10),(1,13),(5,2)]:
            r["decor"].append(dict(model="assembly",at=[x,z],parts=art.pine(x+z)))
    return r


def build():
    places={k:formation(k) for k in SITES}
    artbook=art.designs()
    pieces=[]
    def put(tag,name,model,room=None,at=None,*,kind="prop",desc="",tasks=(),**kw):
        obj=dict(id=tag,name=name,model=model,kind=kind,**kw)
        if desc:
            obj["desc"]=desc
        if room:
            obj.update(room=room,at=list(at))
        if model in artbook:
            obj.update(model="assembly",layers={"base":model})
        if tasks:
            obj["commands"]={f"act{i}":dict(label=t) for i,t in enumerate(tasks)}
        if "hp" in obj:
            obj["maximum"]=obj["hp"]
        pieces.append(obj)
        return obj

    def person(tag,name,model,room,at,**kw):
        return put(tag,name,model,room,at,kind="npc",tasks=["打招呼"],**kw)

    def enemy(tag,name,model,room,at,hp,ac,hit,damage,**kw):
        return put(tag,name,model,room,at,kind="foe",hidden=True,hp=hp,ac=ac,hit=hit,damage=damage,**kw)

    put("silk","条纹大帐","pavilion","oasis",[5,1],offset=[0,0,3],pick_box=dict(at=[0,1.6,-2.91],size=[7.8,3.2,.2]),desc="染色的厚帆布由牵索和木柱撑开。帐门朝向停放货车的空地。")
    put("spring","绿洲水潭","pool","oasis",[14,2],size=[5,4],block=True,offset=[-.5,0,-.5],tasks=["灌满水袋"])
    put("bazaar","散塔林会商摊","market","oasis",[11,7],size=[3,1],block=True,tasks=["打听价钱","试穿沙漠行装"])
    put("cloth","沙漠行装","pack",kind="item",inside="bazaar",use="wear",hue="d28948",
        desc="薄布、护脸的木面罩，还有一小罐遮阳用的沥青。",dm="普通价 4 gp，散塔林会成员 2 gp。可按实际购买量 grant。")
    put("meal","铜盘与椰枣","refreshments","oasis",[5,4],block=True,offset=[0,.132,.31],tasks=["给客人倒水","拿一颗椰枣"])
    person("host","龙裔侍者","villager","oasis",[8,5],hue="ab542d",desc="布围裙下露出铁锈色的鳞片。")
    for i,x in enumerate((2,8),1):
        person(f"watch{i}",f"守帐人·{i}","scout","oasis",[x,7],hue="644258",
               parts=[art.rod((s*.139,1.274,0),(s*.243,1.516,-.14),.056,art.DARK) for s in (-1,1)])
    person("azam","阿扎姆","villager","oasis",[5,3],parts=art.headwrap(),hue="206562",
           desc="穿着实用的沙漠长袍，留着两撇醒目的胡子。",dm="领主联盟的商队主人。辛委托他把特定旅人和神像一起送到帕纳斯特。")
    person("hsing","辛","dragon","oasis",[5,3],offset=[.363,1.067,.086],yaw=18,
           desc="金鳞小龙的眼睛蒙着乳白色，翅膀叠在背上。",dm="靠嗅觉和听觉辨位。它要回去复命，并不默认跟车。")
    put("route_map","沿途地图","scroll",kind="item",owner="azam",dm="原书 39 页，交给玩家前由 DM 决定何时展开。")
    put("statue","三相女神像","triune",kind="item",inside="cart4",desc="三张面孔朝向各自的方向，基座刻着铭文。",dm="原书 40 页。连箱搬动合计力量 20。")
    for i,(cargo,model,desc) in enumerate([("粮袋","pack","口粮和干粮"),("水桶与药材","barrel","饮水和成捆的药草"),
                                          ("兵器箱","crate","送往帕纳斯特的武器"),("衬垫木箱","crate","帆布包得严严实实的木箱")],1):
        cart=f"cart{i}"
        put(cart,f"{'一二三四'[i-1]}号货车","wagon","oasis",[0,0],kind="container",size=[2,3],block=True,
            desc="有篷的木车，辕木磨得发亮。",tasks=["压紧篷布","解开挽具","检查车载货物"],dm=desc)
        if i<4:
            put(f"load{i}",cargo,model,kind="item",inside=cart,desc=desc)
        for j in (i*2-1,i*2):
            person(f"camel{j}",f"驼兽·{j}","camel","oasis",[0,0],size=[1,2],hp=15,ac=9,speed=50,hit=5,damage="1d4",
                   desc="鞍毯下垂着水囊，皮缰绳绕过它的口鼻。",dm=f"起初牵引 {cart}。")["commands"]={"rein":dict(label="牵住缰绳"),"soothe":dict(label="安抚骆驼")}
        if i>1:
            person(f"driver{i-1}",f"车夫·{i-1}","villager","oasis",[0,0],hue=["","", "91552c","74365c","435876"][i],
                   parts=art.headwrap(),hp=4,ac=10,hit=2,damage="1d4",dm=f"起初驾驶 {cart}，按平民。")

    put("embers","篝火","assembly","camp",[6,8],fire=1,parts=art.campfire(),fuel=True,tasks=["添柴","安排守夜"])
    for i,at in enumerate([(1,5),(5,2),(11,3),(13,8),(1,13)],1):
        enemy(f"goblin{i}",f"矮小身影·{i}","ghoul","camp",at,7,15,4,"1d6+2",parts=art.raider(),scale=.73,dm="地精，弯刀或投石索。")
    enemy("boss","地精头领","guard","camp",[13,12],21,17,4,"1d6+2",parts=art.raider(),scale=.8)
    enemy("worg","座狼","wolf","camp",[13,13],26,13,5,"2d6+3")
    put("odd_box","发臭的小木箱","chest",kind="container",owner="boss",dm="原书第 9 页。根据搜身与鉴定再揭示内容。")
    put("clippings","弯曲的浅色薄片","relic",kind="item",inside="odd_box",dm="巨人趾甲，镇上有买主。")
    person("fzoul","弗祖尔","guard","road",[8,4],hp=58,ac=17,hue="35303d",desc="晒得黝黑的佣兵，面上留着刀疤。")
    person("priest","渥金祭司","mage","road",[6,3],hp=27,ac=13,hue="bd8030")
    for i,x in enumerate((3,5,10,12),1):
        person(f"escort{i}",f"黑衣护卫·{i}","guard","road",[x,2],hp=11,ac=16,hue="272832")
    put("cloud","云上楼阁","palace","gale",[7,2],offset=[.5,4.022,.03],tasks=["辨认空中的楼阁"],dm="象征性缩尺。原书高度约一千尺。")
    put("sand","翻滚的沙墙","sandfront","gale",[7,2],hazard=True,radius=100,desc="风声盖过了铃铛和人声。")
    put("post","瞭望塔","assembly","gate",[4,1],size=[3,3],offset=[0,0,0],
        parts=art.shelter(),block=True,dm="参考图 p.29。门房可另行搜查。")
    put("gateway","拱形门洞","portico","gate",[8,6],size=[2,2],desc="门洞上方垒着厚重的石块。")
    put("portcullis","木闸门","grille","gate",[8,7],size=[2,1],block=True,hp=20,ac=13,
        tasks=["喊话请求通行","抬起闸门"],dm="两段各 10 HP，AC 13。升起时改 offset 和 block，通行结果由 DM 判定。")
    put("pennant","破旧军旗","standard","gate",[11,6],dm="恶弗鲁尔的旗帜，讲义 3。")
    for sector,x in enumerate((6,10),1):
        p=[art.box((0,.165,.84),(1.98,.336,.282),"c39161")]
        for i in range(3):
            p.append(art.box((-.759+i*.744,.557,.84),(.42,.516,.364),"b7794d"))
        put(f"wall{sector}","城垛·"+str(sector),"assembly","gate",[x,6],size=[2,2],parts=p,dm="每五尺墙段 AC 16，30 HP。垛口可供掩护。")
    # Both kinds have the very same public silhouette, menu and ID scheme.
    for i,(x,z) in enumerate([(6,7),(7,7),(8,7),(9,7),(10,7),(11,7),(6,6),(7,6),(8,6),(9,6),(10,6)],1):
        actual=i in (2,4,6,10)
        obj=put(f"sentry{i}",f"墙头甲士·{i}","armor","gate",[x,z],scale=.86,yaw=8,block=True,
                desc="覆着沙尘的盔甲从垛口后露出来。",dm="大地精队长，佩戴箭术护腕" if i==4 else "大地精" if actual else "木棍和盔甲撑起的假人。")
        if x in (8,9):
            obj["offset"]=[0,3.024,0]
        if actual:
            obj.update(hp=55 if i==4 else 11,ac=17 if i==4 else 18,maximum=55 if i==4 else 11,
                       hit=4 if i==4 else 3,damage="2d6+2" if i==4 else "1d8+1")
    put("mail","环甲","armor",kind="item",inside="post",dm="查清分支再描述徽记。")
    put("bow","精制短弓","crossbow",kind="item",inside="post",dm="普通短弓，25 gp。")
    put("brace","六边纹护腕","assembly",kind="item",owner="sentry4",parts=art.bracers(),dm="箭术护腕，原书 43 页。两条战斗路线只放一件。")
    enemy("watcher","崖顶身影","ghoul","gate",[12,4],7,15,4,"1d6+2",scale=.68,parts=art.raider(),dm="监视商队的地精。")
    enemy("bird","红褐色飞鸟","hawk","gate",[8,1],7,12,4,"1d4+2",offset=[0,7.5,0],dm="传信血鹰，实际离地约 50 尺，演示高度压缩。")
    put("dispatch","卷起的纸条","scroll",kind="item",inside="bird",dm="玩家资料 4。原文第 42 页。")
    enemy("chief","熊地精酋长","guard","ridge",[8,2],65,17,5,"2d8+3",scale=1.21,hue="84432e",parts=art.raider())
    enemy("bugbear","熊地精","guard","ridge",[4,3],27,16,4,"2d8+2",scale=1.13,hue="865337",parts=art.raider())
    enemy("beast","林间座狼","wolf","ridge",[11,3],26,13,5,"2d6+3")
    for i in range(3):
        put(f"trunk{i+1}",f"钉刺树干·{i+1}","spikes","ridge",[6,3-i],size=[4,1],
            hidden=True,trap=True,radius=80,dm="依 p.14–15 决定备好几根、何时释放与豁免。")
    put("chapel","斧之神殿","assembly","parnast",[9,3],parts=art.shrine(),tasks=["敲门","询问神像的安放处"])
    person("chandra","钱德拉","mage","parnast",[8,6],hue="40776c",desc="半精灵女子站在小木屋的门边。")
    person("raggnar","拉格纳","villager","parnast",[14,5],hue="98492e",desc="大个子男人留着浓密的络腮胡。")
    put("tankard","金酒杯酒馆","house","parnast",[13,2],scale=1.1,tasks=["打听住处","看看今日的酒单"])
    for x in (6,12):
        put(f"fence{x}","路旁木栏","fence","parnast",[x,11],yaw=90)
    for e in pieces:
        if e["kind"]=="npc" and e["id"] not in ("azam","hsing","chandra","raggnar","fzoul"):
            e["quiet"]=True
        pos=places["oasis"]["marks"].get(e["id"])
        if pos:
            e.update(at=pos[:2],yaw=pos[2])
    starts={}
    for k,plan in places.items():
        name,_,intro,*_=SITES[k]
        patch={}
        if k!="oasis":
            for key,mark in plan["marks"].items():
                if not key.startswith("p"):
                    patch[key]=dict(room=k,at=mark[:2],yaw=mark[2])
        starts["main" if k=="oasis" else k]=dict(room=k,name="启程 · "+name if k=="oasis" else "片段 · "+name,
            summary=intro,at=plan["marks"]["p1"],formation=k,time=0,intro=OPENING if k=="oasis" else intro,patch=patch)
    return dict(version=1,id="black_road",title="黑路",default="main",starts=starts,
        roles=[road_party.elaine(),road_party.meo(),road_party.giff()],
        meta=dict(code="DDAL05-02",edition="2014",table_prefix="黑路",formations=places,
                  roster=[key for key in places["oasis"]["marks"] if not key.startswith("p")]
                         +["load1","load2","load3","statue","brace","mail","bow","odd_box","clippings","dispatch"],
                  maps="camp p.28 北朝上，gate p.29–30 与 ridge p.31–32 西朝上。每格 5 尺。绿洲、旅途、镇口为自拟布景。",
                  manifest="cart1 粮，cart2 水与药材，cart3 武器，cart4 神像。各牵两匹骆驼，从 camel1 到 camel8。阿扎姆带头，driver1–3 分驾后三车。"),
        pages=dict(gm={"行程":"以本桌实际开局为准。完整冒险从 oasis 开始。片段开局为独立试演，不预设先前成败。",
                       "商队":"初始四车、八驼、三名车夫和阿扎姆。按实际变动记下在途、失散、损失和去向。"}),
        rooms=[setting(k) for k in SITES],things=pieces,designs=artbook)


def cast():
    notes={k:dict(azam="阿扎姆，跑了几十年黑路的商队主人。衡量人时问过往经历，见到险情先点人、看牲口。精打细算，愿意听护卫的主意。遇到交涉、委托或改变计划的事交主 DM。") for k in SITES}
    notes["oasis"].update(hsing="辛，金色伪龙。看不见，嗅觉和听觉敏锐。爱在肩膀上打盹。懒得开口时只换个姿势，偶尔一句说到点子上。不要替雇主透露计划。",
        host="龙裔侍者。手里忙着给过路客斟水，记得谁先来，听不全桌边的悄悄话。")
    notes["road"]["fzoul"]="弗祖尔，三十来岁的雇佣兵队长。待人直爽，先照顾弟兄，愿意和讲道理的旅人合营。不白送情报。"
    notes["parnast"].update(chandra="钱德拉，寡言的半精灵祭司。用让路、点头或递上一碗热汤来表示欢迎。不知道路上发生了什么。",
                            raggnar="拉格纳，金酒杯酒馆老板。喜欢招呼旅人，逢人就想听一路的见闻。别替别人做承诺。")
    return notes


if __name__=="__main__":
    MODULE.write_text(json.dumps(build(),ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    VOICES.write_text(json.dumps(cast(),ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(validate(MODULE))
