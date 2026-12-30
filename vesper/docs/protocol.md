# 主持接口与棋盘数据

在 `vesper/` 或解压后的桌主目录运行。`./dm` 与本机 MCP 共用 `server/tools.py`。`./dm catalog` 返回当前操作、快捷指令、模型与几何格式。JSON 参数支持直接传字符串、`@文件名` 或 `-` 从标准输入读。玩家只使用席位 HTTP 接口。

**主持决定行动与后果。** 引擎维护画面、坐标、骰面、卡片、受众和写入记录。动作按钮只拟稿。模块里的触发、敌人策略、DC、检定代价和旧版动作脚本都是备团资料。它们不会随移动、开门、时间推进或掷骰自动执行。

## 先读取，再记录

以下示例适用于已有的测试桌。在手动主持模式下操作，实际调用前换成当前桌名、请求号、席位和物件编号。

```sh
export VESPER_TABLE=试演
./dm status
./dm inbox
./dm view p1
./dm world --room bedroom
./dm world --id mirror
./dm measure p1 mirror
./dm character p1
./dm notes
./dm journal --player p1 --limit 50
./dm recap p1 --text
```

- `status` 给出版本、时钟、席位、待办、回合表、标记。`inbox` 只列未答请求。`wait --seconds 90` 等待宣告。`agent` 查本桌自动主持状态。
- `view` 是本席实际画面。`world`、`measure`、`notes`、全体团志与原书可能包含后台真相，不可直接发送给玩家。`world --id` 返回完整实体、位置、记忆和内容物编号。`world --room` 含局部布局，`world --all` 只供本机 CLI 调试。
- `character p1` 查资源和卡片，`notes --player p1` 查文字章节。`journal` 是事件流水，可用 `--after` 分页，按当时送达的席位过滤。`sync` 从同一版存档重建可读记录。玩家的团志只列玩家和 DM 发言。
- 新宣告为 `channel=declare`。每次 `resolve` 或 `adjudicate` 后保存 `steps`，转为 `outcome`，仍可继续操作。`facts` 是送到宣告席的回执，`dm_facts` 和 `dm_rolls` 含主持资料。`reply` 交付后关闭请求。没有改动的纯叙述可直接 `reply`。

例如玩家想开门。主持先判断是否能打开、要不要走过去、门后有什么、谁能看见。若决定原地打开，仅让 p1 看见房间，以下批次同时修改门扇和 p2 的屏幕。该例假定两席都已入桌。

```sh
./dm adjudicate "$QID" '[{"op":"edit","id":"bedroom_nursery","set":{"open":true}},{"op":"display","id":"nursery","to":"p2","visible":false}]' --step door
./dm view p1
./dm view p2
./dm reply "$QID" '门把手转了半圈，门开了。' --to p1
```

每一批改动是一个事务。`--rev` 可核对刚读到的版本，`--uid` 是同次写入的去重编号。多个步骤用不同 `--step`。同一请求下重试同一个步骤要用同名、同内容，回执中 `replayed=true` 表示沿用了已提交结果。省略步骤名和 uid 时，相同内容会复用步骤。两次相同伤害若确实是两次打击请指定不同的步骤名。不要把已写入的内容再次附在 reply 上。

`./dm simulate @改动.json --actor p1` 在副本返回 `changed` 和 `events`。模拟骰面无效，正式掷骰须在原请求操作。`apply` 在宣告外编辑桌面，`play p1` 在宣告外调用一个快捷指令。保存中断时先看原请求和已记步骤，沿用同一个票号或骰键。

## 自动主持专用调用

自动主持只操作当前请求，无需从正文猜测请求号。读工具包括 `vesper_catalog`、`vesper_status`、`vesper_view`、`vesper_world`、`vesper_measure`、`vesper_preview`、`vesper_simulate`、`vesper_frame`、`vesper_journal` 和 `vesper_recap`。

| 工具 | 参数和作用 |
| --- | --- |
| `vesper_read` | `source` 可取 book、pdf、module、layout、cast、skills、actions、protocol、journal、character、notes、designs。长文用 query、offset，PDF 传 page，人物卡传 player。团志可传 player、after、before、limit、recent，`delivered_to` 记录送达，不代表角色听见。 |
| `vesper_resolve` | `cmd` 或 `steps`，另可传 `step`。只执行所选快捷指令。数组整批写入。 |
| `vesper_adjudicate` | `ops` 和可选 `step`。可多次提交不同步骤。带 key 的实骰单独一批。 |
| `vesper_reply` | `text`、可选 `audience`、`ops`、`pages`。非空则交付。空正文预备附加改动，返回 `prepared=true,saved=false` 后用最终 JSON 交付。预备不含新掷骰。若明确指定预备受众，最终受众只可收窄。 |
| `vesper_engine` | `target,key,brief`，将外观与动态交给独立制作 Agent。拿到 key 后随当前操作挂载。无需等制作完成。 |

按 `request.text` 处理玩家最后发送的整句，先检查 `steps`、`check` 和 `dm_rolls`。工具参数出错时读回执、更新参数或改用直接记录。`committed=false` 表示这一次没有写入。不要把工具报错写进剧情。没有改动直接答复。若调用非空正文工具已经交付，最终正文留空。

### 分席与人物记忆

玩家原文默认只给本人和 DM。`self` 指行动者，`scene` 指宣告时同室的席位，`team` 指全桌。以上都是地址。还能用 `p2` 或 `p1,p3` 跨室点名。操作的 `to` 也能给席位数组或当前房间编号。仅供幕后记录时用允许 `gm` 的操作。`scene` 不随本次动作迁移。主持自行判断谁看见、听见和理解到哪一步。

下面是 `vesper_reply` 的预备参数。p2 收到玩家原话，p3 只收到描述，NPC 只记下主持写明的见闻。只有确定整句都能公开给 p2 时才用 `share`。有内心想法、场外说明或秘密时优先只转述可知部分。

```json
{
  "text": "",
  "ops": [
    {"op":"share","to":["p2"]},
    {"op":"journal","to":"p3","text":"门那边传来短短两声低语。"},
    {"op":"memory","id":"rose","text":"她看见那人俯下身，没听清说的是什么。"}
  ],
  "pages":[{"id":"gm","key":"约定","text":"齐安记下了暗号。"}]
}
```

收到预备回执后，最终 JSON 先写 `audience`，再写 `text`。只有选定席位收到流式正文。临时行没有团志序号，中断时撤回，最终只写一次。

```json
{"audience":"self","text":"齐安轻轻点了一下头。"}
```

`journal` 发 DM 台词，`share` 只在当前请求转发原文并去重。`memory` 追加实体记忆。`page` 按 `id=gm` 或玩家编号替换一个 `key` 章节，`text=""` 删除。`pages` 是省略 op 的 page 数组。玩家卡片和团志在同一版存档导出。人类主持可以在 `reply --ops` 内附同样的操作。

### 实骰与检定

需要玩家亲投时提出检定，描述尝试和风险，等玩家确认。检定是一张属于该席的票，与其他宣告相互独立。

```json
[{"op":"check","to":"p1","label":"拨开铜锁","expr":"1d20+3","mode":0,"dc":12}]
```

DC 可省，默认私有，`show_dc:true` 才显示。`mode` 为 0、1、-1，分别对应普通、优势、劣势。优势或劣势适用于单颗 d20。`offer` 仅提出选择。不同席位可以同时确认各自的检定。已签发的票只在被消费、撤回或替换时失效。每席同一时间展示一张票，可加 `replace:true` 替换或用 `dismiss` 清除。`clear_vote` 清除旧版团队休息投票。

- 玩家点「确认投骰」后收到唯一的 `receipt.dice`，原票消耗。新请求里的 `check` 包括 ticket、label、choice、dice，以及已有的 attempt、requested_by、dc。只记录骰面、保留值、修正和总数。由主持决定成败、花费和下一步。旧票中的脚本仅作参考。
- 玩家说“投”可用 `{"verb":"answer","ticket":"当前票号","choice":"roll"}`。本人明确报实体骰且有 `report_count` 时附 `reported:[17]` 等原始骰面。不能把玩家手填的总数作为程序骰。
- 主持要先看一次实骰时，使用下面的 `vesper_adjudicate`。重读同一 key 必须沿用骰式、模式和受众。可连续掷多种骰，默认只发主持。`roll_key` 能引用本请求里已记的骰，`"$check"` 引用玩家这次检定。

```json
{"ops":[{"op":"roll","key":"guard_save","expr":"1d20+2","to":"gm"}]}
```

`hit` 只返回命中骰与 AC 差值。`attack`、`shoot` 只做对应比较，`flame` 只投敏捷豁免。暴击、抗性、伤害类型、豁免结果和对手反应由主持决定。`damage` 对 hp 或 durability 减去净值，最低为零。`heal` 增加记录，不推测恢复上限。需要其他数值直接 `stat`。不会猜测死亡、失去意识、资源消耗或新回合。

```json
{"step":"strike","ops":[
  {"op":"damage","id":"shade","amount":5,"by":"p1"},
  {"op":"spend","id":"p1","cost":"action"},
  {"op":"track","order":["p1","shade"],"round":2,"active":"shade","to":["p1"]}
]}
```

## 地图、距离与展示

每格 5 尺。房间坐标 `at=[x,z]` 从西北角的 [0,0] 起向东、向南增大。玩家文字中的列、行从 1 开始。整层坐标 `map_at=origin+at`。房间有 `map_level` 与 `origin`，同层打开的门连成一张地图。`world --room` 返回实际通道格，`view` 的 `floorplan` 仅含该席的房间、连接、其他棋子和区域。

```sh
./dm measure p1 p2
./dm measure p1 --room hall --at '[4,5]'
./dm measure p1 --range 30
./dm preview p1 '{"room":"hall","at":[4,5]}'
./dm preview p1 '{"target":"mirror"}'
```

`measure` 可以跨关闭的门量距离。`grid_ft` 是两物件占地最近格的格距，`straight_ft` 为同一对格心的直线距离，`delta`、`segment` 给方向和端点。`intersections`、`rooms`、`doors` 与 `zones` 供主持判断途中有什么。不同地图层只报告 `same_level=false`。只传源点时返回同层邻近物，`range` 按格距筛选。旧 `witnesses` 命令只列邻近人物，不判断听觉和视觉。

`preview` 仅依照本席画面画参考线。`path` 是同室路径，`map_path` 是全层路径，`cost` 只表示参考线长度。无连线时为 null。DM 仍可叠放、跨层摆放或指明任意有效落点。`relocate` 只摆棋，`route` 可以另附以落点结束的 path 或 map_path。`animate:true` 将纯动画同步给能显示整条路径的席位，不包含原话。快捷 `move` 能按当前画面连线时默认带动画。经过实际通道才留下对应门的历史。直接摆放不推断通道。

```json
[
  {"op":"relocate","id":"p1","room":"hall","at":[4,5]},
  {"op":"relocate","id":"p2","level":"house","map_at":[14,10]},
  {"op":"zone","id":"mist","name":"薄雾","kind":"fog","room":"hall","at":[4,5],"radius":20,"duration":60},
  {"op":"display","id":"shade","to":"p2","visible":false}
]
```

- `display` 可控制同层房间或棋子。true 固定显示，false 隐藏，null 恢复默认。当前席所在房间和自己的棋子是画面锚点。藏在容器、背包和挂点中的物件按归属展示。开门与遮住秘密同批提交。撤回显示不会抹掉已发送的文字。
- `reveal`、`recall` 更新一席对物件的个人记录。`annotate` 写个人 detail，可带 variant、focus、close_parts。同层另一房间的物件显示在本席地图时，也可回看自己获准的细节。`inspect`、`gaze`、`look` 和 `custom` 返回主持参考资料。发现什么、要不要靠近、谁能看清由 DM 裁定。
- `zone` 和 `unzone` 标记或去掉 fog、light、mark 圆区。可用 `to` 指定席位或 `gm`，`display` 可分席调整。时长与专注归属供查阅。`clock` 明确传 seconds 增减，或以 set 写当前秒数。火、雾、休息、照明、时钟都没有自动结算。`camera` 与 `ping` 只操作镜头和标记。

## 人物卡、物件与扩展

```json
[
  {"op":"stat","id":"p1","set":{"hp":8,"slots":1,"prone":false}},
  {"op":"resource","id":"p1","key":"铜针","value":2},
  {"op":"effect","id":"p1","key":"wet","value":true},
  {"op":"page","id":"p1","key":"装备来历","text":"铁匠送了我两根铜针。"}
]
```

`stat`、`edit`、`status` 写明最终字段。`resource` 的 value 可以是整数、短文本或 null，`delta` 增减自定义计数。`effect` 用 null 移除标记。`track` 跨房记录顺序、轮次、当前人物、先攻数值和受众。可局部更新，空 order 或 `peace` 清除。`fight` 是同一工具的兼容名。`spend` 显式记动作或移动，`end` 只清当前人物标记。回合表、票据、倒地与生命值都不会禁止玩家发言。

`spawn` 添加棋子，`grant` 创建持有物。改位置用 `relocate`，改持有人用 `give`，收入容器用 `store`，挂在物体上用 `attach`，解除用 `detach`。`remove` 撤下物件，`restore` 可指定落点恢复。玩家席位本身保留，用 display 控制位置展示。`room`、`set_room`、`patch_scene`、`weather` 编辑场景。两扇门用 `link` 和 `unlink` 管理配对。`open` 仅同步两面门扇，`enter` 移到配对出口。`bind`、`unbind` 管理起草标签。操作内的 `$actor` 和 `$room` 引用当前行动者及其所在房间。

`fx` 只播放一次画面。例子是 `{"op":"fx","actor":"p1","target":"shade","fx":"flame","to":["p1","p2"]}`。只有画面里包含两个目标的收件席位才收到事件。可选 attack、slash、miss、shoot、flame、bolt、spark、missile、water、heal。不会掷骰、扣血、灭火或写入团志。玩家如果躲在门后，可以单独给他一段 `journal` 描述。

`design` 注册造型，`visual` 挂载一个外观层，`design:null` 卸下。`fit` 把现场物件改为护甲并穿戴，ac 是含盾的最终数值，seconds 只按指定值推进。`toggle_armor` 可以穿脱已持有的护甲并还原此前的调整。直接转交、移动或删除物件只清装备引用。如需更改数字请另写 stat。参见[狼盔](../examples/wolf.json)、[银鸦](../examples/raven.json)和[灯蛾](../examples/moths.json)。

## 预览画面与特化新团

```sh
./dm frame p1 --renderer web --grid --labels --out .local/试摆.png
./dm frame p1 --mode inspect --target mirror --out .local/镜框.png
./dm frame p1 --mode doorway --target bedroom_nursery --out .local/门后.png
./dm frame p1 --ops @examples/clock.json --target clockwork --out .local/座钟.png
./dm compose @examples/clock.json --out .local/带钟的房子.json
./dm validate .local/带钟的房子.json
```

frame 是所选玩家视角的只读快照。样例目标需在对应席位的画面里。输出 PNG 使用未占用的新路径。模式有 board、inspect、doorway、map、routes、bag、sheet。可选 web 或 godot 渲染器。`--ops` 预览整批改动。`compose` 把布景操作叠加到每一种开局都能验证的模组，输出新文件。用 `./run --module 路径 -t 新桌名` 开团，可预存区域、造型、容器关系、人物记忆、幕后笔记和场景标记。开局卡片的 first_stats 可按职业索引提供数值与自定义计数。开局后再做依赖具体席位的配置。新增外观材料及造型格式查 `catalog` 与[制作 Skill](../skills/vesper-engine/SKILL.md)。

## MCP 与玩家接口

本机用 `./dm -t 桌名 mcp` 开启逐行 JSON-RPC。`tools/list` 查看准确 schema，工具名为 `vesper_` 加 `catalog/status/agent/character/notes/view/frame/world/measure/witnesses/journal/recap/inbox/preview/simulate/apply/play/resolve/adjudicate/reply/roll/sync` 中的一项。自动主持的写权限绑定当前请求。MCP 有本地桌主权限，不对玩家开放。

玩家用 JSON POST 和 `Authorization: Bearer 席位码`，成功包含 `ok,data,protocol=2,dm_api=2,bridge`。席位由凭证确定。网页资源和本机开团服务单独提供。请只在可信网络内使用明文 HTTP。

| 接口 | 参数与返回 |
| --- | --- |
| `/join`、`/view` | name、role 绑定席位。view 可带 since 和 watch，返回本人投影和临时正文。 |
| `/declare` | 严格为 uid、rev、text。只提交最终文字。旧 `/act` 不执行命令。 |
| `/roll-check` | uid、rev、ticket。核对本席票号，按原骰式只投一次。同一 uid 重传取回原回执。 |
| `/retry` | 当前 rev。只重排本席中断的自动主持请求。已写入的结果保留。 |
| `/preview`、`/relief` | 分别读取本席路线和已公开的精细造型。 |
| `/journal`、`/recap` | 可带 after，返回本席团志或个人复盘。 |
| `/agents`、`/agents/call`、`/effort` | 仅本机桌主席位。分别查询调用列表、单次调用和设置角色推理等级。 |
| `/transcribe/whisper`、`/transcribe/codex` | 单声道 16 kHz 16 位小端 PCM，最多 30 秒。只返回转写，动作仍由 declare 提交。 |

不同席位的历史、语音、草稿、检定票和玩家身份独立。引擎校验编号、坐标、结构、渲染资源、席位权限、版本与重复写入。这些校验保护存档和展示，玩法上的限制由主持决定。
