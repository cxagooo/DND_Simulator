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
var join_role=0
var join_name=""
var bag_index=""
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
    T.label(p,"北 ↑    ·    每格 5 尺    ·    点空格拟稿，点标记选中物件",20,0,560,31,15,T.MUTED)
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

func abilities():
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

func sheet():
    var e=host.state.me
    var p=present("sheet","人物卡",706,627,"shield")
    Icon.portrait(p,e.face,3,5,106)
    T.label(p,e.name,133,4,398,52,30,T.WHITE,true)
    T.label(p,"%s     ·     %d 级     ·     %s"%[e.role,e.level,"死亡" if e.dead else ("稳定" if e.stable else ("昏迷" if e.effects.get("unconscious") else ("倒地" if e.prone else "在场")))],134,58,457,39,17,T.GOLD)
    var rows=[["生命","%d / %d"%[e.hp,e.maximum]],["护甲等级",str(int(e.ac))],["移动速度","%d 尺"%e.speed],["先攻","%+d"%e.init],
        ["法术位","%d / %d"%[e.slots,e.slot_max]],["豁免难度",str(int(e.dc))],["近战命中","%+d"%e.hit],[e.weapon,e.damage]]
    for i in rows.size():
        var tile=T.panel(p,(i%4)*164,134+int(i/4)*87,151,77,"17272a",T.LINE)
        T.centre(tile,rows[i][0],5,5,141,28,14,T.MUTED)
        T.centre(tile,rows[i][1],5,31,141,39,21,T.WHITE)
    var skills=[]
    for k in e.talents:
        skills.append("%s %+d"%[k,e.talents[k]])
    T.flow(p,"擅长     "+"     ·     ".join(skills),4,327,p.size.x-14,16,T.LIGHT)
    T.flow(p,"生命骰   %dd%d      体质豁免  %+d     死亡豁免   %d 成功   %d 失败"%[e.hd_left,e.hd,e.con,e.saves[0],e.saves[1]],4,387,p.size.x-13,15,T.MUTED)
    var notes=e.get("notes",{})
    var width=p.size.x-4
    if not notes.is_empty() or e.get("resources",{}) or e.spells.any(func(key): return not key in T.ACTION):
        width=width*.5-5
        T.button(p,"人物记录",width+12,452,width,49,character_notes,"teal",17)
    T.button(p,"查看行囊",2,452,width,49,bag,"flat",17)

func character_notes():
    var p=present("notes","人物记录",706,627,"shield")
    var sc=T.scroll(p,0,0,p.size.x-4,435)
    var notes=host.state.me.get("notes",{})
    var lines=[]
    for key in host.state.me.get("resources",{}):
        lines.append(key+"　"+str(host.state.me.resources[key]))
    for spell in host.state.me.spells:
        if not spell in T.ACTION:
            lines.append(spell)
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
    T.label(info,"右手持有" if item.held else ("已穿戴" if item.get("worn") else "存放在行囊中"),0,58,391,32,14,T.TEAL)
    T.rect(info,0,104,397,1,T.EDGE)
    var description=T.scroll(info,0,127,401,161)
    var desc_text=T.flow(description,item.get("detail",item.desc),0,0,378,17,T.LIGHT,5,true)
    desc_text.custom_minimum_size=Vector2(378,desc_text.size.y)
    var actions=[["detail","近看",""]]
    for key in item.extra:
        actions.append(["custom",item.extra[key],key])
    for k in ["use","equip","unequip","give","drop"]:
        if k in item.actions:
            actions.append([k,T.ACTION[k],""])
        if k=="use" and item.get("aid_ally") and host.state.party.size()>1:
            actions.append(["administer","给队友喂药",""])
    var sc=T.scroll(info,0,304,404,216)
    var buttons=T.group(sc)
    buttons.custom_minimum_size=Vector2(383,ceili(actions.size()/2.)*65)
    for i in actions.size():
        var a=actions[i]
        var button=T.button(buttons,a[1].left(10),(i%2)*196,int(i/2)*65,187,51,act.bind(a[0],id,a[2]),"teal" if a[0] in ["detail","custom"] else "flat",15)
        button.tooltip_text=a[1]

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
        Icon.portrait(b,member.face,10,6,60)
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

func join(url,_invite,nickname,role):
    join_address=url
    join_role=role
    join_name=nickname
    var p=present("join","暮影桌    /    加入冒险",612,465,"crest",true)
    host.dock.show()
    host.dock.update_status()
    T.flow(p,"在右下角粘贴团桌地址和你的席位码，用空格隔开。若已指定地址，只需粘贴席位码。",2,0,p.size.x-6,17,T.LIGHT,6)
    T.label(p,"当前地址    "+url,2,89,p.size.x-5,32,15,T.GOLD)
    T.label(p,"首次入桌时选择角色，重连会恢复原角色。",2,151,p.size.x-6,34,15,T.MUTED)
    var cards=[]
    for i in 4:
        var btn=T.button(p,"",i*142,201,134,104,func():
            join_role=i
            for j in 4:
                T.paint_button(cards[j],"tab" if j==i else "flat")
        ,"tab" if role==i else "flat")
        cards.append(btn)
        Icon.portrait(btn,i,38,7,59)
        T.centre(btn,T.ROLES[i],0,66,134,33,15)
    T.label(p,"请仅加入可信任的团桌。席位码不会写入团志。",2,317,p.size.x-4,34,14,T.MUTED)
    host.dock.editor.grab_focus()

func accept_invite(text):
    var parts=text.replace("\n"," ").replace("\t"," ").split(" ",false)
    var address=join_address
    if parts.size()>=2 and parts[0].begins_with("http"):
        address=parts[0]
        parts.remove_at(0)
    if not (address.begins_with("http://") or address.begins_with("https://")) or parts.size()!=1 or parts[0].length()<8:
        host.toast("请粘贴团桌地址和席位码，用空格隔开。")
        return
    host.dock.clear_editor()
    host.login(address,parts[0],join_name,join_role)

func people():
    var p=present("people","邀请同伴",637,444,"party")
    T.flow(p,"同屏可轮换四个席位。更多同伴可用独立席位码加入，桌主在 vesper 目录生成后分别交给同伴。",0,2,p.size.x,17,T.LIGHT)
    T.label(p,"桌主工具",0,88,442,32,15,T.GOLD)
    T.label(p,"./dm -t "+OS.get_environment("VESPER_TABLE")+" invite",0,128,p.size.x,48,16,T.STRAW)
    T.flow(p,"同伴可在入桌时粘贴地址和席位码。当前地址为 "+host.net.url+"。本机回环地址只能用于这台电脑。",0,196,p.size.x,15,T.MUTED,4)
    T.label(p,"同机轮流游玩可用 ./run --local 2 启动。",0,281,p.size.x,34,15,T.TEAL)

func switcher():
    if host.tokens.size()<2:
        people()
        return
    host.release_edit()
    var p=present("switch","轮换席位    /    请将屏幕交给下一位玩家",651,398,"party",true)
    blocker.color=Color(T.DARK)
    for i in host.tokens.size():
        var btn=T.button(p,"",0,56*i,p.size.x,47,func(): host.change_seat(i),"tab" if host.seat==i else "flat")
        T.centre(btn,"本地席位 %d"%int(i+1)+("    ·    当前" if host.seat==i else ""),0,0,p.size.x,47,16)
    T.centre(p,"轮换前已收起草稿和行囊。独立设备请使用各自的席位码。",0,234,p.size.x,36,14,T.MUTED)

func help():
    var p=present("help","桌面操作",790,721,"help")
    var rows=[
        ["右下角","描述行动，或点动作拟稿。检定弹窗点「确认投骰」即掷骰。"],
        ["Enter","发送整段草稿。Shift + Enter 换行。"],
        ["左键  /  Shift  /  Ctrl","点动作或目标拟稿，按住 Shift 追加，按住 Ctrl 直接发送。"],
        ["右键拖动  /  Q、E","旋转镜头，往上或往下拖动以调整俯角。"],
        ["中键  /  滚轮  /  H","平移、缩放、复位。G 切换五尺网格。"],
        ["Tab  /  M  /  N  /  P","显示名称、平面图、已走路线、指出位置。"],
        ["1 – 7  /  空格","按底栏编号选动作。空格拟定结束回合。"],
        ["F  /  B  /  D  /  R","细看选中物、行囊、投骰、提议休息。可直接改写骰式。"],
        ["J","查看完整团志。想复盘时，直接告诉 DM。"],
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
    list=T.scroll(p,4,0,p.size.x-8,602)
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
    var text=T.flow(list,format_journal(),0,0,list.size.x-13,16,T.LIGHT,5)
    text.custom_minimum_size=Vector2(list.size.x-13,text.size.y)
    list.set_deferred("scroll_vertical",prev)
    journal_status.text="已读取 %d 条记录"%journal_rows.size()+("    ·    已到末尾" if events.size()<100 else "")
