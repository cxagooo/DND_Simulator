# 让主持人操作一张桌

这里的命令从 `vesper/` 运行。示例以独立的测试桌为准。JSON 可以直接写在参数中，或传 `@文件名`，或用 `-` 从标准输入读取。命令行和 MCP 共用 `server/tools.py` 的 `host_call`，玩家端只连接席位接口。玩家 HTTP 协议为第 2 版，本地主持工具使用独立的协议版本。

## 先读取，再结算

```sh
export VESPER_TABLE=bedroom
./dm status
./dm inbox
./dm view p1
./dm world --room bedroom
./dm world --id elder
./dm witnesses p1 --hearing
./dm preview p1 '{"target":"wardrobe"}'
./dm journal --player p1 --after 0 --limit 100
./dm agent
./dm character p1
./dm notes
./dm recap p1 --text
./dm catalog
```

`status` 的 `rev` 是整桌版本，`seq` 是最后一条事件号。`pending` 是各席位待回应事项，`fights` 按地点独立推进。`world` 不带参数仅列地点，加 `--all` 返回主持快照。`journal` 指定席位会按事件发生时的受众过滤。每批 1–500 条，用尾项 `n` 接着读。`recap` 提供当前情况、累计统计、最近 25 条关键事件和最近六场交锋各自最后 50 条记录。`--after N` 只统计之后的事件。`--text` 输出可直接阅读的版本。

`agent` 查看主持状态、是否续接、最近使用的工具及制作进度。`character p1` 显示该席完整人物卡，`notes` 显示 DM 私有笔记。自动主持的工作方式见[说明](agent.md)。

### 自动主持专用工具

同一张桌上的所有席位共享主 DM 的 Codex 线程。新宣告先交给行动分流，已掷骰的检定交给主 DM。线程可以连续使用只读工具和下表中的专用接口。服务为写入绑定当前请求号、行动者、受众和版本，并检查结算阶段。玩家 HTTP 没有这些入口。

| 名字 | 调用方式 |
| --- | --- |
| `vesper_read` | 用 `source` 选择 `module/book/pdf/layout/skills/actions/protocol/cast/journal/character/notes/designs`。PDF 使用从 1 起的 `page`。文本可用 `query/offset`，人物卡用 `player`。发言历史可组合 `player/query/after/before/recent/limit`，保留当时的听众。 |
| `vesper_resolve` | `cmd` 执行普通规则，或用 `steps` 顺序提交 1 至 12 步。遇到检定、危险或需要玩家重新决定时停下。检查实际返回的 `facts` 和票据。 |
| `vesper_adjudicate` | 对自由行动使用 `ops` 结算一次。可先单独提交带 `key` 的 `roll`，由主持读实骰后决定后果。 |
| `vesper_engine` | 用 `target/key/brief` 委托后台制作。把返回的 `apply` 或对应的 `fit.design` 放进本轮裁定。专职会话只有 `engine_reference/engine_validate/engine_preview/engine_deliver`。 |
| `vesper_reply` | 流式回复附带变更时用空字符串 `text` 预备，返回 `prepared=true` 后交付最终 JSON。兼容旧会话，非空 `text` 会整条交付。`audience=scene` 面向本次允许的听众，`self` 只给发言人。可带 `pages` 维护章节。未结算时可带确定性的 `ops`。已有 `facts` 后可补叙述、笔记和纯画面装饰，`ops` 此时只允许 `visual`。 |

普通答复用最终 JSON，如 `{"audience":"scene","text":"窗外风声渐止。"}`。先写受众，再写正文。只有确认属于最终答复的正文片段才向玩家显示。需要与正文一起保存的变更先在快照上验证，最终提交时再次检查版本和受众，受众范围不能超过预备时的范围。

玩家端对 `POST /view` 附加 `watch` 字符串，首次为空。后续回传上一响应的 `watch` 和世界版本 `since`，服务器可等待最多 380 毫秒。收到 `stream` 时用其全文替换临时行，即使 `rev` 没变。没有该字段则撤下临时行。正式发言始终以 `dialogue` 为准。切换席位时清空游标和临时行。

工具返回 `committed=false` 时本次调用没有写入。主持继续同一轮，可直接叙述、修正参数或换自由裁定。返回 `resolved=true` 或原请求已有 `facts` 时仅补叙述。多步只执行了一部分时，保留已发生的结果。

若想先知道 NPC 的实骰，向 `vesper_adjudicate` 发送 `{"ops":[{"op":"roll","key":"save","expr":"1d20+2"}]}`。这一批只放带键的投骰，受众 `to` 可选 `gm`（默认）、`self` 或 `scene`。返回 `resolved=false` 和 `dm_rolls.save.dice`，在当前宣告内持久保存。重试沿用同一键、骰式、优劣势和受众。玩家需自己确认的投骰仍发 `check`。模拟结果不计入实骰。

按判定需要用第二批 `ops` 提交后果。战斗中可用 `{"op":"spend","id":"$actor","cost":"action"}` 记动作。伤害可用 `expr` 现投、`amount` 传固定点数或 `roll_key` 引用本宣告先前的伤害骰，三选一。按 `type` 应用抗性和免疫，省略类型按无类型处理。没有状态变化就直接输出最终 JSON。

### 写入长期记录和新造型

- `{"op":"page","id":"gm","key":"未完成的事","text":"钟响前还甲。"}` 更新 DM 私有章节。改成 `id=p1` 则更新第一席的卡片，空串删除。自动回复的 `pages` 省略 `op`。数值和物品仍用对应的主持操作。
- `{"op":"journal","to":"p1","text":"窗外传来一声钟响。"}` 由本地主持向该玩家追加 DM 叙述。也可指定房间。当玩家有待处理请求时用 `reply` 完成原请求。
- `design` 用 `key/tracks` 注册经过校验的造型。用 `{"op":"visual","id":"p1","key":"breastplate","design":null}` 卸下装饰层，传入登记名即可挂上。现有示例见[银鸦](../examples/raven.json)。几何与动画参数见[制作 Skill](../skills/vesper-engine/SKILL.md)。
- `fit` 的 `id` 是原物件，`to` 是穿戴者，`ac` 是未加盾的护甲值，`seconds` 指定本次耗时，`design` 是已注册的造型。用 `toggle_armor` 加 `id/to/seconds` 穿脱已持有的护甲。需在战斗外，目标要可接触。用[狼首甲](../examples/wolf.json)在独立游戏中试演。

`view p1` 给出桌面、当下角色、队员概况、该玩家的行囊、所在房间可见事物、已实走路线、最近事件、先攻、待办和投票。`dialogue` 单独提供玩家和 DM 的发言。`here[].actions` 是基础动词，`extra` 是通过条件筛选的模组按钮，`me.abilities` 描述射程和费用。`feet` 按物件最近占地格算。主持决定行动条件。预设计算仍会核对资源与回合，例外由主持自由裁定。

### 同一层的房间

`view.floorplan` 按席位生成。`level` 标识当前层。`rooms` 以当前房间开头，每项有 `origin`、`size`、布景和 `visited`。在可见的已走过区域继续展开开着的门，最多向未探索区多展示一间的深度。关门、视线被雾阻断或未发现暗门时，不经该方向传递视角。原地不动也能看见已打开的隔壁。开门不记为跨过门槛。

- `links` 每条物理通道只出现一次。`door/back` 是一对门，`a/b` 是两端的房间，`cells` 是含门槛的同层绝对格。`fixture` 指定同一扇门的摆放位置。转角处 `rooms[].corners` 标出相邻墙需降低的两端长度。
- `here` 保留当前地点的对象，`floorplan.others` 提供隔壁可见对象，含 `room, room_name, via` 和允许直接选择的动作。`feet` 是经门的距离估计，实际绕路以 `preview.cost` 为准。主持的 `seat_view` 含 `connected` 房间边界、`open_links` 通道、`zones` 和 `here/nearby` 对象。用 `map_at` 同层坐标、`grid_ft` 五尺格距离和 `opaque` 遮挡辅助判断。主持选用定向能力即确认射程和视线，跨房间不会自动移动或开启本房先攻。
- `./dm preview p1 '{"room":"hall","at":[4,5]}'` 返回 `map_path`。当前房间可省略 `room`。玩家显示格号从 1 开始，规则工具 `{"verb":"move","room":"hall","at":[4,5]}` 指红石大厅的第 5 列、第 6 行。`at` 始终是目标房间内坐标。只读预览不代替规则结算。动作途中的危险、先攻或检定可能打断移动。
- 角色抵达隔壁后，`room.id` 表示现在所在区域。战斗与消息受众按地点处理。事件中的 `level/map_path` 只用于动画。相邻区域的旁观者可能收到只含路径的 `motion`，不会因此收到玩家发言或个人骰面。

用 `world --room 房间号` 查询仅供主持的 `layout.level / origin / passages`。新增房间可在 `room.area` 或 `set_room.set` 指定 `map_level` 及整数原点 `origin:[x,z]`，各轴范围为 −4096 至 4096。省略层号时可由唯一的 `floor` 楼层名推断。未指定原点的房间会尝试按配对门对齐。门的 `wall` 指定朝向，落脚格在门内。新模组还可在 `modules/layouts/模组编号.json` 中以 `levels` 指定房间原点，以 `bends` 指定同层过道拐点。重叠或手工布局堵住门外的过道会被拒绝。建议用 `simulate` 验证整批建房、设门和 `link` 操作。

```sh
./dm simulate '[{"op":"weather","room":"bedroom","light":"dim","tint":"bfd4ff","energy":0.8}]'
./dm apply '[{"op":"camera","to":"p1","at":[4,3],"zoom":1.4,"yaw":132,"pitch":35,"grid":true}]' --rev "$REV" --uid "$REQUEST_ID"
./dm play p1 '{"verb":"open","target":"wardrobe"}' --rev "$REV" --uid "$REQUEST_ID"
./dm roll 1d20+3 --mode 1 --to p1
```

- 每个写操作前刷新 `REV`。每个不同宣告用独有的 `REQUEST_ID`，6–100 位英数字、下划线或横线。仅同一请求重试时复用。`replayed` 表示之前已提交，保留原骰面。所有写操作共用 SQLite 事务，任一操作失败不提交。`simulate` 在丢弃的副本上运行，模拟所得骰面没有效力。
- `apply` 接受数组，每批最多 80 个操作，级联总数最多 400，嵌套最多 8 层。`--actor p1` 或 `reply` 绑定 `$actor`。`$room` 取行动者当前房间，场景钩子和带目标的 `reply` 还可用 `$self`。替换仅在操作的引用字段进行，文字和对象内部的任意字符串不展开。
- `play` 通过常规玩家规则执行一次授权的操作。`roll` 独立投骰，默认只有主持人看见，`--to team` 全队，`--to 房间号` 在场者。单颗 d20 可用 `mode` 为 1、0、-1 表示优势、普通、劣势。骰式支持 1–30 颗 2–100 面骰，整数加减值最多两位。示例 `2d6+3`。
- `./dm backup .local/独立文件名.sqlite` 备份整桌，含主持记录和席位码的验证值。输出目标必须为空。`./dm init --start bedroom` 只创建桌面。`invite` 生成一次分发、绑定后持续使用的席位码，`renew p2` 轮换凭证，原码失效。`wait --seconds 30` 等待开放消息。

## 用玩家画面检查布景

`frame` 读取一次所选席位的视图，独立渲染，不加入桌面、不操作玩家窗口。画面含本席私有消息，勿直接共享。CLI 指定一个新 PNG 文件，MCP 的 `vesper_frame` 直接返回图片。通过 `--renderer web` 或 MCP 参数 `renderer` 选择 Three.js 和临时无头 Chromium。可用 `CHROMIUM_BIN` 指定浏览器。源码目录默认优先用已有的 Godot，独立网页包默认用浏览器。Godot 无桌面渲染可用 Xvfb。

```sh
./dm frame p1 --grid --labels --yaw 130 --out .local/站位.png
./dm frame p1 --renderer web --mode map --out .local/连通图.png
./dm frame p1 --mode bag --target elder --out .local/行囊.png
./dm frame p1 --mode inspect --target mirror --out .local/观察.png
./dm -t foyer frame p1 --ops @examples/clock.json --target clockwork --out .local/前厅试摆.png
```

模式有 `board / map / routes / inspect / doorway / sheet / bag`。近看要求背包内或该席位已经实际观察的目标。`doorway` 的目标必须是本席目前能望入的敞开门。`--ops` 先在副本执行，以上最后一个例子需有席位在前厅的 `foyer` 桌。画面用于检查空间和可见性，副本上的操作、检定与叙述均不落盘。

## 接待玩家

普通宣告由最终发言决定。快捷动作默认起草文字。按住 Shift 完成选择时逐行追加，发送时整段共用一次 declare 请求。按住 Ctrl 直接发送本次生成的文字，保留原草稿。两键同时按住时优先追加。收件箱的 declare 请求包括发言人、原文、原地点、听众、当时的待办编号及事件号。玩家改写预填文字后，主持人只能看到改过的版本。不要推测原始按钮。

- 只需问答时直接 reply。答复默认为当时同室的人，个人结果加 --to p1。处理未建模变化时可用 --ops 在同一次事务里更新场景和 DM 发言。
- 需要调用现成规则时先 resolve，使用实际请求号和动作。投待办用原票号。保存后同一请求变成 outcome。读取 facts，按这次实际发生的事回复。该编号不能再使用规则工具。命中、豁免、法术位和行囊都以存档为准。
- 每次调用前检查版本。不同的写入用独立请求标识，网络重试沿用原标识。手动接手自动主持中断的请求时先区分 declare 与 outcome。旧存档的 review 如仍有未决动作，可在核实后以 reply --approve 完成。
- 个人检定和建议通过 check 或 offer 交给玩家选择。检定弹窗的「确认投骰」直接产生 outcome。其他按钮按普通发言处理。新的 declare 请求不要再用旧按钮的 --approve。

```sh
./dm inbox
./dm view p1
./dm resolve "$QID" '{"verb":"open","target":"wardrobe"}' --rev "$REV" --uid "$UID1"
./dm inbox
./dm reply "$QID" '柜门敞开，里面只有灰尘。' --rev "$NEXT_REV" --uid "$UID2"
```

例如，临时允许在前厅后空翻，失败倒地，不扣血。先核实人物加值和当前回合。

```json
[
  {
    "op":"check","to":"p1","label":"后空翻，失败会倒地","expr":"1d20+1","dc":15,"mode":0,
    "cost":"action","seconds":6,"success":"你稳稳落地。","failure":"护膝一滑，盾沿撞在地板上。",
    "fail_ops":[{"op":"stat","id":"$actor","set":{"prone":true}}]
  }
]
```

`check` 和 `offer` 可加 `target`、`range`（默认 5 尺）、`expect`（目标应保留的字段和值）、`items`（须仍然携带的编号）、`pay`（确认后才收取的代价）。`cost` 取 `free / action / bonus / interact`。通常允许撤回。`required:true` 只用于已经触发的强制豁免。resolve 已经保存了检定结果，无需额外请求旁白。`view.ticket` 只含显示文案、可选项和可见检定数据。`answer` 需携带票号和其中一个选项，旧票无效。`dice_policy` 可开关实体骰。仅在 `ticket.report_count` 存在时，`answer` 可带等长的 `reported` 原始 d20 数组。

开桌时加 `--physical`，或用 `[{"op":"dice_policy","physical":true}]` 改变活桌。个人先攻、豁免、专注、死亡豁免以及符合条件的 d20 检定允许报点。报出的骰面按原始值计，优势或劣势时报告两颗。服务器加上修正值，记录骰面来源。自由骰、攻击和暗骰仍由团桌处理。

`witnesses p1 --range 30 --hearing` 从 p1 的位置查同室目击者和听众。用 --blind 忽略视觉。玩家发言只传到同室玩家。仅在角色实际说话或展示物品时，使用 perceive 与 remember:true 给目击者或听众留下对应记忆。听到的说法保留为未经核实的原话。

## 事物、地点和装配

寻路时，队友所在格是可以经过的困难地形，每经过一格另加 5 尺消耗，不能作为预定终点。`preview.cost` 是实际消耗，规则记录里的行走距离按经过格数统计。

编号匹配 `[A-Za-z][A-Za-z0-9_-]{0,47}`。保留 `gm`、`team`、`p1` 到 `p4` 和 `p1_g0` 一类初始物品编号。每格 5 尺。`at:[x,z]` 是物件占地的西北角，零起算，向东、向南为正。界面行列号从 1 开始。前端场景 1 单位对应 1 格，Y 轴向上。`size:[宽,深]` 默认一格。斜走花一格，不能挤过墙角。

```json
[
  {"op":"spawn","entity":{"id":"cup","name":"铜杯","model":"bottle","kind":"item","room":"kitchen","at":[3,2],"desc":"一只带凹痕的杯子。"}},
  {"op":"attach","id":"cup","to":"bench","socket":"table"},
  {"op":"memory","id":"cup","text":"杯底有旧水渍。"}
]
```

| 用途 | 操作约定 |
| --- | --- |
| 创建和移除 | `spawn.entity` 放置新事物。`grant.entity` 加 `to` 放入指定角色行囊。`edit.id/set` 修改非玩家属性。`remove.id` 移除，不可删除玩家或直接删掉参战敌人。处理关联的容器、子物件和门时保持引用有效。 |
| 归属与挂点 | `give.id/to` 移交旧物。`attach.id/to/socket` 挂在场景实体上，已有 `hand/head/back/nostril/muzzle/shelf/table`。`detach.id/room/at` 独立放置。`route.id/at` 在当前板上寻路。`relocate.id/room/at` 用于非战斗的主持调度。 |
| 场景 | `room.area` 建立房间，最少提供 `id,name,floor,theme,size,intro`。`set_room.id/set` 编辑。两侧各 `spawn` 一个 `kind:door`，再 `link.id/other` 双向连接。`patch_scene.room/decor` 整体替换装饰。`weather.room` 可加 `fog,energy,tint,light`。 |
| 属性与状态 | `stat.id/set` 修改生命、上限、护甲、命中、伤害、速度、法术位、技能等。`status.id/set` 调整角色名、外观、职业描述。`effect.id/key/value` 支持固定伤害 `damage`、治疗 `heal`、一般状态。`null` 清掉一般状态。`damage.id/expr/type` 按骰式结算伤害。 |
| 交战 | `fight.room` 开始先攻，`peace.room` 暂停。`tactic.id/strategy` 设 `threat / finish / hold`，可附 `focus` 优先目标。`clock.seconds` 推进非战斗时间。`extinguish.id/residual` 减弱或结束火势。 |
| 临时区域 | `{"op":"zone","id":"mist","room":"street","at":[5,4],"kind":"fog","radius":20,"duration":60}`。单位为尺和秒，持续 0 表示不自动到期。`kind` 可用 `fog/light/mark`。可加 `color/name/focus`。`{"op":"unzone","id":"mist"}` 移除。 |
| 信息与记忆 | `memory.id/text` 记主持私有事实。`flag.key/value` 存世界状态。`reveal.id/to` 让一名玩家发现隐藏物件，`recall.id/to` 清除其对该物件的当前细看与重试记录，历史团志保留。`annotate.id/to/label/text` 单独补充观察结果。 |
| 感知与镜头 | `note.text/to` 直接叙述。`perceive.id/text/range` 基于来源、距离、视线和听觉分发，默认 `sight:true,hearing:false`。`ping.room/at` 标点。`camera.to` 可附 `at,zoom,yaw,pitch,grid`，角度用度，缩放 0.65–3。 |
| 新动作 | `bind.id/key/command` 令物体出现专属按钮，`unbind.id/key` 移除。`command` 包含 `label,ops`，可含 `confirm,cost,seconds,when,know,items,scope`。`when` 按旗标比较，`know` 按该玩家已知线索，`items` 按持有物。`scope` 为 `scene`、`carried`、`held` 或默认的 `either`，分别限场景、随身、手持或不限。 |

`./dm catalog` 是可机读的动词、工具、模型、几何部件、职业与能力表。`server/director.py` 还定义了供模组触发器使用的条件和流程操作。门两侧开合联动。`kind` 支持 `prop/item/container/door/foe/npc`，玩家由入桌建立。敌人需 `hp,maximum`，可带 `ac,hit,damage,dex,init,speed,swings,resist,immune,drain,phase`。`block` 控制占地，`opaque` 控制视线。`wall` 取 `N/E/S/W`。纯装饰 `decor` 不可拾取，重要的互动对象应放入 `things`。

云雾术由玩家选择 `cloud` 和 `at`，确认后消耗动作与一环位。中心保持在原格，20 尺半径，受伤时可能需要专注检定，`dismiss` 放弃专注。雾会拦截依赖视线的法术和细看。桌面仍标识已知棋子，可对已知位置尝试近战和射击。雾内匿踪和未知位置由主持人判断。

在 5 尺外、30 尺内使用 `gaze` 原地观察。视觉线索的 `range` 默认 5 尺，可提升至 30 尺。`gaze` 与 `inspect` 分别触发同名钩子。前者不靠近，不能取得仅可触摸或贴近发现的线索。暗骰按同一线索、角色、照明条件复用，不能靠重复点选刷结果。

门和拱门可设 `sight` 表示门口能看到的纵深，默认 15 尺，0 禁用，最多 30 尺。门开、角色在 5 尺内且视线通畅时，`view.here` 里的门会有 `outlook`。其 `objects` 仅含门内视野里的可见造型，排除隐藏、附着、`concealed:true` 和未出柜的物体。`right/depth` 是相对门框向右和向前的格数。此时还没有访问目的地，不能隔着门拾取或攻击。

## 每个新团的特化

1. 将剧本拆成地点、实体、相邻出口、常态描述、条件线索和触发事件。用已给的剧本作为依据，另写文字与布景。`modules/death_house.json` 是可直接使用的模组。`tools/death_house.py` 是其作者源。引擎加载 JSON，开桌后存为该桌独立快照。
2. 查看 [风车座钟扩展](../examples/clock.json)。它用 `assembly`、`parts`、`bind`、`perceive` 和 `memory` 构建一只原本不存在的座钟。`parts` 可附加在常规模型上。部件 `shape` 取 `box/ball/cylinder/rod/light/model/picture`。`at:[x,y,z]` 为模型局部单位，`rotate` 是三个角度，`color` 为六位 RGB，材质 `plain/metal/wood/glow`。`picture.image` 为所有客户端 `client/art` 中已存在的 PNG 基名。禁止脚本、网络地址和文件路径。每组最多 160 个部件、3 盏灯、14 个预制模型。
3. `desc` 只写远看能知的内容，`detail` 写接近细查后的常态，柜子可另设 `exterior`。`clues` 各有独立 `key/dc/text`，可附 `skill,visual,ops,close_parts`。`close_parts` 只在发现后发给该席位，且仅近看绘制。`hidden:true` 的物件要由 `reveal/discover` 等揭示。避开远景发光、按钮、提示和名称剧透。`on` 可响应 `near,inspect,open,close,enter,take,use,attack,break,defeat,ignite,douse` 等事件，`once` 配旗标控制全桌一次性效果。
4. `starts` 定义入口、位置、时间、随身物品和分支初始化。可用 `carry,patch,add,first_stats,first_items,worn,crossings,flags` 重建开局，保留原始团桌。`terrain.water` 与 `terrain.platforms` 控制水面和高台。场景主题可选 `street/manor/stone/dust/terrace/attic/crypt`。

```sh
./dm compose --out .local/clock-house.json @examples/clock.json
./dm validate .local/clock-house.json
./run -t clock-test --module .local/clock-house.json --start foyer
```

`compose` 只允许静态布景操作，拒绝覆盖已有输出。支持多个按序扩展文件。`validate` 逐个开局模拟四个席位加入并生成公开视角。实际路径、叙事和发现条件仍需试玩。有角色已在场时，用备份后的一次 `apply` 调整当前桌。

## MCP 与玩家接口

`./dm -t bedroom mcp` 启动本地 stdio MCP 服务。配置例子中的绝对路径要换成实际位置。

```toml
[mcp_servers.vesper]
command = "/absolute/path/to/vesper/dm"
args = ["-t", "bedroom", "mcp"]
```

工具名为 `catalog / status / agent / character / notes / view / frame / world / witnesses / journal / recap / inbox / preview / simulate / apply / play / resolve / reply / roll / sync`，每个都加 `vesper_` 前缀。`tools/list` 返回输入 schema。`apply,play,resolve,reply,roll` 都接受 `rev,uid`。MCP 授予本机受信任主持权限。不要将其暴露给玩家或直接将第三方聊天文本拼接到 shell 命令。

网络端接受 JSON POST，使用 `Authorization: Bearer 席位码`。请求体上限 16 KiB。成功返回 `ok/data/protocol/bridge`。所有操作按凭证确定席位。明文 HTTP 只用于可信局域网。

| 接口 | 参数与可见范围 |
| --- | --- |
| `/join` | `name,role` 绑定或重连本人席位 |
| `/view` | `since` 轮询本人视角。`dialogue` 是两种发言，`events` 供动画使用 |
| `/preview` | `at` 可配 `room`，或传 `target`。仅读取路径 |
| `/relief` | `target` 查当前席位获准近看的精细模型。无权选择模型变体或文件 |
| `/declare` | 只收 `uid,rev,text`。拒绝附带角色、动词、目标或操作的请求。旧版 `/act` 已停用 |
| `/roll-check` | 只收 `uid,rev,ticket`。确认本席当前的 `check` 票号，返回 `receipt` 和本席 `view`。不接受指定骰式、结果、报点、角色或命令 |
| `/retry` | 自动主持模式下只收 `{"rev":当前整数版本}`。只恢复本席首条可重试的原请求。返回本席新视角。版本过期、无可重试项、非本席或重复提交返回 409 |
| `/journal` | `after` 翻阅本人当时可见的发言，每页最多一百条。`speaker` 只取 `player` 或 `dm` |
| `/recap` | `after` 只读统计，供需要复盘的客户端使用 |

同源 GET 仅服务浏览器公开资源。只有桌主以 `--web` 启动本机大厅时，回环地址加本次进程临时令牌才能使用 `/desk`、`/desk/start`、`/desk/invite`。席位码不能当桌主令牌用。主持写入仍经本地 CLI 或 MCP 执行。

新客户端仅在 `ticket.roll_now` 为真时显示「确认投骰」，连接旧服务器时仍可用文字回应。确认时服务器在同一事务内核对原票号与现场条件，按已定的骰式和优势或劣势掷骰，支付代价并保存结果。请求使用原 `uid` 重试会返回相同的 `receipt.dice`。换新编号再次确认已消费的票号会被拒绝。

确认只排入一条 `outcome`。Agent 收到的 `request.check` 含 `label,dc,dice,passed`，可用时还带发起检定的原话 `attempt`。`dice` 记录原始骰面、取值、加值和总数。`facts` 仅含实际发生的结果。私有检定的内容和骰面不会加入公开发言。

本人有中断时，`/view` 携带 `handoff: true` 和 `interruption`。其中 `reason` 为分类，`retry` 表示原请求是否可继续，`narration` 表示只剩叙述。其他席位看不到这些诊断。重试不会写入玩家发言，不接受请求号、动作、目标或补充文字。没有新草稿时用原发送键重试。桌主模式禁用该接口。

桌主可从 `inbox` 读取 `handoff_reason`。旧版的 `ruling` 表示主持主动转交。当前的 `no_reply` 表示提醒后仍未交付答复，`protocol` 表示工具协议不兼容。还可能出现 `timeout`、`network`、`login`、`limit`、`missing`、`cli`、`invalid` 和 `internal`。转交回执在 SQLite 的 `receipts.action` 中保留请求号、阶段、原因及 Unix 时间。不会把模型的原始错误流写进团志或转交记录。没有原因字段的旧转交、`manual` 和 `legacy` 由桌主接手。

玩家发言和队列操作只更新 `rev`。裁定等现场变更同时更新 `world_rev`。对于未执行的宣告，重试前后复核原现场版本，过期显示 `stale`。对于已有 `facts` 的结果，沿用原受众补充叙述。允许附上文字笔记和公开装饰层，不能改变数值、移动物件或重新掷骰。设置物件的 `commands.<key>.dm_only` 为 `true` 可将互动留给主持。仅当对象可见且条件满足时，自动主持才会看到该键和标签，玩家端不显示该动作。

桌主的 `table.sqlite` 保留完整事件。`resources.json` 保存可读资源，`journal.md` 保存玩家与 DM 的文字，包含各席位私有回复。每席导出一份 `character-p1.md` 等人物卡，另有 `dm-notes.md`。这些文件使用相同的存档版本，写盘中断可用 `./dm sync` 同步。用上文的操作修改原记录，直接编辑导出文件不会回写存档。不向玩家分发这些文件、席位密钥或模组底稿。
