# DND Simulator 跑团动作记录

用户要求把试玩中补做的新动作长期保留下来。收到行动时先查已有动作，按当前人物、物件和距离组合使用。需要新增动作时，把实现保留在项目里，验证后在这里记下调用方式、前提和验证方法。重置现场只重置世界状态。不要把上次的命中、伤害或落点当作下次的结果。

## 赤帆港

运行中的场景通过 `./act` 接收指令，`./act list` 查看现场，`./act --help` 查看动作。引擎实现在 `game/scripts/harbor.gd`。回执确认收到指令，连续动作要等上一动作实际完成。下表记录可组合的操作，按玩家意图选用。

| 能力 | 示例 | 条件与判定 |
| --- | --- | --- |
| 让悬吊货箱落水漂流 | `./act cut rope` | 绳索承重时切断，落点、浮力和水流由物理引擎结算 |
| 跳上移动货箱、随箱移动 | `./act jump cargo` | 按箱子当前速度预判，落稳后角色的 support 为 cargo |
| 跳回岸上 | `./act jump -1.65,0,15.2` | 示例为下游岸边，按实时距离另选可达落点 |
| 攀树 | `./act climb perch` 或 `./act 爬上 树` | 靠近岸边树，等角色的 support 变为 perch |
| 折下树枝 | `./act pluck branch` 或 `./act 掰下 树枝` | 枝条仍连在树上且伸手可及，折下后由角色持有 |
| 把手中树枝抛向目标 | `./act lob branch watch` 或 `./act 扔向 树枝 守卫` | 从手边出发，按重力飞行。核对本次更新的 `.local/harbor/impact.json`，以首次碰撞为准 |
| 沿树干下地 | `./act descend` 或 `./act 下树` | 从 perch 下到树旁经射线确认的地面。等角色落稳后可直接寻路进港 |
| 施放云雾术 | `./act fog watch` 或 `./act 云雾术 守卫` | 指向人物或位置，雾中心固定，半径约 6.1 米。人物的 obscured 表示身处雾中。重复施法会替换旧雾 |
| 雾中卸装 | `./act ungear watch` 或 `./act 卸装 守卫` | 目前支持已着装的 watch。双方在雾中，相距不超过 1.45 米，停止移动后保持接近一秒。outfit 变为 underwear，地上留下独立物件 watch_gear。没有额外进行对抗或隐匿检定 |
| 捡回或取下原树枝 | `./act pickup branch` 或 `./act 捡起 树枝` | 靠近已落地或别在守卫鼻孔的原物件。拾取动作约 0.51 秒，完成后 support 为角色，socket 为 hand |
| 枝尖插入守卫鼻孔 | `./act nose branch watch` 或 `./act 插鼻孔 树枝 守卫` | 手持原树枝，双方停稳，距离不超过 1.5 米。枝尖跟随头部，support 为 watch，socket 为 nostril。按恶作剧处理，守卫仰头，不扣血 |
| 近距离观察 | `./act detail -5.27,1.44,-4.16 --power 1.48` | 以当前场景的目标高度与坐标构图。用 `./act home` 还原镜头 |

树枝的命中记录目前由此场景的 `branch` 提供。换地图时先检查目标有没有相应的支撑面、可折取物件和碰撞处理。

在独立测试场景中验证，不操作正在游玩的存档。

```sh
./run.sh --headless --fixed-fps 60 -s res://tests/test_harbor.gd
./run.sh --headless --fixed-fps 60 -s res://tests/test_harbor_tree.gd
./run.sh --headless --fixed-fps 60 -s res://tests/test_harbor_fog.gd
./run.sh --headless --fixed-fps 60 -s res://tests/test_harbor_twig.gd
```
