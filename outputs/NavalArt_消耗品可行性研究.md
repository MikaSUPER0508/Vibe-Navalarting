# NavalArt 战舰世界式消耗品：可行性研究

日期：2026-12-11　适用版本：Steam Build `27281328`（Unity 2021.3.34f1 / Mirror 联机）
性质：**只做研究，不实施**。所有结论基于 `work/navalart_plugins_27281328/inspect` 里的反编译源码（1257 个类）与现有 BepInEx 插件经验。

---

## 1. 结论

**可以做，但"能不能做"分成两类：**

| 类型 | 结论 | 原因 |
|---|---|---|
| 影响**已有数值/状态**的消耗品（损管、维修、引擎增压、鱼雷再装填、防空弹幕、主炮装填加速） | ✅ 可行性高 | 游戏已有 HP(SyncVar)、模块状态机、推力、装填计时等接口，插件直接在服务端改即可 |
| 需要**新机制**的消耗品（烟雾隐蔽、水听/雷达点亮、战斗机侦察） | ⚠️ 可行性中低 | 游戏**没有视野/隐蔽系统**，也没有火灾/进水的持续伤害；这类要自己造规则，工作量和平衡风险都高 |

**推荐路径：单个 BepInEx 插件（服务端权威）+ 自绘 HUD，不做零件 mod、不改 Assembly-CSharp。**
MVP 建议先做 **损管 / 维修小组 / 引擎增压 / 鱼雷再装填** 四个，约 1.5–2 天；其余按需扩展。

---

## 2. 现状盘点：游戏里已经有什么

### 2.1 可直接复用的接口

| 能力 | 接口 | 位置 |
|---|---|---|
| 舰船总血条 | `Ship_Manager.hp`（`[SyncVar] int`）、`maxHp`、`Networkhp` setter | `Ship_Manager.cs:585-588, 936-945` |
| 单件血量同步 | `Ship_Manager.RpcAttributeSetHp(float hp, uint attribute)` | `Ship_Manager.cs:3112` |
| 模块状态机 | `Module.status`（Normal/Destroyed/Repairing）、`leftRepairTime`、`repairTime` | `Module.cs:5-25, 73-84` |
| 批量修模块 + 回血 | `Ship_Manager.SetPartModulesStatus(type, destroy:false, affectShipHp:true, playDamageEffects:false)` | `Ship_Manager.cs:4128-4221`（内部 `ApplyPartModulesStatus`） |
| 灭火/清特效 | `Module.ClearDamageEffects()` | `Module.cs:175` |
| 推进 | `Ship_Manager.Thruster(float index)`、`gearIndex`、`gear`；联机走 `CmdSyncRudderAndThruster` | `Ship_Manager.cs:1917-1985, 2103-2190`；`NANetworkShip.cs:219` |
| 鱼雷装填 | `Weapon_Torpedo.Loading()` 里 `muzzle.loadTime -= Time.deltaTime * Game.TORPEDO_RELOAD_INDEX`（静态，默认 1） | `Weapon_Torpedo.cs:236-259`；`Game.cs:105` |
| 鱼雷数值 | `Weapon_Torpedo.damage / maxRange / torpedoSpeed / loadTime` | 已在本机原生数据里改过 |
| 舰载机出击 | `Ship_Manager.SquadSortie(int squadId)` → `Squadron.InitializeSquadron(...)` | `Ship_Manager.cs:4374-4450`；`Squadron.cs:570` |
| 空袭 | `AirstrikeManager`（Airport / OffMap 两种出生点） | `AirstrikeManager.cs:330-333` |
| 雷达 UI | `UI_Radar` + `RadarDot` | `UI_Radar.cs:8-15` |
| 烟雾粒子 | `Particles/FlamesWithSmoke`、`Particles/Fire2`、`Aerial_SmokeGenerator`（只有飞机尾烟） | `Module.cs:143-160`；`Aerial_SmokeGenerator.cs` |
| 战斗 HUD | `UI_BattleCanvas` 暴露大量 `Button/Text/Image`（`bulletHe`、`bulletAp`、`pauseBtn`…），`EventSystem.current` 在战斗中可用 | `UI_BattleCanvas.cs:12-116` |
| 输入 | `KeybindManager`（`Zig.Keybinding`）+ 固定 `NAGameAction` 枚举 | 枚举编译期固定，无法扩展；插件直接读 `Input.GetKey` |

### 2.2 关键缺口（决定哪些消耗品难做）

1. **没有视野/隐蔽系统。** 全工程没有视野半径、点亮/熄灭、烟雾遮挡之类的概念；`UI_Radar` 只是把已知目标画成点，`Detect_Identity.spotted` 只服务鱼雷发现。→ 烟雾、水听、雷达这类"信息类"消耗品需要**从零造规则**。
2. **没有火灾/进水的持续伤害。** `Module.SetModuleOnFire()` 只 `Instantiate` 一个火焰/气泡粒子（`Module.cs:143-160`），不掉血；沉船是脚本化下沉序列（`Ship_Manager.cs:3490-3575` 的 `sinkCase`），不是分舱进水。→ 传统"损管"能救的东西有限，只能救**模块状态和 HP**。
3. **没有 buff/消耗品框架。** 全工程搜不到 Consumable/Ability/Buff/Cooldown 一类系统，UI 也没有槽位。
4. **没有"每舰消耗品配置"数据。** 配件/舰船数据里没有槽位字段，得插件自己维护映射表。

---

## 3. 三条可选技术路径

| 路径 | 做法 | 优点 | 缺点 | 结论 |
|---|---|---|---|---|
| **A. BepInEx 插件（推荐）** | 独立 DLL：Harmony 补丁 + 直接调服务端 API + 自绘 uGUI 槽位条 | 不改游戏文件、更新后可重编、可做全局 UI/冷却/配置、联机只在 host 生效公平 | 需要维护 Harmony 目标，更新可能失效（能日志报错） | ✅ 主推 |
| B. 零件 mod（.namod） | 把消耗品做成船上零件，脚本挂在零件 prefab 上 | 天然"装到船上"，跟随存档 | 每种船都要装零件才生效；共享 UI/冷却/按键极难；mod 工具只保证 `PartAttributeProxy`，自定义脚本引用不可靠 | ❌ 不适合 |
| C. 改 Assembly-CSharp.dll | 直接补丁代码 | 最"原生" | 与 U 键旧补丁同源：更新即失效、Steam 校验即回滚、易崩 | ❌ 不推荐 |

---

## 4. 逐个消耗品：实现清单与难度

> 难度按"能在单机/主机权威下做出可玩效果"估算，含数值平衡与验证。

### ✅ 易（复用现成接口，0.25–0.5 天/个）

**1. 损管小组（Damage Control）**
- 效果：立刻把全舰 `Destroyed/Repairing` 模块恢复为 `Normal`，`selfToughness = maxSelfToughness`，清火焰特效。
- 实现：
  - 四个类型直接 `SetPartModulesStatus(type, destroy:false, affectShipHp:true, playDamageEffects:false)`（`Engine/Rudder/Propeller/Fin`）；
  - 武器/雷达/弹库等不在枚举里的，遍历 `Ship_Manager.modules` 逐个 `status=Normal; attribute.selfToughness=maxSelfToughness; ClearDamageEffects()`，再用 `Networkhp += 恢复量` 补总血。
- 注意：**没有持续伤害可清**，所以它的价值是"被打黑的炮塔/舵/引擎立刻恢复"，不是 WoWS 的灭火。

**2. 维修小组（Repair Party）**
- 效果：N 秒内按秒回 `hp`（可设上限，如回复不超过最大血量的 X%）。
- 实现：每帧/每秒 `Networkhp = Mathf.Min(maxHp, hp + rate * dt)`（服务端）；可选同时按比例修模块。
- 风险：`hp` 是 `[SyncVar]`，单机 host 直接写没问题；联机必须 host 写。

**3. 鱼雷再装填（Torpedo Reload Booster）**
- 效果：立刻/极快完成本舰鱼雷管装填。
- 实现：遍历 `player.turrets` 里的 `Weapon_Torpedo`，把 `muzzles[].loadTime` 置 0、`isLoading=false`；或临时放大 `Game.TORPEDO_RELOAD_INDEX`（全局，谨慎）。
- 备注：`Game.TORPEDO_RELOAD_INDEX` 是静态全局量，改它会同时加速敌方鱼雷 → 优先按本舰置 `loadTime`。

**4. 引擎增压（Engine Boost）**
- 效果：N 秒内最大航速 +X%。
- 实现：Harmony postfix `Ship_Manager.Thruster(float index)`，仅对本舰把 `index *= 1.X`；或临时改 `gear`/`gearIndex` 无效（会被 `UpdateThruster` 覆盖），所以走 `Thruster` 补丁最稳。
- 同步：`gearIndex` 由 `CmdSyncRudderAndThruster` 同步，服务端改推力即可，客户端看到的是位移（NetworkTransform）。

### ⚠️ 中（需要新规则或新对象，1–2 天/个）

**5. 战斗机 / 侦察机（Catapult Fighter / Spotter）**
- 现状：`Ship_Manager.SquadSortie(squadId)` 只对**已配置舰载机/跑道**的船有效（航母、带水上飞机的船）；普通战舰没有 squad 配置。
- 做法 A（受限）：只对 config 里声明过 squad 的船开放。
- 做法 B（通用）：`Resources.Load` 飞机 prefab + `Squadron.InitializeSquadron(...)` 手动造一个临时中队，绑定到本舰 `ISquadronOwner`；需要处理 AI、弹药、回收。
- 风险：中队的网络对象是 `NetworkServer.Spawn`，单机可行；平衡上等于白送视野/防空。

**6. 空袭（Airstrike）**
- 现状：`AirstrikeManager` 已有 Airport/OffMap 两套流程和 UI（`UI_AirstrikeCustomMode` 等）。
- 做法：复用管理器，给玩家一个"呼叫空袭"按钮，走现成的波次生成；主要工作在 UI 与冷却。

### ❌ 难 / 伪需求（要先造系统，3 天以上）

**7. 烟雾（Smoke Screen）**
- 粒子可复用，但游戏**没有视野系统**：敌人照样看得见你，AI 照样打你。
- 要真做，得自建：①烟雾体积/持续时间；②"被遮挡"判定（对 AI 的 `Enemy_Manager` 命中率/目标位置做衰减）；③UI 提示。
- 结论：**装饰性烟雾 0.5 天；有战术意义的烟雾 3 天起，且只能对 AI 生效（联机对手是人类，客户端看不到就是作弊）**。

**8. 水听 / 雷达（Hydroacoustic / Radar）**
- 没有隐蔽/发现机制 → 只能做"UI 上显示更多信息"（例如把远处目标/鱼雷画到雷达上）。
- 如果目标本来就全程可见，这类消耗品**没有实际收益**，属于伪需求。

---

## 5. 架构设计（如果要实施）

```
NavalArtConsumables.dll            (BepInEx 5 插件)
├─ ConsumableCatalog.cs            读取 JSON：id/名称/按键/数量/冷却/持续时间/参数
├─ ConsumableSlot.cs               单槽运行时：charges, cooldownEnd, activeUntil, tick
├─ ConsumableEffects.cs            各效果实现（DamageControl / Repair / Boost / Reload / ...）
├─ ShipConsumableSet.cs            绑定到 Ship_Manager：按舰船名/类型给槽位表
├─ ConsumableHud.cs                uGUI：底部 4 格图标 + 冷却环 + 数量 + 快捷键
├─ Patches/ThrusterPatch.cs        Harmony 补丁（仅本舰生效）
└─ ConsumableConfig.cs             BepInEx Config：总开关/按键/是否允许联机
```

要点：
- **权威**：所有效果只在 `NetworkServer.active`（单机=host）时执行；客户端只做 UI 预测。联机时非 host 玩家看不到槽位（或置灰），避免作弊争议。
- **生命周期**：`Battle_Manager.Start` 后按 `RunTime_Manager.instance.ships` 给每艘船建 `ShipConsumableSet`；战斗结束/切场景销毁。
- **UI**：继续用现有高层级 `Canvas`（`sortingOrder 30000`）方案，需加 `GraphicRaycaster` + `EventSystem` 才能点按钮；也可以只做键盘 1–4，不拦鼠标。
- **配置**：JSON 放 `BepInEx/config/consumables.json`，允许按舰船名匹配（如 `Schlieffen_V27.na` → 损管+维修+增压）。
- **存档**：消耗品是"每场战斗"状态，不需要写进 `.na`；避免污染存档格式。

---

## 6. 联机与平衡

- 单机/战役：`NAOfflineNetworkManager` 自建 host，插件天然是服务端 → 所有效果直接生效。
- 联机房间：`NARoomManager`，只有 **host 装插件** 才能改权威状态；客户端装插件只能改本地显示（会被服务器覆盖）。要做"人人可用"，得给插件加 `[Command]`（客户端请求、host 校验次数与冷却）——工作量 ×1.5，且有作弊面。
- 建议：**v1 只承诺单人/自建房间（host）**，联机时 UI 显示"该功能仅主机可用"。

---

## 7. 风险清单

| 风险 | 影响 | 缓解 |
|---|---|---|
| 游戏更新改方法名/签名 | Harmony 补丁静默失效 | 每个补丁 try/catch + 启动自检日志；版本号写死校验 |
| Steam 校验/更新 | 覆盖原生数据补丁（鱼雷数值） | 安装包重打；插件式消耗品不受影响 |
| 数值失衡 | 单机无碍，联机不公平 | 配置化数值 + 默认保守；联机默认关闭 |
| 与现有 mod 冲突 | 少见 | 只读游戏 API，不改资源 |

---

## 8. 工作量与里程碑

| 阶段 | 内容 | 估算 |
|---|---|---|
| M0 | 插件骨架 + JSON 配置 + HUD 槽位 + 冷却/数量 + 无头测试台用例 | 0.5 天 |
| M1 | 损管 + 维修 + 鱼雷再装填 + 引擎增压（4 个） | 1 天 |
| M2 | 实机调平衡、HUD 图标、按舰绑定、联机置灰 | 0.5–1 天 |
| M3（可选） | 战斗机（限制到有 squad 的船） | 1 天 |
| M4（可选，慎） | 烟雾（先做纯视觉，再评估 AI 衰减） | 1–3 天 |

---

## 9. 验证方案（已有基础设施可直接复用）

- 无头 Unity 测试台（`work/navalart_plugins_27281328/verify.ps1`，`-batchmode -nographics` + `RuntimeInitializeOnLoads`）可以构造假舰船、假模块，断言：
  - 损管后所有模块 `Normal` 且 `selfToughness==maxSelfToughness`；
  - 维修后 `hp` 不超过 `maxHp`；
  - 增压期间 `Thruster` 输入被放大、结束后恢复；
  - 再装填后 `muzzle.loadTime==0`；
  - 冷却/次数边界（连点无效、次数耗尽置灰）。
- 实机验证：HUD 位置、按键冲突、暂停时冷却是否继续（应暂停）。

---

## 10. 建议的下一步（需你拍板）

1. 先做哪几个？建议 **损管、维修小组、引擎增压、鱼雷再装填**。
2. 数值表：每个消耗品的数量/冷却/持续时间/效果幅度（例如维修 20 秒回 15% 血、增压 15% 航速 30 秒）。
3. 绑定方式：所有船通用，还是按你的常用舰（Schlieffen / Grozovoi / St Vincent…）单独配？
4. 是否要求联机可用（决定要不要加 Command 与服务端校验，工作量 +50%）。

拍板后我再开工；本轮只交付这份研究。
