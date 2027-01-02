# 暮影桌操作与动作记录

修改引擎前先读[引擎设计指示](docs/design-log.md)。每次收到新设计或调整指示，追加用户原话并同步现行约定。新旧指示分条保留。主持、续跑、备团或复盘先读 [vesper-dm](skills/vesper-dm/SKILL.md)。以下命令在 `vesper/` 下执行，和上层赤帆港的 `./act` 分开。

## 先看现场

Godot 和 Three.js 共用同一张棋盘。用 `./dm catalog` 查工具，指定桌名后依次读 `status`、`inbox`、`view p1`、`character p1`、`notes` 和 `world --id 目标`。`world`、私骰、DM 笔记和全桌调用记录只给主持。`journal --player p1` 表示当时发给该席的事件。玩家知道的内容和人物知道的内容需要分别判断。

拿到宣告后，先查 `request.steps`、`dm_rolls` 和 `check`，再查当前场景、模组和人物记忆。由主持决定能否做到、谁看见或听见、是否需要投骰、消耗、经过时间、敌人反应和剧情。模组中已有的 on、commands、clues、策略、数值和历史操作供主持参考。读到一串旧操作时，按当下情形挑选结果，用现行工具记录。不要把旧脚本原样提交，也不要沿用上次的成功、伤害或落点。

## 从宣告到叙述

- 「私聊 Agent」能主动主持。例「让阿扎姆走近营地并向全队喊话」。私聊用 `vesper_resolve` 在 cmd 内写 actor，`vesper_adjudicate` 分步处理 spawn、track、实骰和后果，`vesper_reply` 写明确的 audience 和玩家正文。核对 seat_views 与主持回执，原私信不外发。用 `python3 -m unittest discover -s tests -p test_private_dm.py` 和 `python3 tools/web.py --only dm` 在临时桌验证。
- 手动审批在「排队中的宣告」点「先处理」即可跳过队首，等开始生成后再逐项审批。点「取消」或「取消宣告」静默关闭待办，保留已执行的步骤和骰面。纯人工桌也能选单。用 `python3 -m unittest discover -s tests -p test_review.py` 和 `python3 tools/web.py --only dm` 验证选单、草稿、静默取消和旧票失效。
- 主持台按住 F8 或麦克风听写。协作时可点「亲自回复」跳过生成或接管待审批的提议。以人类 DM 实际交付的团志为准。纯人工用 `./black-road --manual`。在临时桌用 `python3 tools/web.py --only dm` 验证听写和直接回复。
- `./black-road --co-dm` 或 `./run --web --co-dm` 启用[协作主持](docs/agent.md#人类-dm-与-codex-协作)。人类 DM 在主持台顶栏切换手动审批与自动批准。自动批准立即放行当前提议，后续生成、工具和交付都由服务端批准。切回手动从下一项等待。Agent 仍须按工具回执继续。用 `python3 -m unittest discover -s tests -p test_review.py` 在临时桌验证切换、改稿、实骰、多人私聊、后台制作和中断恢复。

- 在团志或 J 完整历史勾选已送达的发言，点「共享」指定其他角色或所有人，点「加入笔记」追加并保存，再用「笔记」编辑。共享只投递原文，收件人下次宣告或投骰时查 shared。个人笔记不进入主持上下文。用 `python3 -m unittest discover -s tests -p test_journal.py`、`python3 tools/web.py --only hall` 和 `./check` 在临时桌验证分席、重试和两端编辑。
- 玩家只有一个固定输入框。按钮默认拟稿，按住 Ctrl 直接发本次文字，Shift 逐行追加，二者同时按住时优先追加。语音在 Agent 旁选 Whisper 或 Codex，按住麦克风或 F8，松开追加，Esc 取消。`POST /declare` 只发最终文本及请求号和版本。任何人可随时说明意图。
- [分流 Agent](skills/vesper-route/SKILL.md) 可以处理肯定无事的同室步行。风险或歧义转给主 DM。[扮演 Agent](skills/vesper-roleplay/SKILL.md) 只在明确的普通对话时直接回应，自己选择值得记住的见闻。混合行动仅拟台词。主人物资料用 `modules/voices/<模组编号>.json`，参考[口吻 Skill](skills/vesper-voice/SKILL.md)。
- [非战斗任务池](docs/agent.md#非战斗任务池)用于自动主持和协作自动批准。分流 low 用 `wait_for` 列出依赖的请求号。冲突重算时先查同一请求的实骰和已执行步骤。手动审批与战斗仍逐项处理。网页 Agent 弹窗可查池中数量。用 `python3 -m unittest discover -s tests -p test_task_pool.py` 验证并行、等待、误判和审批切换，`python3 tools/agent_wire.py` 在临时桌用本机模拟服务验证两个 CLI 调用重叠。
- 主 DM 在 `server/agent.py` 接续本桌会话。既可直接叙述，也可多次调用 `vesper_adjudicate` 或 `vesper_resolve`。一次操作批次原子提交，用不同 `step` 标记不同步骤。重试沿用原请求、步骤名和内容。已有结果仍可补写后果。投骰工具只记原始数字。
- [主持上下文](docs/agent.md#主持上下文)每轮保留完整请求与即时状态。长会话的 `changes` 按版本列出笔记、背包、商队和 NPC 记忆摘要的变化。缺基准时用 `vesper_read` 查 notes、character、roster，或用 `vesper_world` 查人物记忆。在临时桌用 `python3 -m unittest discover -s tests -p test_agent_context.py` 验证分席、私聊、投骰、变更与删除、压缩后重建和正文翻页。
- 玩家原话默认只给本人和 DM。用 `share` 逐席转发原话，`journal` 给其他席位分别叙述，`memory` 单独记录人物所得。公开片段和私密宣告分开。最终 JSON 先写 `audience` 再写 `text`。只流式发送选定受众的最终正文。可先用空 `text` 的 `vesper_reply` 预备非随机改动或笔记，与正文一起提交。玩家团志只显示玩家和 DM。
- 开团、重连、调用检查和协议详见[长会话](docs/agent.md)、[浏览器](docs/browser.md)、[工具协议](docs/protocol.md)。`./dm -t 桌名 agent` 可查状态。桌主在团志顶栏 Agent 弹窗设置各角色推理等级并查看调用原文。不要分享 `*.agents.sqlite*`。当前服务返回 `protocol=2`、`dm_api=2`。接回原桌先确认旧进程已停，再用 `./run --web -t 桌名 --reconnect`。刷新网页不会替换后端。

## 现行工具速查

下表 JSON 为操作数组中的元素，`verb` 为 `resolve` 的快捷指令。手动主持可先 `./dm -t 桌名 simulate @改动.json --actor p1` 查看副本的 `changed`，再用 `adjudicate 请求号 @改动.json --step 步骤名` 和 `reply 请求号 '叙述' --to p1`。独立布景用 `apply`。核对当前版本、席位和真实编号。

| 场景 | 调用示例 | 前提与核对 |
| --- | --- | --- |
| 测距与路径 | `./dm measure p1 mirror`、`./dm preview p1 '{"room":"hall","at":[4,5]}'` | 改成实际目标。量尺含隐藏物，参考线仅用本席地图。5 尺一格。路线为空时仍可指明落点。 |
| 摆棋、穿门 | `{"op":"relocate","id":"p1","room":"hall","at":[4,5]}`、`{"verb":"move","room":"hall","at":[4,5]}` | 可以跨层、叠放。move 能画出路线时带动画。核对 `me.at`、`me.map_at` 和已走路线。单纯摆放不推测经过的门。 |
| 门、柜、观察 | `{"verb":"open","target":"wardrobe"}`、`{"op":"annotate","id":"mirror","to":"p1","text":"木框内沿刻着细纹。"}` | 先裁定锁、距离和线索。双向门同步开闭。按需要同批 `display` 遮住房间或物件。查两席 `view` 和 `frame`。 |
| 显示与分席 | `{"op":"display","id":"nursery","to":"p2","visible":false}`、`{"op":"share","to":["p2"]}` | `visible:null` 恢复默认。`share` 需要现有宣告。用 `journal --player p2` 和另一席对照，单独判断 NPC 所知。 |
| 玩家亲投 | `{"op":"check","to":"p1","label":"开锁","expr":"1d20+3","dc":12}` | 确认按钮直投，报点另用本人原始骰面。DC 默认私密。查 `check.dice`，自行处理成败与代价。撤销用 `dismiss`，替换加 `replace:true`，旧版休息投票可用 `clear_vote` 清除。 |
| 命中与伤害 | `{"op":"hit","expr":"1d20+4","ac":13}`、`{"op":"damage","id":"shade","amount":5,"by":"p1"}` | 核对目标和加值。hit 返回骰与差值。伤害写净值。0 生命不会触发死亡、豁免、敌人行动或结束战斗。独立实骰用带 key 的 roll。 |
| 资源、回合、时间 | `{"op":"resource","id":"p1","key":"铜针","delta":-1}`、`{"op":"track","order":["p1","p2"],"active":"p2","round":2}`、`{"op":"clock","seconds":6}` | 人物卡既有字段用 stat，任意计数用 resource。查 `character p1`、`status`、`resources.json`。改时间不会触发任何定时后果。 |
| 按数量交接物品 | `{"op":"give","id":"p1_g3","to":"p2","count":3}` | 玩家按 B 选物品、数量和接收人，「确认转移」后生成一条宣告。主持核对持有者、余量和距离，批准的各项一次记账。默认从宣告人行囊扣除，独立操作指定 owner。查双方 bag。见[按数量交接物品](docs/protocol.md#按数量交接物品)。 |
| 分部位换装与来源 | `{"op":"loadout","id":"p1","slots":{"main":"p1_g2","off":null},"sources":{"ac":{"@p1_g0":16,"防御风格":1}}}` | 玩家按 I 点「确认修改」，整批宣告交主持。核对本人物件和原部位，批准后同批用 stat 写最终数值。来源只填本人已知的效果。见[部位和核对方法](docs/protocol.md#分部位换装)。 |
| 物品、穿戴与展示 | `{"op":"give","id":"elder","to":"p1"}`、`{"verb":"equip","target":"elder"}`、`{"op":"attach","id":"hat","to":"p1","socket":"head"}` | 查同一物件的 owner、equip 或 parent。收进容器用 store。转移或卸下物件不自行增减数值，明确调用 fit 或 toggle_armor 可同时改 AC。 |
| 长期记录 | `{"op":"page","id":"gm","key":"约定","text":"第三声钟响前归还。"}`、`{"op":"memory","id":"rose","text":"她记住了他的名字。"}` | page 按节替换，空文字删除。id 为本人则写人物卡。查 `notes`、`character p1`、`world --id rose`。 |
| 雾、火与照明 | `{"op":"zone","id":"mist","kind":"fog","room":"hall","at":[5,4],"radius":20}`、`{"op":"edit","id":"family","set":{"fire":1}}` | 看实际落点。雾、光、火供展示与测量。想熄火、移除区域、消耗水或处理专注时逐项写入。可用 to 控制标记的受众。 |
| 单次动画 | `{"op":"fx","actor":"p1","target":"shade","fx":"flame","to":"p1,p2"}` | 选择同时显示两个棋子的席位。只演示，另行裁定后果。用 `test_board.py` 检查收件人与无附加消耗，`tools/online.py` 和 `tools/web.py` 运行前端。 |

## 模组动作和新表现

- 《死亡之屋》的画像、苹果、银叉、鹿角、狼头盔、弩矢和临时互动保留原编号。用 `world --id elder`、`world --id bench`、`world --id wolf2`、`world --id denfire`、`world --id locker` 读相关设计。可查各物件的 `show`、`feed`、`bite`、`decorate_hat`、`wear_hat`、`pry` 提示，核对玩家当前持有物。喂苹果后收回画布可用 `give` 和 `memory`，把画像举给某人看另选受众。孩子被扛走时查 `rose` 或 `thorn` 的处境和 `force_inside` 提示，分别决定反应、随行位置和谁察觉。`custom` 只读意图提示。
- 隔门攻击先看两端位置和门。`{"verb":"flame","target":"shade"}` 只投豁免，是否打中、伤害与行动消耗由主持继续处理。休息、点灯、扑火、死亡豁免、拆画、取盔和治疗同理。需要任意新操作时可组合通用工具，按钮只在 `bind` 里留拟稿标签。
- 特化用 `compose` 生成新模组，见[风车座钟](examples/clock.json)。改《死亡之屋》作者源 `tools/death_house.py` 后用 `python3 tools/death_house.py` 同步。临时桌验证新动作，再把调用、前提和验证补到这里。重置时保留实现和旧桌。
- 缺画面用[引擎制作 Agent](skills/vesper-engine/SKILL.md)。`simulate @examples/wolf.json --actor p1` 在 gallery 试装，按当前人物指定最终 AC 和耗时。`examples/raven.json` 试挂动态造型，`examples/moths.json` 先把灯具目标换成当前编号。撤下用 `{"op":"visual","id":"lamp","key":"moths","design":null}`。交付只改画面。用 `python3 tools/agent_frames.py` 对照两种渲染器。

## 验证

角色快捷栏用 `./dm -t 桌名 view p1` 查 `me.quickbar` 的 explore、combat 和 entries。浏览器和 Godot 共用 `server/shortcuts.py` 的排序、目标类型、措辞与角标。按 X 手动切页，1 到 8 选动作，9 打开更多。点技能生成普通宣告，主持按原流程裁定。用 `python3 -m unittest discover -s tests -p test_shortcuts.py` 验证七张卡和换装刷新，`python3 tools/web.py --only shortcuts --out /tmp/vesper-quick` 检查地图、行囊、切角和手机。Godot 操作验证已纳入 `./check`。

按数量交接用 `python3 -m unittest discover -s tests -p test_transfer.py` 在独立桌核对拆分、合并、越界回滚、审批和重试。用 `python3 tools/web.py --only transfer --out /tmp/vesper-transfer` 验证桌面和手机。Godot 操作验证已纳入 `./check`。

分部位换装在临时桌用 `python3 -m unittest discover -s tests -p test_equipment.py` 核对分席、旧卡、挂件、投递重试和主持实际落账。用 `python3 tools/web.py --only equipment --out /tmp/vesper-equipment` 检查网页与手机。Godot 操作验证已纳入 `./check`。

同屏仍用四个快捷席位，更多玩家可独立入桌。用 `python3 tools/web.py --only party --out /tmp/vesper-party` 验证十席的名单与交接。`test_network.py` 另验两位数席号的私信。多人可同时保有各自的检定票，确认时只核对自己的号码和签发版本。

在独立桌或隔离副本中运行，别重置玩家存档。`./dm validate` 核对模组。`python3 -m unittest discover -s tests -p test_board.py` 检查当前棋盘、跨房、分席、实骰和重复请求。`test_agent.py`、`test_streaming.py`、`test_routing.py` 和 `test_network.py` 覆盖主 DM、对白、重试与玩家接口。`tools/replay/` 仅供离线重放旧团和生成历史画面，线上服务、自动主持、浏览器包都不得调用旧脚本。

`./check --full` 测 Godot 和四客户端。`./check --web --full` 测 Three.js 与打包，`python3 tools/mixed.py` 让两端同桌。渲染脚本会写 `.local/qa`，需要保留旧截图时在独立副本运行。`python3 tools/agent_wire.py` 和 `python3 tools/agent_package.py` 用真实 CLI 与本地模拟提供方。已获额度授权时才运行 `python3 tools/board_live.py --real-codex`，使用独立虚构桌检查分席、投骰、续判和物资记录。

## 黑路 · DDAL05-02

备团读[专用主持技能](skills/vesper-black-road/SKILL.md)和[开局说明](docs/black-road.md)。在 `vesper/` 运行 `./black-road`，选绿洲开局。先确认当前桌名与 `world`，查 `resources.json` 的 `roster`、原件位置和货物归属。切换行程不新建桌。

三张 4 级默认卡由 `tools/road_party.py` 维护。用 `./black-road -t 新桌名 --local 3` 按伊莲、米欧、快乐的河马的顺序开新桌。实际席位以 `status` 为准。米欧使用金龙血脉术士版，`character` 中 `slots` 记一环，`resources` 分开记二环法术位和术法点。钢铁卫士的编号查主人的 `companion`，随队时单独列入编队。用下列隔离测试核对选角、换景与资源持久化。

| 能力 | 操作和前提 | 验证 |
| --- | --- | --- |
| 商队分批换景 | `{"op":"formation","key":"camp","ids":["p1","cart4","camel7","camel8"]}`。只选实际随行且独立在场的棋子，查 meta.formations 可用位置。 | 先 simulate，查 cart4 内的 statue、未列人员、clock、两席 view 和 roster。 |
| 主持单独展示 | `{"op":"display","id":"bird","to":"p1","visible":true}`。确认人物能否发现后再用。 | 在 gate 比对 p1 与 p2。纸条仍在鸟身上，不会自动交付。 |
| 量坡与放滚木 | `./dm -t 桌名 measure p1 trunk1`。查坡道实际站位后用 route 指明原木编号与沿路逐格 path。 | 核对 rise_ft、spatial_ft、原木位置和实际受众。豁免、受伤、地形等由 DM 另记。 |

用 `python3 tools/black_road.py` 更新新桌数据，`./dm validate modules/black_road.json` 验七个入口，在隔离桌运行 `python3 -m unittest discover -s tests -p test_black_road.py`。生成物和主持人底稿可随桌主包分发，原书与用户团桌不进包。
