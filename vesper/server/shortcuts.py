"""Private, read-only suggestions built from this seat's current character card.

The two clients use identical button order, hints and wording. The order lists
are preferences, never grants of abilities. Only the finished prose is sent.
"""

# Prefer eight frequent actions per situation. Existing engine verbs keep their
# keys so previously saved boards and the standard action menu still work.
PAGES={
    "圣武士":("attack 神圣感知 圣疗 察觉 洞悉 游说 祝福术 命令术",
             "attack 至圣斩 投标枪 圣疗 祝福术 虔诚护盾 神圣武器 疗伤术"),
    "术士":("游说 洞悉 魅惑人类 次级幻影 传讯术 法师之手 spark 迷踪步",
           "spark 冷冻射线 missile 护盾术 迷踪步 魅惑人类 shoot attack"),
    "奇械师":("shoot 指挥卫士 神导术 修复术 鉴定术 调查 开锁 奥秘",
            "shoot attack 力场撕咬 偏斜攻击 妖火 护盾术 疗伤术 星界火花"),
    "风暴牧师":("attack flame bolt heal light 察觉 洞悉 调查",
             "attack flame bolt heal 风暴之怒 cloud dodge aid"),
    "荒原游侠":("shoot attack 隐匿 察觉 调查 运动 dash aid",
             "shoot attack 隐匿 disengage dash dodge aid 察觉"),
    "星象法师":("spark missile light 奥秘 调查 察觉 游说 attack",
             "spark missile attack light dodge dash disengage aid"),
    "盾卫":("attack second 运动 威吓 察觉 调查 shield aid",
           "attack second dodge dash disengage aid shield 运动"),
}
BASIC={
    "attack":("sword","target"), "shoot":("bow","target"), "flame":("flame","target"),
    "bolt":("bolt","target"), "heal":("heart","target"), "spark":("flame","target"),
    "missile":("star","target"), "second":("heart","direct"), "aid":("heart","target"),
    "dodge":("shield","direct"), "dash":("boot","direct"), "disengage":("boot","direct"),
    "stand":("boot","direct"),
}
# The player chooses an actor/object, a board square, or simply edits the draft.
SPELLS={
    "圣火术":("flame","target"), "火焰箭":("flame","target"),
    "祝福术":("sun","target"), "虔诚护盾":("shield","target"),
    "命令术":("chat","target"), "疗伤术":("heart","target"), "英雄气概":("helm","target"),
    "庇护术":("shield","target"), "防护善恶":("shield","target"),
    "魅惑人类":("charm","target"), "护盾术":("shield","direct"),
    "强化属性":("bolt","target"), "迷踪步":("blink","point"),
    "次级幻影":("moon","point"), "传讯术":("chat","target"),
    "魔法伎俩":("star","direct"), "冷冻射线":("frost","target"), "法师之手":("hand","point"),
    "修复术":("hammer","target"), "神导术":("sun","target"), "妖火":("flame","point"),
    "吸收元素":("bolt","direct"), "滑腻术":("water","point"), "鉴定术":("eye","target"),
    "羽落术":("cloak","target"),
}
SKILLS={
    "察觉":("eye","留意周围的动静，寻找异常的细节。"),
    "调查":("search","仔细调查{target}，寻找线索。"),
    "洞悉":("eye","留意{target}的神情和语气，试着判断对方的意图。"),
    "游说":("chat","尝试说服{target}。"), "威吓":("helm","试着威吓{target}。"),
    "欺瞒":("chat","试着用谎言瞒过{target}。"), "表演":("star","尝试用表演吸引周围人的注意。"),
    "隐匿":("cloak","寻找掩护，放轻脚步，尝试隐藏自己的行踪。"),
    "运动":("fist","试着用力推开{target}。"), "体操":("boot","尝试保持平衡，灵巧地通过这里。"),
    "奥秘":("book","尝试辨认{target}上与魔法有关的痕迹。"),
    "历史":("book","回想与{target}有关的历史。"), "求生":("boot","寻找足迹，辨别前进的方向。"),
    "医药":("heart","查看{target}的伤势。"), "驯兽":("paw","试着安抚{target}。"),
    "巧手":("hand","试着不引人注意地操作{target}。"),
    "自然":("sun","尝试辨认{target}的自然特征。"), "宗教":("book","辨认{target}上的宗教标记。"),
}


def build(m,bag):
    entries={}
    names={}
    resources=m.get("resources",{})
    owned={e["name"]:e for e in bag if e.get("count",1)>0}

    def add(key,label,group,icon,mode,hint,words="",badge=None):
        row=dict(label=label,group=group,icon=icon,mode=mode,hint=hint)
        if mode=="target" and label in ("鉴定术","修复术","卫士修复","调查","奥秘","历史","自然","宗教","巧手","开锁"):
            row["bag"]=True
        if words:
            row["words"]=words
        if badge is not None:
            row["badge"]=str(badge)
        entries[key]=row
        names[label]=key

    def feature(label,icon,words,hint,badge=None):
        mode="target" if "{target}" in words else "direct"
        add("q-"+label,label,"职业",icon,mode,hint,words,badge)

    for key in ["attack",*m["spells"],"dodge","dash","disengage","aid","stand"]:
        if key not in BASIC or key in entries:
            continue
        label,reach,cost,note=m["abilities"][key]
        icon,mode=BASIC[key]
        if key=="shoot" and "手枪" in label:
            icon="pistol"
        group="法术" if key in ("spark","missile","flame","bolt","heal") else "动作"
        hint=" · ".join(x for x in [cost,f"{reach} 尺" if reach else "",note] if x)
        add(key,label,group,icon,mode,hint)
    if "light" in m.get("cantrips",[]):
        add("light","光亮术","法术","sun","direct","熄灭光亮术" if m["effects"].get("light") else "施放光亮术")
    if "cloud" in m["areas"]:
        add("cloud","云雾术","法术","cloud","point","选择中心 · 半径 20 尺 · 专注")
    if m["focus"]:
        add("dismiss","结束专注","动作","cloud","direct",m["focus"],"结束对"+m["focus"]+"的专注。")
    if "shield" in m:
        add("shield","卸下盾牌" if m["shield"] else "举起盾牌","动作","shield","direct","调整持盾状态")
    for name in [*m.get("cantrips",[]),*m["spells"]]:
        if name in entries or name in names:
            continue
        icon,mode=SPELLS.get(name,("star","direct"))
        words={"direct":"施放"+name+"。","target":"对{target}施放"+name+"。",
               "point":"在{target}施放"+name+"。"}[mode]
        if name=="迷踪步":
            words="施放迷踪步，尝试传送到{target}。"
        if name in ("护盾术","吸收元素"):
            words="尝试用反应施放"+name+"。"
        info=m["abilities"].get(name,[])
        hint={"point":"选择地图位置","target":"选择目标","direct":"直接拟稿"}[mode]
        if len(info)>=4 and info[3]:
            hint+=" · "+info[3]
        if name in m.get("cantrips",[]):
            hint="戏法 · "+hint
        free=resources.get(name+"（免费）")
        if free is not None:
            hint+=f" · 免费次数 {free}"
        add("q-"+name,name,"法术",icon,mode,hint,words,free)

    if "圣疗" in resources:
        feature("圣疗","heart","触碰{target}，尝试用圣疗恢复生命。","触碰 · 可在草稿中指定点数",resources["圣疗"])
    if "神圣感知" in resources:
        feature("神圣感知","sun","开启神圣感知，探查周围。","探查周围的神圣或邪恶气息",resources["神圣感知"])
    if "引导神力" in resources and m["role"]=="圣武士":
        feature("神圣武器","sword","用引导神力强化手中的武器。","引导神力 · 强化手持武器",resources["引导神力"])
        feature("驱散邪秽","sun","展示圣徽，尝试驱散邪秽。","引导神力 · 驱散邪魔和不死生物",resources["引导神力"])
    if m["role"]=="圣武士" and m["slot_max"]:
        feature("至圣斩","smite","近战攻击{target}，若命中则尝试追加至圣斩。","近战命中后使用法术位",m["slots"])
    if "标枪" in owned:
        feature("投标枪","spear","向{target}投掷标枪。","选择投掷目标",owned["标枪"].get("count",1))
    if "盗贼工具" in owned:
        feature("开锁","key","尝试用盗贼工具打开{target}的锁。","使用随身的盗贼工具")
    metamagic=m.get("notes",{}).get("施法与超魔","")
    if "术法点" in resources and "微妙法术" in metamagic:
        feature("微妙法术","moon","想用微妙法术隐去下一道法术的言语和姿势。","可与施法宣告一起追加",resources["术法点"])
    if "术法点" in resources and "延长法术" in metamagic:
        feature("延长法术","time","想用延长法术延长这次施法的持续时间。","可与施法宣告一起追加",resources["术法点"])
    if "星界火花" in resources:
        feature("星界火花","star","若本次武器攻击命中，尝试追加星界火花。","可追加到武器攻击宣告",resources["星界火花"])
    if m["wrath_max"]:
        feature("风暴之怒","bolt","尝试用风暴之怒反击{target}。","选择反击目标",m["wrath"])
    buddy=m.get("companion_state")
    if buddy and m["role"]=="奇械师":
        pet=buddy["name"]
        feature("指挥卫士","helm","指挥钢铁卫士"+pet+"保护{target}。","指挥"+pet+"保护指定目标")
        feature("力场撕咬","paw","指挥钢铁卫士"+pet+"对{target}使用力场撕咬。","附赠动作 · 指挥"+pet+"攻击")
        feature("偏斜攻击","shield","让钢铁卫士"+pet+"尝试偏斜{target}发起的攻击。","卫士反应 · 选择攻击者")
        if "修复" in buddy.get("resources",{}):
            feature("卫士修复","hammer","指挥钢铁卫士"+pet+"尝试修复{target}。","选择构装体或物件",buddy["resources"]["修复"])
    for name,bonus in m["talents"].items():
        if not isinstance(bonus,(float,int)):
            continue
        icon,words=SKILLS.get(name,("dice","尝试运用"+name+"。"))
        add("skill-"+name,name,"技能",icon,"target" if "{target}" in words else "direct",
            words.replace("{target}","目标"),words,f"{bonus:+}")

    def page(preference):
        order=[]
        def include(key):
            if key in entries and key not in order:
                order.append(key)
        for name in preference.split():
            include(names.get(name,name))
        # A newly equipped ranged weapon should be immediately reachable.
        if "shoot" in entries and "shoot" not in order and any(e["id"]==m["equip"] and e["name"]==entries["shoot"]["label"] for e in bag):
            order.insert(1,"shoot")
        for key in ["attack",*m["spells"],*m.get("cantrips",[]),*m["talents"],*entries]:
            include(names.get(key,key))
        result=order[:8]
        if m["prone"] and "stand" not in result:
            result[-1]="stand"
        return result

    explore,combat=PAGES.get(m["role"],("",""))
    return dict(explore=page(explore),combat=page(combat),entries=entries)
