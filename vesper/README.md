# 暮影桌 Vesper · 死亡之屋与黑路

[功能清单和使用说明](docs/quickstart.md) · [玩家操作](docs/player.md) · [主持工具](docs/protocol.md)

**DM 负责裁定，棋盘负责展示、测量和记录。** 同一层的房间、门槛和走廊画在一张三维地图上。开门后可点选隔壁的目标。Three.js 和 Godot 共用存档，可以同桌游玩。固定输入框支持 Shift 追加、Ctrl 直发，团志只显示玩家和 DM 的发言。

![浏览器中的纹章前厅和彩玻璃门后的红石大厅](preview/web-open.png)

## 人类 DM 与 Codex 协作

远程语音开团可用 `./black-road --tailscale`。把终端显示的 [Tailscale HTTPS 玩家地址](docs/browser.md#tailscale-玩家入口)发给队友，玩家无需安装自签证书。

在大厅选择 **人类 DM + Codex**。网页版桌主点团志顶栏的 **主持台**，Godot 桌主会另开浏览器主持台。也可从终端打印的 DM 专用链接加入，不占玩家席。直接启动用 `./black-road --co-dm` 或 `./run --web --co-dm`。

在主持台按住 **F8** 说话，松开转写，Esc 取消。点 **亲自回复** 可跳过拟稿，选择发言人或全桌，按 Enter 直接发送。全程自己主持可选「本地」或运行 `./black-road --manual`，无需 Codex。

主持台顶栏可切换 **手动审批** 与 **自动批准**。自动批准立即放行待批项，之后自动生成、执行工具并发送回复。手动审批时按 **Enter** 让 Agent 生成，可先输入指示。审阅时留空按 **Enter** 批准，写意见按 **Enter** 退回。空闲时直接输入文字按 **Enter** 私聊主 Agent，有宣告时点「私聊 Agent」。见[使用说明](docs/agent.md#人类-dm-与-codex-协作)和[主持台实机预览](preview/co-dm.png)。

## 黑路 · DDAL05-02

在 `vesper/` 运行 `./black-road` 打开浏览器大厅，或用 `./black-road --godot`。完整冒险从「启程 · 维尔希尔绿洲」开始，其他入口是独立试演。支持七处野外棋盘、分队行程、商队货物与人员清单、坡地量尺和专用主持 Skill。见[黑路开团说明](docs/black-road.md)。

![维尔希尔绿洲](preview/black-road.png)

## 死亡之屋开团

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
5. 收到 DM 的检定提示后点 **确认投骰**，会立即保存骰面并交给主 DM。也可以说“投”，或在允许使用实体骰时选「报实体骰」。检定的后果由主持决定。

每个角色都有[探索和战斗快捷栏](docs/player.md#角色快捷栏)，会随战斗开始和结束自动切换。按 **X** 手动切页，**1–8** 选常用动作，**9** 看全部动作。[查看快捷栏](preview/shortcuts.png)

按 **B** 打开行囊，点[转移物品](docs/player.md#转移物品)，选好各项数量和接收人。点「确认转移」一次送审。[查看转移画面](preview/transfer.png)

按 **I** 打开[装备与加值](docs/player.md#装备与加值)，点部位试选物件。核对底部清单后，点「确认修改」把整批调整交给主持审核。[查看换装画面](preview/equipment.png)

右键旋转，中键平移，滚轮缩放，H 复位。手机单指旋转、双指缩放和平移。Tab 切换名称，G 切换网格，M 看平面图，点格子也能拟定走位。N 看已走路线。B 打开行囊，D 起草自由投骰，空格起草结束回合，J 看完整团志。查看已有资料和调整视角不发消息。

[四处连通的全景](preview/web-connected.png) · [转角过道](preview/web-passage.png) · [浏览器平面图](preview/web-map.png) · [手机端](preview/web-mobile.png) · [Godot 连通地图](preview/godot-open.png)

[开团菜单](preview/lobby.png) · [四人桌](preview/street.png) · [西侧卧室](preview/bedroom.png) · [行囊](preview/bag.png) · [平面图](preview/map.png) · [路线](preview/routes.png) · [投骰](preview/dice.png)

## DM 如何裁定

所有普通宣告都经 `/declare` 提交最终文字。服务端按席位记录发言，未发出的草稿留在本机。投骰确认单独使用 `/roll-check`。玩家可以随时提问或改口。

- 分流 Agent 可处理明确无事的同室步行，扮演 Agent 可接普通对白。跨房、危险、调查、战斗和不确定的情况由主 DM 判断。主持决定能否行动、谁听见、何时需要检定、资源消耗、时间、敌人行动与剧情触发。
- 棋盘提供位置、距离、参考路线、计数、回合表、命中比较和伤害工具。参考路线画不出也能发言，DM 可以直接摆棋。开门不会自动移动角色或触发遭遇。检定只保留骰面与加值。主 DM 可沿用实骰，分多步写入结果。
- 缺少表现时，DM 可委托[引擎 Agent](skills/vesper-engine/SKILL.md)在后台制作。造型自动出现在 Godot 和 Three.js 两端。可看[银鸦与缎带动画](preview/agent-raven.mp4)、[守灯人的光蛾动画](preview/agent-moths.mp4)、[Godot 试装](preview/agent-godot.png)、[Godot 光蛾](preview/agent-moths-godot.png)和[狼首甲](preview/agent-wolf.png)。
- 游戏内自动主持使用[独立的 Codex 会话目录](docs/agent.md#跑团会话目录)，默认在仓库外的 `~/.local/state/vesper/codex-home/`。停服后用原桌名重开可续接主持，旧桌首次接回时会尝试导入原线程。桌主用 `./dm -t 桌名 agent` 查看最近使用的技能、工具、续接和制作情况。

### 主持中断了怎么办

保留原发言。清空输入框并点「重试」即可继续原请求。主持会核对最新棋盘、已掷的骰面与已完成的步骤。开始输入后按钮恢复「发送」。

看到「等待桌主」时，桌主用 `./dm -t 桌名 inbox` 查看 `handoff_reason` 和当前阶段。旧版转交可能没有原因记录。先核对 `steps`、`facts`、`dm_rolls` 和 `check`，只处理尚未完成的部分。详见[接手步骤](skills/vesper-dm/SKILL.md)。

## 多人和存档

默认监听 `0.0.0.0:8274`，玩家可用桌主的局域网或 Tailscale IPv4 地址连接。仅限本机时加 `--bind 127.0.0.1`。请只在可信网络使用，桌主链接和 DM 链接不要发给玩家。

玩家用浏览器打开 `http://桌主的局域网或Tailscale地址:8274/`，点击角色即可入桌。已有角色沿用原人物卡。首次选中尚未上桌的角色时会创建人物卡。远程玩家按 F2 可换角色。桌主同屏用 `--local 2` 至 `--local 4`，按 F2 换人。

每个角色各自保留行囊、线索和待办。宣告默认发给该角色和 DM。任何能访问团桌的人都可以选择任一玩家角色，读取该角色的个人记录并代其行动。多人选中同一角色会共享进度。

Godot 玩家包可用 `python3 tools/player_pack.py --out dist/新版.zip` 新建。用 `python3 tools/web_pack.py` 生成的网页桌主包包含模组底稿，勿发给玩家。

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

`client/` 是 Godot 前端，`web/` 是 Three.js 前端。`server/` 提供棋盘、主持工具、记录与分席地图。`modules/` 保存模组，`tools/death_house.py` 是当前房间数据源。`tools/replay/` 仅用于重放早期脚本和生成历史测试画面，不参与实际跑团。

`./check` 运行离线测试，`./check --network` 加测回环服务和四个独立客户端，`./check --full` 加测 Godot 实际渲染。`./check --web --full` 单独检查 Three.js、桌主包、七种主持快照和浏览器交互。测试使用独立存档和本地模拟主持，不调用外部模型。
