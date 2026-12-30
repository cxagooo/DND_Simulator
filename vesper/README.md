# 暮影桌 Vesper · 死亡之屋

[功能清单和使用说明](docs/quickstart.md) · [玩家操作](docs/player.md) · [主持工具](docs/protocol.md)

**开门就能看到隔壁，点门那边的地面就能拟定走位。** 同一层的房间、门槛和过道都在一张可旋转的三维地图上。Three.js 浏览器端和 Godot 玩家端共用存档，可以同桌游玩。固定输入框支持 Shift 追加、Ctrl 直发，团志只显示玩家与 DM 的话。

![浏览器中的纹章前厅和彩玻璃门后的红石大厅](preview/web-open.png)

## 开团

从项目根目录启动浏览器大厅

```sh
cd vesper
./run --web
```

选「新团」或「续团」。桌主需要 Python 3.10 或更高版本。电脑或手机用支持 WebGL 2 的浏览器打开，游戏资源已随项目提供。可加 `--no-open` 手动打开终端里的桌主链接。请勿转发该链接。见[浏览器开团指南](docs/browser.md)。

想用 Godot 时运行 `./run --lobby`，需要 Godot 4 和中文字体。可通过 `GODOT_BIN` 指定引擎路径。开发验证使用 Godot 4.7.2。两端都支持下表中的开局参数。在命令里加 `--web` 即可使用浏览器。

默认由本机已登录的 Codex CLI 主持。**每桌单独保存主持会话。发言后，模组、可用的原书正文、Skill、团志、笔记、人物卡和现场会交给模型服务。主持和后台制作会使用桌主的账号额度。** 见[长会话、资料与引擎委托](docs/agent.md)。未找到 Codex 时等待本地主持人。运行 `./run --manual` 或在菜单取消「Codex 主持」，可以由当前 Codex 会话加载[主持技能](skills/vesper-dm/SKILL.md)后使用 `./dm` 或 MCP 主持。此时需要有主持人实际读写收件箱。

直接指定开局也可以。已存在的桌名会续团，另取桌名会创建新桌。

| 命令 | 起点 |
| --- | --- |
| `./run --web -t 初访 --start foyer` | 从前厅开新桌。点彩玻璃门、打开、发送，待主持回应后点隔壁的地面 |
| `./run --web -t 初访` | 继续「初访」，沿用原来的门、站位、背包和团志 |
| `./run` | 雾中的村街 |
| `./run --start reprise` | 第一天 15:57 的独立分支。首席牧师 4/10 生命、法术位 0/2，携带画卷等物品 |
| `./run --start bedroom` | 西侧卧室，资源全满 |
| `./run --start foyer` | 纹章前厅 |
| `./run --start gallery` | 二楼家族画廊 |
| `./run --start cellar` | 地窖梯口 |
| `./run -t 雨夜 --start bedroom --local 3 --physical` | 三人同屏，可报告个人检定的实体骰点数 |

### 主持口吻

新宣告先由低推理 Agent [分流](docs/agent.md#宣告分流与调用记录)。点团志顶栏的 **Agent**，可分别设置推理等级和查阅调用原文。主 DM 加载 dnd-dm、vesper-dm 和[人物与对白](skills/vesper-voice/SKILL.md)的 D 版。可看[六版原话对照](docs/voice-comparison.html)和[选版记录](docs/voice.md)。可用以下参数指定主持模型和主 DM 的推理强度。模型默认沿用 Codex CLI 设置，主 DM 初始为 high。

```sh
./run --lobby --model gpt-6.3-astra --effort xhigh
```

加 `--voice continuity` 试 F 版，`--voice intent` 试 C 版，`--voice ensemble` 试 E 版，`--voice classic` 关闭口吻指导。切换只影响本次开服，旧团志不重写。手动主持时由当前主持人阅读所选版本。

## 玩家怎么操作

1. 直接在右下角描述行动。也可以点「近战」再点目标，得到“岚舟用战锤近战攻击苍白的女子。”这样的草稿。
2. 改成“岚舟只佯攻，等她露出破绽”或补充台词。按 Enter 或点发送。Shift + Enter 换行。发送的只有最终文字，不携带原攻击指令。
3. 按住 **Shift** 点地面、动作或最终目标，逐行追加到草稿。比如先点「靠近」，再按住 Shift 点「打开」。按 Enter 把整段交给 DM。松开 Shift 后普通点击会替换未改写的自动草稿。
4. 想跳过编辑时，按住 **Ctrl** 点地面、开门、拾取或结束回合。近战和法术在选中目标时判断 Ctrl。只发这次动作的文字，保留原有草稿。Ctrl 和 Shift 同时按住时只追加。
5. DM 提出检定后，点 **确认投骰** 就会立即掷骰并把结果交给 DM。也可以打字说“投”，或在允许使用实体骰时选「报实体骰」填写点数。先攻、死亡豁免和反应等仍按普通动作处理。

右键旋转，中键平移，滚轮缩放，H 复位。手机单指旋转、双指缩放和平移。Tab 切换名称，G 切换网格，M 看平面图，点格子也能拟定走位。N 看已走路线。B 打开行囊，D 起草自由投骰，空格起草结束回合，J 看完整团志。查看已有资料和调整视角不发消息。

[四处连通的全景](preview/web-connected.png) · [转角过道](preview/web-passage.png) · [浏览器平面图](preview/web-map.png) · [手机端](preview/web-mobile.png) · [Godot 连通地图](preview/godot-open.png)

[开团菜单](preview/lobby.png) · [四人桌](preview/street.png) · [西侧卧室](preview/bedroom.png) · [行囊](preview/bag.png) · [平面图](preview/map.png) · [路线](preview/routes.png) · [投骰](preview/dice.png)

## DM 如何裁定

手动发送和 Ctrl 直发都通过 `/declare` 提交文字。服务器根据席位码确定人物，记录当时在场者。未发出的草稿只留在本机。预览路径不会改变站位。

- Codex 决定行动能否做到、要不要检定、付出什么代价和发生什么。隔门施法时，DM 会结合角色站位、门洞和遮挡判断能否从原地瞄准。预设规则不适用时，DM 可以在同一轮继续处理，先看实骰再决定后果。
- 后端提供可选的规则计算、实骰和记账。点击检定弹窗的「确认投骰」时，`/roll-check` 只确认本人当前的检定。重发同一请求会取回原回执。
- 缺少表现时，DM 可委托[引擎 Agent](skills/vesper-engine/SKILL.md)在后台制作。造型自动出现在 Godot 和 Three.js 两端。可看[银鸦与缎带动画](preview/agent-raven.mp4)、[守灯人的光蛾动画](preview/agent-moths.mp4)、[Godot 试装](preview/agent-godot.png)、[Godot 光蛾](preview/agent-moths-godot.png)和[狼首甲](preview/agent-wolf.png)。
- 游戏内的 Codex 会话独立于当前聊天窗口。停服后用原桌名重开可续接主持。历史版本首次升级会从存档重建上下文。桌主用 `./dm -t 桌名 agent` 查看最近使用的技能、工具、续接和制作情况。

### 主持中断了怎么办

保留原发言。输入框为空且原请求可以继续时，点击原位置的「重试」。这会再次调用 Codex，沿用原请求号。分步裁定保留已投的骰面，已完成结算的请求只补写叙述。开始打字后按钮恢复「发送」，草稿仍归本席所有。

看到「等待桌主」时，桌主用 `./dm -t 桌名 inbox` 查看 `handoff_reason` 和当前阶段。旧版转交可能没有原因记录。未执行的动作若遇到现场变化，先核对新情况。已有 `facts` 时只用 `reply` 补叙述。详见[接手步骤](skills/vesper-dm/SKILL.md)。

## 多人和存档

同屏用 `--local 2` 至 `--local 4`，按 F2 换人。不同席位各自保留草稿、行囊、线索和待办。同室玩家能看到发言，个人结果按原受众返回。运行 `./run -t 同行 --bind 你的局域网地址 --invites 2` 可邀请两人。每位玩家需要独立的席位码。见[玩家指南](docs/player.md)。明文 HTTP 仅用于可信局域网。

`./run --web -t 同行 --bind 0.0.0.0` 开桌后按 F2 生成独立席位码。朋友用浏览器访问桌主的局域网地址和端口即可加入。也可以用 `./dm -t 同行 invite` 增发席位码，`./dm -t 同行 renew p2` 重置第二席的码。Godot 玩家包可用 `python3 tools/player_pack.py --out dist/新版.zip` 新建。用 `python3 tools/web_pack.py` 生成的网页桌主包包含模组底稿，勿发给玩家。

每桌存档位于 `.local/桌名/`，也可用 `VESPER_TABLES` 指定根目录。下列文件都只供桌主使用。

| 文件 | 内容 |
| --- | --- |
| `resources.json` | 各席位的生命、法术位、装备、行囊、位置等 |
| `journal.md` | 玩家原话与 DM 叙述，含个人回复。保留完整历史 |
| `character-p1.md` 等 | 按席位导出的人物卡，含数值、装备、行囊与自由文字 |
| `dm-notes.md` | 主持的私有笔记 |
| `table.sqlite` | 可恢复的完整世界、骰面、权限、收件箱、回执和事件 |
| `local-*.key` | 本地席位凭证 |

每次存档后从同一版数据库生成可读文件，版本号为 `rev`。要永久修改记录，请通过主持工具提交。直接编辑导出文件会在下次生成时被覆盖。出现写盘中断可运行 `./dm -t 同行 sync` 重建。在线备份用 `./dm -t 同行 backup .local/同行备份.sqlite`。

## 开发与验证

- [历次设计指示](docs/design-log.md) · [主持技能](skills/vesper-dm/SKILL.md) · [动作记录](AGENTS.md) · [工具协议](docs/protocol.md)
- [场景取舍，含剧透](docs/choices.md) · [美术说明](docs/art.md) · [模组扩展示例](examples/clock.json)

`client/` 为 Godot 前端，`web/` 为独立的 Three.js 前端。`server/` 提供主持接口、规则、可见地图和存储。`modules/` 保存模组，`tools/death_house.py` 是当前房间数据源。死亡之屋的[六层布局](modules/layouts/death_house.json)连接 42 个地点，共 41 条同层通道和 7 组跨层出口。沿用原项目的放大、合并与改编，不保证与原书格数一致。老桌的房间内坐标保留。开新团时可先由 Codex 制作布景，启动时载入所选模组。

`./check` 运行离线测试，`./check --network` 加测回环服务和四个独立客户端，`./check --full` 加测 Godot 实际渲染。`./check --web --full` 单独检查 Three.js、桌主包、七种主持快照和浏览器交互。测试使用独立存档和本地模拟主持，不调用外部模型。
