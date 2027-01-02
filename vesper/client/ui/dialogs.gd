extends RefCounted
const T=preload("res://ui/theme.gd")
const Icon=preload("res://ui/glyph.gd")
const Map=preload("res://ui/map.gd")
const Itinerary=preload("res://ui/itinerary.gd")
var host
var kind=""
var through={}
var panel
var blocker
var body
var title
var join_address=""
var choosing=false
var bag_index=""
var gear
var transfer_panel
var list
var info
var lock=false
var journal_rows=[]
var journal_status
var route_map
var route_id=""
var route_note

func _init(h):
    host=h

func present(key,caption,w,h,glyph="star",locked=false):
    close()
    kind=key
    lock=locked
    host.hide_hint()
    var width=host.size.x if kind=="switch" else host.edge()
    blocker=T.rect(host,0,0,width,host.size.y,"03090cc2")
    blocker.mouse_filter=Control.MOUSE_FILTER_STOP
    panel=T.panel(blocker,(width-w)*.5,(host.size.y-h)*.5,w,h,"111e23ff","95794f",10,17)
    Icon.add(panel,glyph,23,20,32,T.GOLD)
    title=T.label(panel,caption,68,12,w-131,48,23,T.WHITE,true)
    T.rect(panel,22,69,w-44,1,T.EDGE)
    body=T.group(panel,25,87,w-50,h-111)
    if not locked:
        Icon.tool(panel,"close",w-59,15,40,close,"关闭   Esc","bare")
        blocker.gui_input.connect(func(ev):
            if ev is InputEventMouseButton and ev.pressed and ev.button_index==MOUSE_BUTTON_LEFT:
                close()
        )
    return body

func close():
    through={}
    if kind=="detail":
        host.table.close_detail()
        host.table.adjust()
        host.main_layer.show()
    if blocker and is_instance_valid(blocker):
        blocker.hide()
        blocker.queue_free()
    kind=""
    blocker=null
    panel=null
    lock=false

func act(k,id="",arg=""):
    close()
    host.action(k,id,arg)

func reflow():
    var width=host.size.x if kind=="switch" else host.edge()
    blocker.size=Vector2(width,host.size.y)
    panel.position=Vector2(20 if kind=="detail" else (width-panel.size.x)*.5,(host.size.y-panel.size.y)*.5)

func doorway(door):
    if not door.get("outlook"):
        return
    var copy=door.duplicate(true)
    copy.through=true
    var lines=["你还站在门外。每道铜刻线相隔 5 尺。"]
    for item in door.outlook.objects:
        var side="左前方" if item.right<-.45 else ("右前方" if item.right>.45 else "正前方")
        lines.append("%s    ·    %d 尺\n%s"%[side,item.feet,item.name])
    if lines.size()==1:
        lines.append("从门口看不清更多陈设。")
    copy.detail="\n\n".join(lines)
    detail(copy)
    through=copy.outlook

func detail(e):
    close()
    host.main_layer.hide()
    kind="detail"
    host.hide_hint()
    host.table.detail(e)
    blocker=T.group(host,0,0,host.edge(),host.size.y)
    var w=300.
    var h=675.
    panel=T.panel(blocker,20,(host.size.y-h)*.5,w,h,"101c22fd","92774c",9,12)
    Icon.add(panel,"eye",23,28,27,T.GOLD)
    var title_text="从门口望去" if e.get("through") else ("原地观察" if e.get("remote") else "近距离观察")
    T.label(panel,title_text,62,16,240,48,19,T.GOLD,true)
    Icon.tool(panel,"close",w-59,20,38,close,"返回桌面   Esc","bare")
    T.rect(panel,21,78,w-42,1,T.EDGE)
    T.label(panel,e.name,26,95,w-48,63,27,T.WHITE,true)
    var room=host.state.room
    T.label(panel,room.floor+"   /   "+room.name+"     ·     "+("随身物件" if e.has("held") else "%d 尺"%e.get("feet",0)),27,159,w-55,27,14,T.MUTED)
    var scroll=T.scroll(panel,27,211,w-49,h-453)
    var text=T.flow(scroll,e.get("detail",e.desc),0,0,w-61,18,T.LIGHT,8,true)
    text.custom_minimum_size=Vector2(w-61,text.size.y)
    if e.get("focus")=="rim":
        T.button(panel,"放大木框细节",22,h-233,w-44,43,host.table.detail_focus,"teal")
    T.rect(panel,22,h-173,w-44,1,T.EDGE)
    T.centre(panel,"右键旋转  ·  中键平移  ·  滚轮缩放",0,h-166,w,39,14,T.MUTED)
    T.button(panel,"−",22,h-119,60,42,func():host.table.magnify(.82),"ghost",22)
    T.button(panel,"+",89,h-119,60,42,func():host.table.magnify(1.21),"ghost",22)
    T.button(panel,"复位",156,h-119,122,42,func():host.table.detail(e),"ghost")
    T.button(panel,"回到桌面",22,h-59,w-44,41,close,"gold",16)

func map():
    var p=present("map","平面图    /    "+host.state.room.name,1060,758,"map")
    T.button(panel,"走过的路    N",811,17,175,38,routes,"teal",15)
    var board=Map.new()
    board.state=host.state
    T.put(board,p,0,31,587,536)
    board.picked.connect(select_map)
    board.square.connect(select_cell)
    var side=T.scroll(p,615,39,392,502)
    var up={"N":"北","W":"西","S":"南","E":"东"}[host.table.house.land.get("up","N")]
    T.label(p,up+" ↑    ·    每格 5 尺    ·    点空格拟稿，点标记选中物件",20,0,560,31,15,T.MUTED)
    T.label(p,"现场事物与距离",624,-3,328,36,17,T.STRAW,true)
    var list_items=T.group(side)
    var pieces=host.state.here+host.state.get("floorplan",{}).get("others",[])
    list_items.custom_minimum_size=Vector2(374,pieces.size()*44)
    for i in pieces.size():
        var e=pieces[i]
        var b=T.button(list_items,"",0,i*44,370,39,select_map.bind(e.id),"bare")
        var pawn=e.kind in ["npc","foe","player"]
        T.centre(b,e.name.left(1) if pawn else str(i+1),5,0,42,39,15,T.GOLD)
        T.label(b,(e.room_name+" · " if e.has("room_name") else "")+e.name,57,0,209,39,16,T.RED if e.kind=="foe" else T.LIGHT)
        T.label(b,"%d 尺"%e.feet,276,0,76,39,15,T.MUTED,false,HORIZONTAL_ALIGNMENT_RIGHT)
    T.rect(p,8,566,p.size.x-15,1,T.EDGE)
    var path="去过的地点    "+"   ·   ".join(host.state.places)
    var visited=T.scroll(p,12,582,p.size.x-26,58)
    var path_text=T.flow(visited,path,0,0,p.size.x-46,15,T.MUTED)
    path_text.custom_minimum_size=Vector2(p.size.x-46,path_text.size.y)

func select_map(id):
    close()
    host.choose_target(id)

func select_cell(hit):
    close()
    host.choose_cell(hit)

func routes():
    var p=present("routes","走过的路    /    "+host.state.me.name,1092,783,"map")
    T.button(panel,"房间平面图    M",835,17,180,38,map,"teal",15)
    T.label(p,"按离当前位置的门数排列。仅记录你通过的出口，点地点可查看路线。",12,0,968,28,15,T.MUTED)
    list=T.scroll(p,7,43,p.size.x-12,485)
    list.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_AUTO
    route_map=Itinerary.new()
    T.put(route_map,list)
    route_map.picked.connect(select_route)
    T.rect(p,7,546,p.size.x-13,1,T.EDGE)
    route_note=T.group(p,7,558,p.size.x-8,117)
    refresh_routes()

func refresh_routes():
    var chart=host.state.routes
    var here=host.state.room.id
    route_map.layout(chart,here)
    var old=route_id
    if not old in chart or old==here:
        old=here
        for k in chart:
            if chart[k].path.size()>chart[old].path.size():
                old=k
    select_route(old)

func select_route(id):
    var places=host.state.routes
    route_id=id
    var r=places[id]
    route_map.highlight(r.path)
    T.clear(route_note)
    if not r.path or r.path.size()==1:
        T.flow(route_note,"你在"+r.name+"。穿过一扇门后，连线会自动出现在这里。" if r.path else "没有已知的连通路线。",5,13,910,17,T.STRAW)
        return
    var e=host.entity(r.first)
    var side={"N":"北侧","S":"南侧","E":"东侧","W":"西侧"}.get(e.get("wall",""),"")
    var order=r.path.map(func(k): return places[k].name)
    var s="前往"+r.name+"    ·    %d 段路    ·    先找%s%s"%[order.size()-1,side,e.get("name","出口")]
    T.label(route_note,s,5,0,765,39,18,T.STRAW,true)
    var sc=T.scroll(route_note,5,44,780,64)
    var steps=T.flow(sc,"    ›    ".join(order),0,0,759,15,T.LIGHT)
    steps.custom_minimum_size=Vector2(759,steps.size.y+1)
    T.button(route_note,"选中第一处出口",809,23,216,52,select_map.bind(r.first),"gold",17)

func all_actions():
    var p=present("abilities","全部动作",990,745,"more")
    var sc=T.scroll(p,0,0,p.size.x,p.size.y)
    var list=T.group(sc)
    var y=0
    var entries=host.state.me.quickbar.entries
    for category in ["职业","法术","技能","动作"]:
        var keys=entries.keys().filter(func(k):return entries[k].group==category)
        if not keys:
            continue
        T.label(list,category,0,y,180,33,18,T.GOLD,true)
        y+=42
        var i=0
        for k in keys:
            var row=entries[k]
            var b=T.button(list,"",i%3*307,y+int(i/3)*86,299,78,act.bind(k),"flat",16,row.hint)
            Icon.add(b,row.icon,14,23,29,T.TEAL)
            T.label(b,row.label+("   "+row.badge if row.has("badge") else ""),57,7,232,28,16,T.STRAW,true)
            var note=T.label(b,row.hint,57,33,232,40,13,T.MUTED)
            note.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
            note.max_lines_visible=2
            i+=1
        y+=ceili(keys.size()/3.)*86+12
    list.custom_minimum_size=Vector2(921,y)

func abilities():
    if host.state.me.has("quickbar"):
        all_actions()
        return
    var p=present("abilities","动作",694,765,"boot")
    var actions=["dodge","dash","disengage","aid","stand"]
    for i in actions.size():
        var k=actions[i]
        var row=host.state.me.abilities[k]
        var card=T.button(p,"",0,85*i,p.size.x,77,act.bind(k),"flat")
        Icon.add(card,T.ICONS[k],20,22,32,T.GOLD)
        T.label(card,row[0]+"     ·     "+row[2],71,5,546,32,17,T.STRAW,true)
        T.label(card,row[3],71,36,552,34,15,T.MUTED)
    if host.state.me.has("shield"):
        var up=host.state.me.shield
        var strap=T.button(p,"",0,425,p.size.x,77,act.bind("shield"))
        Icon.add(strap,"shield",20,22,32,T.GOLD)
        T.label(strap,("卸下盾牌" if up else "举起盾牌")+"     ·     动作",71,5,546,32,17,T.STRAW,true)
        T.label(strap,"护甲等级 −2，左手可用。" if up else "护甲等级 +2，占用左手。",71,36,552,34,15,T.MUTED)
    var y=510 if host.state.me.has("shield") else 425
    if "cloud" in host.state.me.get("areas",[]):
        var spell=T.button(p,"",0,y,p.size.x,77,act.bind("cloud"),"flat")
        Icon.add(spell,"cloud",20,22,32,T.BLUE)
        T.label(spell,"云雾术     ·     动作  /  一环  /  专注",71,5,546,32,17,T.STRAW,true)
        T.label(spell,"在地图上选择中心，预览半径 20 尺的范围。",71,36,552,34,15,T.MUTED)
        y+=85
    if host.state.me.get("focus",""):
        T.button(p,"结束专注    ·    "+host.state.me.focus,0,y,p.size.x,42,act.bind("dismiss"),"flat")

func resource_label(key,value):
    return key+" "+(str(value) if value is String else str(int(value)))

func equipment(id=""):
    if not host.state.me.has("loadout"):
        host.toast("请重启桌主程序，再打开装备面板。")
        return
    var p=present("equipment","装备与加值",1122,741,"armor")
    gear=T.put(preload("res://ui/equipment.gd").new(),p,0,0,p.size.x,p.size.y)
    gear.setup(host,id)

func sheet():
    var e=host.state.me
    var p=present("sheet","人物卡",706,627,"shield")
    Icon.portrait(p,e.face,3,5,106,true,e.get("portrait",""))
    T.label(p,e.name,133,4,398,52,30,T.WHITE,true)
    T.label(p,"%s     ·     %d 级     ·     %s"%[e.role,e.level,"死亡" if e.dead else ("稳定" if e.stable else ("昏迷" if e.effects.get("unconscious") else ("倒地" if e.prone else "在场")))],134,58,457,39,17,T.GOLD)
    T.button(p,"装备与加值",510,26,141,48,equipment,"teal",16)
    var rows=[["生命","%d / %d"%[e.hp,e.maximum]],["护甲等级",str(int(e.ac))],["移动速度","%d 尺"%e.speed],["先攻","%+d"%e.init],
        ["一环法术位" if e.has("attributes") else "法术位","%d / %d"%[e.slots,e.slot_max]],["豁免难度",str(int(e.dc))],["近战命中","%+d"%e.hit],[e.weapon,e.damage]]
    for i in rows.size():
        var tile=T.panel(p,(i%4)*164,134+int(i/4)*87,151,77,"17272a",T.LINE)
        T.centre(tile,rows[i][0],5,5,141,28,14,T.MUTED)
        T.centre(tile,rows[i][1],5,31,141,39,21,T.WHITE)
    var skills=[]
    for k in e.get("trained",e.talents.keys()):
        skills.append("%s %+d"%[k,e.talents[k]])
    T.flow(p,"擅长     "+"     ·     ".join(skills),4,327,p.size.x-14,16,T.LIGHT)
    T.flow(p,"生命骰   %dd%d      体质豁免  %+d     死亡豁免   %d 成功   %d 失败"%[e.hd_left,e.hd,e.con,e.saves[0],e.saves[1]],4,373,p.size.x-13,15,T.MUTED)
    if e.has("attributes"):
        var resources=[]
        for key in e.get("resources",{}):
            resources.append(resource_label(key,e.resources[key]))
        T.label(p,"　".join(resources),4,402,p.size.x-13,30,15,T.TEAL)
    var notes=e.get("notes",{})
    var width=p.size.x-4
    if not notes.is_empty() or e.get("resources",{}) or e.spells.any(func(key): return not key in T.ACTION):
        width=width*.5-5
        T.button(p,"人物记录",width+12,452,width,49,character_notes,"teal",17)
    T.button(p,"查看行囊",2,452,width,49,bag,"flat",17)

func character_notes():
    var p=present("notes","人物记录",706,627,"shield")
    var sc=T.scroll(p,0,0,p.size.x-4,435)
    var e=host.state.me
    var notes=e.get("notes",{})
    var lines=[]
    if e.has("attributes"):
        var scores=[]
        var skills=[]
        for key in e.attributes:
            scores.append("%s %d（豁免 %+d）"%[key,e.attributes[key],e.saving_throws[key]])
        for key in e.talents:
            skills.append("%s %+d"%[key,e.talents[key]])
        lines.append("熟练 %+d　被动察觉 %d　法术攻击 %+d　经验 %d"%[e.proficiency,e.passive,e.spell_attack,e.xp])
        lines.append("　".join(scores))
        lines.append("　".join(skills))
    if e.get("ammo_label",""):
        lines.append("%s　%d"%[e.ammo_label,e.arrows])
    for key in e.get("resources",{}):
        lines.append(resource_label(key,e.resources[key]))
    if e.has("companion_state"):
        var buddy=e.companion_state
        lines.append("%s　生命 %d/%d　AC %d"%[buddy.name,buddy.hp,buddy.maximum,buddy.ac])
        for key in buddy.resources:
            lines.append(resource_label(key,buddy.resources[key]))
    var spells=[]
    for spell in e.spells:
        if not spell in T.ACTION:
            spells.append(spell)
    if spells:
        lines.append("、".join(spells))
    for key in notes:
        lines.append(key+"\n"+notes[key])
    var words=T.flow(sc,"\n\n".join(lines),0,0,p.size.x-28,18,T.LIGHT)
    words.custom_minimum_size=words.size
    T.button(p,"返回人物卡",2,452,p.size.x-4,49,sheet,"flat",17)

func bag(id=""):
    var p=present("bag","随身行囊    /    "+host.state.me.name,831,635,"bag")
    var items=host.state.bag
    if not items:
        T.centre(p,"行囊空空如也。",0,182,p.size.x,78,18,T.MUTED)
        return
    var sc=T.scroll(p,0,1,343,518)
    list=T.group(sc)
    list.custom_minimum_size=Vector2(328,58*items.size())
    info=T.group(p,370,0,404,521)
    bag_select(id if id else items[0].id)

func bag_select(id):
    T.clear(list)
    T.clear(info)
    var items=host.state.bag
    bag_index=id
    for i in items.size():
        var e=items[i]
        var b=T.button(list,"",0,58*i,326,51,bag_select.bind(e.id),"tab" if e.id==id else "flat")
        Icon.add(b,"hand" if e.held else ("book" if e.model in ["book","portrait"] else "star"),14,16,19,T.GOLD)
        T.label(b,e.name,45,1,214,48,16,T.AQUA if e.held else T.LIGHT)
        if e.held or e.get("worn",false) or e.get("count",1)>1:
            T.centre(b,"手持" if e.held else ("已穿" if e.get("worn") else "× %d"%e.count),251,0,68,50,14,T.GOLD)
    var item=host.entity(id)
    if not item:
        return
    T.label(info,item.name,0,8,399,43,23,T.WHITE,true)
    T.label(info,host.state.me.get("slot_names",{}).get(item.get("equipped_slot",""),"存放在行囊中"),0,58,391,32,14,T.TEAL)
    T.rect(info,0,104,397,1,T.EDGE)
    var description=T.scroll(info,0,127,401,161)
    var desc_text=T.flow(description,item.get("detail",item.desc),0,0,378,17,T.LIGHT,5,true)
    desc_text.custom_minimum_size=Vector2(378,desc_text.size.y)
    var actions=[["transfer","转移物品",""],["equipment","调整装备",""],["detail","近看",""]]
    var entry=host.quick_entry(host.target_mode)
    if entry.get("bag"):
        actions.push_front([host.target_mode,"对它使用"+entry.label,""])
    for key in item.extra:
        actions.append(["custom",item.extra[key],key])
    for k in ["use","equip","unequip","give","drop"]:
        if k in item.actions:
            actions.append([k,"交接拟稿" if k=="give" else T.ACTION[k],""])
        if k=="use" and item.get("aid_ally") and host.state.party.size()>1:
            actions.append(["administer","给队友喂药",""])
    var sc=T.scroll(info,0,304,404,216)
    var buttons=T.group(sc)
    buttons.custom_minimum_size=Vector2(383,ceili(actions.size()/2.)*65)
    for i in actions.size():
        var a=actions[i]
        var button=T.button(buttons,a[1].left(10),(i%2)*196,int(i/2)*65,187,51,act.bind(a[0],id,a[2]),"gold" if a[0]==host.target_mode else ("teal" if a[0] in ["transfer","equipment","custom"] else "flat"),15)
        button.tooltip_text=a[1]

func transfer(id):
    if not host.state.me.has("transfer_pending"):
        host.toast("请重启桌主程序，再打开转移面板。")
        return
    var p=present("transfer","转移物品",948,665,"party")
    transfer_panel=T.put(preload("res://ui/transfer.gd").new(),p,0,0,p.size.x,p.size.y)
    transfer_panel.setup(host,id)

func give(id,feed=false):
    var p=present("give","给队友喂药   ·   动作" if feed else "交给队友",561,417,"party")
    var members=p
    if host.state.party.size()>4:
        var scroll=T.scroll(p,0,0,p.size.x,246)
        members=T.group(scroll)
        members.custom_minimum_size=Vector2(p.size.x-19,(host.state.party.size()-1)*82)
    var i=0
    for member in host.state.party:
        if member.id==host.state.me.id:
            continue
        var b=T.button(members,"",0,i*82,members.custom_minimum_size.x if members!=p else p.size.x,73,func():
            close()
            host.draft({"verb":"use" if feed else "give","target":id,"to":member.id})
        )
        Icon.portrait(b,member.face,10,6,60,true,member.get("portrait",""))
        var e=host.entity(member.id)
        var where="%d 尺"%e.feet if e.has("feet") else member.location
        T.label(b,"%s      ·      %s      ·      %s"%[member.name,member.role,where],92,0,391,73,17)
        i+=1
    T.label(p,"选择队友后，可以在宣告里补充交接方式。",0,251,p.size.x,42,15,T.MUTED)

func rest():
    var p=present("rest","扎营休息",564,421,"camp")
    T.flow(p,"选择休息方式起草宣告，可以补充地点、警戒和时长。",0,2,p.size.x,16,T.LIGHT)
    for i in range(2):
        var k=["short","long"][i]
        var b=T.button(p,"",0,83+i*109,p.size.x,96,func():
            close()
            host.draft({"verb":"rest","kind":k})
        )
        Icon.add(b,"camp" if not i else "moon",19,30,34,T.GOLD)
        T.label(b,["短休  ·  1 小时","长休  ·  8 小时"][i],74,9,423,36,19,T.STRAW,true)
        T.label(b,["可以说明要使用的生命骰。","可以说明守夜和扎营安排。"][i],74,45,414,36,15,T.MUTED)

func join(url,_invite,_nickname,_role):
    join_address=url
    var p=present("join","暮影桌    /    选择角色",672,478,"crest",true)
    host.dock.show()
    host.dock.update_status()
    T.label(p,url,2,0,p.size.x-5,32,15,T.GOLD)
    T.flow(p,"点击角色进入团桌。要换一张桌，在右下角粘贴新地址并按 Enter。",2,48,p.size.x-6,16,T.LIGHT,6)
    host.net.url=url
    load_characters(p)

func load_characters(p):
    var status=T.label(p,"正在连接团桌…",2,95,p.size.x-6,32,15,T.MUTED)
    host.net.send_request("/roles",{},func(ok,data):
        if not is_instance_valid(p) or p!=body or kind not in ["join","switch"]:
            return
        if not ok:
            status.text=data
            T.button(p,"重新连接",0,153,155,42,func():
                if kind=="join":
                    join(join_address,"","",0)
                else:
                    switcher()
            )
            return
        if data.roles.is_empty() or not data.roles[0].has("index"):
            status.text="请桌主重启旧版服务以启用直接选角。"
            return
        status.text=data.title
        join_cards(p,data.roles)
    )

func join_cards(p,roles):
    var sc=T.scroll(p,0,140,p.size.x,p.size.y-140)
    var grid=T.group(sc)
    var columns=min(4,roles.size())
    var step=(p.size.x-8)/columns
    grid.custom_minimum_size=Vector2(p.size.x-16,ceil(float(roles.size())/columns)*121)
    for i in roles.size():
        var card=roles[i]
        var active=host.state.get("me",{}).get("id","")==card.get("player","-")
        var btn=T.button(grid,"",(i%columns)*step,floor(float(i)/columns)*121,step-8,112,func():
            select_character(card,p)
        ,"tab" if active else "flat")
        btn.set_meta("character",card.get("player",""))
        Icon.portrait(btn,int(card.index),step*.5-34,7,59,true,card.get("portrait",""))
        T.centre(btn,card.name,0,66,step-8,24,15)
        T.centre(btn,card.role,0,89,step-8,19,13,T.MUTED)

func select_character(card,p):
    if choosing or host.net.joining or host.net.unconfirmed:
        return
    choosing=true
    host.net.send_request("/choose",{"role":int(card.index),"player":card.get("player")},func(ok,data):
        choosing=false
        if not is_instance_valid(p) or p!=body or kind not in ["join","switch"]:
            return
        if not ok:
            host.toast(data,T.RED)
            return
        if host.state:
            if not host.tokens.has(data.session):
                host.tokens.append(data.session)
            var idx=host.tokens.find(data.session)
            if idx==host.seat:
                close()
            else:
                host.change_seat(idx)
        else:
            host.dock.clear_editor()
            host.login(join_address,data.session,"",int(card.index))
    )

func connect_address(text):
    var address=text.strip_edges().get_slice("#",0).trim_suffix("/")
    if not (address.begins_with("http://") or address.begins_with("https://")) or " " in address:
        host.toast("请粘贴团桌网址。")
        return
    host.dock.clear_editor()
    join(address,"","",0)

func people():
    var p=present("people","邀请同伴",637,380,"party")
    T.flow(p,"让同伴用浏览器打开这张桌的局域网或 Tailscale 地址，点击角色即可进入。",0,2,p.size.x,17,T.LIGHT)
    T.label(p,host.net.url,0,104,p.size.x,42,16,T.STRAW)
    T.flow(p,"回环地址只能在本机使用。请只把团桌地址分享给可信的玩家。",0,172,p.size.x,15,T.MUTED,4)

func switcher():
    if host.visitor:
        if host.net.unconfirmed:
            host.toast("请等当前行动收到回执。")
            return
        var chooser=present("switch","选择角色",672,465,"party")
        T.flow(chooser,"点击角色切换人物卡。两台设备选择同一个角色会共享进度。",2,12,chooser.size.x-6,16,T.LIGHT,6)
        load_characters(chooser)
        return
    if host.tokens.size()<2:
        people()
        return
    host.release_edit()
    var p=present("switch","轮换席位    /    请将屏幕交给下一位玩家",651,398,"party",true)
    blocker.color=Color(T.DARK)
    for i in host.tokens.size():
        var btn=T.button(p,"",0,56*i,p.size.x,47,func(): host.change_seat(i),"tab" if host.seat==i else "flat")
        T.centre(btn,"本地席位 %d"%int(i+1)+("    ·    当前" if host.seat==i else ""),0,0,p.size.x,47,16)
    T.centre(p,"轮换前已收起草稿和行囊。同伴打开团桌网址即可选角。",0,234,p.size.x,36,14,T.MUTED)

func help():
    var p=present("help","桌面操作",790,721,"help")
    var rows=[
        ["右下角","描述行动，或点动作拟稿。检定弹窗点「确认投骰」即掷骰。"],
        ["Enter","发送整段草稿。Shift + Enter 换行。"],
        ["左键  /  Shift  /  Ctrl","点动作或目标拟稿，按住 Shift 追加，按住 Ctrl 直接发送。"],
        ["右键拖动  /  Q、E","旋转镜头，往上或往下拖动以调整俯角。"],
        ["中键  /  滚轮  /  H","平移、缩放、复位。G 切换五尺网格。"],
        ["Tab  /  M  /  N  /  P","显示名称、平面图、已走路线、指出位置。"],
        ["1 – 9  /  X  /  空格","按编号选动作，X 切换探索或战斗，空格拟定结束回合。"],
        ["F  /  B  /  D  /  R","细看选中物、行囊、投骰、提议休息。可直接改写骰式。"],
        ["I  /  J","装备与加值、查看完整团志。"],
        ["F2  /  Esc","切换本地席位，或取消选择、关闭窗口。"]
    ]
    for i in rows.size():
        T.label(p,rows[i][0],3,i*51,213,46,16,T.GOLD)
        T.label(p,rows[i][1],207,i*51,530,46,16,T.LIGHT)
        T.rect(p,3,i*51+48,722,1,T.LINE)
    T.button(p,"邀请同伴",4,539,348,52,people,"flat",16)
    T.button(p,"回到桌面",369,539,360,52,close,"gold",16)

func journal():
    var p=present("journal","本席完整团志",864,782,"book")
    journal_rows=[]
    host.dock.actions.toolbar(p,0)
    list=T.scroll(p,4,45,p.size.x-8,557)
    journal_status=T.label(p,"读取中…",5,619,240,43,14,T.MUTED)
    T.button(p,"复制已读段落",413,618,174,45,func():
        DisplayServer.clipboard_set(format_journal())
        host.toast("已复制已加载的团志。")
    )
    T.button(p,"继续读取",599,618,207,45,func():
        host.net.history(int(journal_rows.back().n) if journal_rows else 0)
    ,"teal")
    host.net.history(0)

func format_journal():
    var rows=[]
    for v in journal_rows:
        rows.append(host.dock.speaker(v)+"\n"+v.text)
    return "\n\n".join(rows)

func append_journal(events):
    if kind!="journal":
        return
    var prev=list.scroll_vertical
    for e in events:
        if not journal_rows or int(journal_rows.back().n)<int(e.n):
            journal_rows.append(e)
    T.clear(list)
    var lines=T.group(list)
    var y=5.
    for e in journal_rows:
        y=host.dock.actions.row(lines,e,y,list.size.x-28)
    lines.custom_minimum_size=Vector2(list.size.x-13,y)
    list.set_deferred("scroll_vertical",prev)
    journal_status.text="已读取 %d 条记录"%journal_rows.size()+("    ·    已到末尾" if events.size()<100 else "")
