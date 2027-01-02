extends RefCounted
const K=preload("res://world/kit.gd")
const INK="0f191d"
const DARK="0a1217"
const PANEL="131e22"
const EDGE="4c4840"
const LINE="3d4442"
const LIGHT="eee2cb"
const WHITE="fff1d9"
const MUTED="a9aca6"
const QUIET="889592"
const GOLD="d9b479"
const STRAW="ebce98"
const BRONZE="8b704b"
const TEAL="70d3bd"
const AQUA="9fe9d3"
const RED="e28773"
const BLOOD="733932"
const BLUE="8fb7dd"
const ROLES=["风暴牧师","荒原游侠","星象法师","盾卫"]
const COLORS=["79d4c5","a9cc8e","c4aff8","dc917a"]
const ACTION={
    "gaze":"原地观察",
    "cloud":"云雾术","dismiss":"结束专注",
    "shield":"盾牌","wait":"等待苏醒","move":"行走","approach":"靠近","inspect":"细看","look":"查看","open":"打开","close":"关上","enter":"通过","take":"拾取",
    "drop":"放下","give":"交给队友","use":"使用","equip":"拿在手里","unequip":"收好","ignite":"点燃","douse":"泼水",
    "attack":"近战","flame":"圣火术","bolt":"曳光弹","heal":"治愈真言","shoot":"长弓","spark":"火焰箭","missile":"魔法飞弹",
    "second":"回气","stand":"起身","dash":"疾走","dodge":"闪避","disengage":"撤离","aid":"急救","end":"结束回合","light":"光亮术",
    "more":"动作","bag":"行囊","equipment":"装备","rest":"休息","roll":"投骰","detail":"近看","map":"地图","journal":"团志"
}
const ICONS={
    "attack":"sword","flame":"flame","bolt":"bolt","heal":"heart","shoot":"bow","spark":"flame","missile":"star",
    "second":"heart","stand":"boot","dash":"boot","dodge":"shield","disengage":"boot","aid":"heart","end":"next",
    "light":"sun","more":"more","bag":"bag","equipment":"armor","rest":"camp","roll":"dice","move":"boot","inspect":"eye","look":"eye",
    "map":"map","journal":"book","take":"hand","open":"door","close":"door","enter":"door","approach":"boot",
    "drop":"hand","give":"party","equip":"hand","unequip":"bag","ignite":"flame","douse":"water","chat":"chat","use":"star","detail":"eye"
}
static var _sans:Font
static var _serif:Font
static var _latin:Font

static func font(serif=false)->Font:
    if not _sans:
        _sans=system(["Noto Sans CJK SC","MiSans","Microsoft YaHei","PingFang SC","WenQuanYi Zen Hei","Droid Sans Fallback","Noto Sans"])
        _serif=system(["Source Han Serif CN","Noto Serif CJK SC","Songti SC","STSong","SimSun","Noto Sans CJK SC"])
    return _serif if serif else _sans

static func latin()->Font:
    if not _latin:
        _latin=system(["EB Garamond","Liberation Serif","DejaVu Serif","Georgia","Noto Serif"])
    return _latin

static func system(names:Array)->Font:
    var f=SystemFont.new()
    f.font_names=PackedStringArray(names)
    f.allow_system_fallback=true
    f.antialiasing=TextServer.FONT_ANTIALIASING_GRAY
    return f

static func box(bg,line="00000000",r=6,border=1,pad=0,shadow=0)->StyleBoxFlat:
    var style=StyleBoxFlat.new()
    style.bg_color=K.colour(bg)
    style.border_color=K.colour(line)
    style.set_border_width_all(border)
    style.set_corner_radius_all(r)
    style.content_margin_left=pad
    style.content_margin_right=pad
    style.content_margin_top=0
    style.content_margin_bottom=0
    if shadow:
        style.shadow_color=Color("00000077")
        style.shadow_size=shadow
        style.shadow_offset=Vector2(0,3)
    return style

static func put(c:Control,parent:Node,x=0.,y=0.,w=0.,h=0.):
    parent.add_child(c)
    c.position=Vector2(x,y)
    c.size=Vector2(w,h)
    return c

static func full(c:Control,margin=0):
    c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT,Control.PRESET_MODE_MINSIZE,margin)
    return c

static func clear(parent:Node):
    for child in parent.get_children():
        parent.remove_child(child)
        child.queue_free()

static func panel(parent,x,y,w,h,bg=PANEL,edge=EDGE,r=6,shade=0)->Panel:
    var p=Panel.new()
    p.add_theme_stylebox_override("panel",box(bg,edge,r,1,0,shade))
    put(p,parent,x,y,w,h)
    return p

static func group(parent,x=0,y=0,w=0,h=0)->Control:
    var g=Control.new()
    g.mouse_filter=Control.MOUSE_FILTER_IGNORE
    return put(g,parent,x,y,w,h)

static func rect(parent,x,y,w,h,c)->ColorRect:
    var bar=ColorRect.new()
    bar.color=K.colour(c)
    bar.mouse_filter=Control.MOUSE_FILTER_IGNORE
    return put(bar,parent,x,y,w,h)

static func label(parent,text,x,y,w,h,sz=16,col=LIGHT,serif=false,align=HORIZONTAL_ALIGNMENT_LEFT)->Label:
    var l=Label.new()
    l.add_theme_font_override("font",font(serif))
    l.add_theme_font_size_override("font_size",sz)
    l.add_theme_color_override("font_color",K.colour(col))
    l.vertical_alignment=VERTICAL_ALIGNMENT_CENTER
    l.horizontal_alignment=align
    l.mouse_filter=Control.MOUSE_FILTER_IGNORE
    l.clip_text=true
    l.text=str(text)
    return put(l,parent,x,y,w,h)

static func centre(p,text,x,y,w,h,sz=15,col=LIGHT,serif=false)->Label:
    return label(p,text,x,y,w,h,sz,col,serif,HORIZONTAL_ALIGNMENT_CENTER)

static func flow(parent,text,x,y,w,sz=16,col=LIGHT,space=5,serif=false)->Label:
    var l=label(parent,text,x,y,w,0,sz,col,serif)
    l.clip_text=false
    l.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
    l.vertical_alignment=VERTICAL_ALIGNMENT_TOP
    l.add_theme_constant_override("line_spacing",space)
    l.size=Vector2(w,l.get_minimum_size().y)
    return l

static func paint_button(b:Button,kind="flat"):
    var bg="1b2a2e"
    var line=EDGE
    var text=LIGHT
    var hot="293939"
    var hot_edge=GOLD
    match kind:
        "bare":
            bg="00000000"
            line=bg
            hot="dcb87515"
            hot_edge="d9b47947"
            text=MUTED
        "tab":
            bg="1f302e"
            hot="28403a"
            line="426058"
            text=AQUA
        "gold":
            bg="ddba7c"
            line="fde1a5"
            hot="f0ce8c"
            text="181b1c"
        "teal":
            bg="1e423f"
            hot="2c5650"
            line="47796c"
            text=AQUA
        "red":
            bg="462722"
            text="f2b799"
            line="975942"
            hot="61322a"
        "ghost":
            bg="101a1cb4"
            line="96794f81"
            text=GOLD
            hot="38322a"
    b.add_theme_stylebox_override("normal",box(bg,line,5))
    b.add_theme_stylebox_override("hover",box(hot,hot_edge,5))
    b.add_theme_stylebox_override("pressed",box("63523a" if kind!="gold" else "cca164",GOLD,5))
    b.add_theme_stylebox_override("focus",StyleBoxEmpty.new())
    b.add_theme_stylebox_override("disabled",box("141e20a6","353a37",5))
    b.add_theme_color_override("font_color",Color(text))
    b.add_theme_color_override("font_hover_color",Color("282017" if kind=="gold" else WHITE))
    b.add_theme_color_override("font_pressed_color",Color("251b16" if kind=="gold" else WHITE))
    b.add_theme_color_override("font_disabled_color",Color("70807e"))
    b.focus_mode=Control.FOCUS_NONE
    b.mouse_default_cursor_shape=Control.CURSOR_POINTING_HAND

static func button(parent,text,x,y,w,h,act:Callable,kind="flat",sz=15,tip="")->Button:
    var b=Button.new()
    b.text=text
    b.clip_text=true
    b.add_theme_font_override("font",font())
    b.add_theme_font_size_override("font_size",sz)
    paint_button(b,kind)
    b.tooltip_text=tip
    if act.is_valid():
        b.pressed.connect(act)
    return put(b,parent,x,y,w,h)

static func scroll(parent,x,y,w,h)->ScrollContainer:
    var s=ScrollContainer.new()
    s.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED
    var bar=s.get_v_scroll_bar()
    bar.add_theme_stylebox_override("scroll",box("121b1e","00000000",2,0,2))
    for state in ["grabber","grabber_highlight","grabber_pressed"]:
        bar.add_theme_stylebox_override(state,box("776446","00000000",2,0,2))
    return put(s,parent,x,y,w,h)

static func clock_text(t):
    t=int(t)
    return "%02d:%02d:%02d"%[t/3600,t/60%60,t%60] if t>=3600 else "%02d:%02d"%[t/60%60,t%60]
