# 暮影桌操作与动作记录

修改引擎前先读[引擎设计指示](docs/design-log.md)。按用户要求，每次收到新的引擎设计或调整指示，追加用户原话并更新该文档的现行约定。旧指示和新指示分条保留。保留一个固定输入框，普通动作默认拟稿，Ctrl 可直接发送，DM 检定弹窗可直接投骰。团志只展示玩家和 DM 两类发言。

在这个目录主持、续跑、备团或复盘时，先读 [vesper-dm](skills/vesper-dm/SKILL.md)。在 `vesper/` 下执行本文命令。Godot 与独立的 Three.js 玩家端共用规则进程、工具协议和存档。浏览器使用 `./run --web`，同桌的其他玩家可用浏览器直接打开桌主地址。见[浏览器说明](docs/browser.md)。不要用上层目录的场景命令操作本桌。

先查 `./dm catalog`、`./dm -t 桌名 status`、`./dm -t 桌名 view p1` 和目标的 `world --id`，再组合人物、物件、回合与距离。主持可见的 `world`、`status` 和未过滤的团志不得直接发给玩家。

## 处理宣告

- 主 DM 只流式展示已明确听众的最终正文，直接 NPC 回应只取 `route=reply` 的正文。需要顺带保存笔记或检定时，用 `vesper_reply` 传入空 `text` 预备变更，最终按 `audience,text` 回复。临时行不占团志序号。用 `python3 -m unittest discover -s tests -p test_streaming.py` 验证断线、受众和只提交一次。

- 自动主持先加载 [分流 Skill](skills/vesper-route/SKILL.md)。同室普通步行须整条路径复核通过。战斗、陷阱、额外时钟影响或其他中断时不提交试走。直接对白由 [角色扮演 Skill](skills/vesper-roleplay/SKILL.md) 接续人物记忆，含行动的对白先拟稿，再交主 DM 裁定。检定结果直接续给主 DM。先用临时桌执行 `python3 -m unittest discover -s tests -p test_routing.py`。
- 本机桌主在团志顶栏打开 Agent，可分别设置等级，按宣告查看各调用的输入输出与工具内容。调用记录含幕后资料，勿提交或对玩家开放 `*.agents.sqlite*`。用 `python3 tools/agent_wire.py` 检查真实 CLI 与回环模型的通讯，用 `python3 tools/online.py --gl` 和 `python3 tools/web.py --out /tmp/vesper-qa` 验证两个前端。

- 玩家可在 Agent 旁选 Whisper 或 Codex，按住麦克风或 F8 录入。松开追加草稿，Ctrl 直发，Shift 优先追加，Esc 取消。`POST /transcribe/whisper` 与 `POST /transcribe/codex` 只返回听写文字，最终按原有 `/declare` 处理。验证用临时桌 `python3 tools/online.py` 和 `python3 tools/web.py --only hall --out /tmp/vesper-voice-qa`，均使用模拟音频。

- 遇到「主持处理出错」先核对在用服务，刷新浏览器不会替换 Python 进程。新版 Web 服务返回 `Vesper/2` 和 `dm_api=1`。确认旧服务已停且原桌空闲时，用 `./run --web -t 桌名 --reconnect` 保留原席位和待答请求。用临时桌执行 `python3 tools/web.py --only hall` 和 `python3 tools/agent_package.py` 验证新网页识别旧服务、切换后原请求重试和打包续团。

- 人物对白见[口吻 Skill](skills/vesper-voice/SKILL.md)。自动主持从项目加载正文，不依赖全局技能目录。手动主持时只选一种口吻。备团可以用 `modules/voices/<模组编号>.json` 按地点和人物编号记录其能说出口的见闻、关系与信念。勿写后台真相或其他席位的隐私。验证用 `python3 tools/voice_replay.py` 在临时桌重放已保存的响应，见[同场试验](docs/voice.md)。
- 隔门施法和射击先查同层坐标、敞开的门和遮挡，主持自行判断视线、距离与先攻。确认可以原地结算才用 `vesper_resolve` 的 `{"cmd":{"verb":"flame","target":"shade"}}`，目标须在本席当前场景或相邻投影中。预设工具不适用时在同一轮改用自由裁定。需要先读实骰时用 `vesper_adjudicate` 的 `{"ops":[{"op":"roll","key":"save","expr":"1d20+2"}]}`。按本次加值替换示例，沿用原请求中同名实骰，按结果提交消耗与后果。用 `python3 -m unittest discover -s tests -p test_agent.py` 验证隔门施法、未命中、闭门、旧桌重试、私骰及断线续判。
- 普通宣告只发最终文字，`POST /declare` 的请求体是 `uid,rev,text`。动作最后一步按住 Shift 逐行追加，按住 Ctrl 直接发送，二者同时按住时优先追加。整段只发送一次。核对 `./dm inbox` 里的真实意图。读取 `./dm view p1`、目标、距离和当前回合。用 `python3 tools/online.py` 验证连续追加、撤销、手写内容保护和整段发送。
- 本席 `ticket.kind=check` 且 `roll_now` 为真时，点「确认投骰」发送 `POST /roll-check`，只传 `uid,rev,ticket`。桌面已经掷骰、支付代价并把原请求转为 `outcome`。按 `check` 及 `facts` 叙述，勿再执行 `resolve`。用 `python3 tools/online.py` 验证直发、保留草稿和一键检定。用 `VESPER_LOOPBACK=1 python3 -m unittest discover -s tests -p test_network.py` 验证票号、身份及重试。
- 对需要规则的 `declare`，使用 `./dm resolve "$QID" '{"verb":"open","target":"wardrobe"}' --rev "$REV" --uid "$UID1"`。同一编号进入 `outcome` 后只读 `facts`，用 `./dm reply "$QID" '柜门开了，里面只有薄灰。'` 描述本次真实结果。若是问话或自由裁定，可直接 `reply`，需要改动时带 `--ops`。举例文字不能当作实况。
- 在桌主存档目录核对 `resources.json`、`journal.md`、`dm-notes.md`、`character-p1.md` 等文件的版本。需要恢复时运行 `./dm sync`。只在测试桌验证。运行 `python3 -m unittest discover -s tests -p test_declarations.py`、`python3 tools/online.py`、`python3 tools/peers.py` 验证一处输入、改写、投骰、交接与两种发言。

## 主持记忆与引擎制作

自动主持来自 `server/agent.py`，每桌独立续接。用 `./dm -t 桌名 agent` 查看实际模型、强度、技能、续接与交付状态。先查 `./dm -t 桌名 character p1`、`./dm -t 桌名 notes` 和按当时听众过滤的团志。见[长会话说明](docs/agent.md)和[引擎制作 Skill](skills/vesper-engine/SKILL.md)。工作中的团桌切勿拿来试验。

| 能力 | 调用示例 | 条件和检查 |
| --- | --- | --- |
| 更新人物卡和幕后记录 | `./dm apply '[{"op":"page","id":"gm","key":"约定","text":"第三声钟响前归还。"}]'` | 先读当前章节，合并尚有效的内容。写给该玩家的内容用 `id=p1` 等。空文字删除。自动主持在 `vesper_reply.pages` 内省略 `op`。核对卡片、DM 笔记及其他席的视图。 |
| 追加 DM 叙述 | `./dm apply '[{"op":"journal","to":"p1","text":"钟响了。"}]'` | 仅用于本地主持独立叙述，受众为玩家或所在房间。有待答请求时使用其原编号回复。核对 `./dm journal --player p1`。 |
| 试穿现场盔甲 | `./dm simulate @examples/wolf.json --actor p1` | 示例限独立测试桌。用 `./run --web --manual -t 试装 --start gallery` 建桌并入席，在另一终端设 `export VESPER_TABLE=试装`，随后 `./dm play p1 '{"verb":"approach","target":"suit0"}'`。核实未交战、可接触、人物身形、熟练、耗时和基础 AC，确认后用新版本和请求号提交 `apply`。自动主持能复用 `wolf_steel` 造型，目标、AC 和耗时须现场重定。 |
| 穿脱或交接已穿过的护甲 | `{"op":"toggle_armor","id":"suit0","to":"p1","seconds":300}` | 使用原物件，须在本人行囊、战斗外。普通动作用 `{"verb":"use","target":"suit0"}`。核实 `character p1`、盾牌、站位、时钟及实际穿戴者。脱下后可转交。 |
| 挂载和撤下动态外观 | `./dm simulate @examples/raven.json --actor p1`，撤下用 `{"op":"visual","id":"p1","key":"breastplate","design":null}` | 先用 `design` 登记可复用的造型。新效果可由自动主持通过 `vesper_engine` 委托并立即随裁定挂载。交付只改变外观。验收时检查两端实际画面、重启和存档，禁止重做动作。 |
| 点灯后两只光蛾绕灯飞行 | `./dm simulate @examples/moths.json --actor p1` | 示例目标为灯塔试演的 `lamp`，换桌先查真实灯具编号、外形、位置和亮灭，替换示例中的目标。点灯由本团另行裁定。熄灯时加 `{"op":"visual","id":"lamp","key":"moths","design":null}`。用 `python3 tools/agent_clip.py --scene moths` 检查取景和动画接缝。 |

## 已有主持工具

下表的 JSON 是 `resolve` 的动作参数。桌主另可用 `./dm -t 桌名 play p1 '…'` 执行玩家明确委托的独立操作。不要对同一宣告再用一次 `play`。先查 `here`、`bag`、`extra`、`me.abilities`、`ticket.choices`。遇到先攻、豁免、反应、倒地、借机或待决宣告停下等玩家。重试复用 `--uid`，新行动重新裁定。

| 做法 | 指令示例 | 前提与验证 |
| --- | --- | --- |
| 预览并行走 | `./dm preview p1 '{"at":[4,3]}'`、`{"verb":"move","at":[4,3]}` | 5 尺一格，避免切墙角。经过队友时每格额外消耗 5 尺，不能主动停在同一格。实走后核对 `me.at` 和 `ticket`。 |
| 同层穿门行走 | `./dm preview p1 '{"room":"hall","at":[4,5]}'`、`{"verb":"move","room":"hall","at":[4,5]}` | 已开门且目的地在本席 `floorplan.rooms`。房间内列、行从 0 起。按 `map_path` 预览，落点查 `room.id / me.at`。遇到先攻或检定停下。用 `test_floor.py` 和 `client/tests/continuous.gd` 验证。 |
| 走近隔壁物件 | `{"verb":"open","target":"hall_kitchen"}` | 从前厅打开通往大厅的门后，先查本席 `floorplan.others` 有此目标和操作。执行后核对站位、门和中断，勿再重复穿门。 |
| 查看和布置连通区域 | `./dm world --room foyer`、`./dm frame p1 --renderer web --grid --out .local/开门.png` | 桌主查 `layout`，新增房间可设 `map_level` 和 `origin`。近看与截图受本席视角限制。用 `./check --web --full` 在临时桌验证。 |
| 细看 | `{"verb":"inspect","target":"mirror"}` | 探索时自动靠近，战斗中先走到 5 尺内。暗骰按观察者与照明分别缓存，确认本人 `detail`。 |
| 村街上强行带孩子进屋 | `{"verb":"custom","target":"rose","key":"force_inside","confirm":true}` | 也可指定 `thorn`。先查目标的 `world --id` 有这项操作、孩子仍在、能够接近、玩家确实动手。劝说或询问不触发。只处理这次变故，不自动开门入屋。用 `python3 -m unittest discover -s tests -p test_recovery.py` 在临时桌验证两个目标、劝说分支、站位、时间和重试。 |
| 用鹿角装饰礼帽 | `{"verb":"custom","target":"denfire","key":"decorate_hat","confirm":true}` | 须有原礼帽 `hat`、鹿角尚在、可接近壁炉，确认玩家要把鹿角系在帽上。原帽挂在人物的 `head`，可用 `take hat` 收回，再用 `{"verb":"custom","target":"hat","key":"wear_hat"}` 戴上。用 `test_recovery.py` 验证无帽拒绝、移动跟随、取戴和避免重复取角。 |
| 原地观察 | `{"verb":"gaze","target":"mirror"}` | 目标在 5 尺外、30 尺内且视线通畅。视觉线索须满足各自的距离要求。检查 `me.at` 保持不动。 |
| 望进门内 | `./dm frame p1 --mode doorway --target bedroom_nursery --out .local/门口.png` | 门开着、5 尺内且视线清楚。只读操作，检查门的 `outlook` 与本席 `routes`，不会跨过门槛。 |
| 操作门柜 | `{"verb":"open","target":"wardrobe"}`、`{"verb":"enter","target":"bedroom_nursery"}` | 门先开再过。打开事件可中断。在现场检查 `room`、`open`、`parent`。 |
| 拿取和展示 | `{"verb":"take","target":"elder"}`、`{"verb":"equip","target":"elder"}` | 拆画耗时，留空框。画布进入原持有人的 `bag`，手持后查 `me.equip`。 |
| 展开画布 | `{"verb":"custom","target":"elder","key":"show","confirm":true}` | 须手持画卷。重开行囊点“展示画像”。只向 20 尺内有视线的角色展示。用 `witnesses p1 --range 20` 和各自的记忆核对。 |
| 给同伴喂药 | `{"verb":"use","target":"medicine","to":"p2"}` | 随身有药水，队友未死且没满血、5 尺内、动作可用。检查药量、回复和倒地状态。 |
| 松手、收回、交接 | `{"verb":"drop","target":"elder"}`、`{"verb":"unequip"}`、`{"verb":"give","target":"elder","to":"p2"}` | 手持物松手落在当前脚下。交接需同室、5 尺内、对方清醒。查看同一编号的 `owner` 或 `at`。 |
| 喂苹果、夹进狼嘴 | `{"verb":"custom","target":"bench","key":"feed","confirm":true}`、`{"verb":"custom","target":"wolf2","key":"bite","confirm":true}` | 操作台需同持画布与苹果。检查画布回包和 `memory`。狼标本需苹果，核对 `parent`、`socket`。 |
| 银叉撬锁、砸锁 | `{"verb":"custom","target":"locker","key":"pry","confirm":true}`、`{"verb":"attack","target":"locker","confirm":true}` | 持有餐厅银叉。力量劣势，失败弯曲。砸锁按 AC 和耐久判定。锁断后另行开柜。 |
| 盾牌、弩、弩矢 | `{"verb":"shield"}`、`{"verb":"equip","target":"bow0"}`、`{"verb":"shoot","target":"suit0","confirm":true}` | 两手弩需卸盾。按当前武器核对射程与命中。每击消耗一支。击落的头盔是可拾取物。 |
| 光源和火势 | `{"verb":"light"}`、`{"verb":"use","target":"wick2"}`、`{"verb":"ignite","target":"family","confirm":true}`、`{"verb":"douse","target":"family"}` | 检查火绒盒、满水袋、燃烧阶段。双处起火需另投检定，取消保留水。厨房水桶或水井可 `use` 补水。 |
| 云雾术和解消 | `{"verb":"cloud","at":[5,4],"confirm":true}`、`{"verb":"dismiss"}` | 风暴牧师在“动作”里选择。需空手、一环位、动作和 120 尺内无遮挡的点。核对 `zones`、`me.focus`。半径 20 尺，中心固定，最多一小时。受伤后按 `ticket` 处理专注豁免。 |
| 投骰与确认 | `{"verb":"roll","expr":"1d20+4","mode":-1}`、`{"verb":"answer","ticket":"替换为实际编号","choice":"roll"}` | 自由骰不清待办。实体骰仅在票据有 `report_count` 且玩家明确报点时传 `reported` 原始骰面。 |
| 战斗 | `{"verb":"flame","target":"shade","confirm":true}`、`{"verb":"stand"}`、`{"verb":"end"}` | 核对先攻、动作、手部、距离、视线和本人票据。生命汲取先处理溢出，再看体质、反应或死亡豁免。天然 20 苏醒后仍倒地。 |
| 团队 | `{"verb":"pin","at":[5,2]}`、`{"verb":"rest","kind":"short"}`、`{"verb":"vote","ticket":"表决号","yes":true}` | 标记只给在场者。休息全员同意后推进时钟。全队稳定可用 `wait` 等最早苏醒。 |

## 临时动作与复用

主持批处理用 `./dm -t 桌名 simulate @动作.json --actor p1` 校验，再按当前 `rev` 原子提交。用 `check` 提出检定，`offer` 提出临时操作。除检定确认外，待办选择按普通宣告处理。`perceive` 按现场传播。用 `bind` 持久增加可点的动作。完整例子见 [工具协议](docs/protocol.md) 和 [风车座钟](examples/clock.json)。

新增时将通用规则放入 `server/`，渲染放入 `client/world/`，按钮与表现放入 `client/ui/`。模组专属条件、道具和遭遇优先放在作者源 `tools/death_house.py` 或独立扩展文件。修改作者源后运行 `python3 tools/death_house.py` 同步 JSON。把新动作的调用、前提和验证方式补在本文。重置现场用新桌名，保留动作实现和原桌。

## 验证

只在临时桌执行。每项操作都要在隔离存档重新结算。

`./check --full` 一次执行下面的检查，还覆盖 `tools/peers.py` 的四进程交接、`tools/frame.py` 的副本渲染和 `test_pack.py` 的独立玩家工程启动。

```sh
./dm validate
python3 -m unittest discover -s tests
VESPER_LOOPBACK=1 python3 -m unittest discover -s tests
tools/parse.sh
tools/screens.sh --headless main4 reprise:routes bedroom:bag glass:inspect:mirror:focus battle:select:shade
python3 tools/online.py --gl
```

`test_journey.py` 覆盖从村街走到地下再脱出、银叉、拆画、交接物件、狼头盔、实体骰和历史分支。`test_rules.py` 覆盖视角、容器分层、火势、死亡豁免、打断、策略与幂等。`test_zones.py` 覆盖云雾、专注与见证者。`test_director.py` 覆盖扩展和 Codex 边界。`test_shell.py` 检查启动器与主持命令。`test_network.py` 使用本机随机端口。`online.py` 自动建临时桌，驱动真实 Godot 控件执行多人流程。

`test_agent.py` 检查主持工具、人物卡、隐私、检索、旧桌重试与后台交付。`python3 tools/agent_wire.py` 和 `python3 tools/agent_package.py` 用真实 Codex 进程与本机模拟模型验证协议和解压后续团。`python3 tools/agent_frames.py` 核对两种渲染器，`python3 tools/agent_clip.py` 可另存试装动画。真实模型试演使用虚构的临时团，会消耗桌主额度。仅在获得授权后，使用 `python3 tools/agent_live.py --real-codex`、`python3 tools/agent_continuity.py --real-codex --out 新测试目录` 或 `python3 tools/agent_dialogue.py --real-codex --archive dist/vesper-web-agent.zip --out 新测试目录`。
