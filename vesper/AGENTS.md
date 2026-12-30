# 暮影桌操作与动作记录

修改引擎前先读[引擎设计指示](docs/design-log.md)。每次收到新设计或调整指示，追加用户原话并同步现行约定。新旧指示分条保留。主持、续跑、备团或复盘先读 [vesper-dm](skills/vesper-dm/SKILL.md)。以下命令在 `vesper/` 下执行，和上层赤帆港的 `./act` 分开。

## 先看现场

Godot 和 Three.js 共用同一张棋盘。用 `./dm catalog` 查工具，指定桌名后依次读 `status`、`inbox`、`view p1`、`character p1`、`notes` 和 `world --id 目标`。`world`、私骰、DM 笔记和全桌调用记录只给主持。`journal --player p1` 表示当时发给该席的事件。玩家知道的内容和人物知道的内容需要分别判断。

拿到宣告后，先查 `request.steps`、`dm_rolls` 和 `check`，再查当前场景、模组和人物记忆。由主持决定能否做到、谁看见或听见、是否需要投骰、消耗、经过时间、敌人反应和剧情。模组中已有的 on、commands、clues、策略、数值和历史操作供主持参考。读到一串旧操作时，按当下情形挑选结果，用现行工具记录。不要把旧脚本原样提交，也不要沿用上次的成功、伤害或落点。

## 从宣告到叙述

- 玩家只有一个固定输入框。按钮默认拟稿，按住 Ctrl 直接发本次文字，Shift 逐行追加，二者同时按住时优先追加。语音在 Agent 旁选 Whisper 或 Codex，按住麦克风或 F8，松开追加，Esc 取消。`POST /declare` 只发最终文本及请求号和版本。任何人可随时说明意图。
- [分流 Agent](skills/vesper-route/SKILL.md) 可以处理肯定无事的同室步行。风险或歧义转给主 DM。[扮演 Agent](skills/vesper-roleplay/SKILL.md) 只在明确的普通对话时直接回应，自己选择值得记住的见闻。混合行动仅拟台词。主人物资料用 `modules/voices/<模组编号>.json`，参考[口吻 Skill](skills/vesper-voice/SKILL.md)。
- 主 DM 在 `server/agent.py` 接续本桌会话。既可直接叙述，也可多次调用 `vesper_adjudicate` 或 `vesper_resolve`。一次操作批次原子提交，用不同 `step` 标记不同步骤。重试沿用原请求、步骤名和内容。已有结果仍可补写后果。投骰工具只记原始数字。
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

同屏仍用四个快捷席位，更多玩家可独立入桌。用 `python3 tools/web.py --only party --out /tmp/vesper-party` 验证十席的名单与交接。`test_network.py` 另验两位数席号的私信。多人可同时保有各自的检定票，确认时只核对自己的号码和签发版本。

在独立桌或隔离副本中运行，别重置玩家存档。`./dm validate` 核对模组。`python3 -m unittest discover -s tests -p test_board.py` 检查当前棋盘、跨房、分席、实骰和重复请求。`test_agent.py`、`test_streaming.py`、`test_routing.py` 和 `test_network.py` 覆盖主 DM、对白、重试与玩家接口。`tools/replay/` 仅供离线重放旧团和生成历史画面，线上服务、自动主持、浏览器包都不得调用旧脚本。

`./check --full` 测 Godot 和四客户端。`./check --web --full` 测 Three.js 与打包，`python3 tools/mixed.py` 让两端同桌。渲染脚本会写 `.local/qa`，需要保留旧截图时在独立副本运行。`python3 tools/agent_wire.py` 和 `python3 tools/agent_package.py` 用真实 CLI 与本地模拟提供方。已获额度授权时才运行 `python3 tools/board_live.py --real-codex`，使用独立虚构桌检查分席、投骰、续判和物资记录。
