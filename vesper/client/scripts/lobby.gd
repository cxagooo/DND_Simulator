extends SceneTree
## Local launch menu. A host-only process supplies filtered previews in a
## private temporary directory. Connecting clients never receive this file.
const Table=preload("res://world/tabletop.gd")
const T=preload("res://ui/theme.gd")
const Icon=preload("res://ui/glyph.gd")
var path=OS.get_environment("VESPER_MENU")
var spec
var world
var ui
var sidebar
var content
var hero
var header
var foot
var mode="new"
var index=0
var seat_count=1
var role=0
var prior=0
var codex=false
var co_dm=false
var physical=false
var table_label
var note
var action
var role_buttons=[]
var seat_buttons=[]
var toggles=[]
var card_buttons=[]
var wide=580.
var idle=0.
var base_yaw=0.

func _initialize():
    call_deferred("run")

func run():
    if not path or not FileAccess.file_exists(path+"/menu.json"):
        push_error("从 vesper 目录用 ./run --lobby 打开开团菜单。")
        quit(1)
        return
    spec=JSON.parse_string(FileAccess.get_file_as_string(path+"/menu.json"))
    for i in spec.starts.size():
        if spec.starts[i].id==spec.chosen:
            index=i
    role=int(spec.role)
    seat_count=int(spec.local)
    physical=spec.physical
    codex=spec.codex
    co_dm=spec.get("co_dm")==true
    world=Table.new()
    root.add_child(world)
    var layer=CanvasLayer.new()
    root.add_child(layer)
    ui=Control.new()
    layer.add_child(ui)
    T.full(ui)
    hero=T.group(ui)
    sidebar=T.panel(ui,0,0,wide,911,"101b20fb","756045",12,16)
    header=T.group(sidebar)
    content=T.group(sidebar,29,147,wide-58,642)
    foot=T.group(sidebar,29,792,wide-58,102)
    ui.resized.connect(reflow)
    reflow()
    choose(mode)
    var qa=OS.get_cmdline_user_args()
    if "--qa" in qa:
        for label in ["new","reprise","resume","join"]:
            if label=="reprise":
                if spec.starts.size()>1:
                    select_start(1)
            else:
                choose(label)
            for _i in range(6):
                await process_frame
            if DisplayServer.get_name()!="headless":
                root.get_texture().get_image().save_png(path+"/ui-menu-"+label+".png")
        choose("new")
        select_start(0)
        select_role(2)
        select_number(3)
        confirm()

func _process(delta):
    if world and world.is_ready:
        idle+=delta
        world.aim_yaw=base_yaw+.088*sin(idle*.24)
    return false

func reflow():
    if not sidebar:
        return
    sidebar.position=Vector2(ui.size.x-wide-31,(ui.size.y-sidebar.size.y)*.5)
    world.tray_width=wide+104
    world.adjust()
    draw_hero()

func draw_hero():
    T.clear(hero)
    var entry=spec.starts[index]
    var margin=50.
    Icon.add(hero,"crest",margin,43,65,T.GOLD,.96)
    T.label(hero,"暮 影 桌",margin+85,35,344,45,27,T.STRAW,true)
    T.label(hero,"V  E  S  P  E  R",margin+87,80,290,29,14,T.GOLD)
    var x=ui.size.x-wide-427
    T.label(hero,"场景预览    /    "+entry.scene.room.floor,x,44,349,38,17,T.MUTED,true,HORIZONTAL_ALIGNMENT_RIGHT)
    T.rect(hero,x+235,92,114,1,T.BRONZE)
    var y=ui.size.y-190.
    var caption=T.panel(hero,margin,y,ui.size.x-wide-margin-76,149,"0b151ad6","76604682",6,7)
    caption.mouse_filter=Control.MOUSE_FILTER_IGNORE
    T.label(caption,entry.name,29,10,caption.size.x-71,57,31,T.WHITE,true)
    T.flow(caption,entry.intro,31,77,caption.size.x-72,17,T.LIGHT,5)
    Icon.add(caption,"rose",caption.size.x-82,10,55,"ad936382",.67)

func choose(key):
    mode=key
    T.clear(header)
    T.clear(content)
    T.clear(foot)
    T.label(header,spec.title,29,14,430,58,30,T.STRAW,true)
    Icon.tool(header,"close",wide-66,25,36,func():quit(0),"退出","bare")
    for i in range(3):
        var item=["new","resume","join"][i]
        var text=["新冒险","继续冒险","远程加入"][i]
        T.button(header,text,29+176*i,85,170,42,choose.bind(item),"tab" if mode==item else "flat",16)
    T.rect(header,30,140,wide-60,1,T.EDGE)
    note=T.label(foot,"",0,0,content.size.x,37,14,T.MUTED)
    action=T.button(foot,{"new":"开始冒险","resume":"回到团桌","join":"连接团桌"}[mode],0,40,content.size.x,54,confirm,"gold",18)
    if mode=="new":
        create_new()
    elif mode=="resume":
        resume()
    else:
        join()
    if not world.is_ready:
        update_scene()

func update_scene():
    var entry=spec.starts[index]
    var preview=entry.scene.duplicate(true)
    for j in seat_count:
        preview.here.append_array(entry.lineups[role][j])
    world.update_view(preview)
    world.home(true)
    base_yaw=world.yaw
    world.zoom_aim=.905
    world.zoom=.905
    world.adjust()
    idle=0.
    draw_hero()

func create_new():
    var p=content
    T.label(p,"从哪里开始",0,5,374,35,16,T.GOLD,true)
    var sc=T.scroll(p,0,43,p.size.x,163)
    var all=T.group(sc)
    all.custom_minimum_size=Vector2(506,54*ceili(spec.starts.size()/2.))
    card_buttons=[]
    for i in spec.starts.size():
        var e=spec.starts[i]
        var x=i%2*257
        var y=int(i/2)*54
        var b=T.button(all,"",x,y,249,48,select_start.bind(i),"flat",16,e.intro)
        T.label(b,"%02d"%(i+1),14,0,37,48,14,T.BRONZE)
        T.label(b,e.name,51,0,189,48,17,T.LIGHT)
        card_buttons.append(b)
    T.label(p,"首位玩家",0,208,205,36,16,T.GOLD,true)
    T.label(p,"其余席位按顺序分配",245,208,274,36,14,T.MUTED,false,HORIZONTAL_ALIGNMENT_RIGHT)
    role_buttons=[]
    var step=528./spec.roles.size()
    for i in spec.roles.size():
        var card=spec.roles[i]
        var b=T.button(p,"",i*step,250,step-8,108,select_role.bind(i))
        Icon.portrait(b,i,step*.5-34,5,60,true,card.get("portrait",""))
        if card.has("name"):
            T.centre(b,card.name,3,62,step-14,24,15)
            T.centre(b,"%s · %d 级"%[card.role,card.level],3,84,step-14,21,13,T.MUTED)
        else:
            T.centre(b,card.role,3,70,step-14,32,15)
        role_buttons.append(b)
    T.label(p,"同屏人数",0,379,134,44,16,T.GOLD,true)
    seat_buttons=[]
    for i in 4:
        var b=T.button(p,str(i+1),145+i*96,379,89,44,select_number.bind(i+1))
        seat_buttons.append(b)
    T.label(p,"团桌名",0,445,135,43,16,T.GOLD,true)
    table_label=T.label(p,spec.starts[index].table,145,445,376,43,17,T.STRAW)
    select_start(index)
    select_role(role)
    select_number(seat_count)
    options()

func options():
    toggles=[]
    if not spec.connected:
        codex=false
        co_dm=false
    for i in 3:
        toggles.append(T.button(content,"",176*i,511,169,46,toggle.bind(i),"flat",15))
    toggles[0].disabled=not spec.connected
    toggles[2].disabled=not spec.connected
    update_options()

func update_options():
    var values=[codex and not co_dm,physical,co_dm]
    var labels=["Codex 主持","实体骰报点","人类 DM + Codex"]
    for i in 3:
        toggles[i].text=("✓  " if values[i] else "")+labels[i]
        T.paint_button(toggles[i],"tab" if values[i] else "flat")
    if not content.has_node("OptionHint"):
        var hint=T.label(content,"",0,570,522,63,14,T.MUTED)
        hint.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
        hint.name="OptionHint"
    content.get_node("OptionHint").text=("Codex 读取模组、团志、人物卡与技能。主持和引擎调整使用账号额度。"
        if codex else "每次发言都等候桌主通过 ./dm 或本地 Codex 会话裁定。")
    if co_dm:
        content.get_node("OptionHint").text="人类 DM 可在浏览器主持台切换手动审批和自动批准，也可亲自回复。生成使用账号额度。"
    note.text="点选动作只填写草稿，发送后交给 DM。"
    if not spec.connected:
        note.text="本机未找到 Codex 命令，等待桌主接手。"

func toggle(i):
    if i==0:
        codex=not codex or co_dm
        co_dm=false
    elif i==2:
        co_dm=not co_dm
        codex=true
    else:
        physical=not physical
    update_options()

func select_start(i):
    index=i
    for j in card_buttons.size():
        T.paint_button(card_buttons[j],"teal" if j==i else "flat")
    table_label.text=spec.starts[i].table
    update_scene()

func select_role(i):
    role=i
    for j in role_buttons.size():
        T.paint_button(role_buttons[j],"teal" if j==role else "flat")
    update_scene()

func select_number(n):
    seat_count=n
    for j in 4:
        T.paint_button(seat_buttons[j],"teal" if j+1==n else "flat")
    update_scene()

func resume():
    T.label(content,"本机团桌    ·    按保存时间排列",0,2,507,43,16,T.GOLD,true)
    if spec.prior.is_empty():
        Icon.add(content,"book",218,135,79,T.BRONZE,1.1)
        T.centre(content,"还没有本机存档",0,232,514,53,20,T.STRAW,true)
        T.centre(content,"开团后，进度会自动保存在这里。",0,289,514,46,16,T.MUTED)
        action.disabled=true
        return
    var sc=T.scroll(content,0,60,522,432)
    var rows=T.group(sc)
    rows.custom_minimum_size=Vector2(505,spec.prior.size()*83)
    card_buttons=[]
    for i in spec.prior.size():
        var entry=spec.prior[i]
        var b=T.button(rows,"",0,i*83,500,75,pick_prior.bind(i))
        T.label(b,entry.name,14,5,332,35,17,T.LIGHT)
        T.label(b,entry.title+"    ·    %d 席"%entry.seats,14,40,305,27,14,T.MUTED)
        T.label(b,"已落幕" if entry.ended else entry.time,343,16,138,41,15,T.STRAW,false,HORIZONTAL_ALIGNMENT_RIGHT)
        card_buttons.append(b)
    options()
    pick_prior(prior)

func pick_prior(i):
    prior=i
    for j in card_buttons.size():
        T.paint_button(card_buttons[j],"tab" if j==i else "flat")
    physical=spec.prior[i].physical
    if spec.get("co_dm")==null:
        co_dm=codex and spec.prior[i].get("co_dm",false)
    toggles[1].disabled=physical
    toggles[1].tooltip_text="已开启。关闭请由桌主通过 dice_policy 调整。" if physical else ""
    update_options()
    note.text="恢复原有席位和游戏进度。左侧仅为开场预览。"

func join():
    T.label(content,"直接选角入桌",0,55,472,44,22,T.GOLD,true)
    T.flow(content,"请向桌主领取团桌网址，进入下一页后粘贴到右下角，按 Enter 连接。",0,126,494,18,T.LIGHT,6)
    T.flow(content,"点击角色即可进入团桌。已有角色会沿用原人物卡。",0,250,494,16,T.MUTED,6)
    note.text="主持方式由桌主设置。"

func reject(msg):
    note.text=msg
    note.add_theme_color_override("font_color",Color(T.RED))

func confirm():
    var result={"mode":mode,"physical":physical,"codex":codex,"co_dm":co_dm}
    if mode=="new":
        result.merge({"table":spec.starts[index].table,"role":role,"local":seat_count,"start":spec.starts[index].id})
    elif mode=="resume":
        result.table=spec.prior[prior].name
    elif mode=="join":
        result.url="http://127.0.0.1:8274"
    var dest=FileAccess.open(path+"/result.json",FileAccess.WRITE)
    if not dest:
        reject("无法保存开局选项，请检查临时目录。")
        return
    dest.store_string(JSON.stringify(result))
    dest.close()
    quit(0)
