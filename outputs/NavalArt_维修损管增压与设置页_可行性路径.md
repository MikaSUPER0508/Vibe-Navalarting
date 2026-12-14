# 维修 / 损管 / 引擎增压 + 内置调节页：可行性路径

日期：2026-12-11　适用版本：Steam Build `27281328`
前置文档：[NavalArt_消耗品可行性研究.md](NavalArt_消耗品可行性研究.md)（整体盘点）
性质：**只做路径研究，不实施**。

---

## 0. 结论速览

| 项目 | 可行性 | 核心手段 | 主要风险 |
|---|---|---|---|
| 维修回血 | ✅ 高 | 直接写 `Ship_Manager.Networkhp`（有上限、模仿原生钳制） | 只有 host 能写（联机）；回血量与上限要配 |
| 损管 | ✅ 高 | `SetPartModulesStatus(type, destroy:false, …)` + 逐模块恢复 `Module.status/selfToughness` | 会复活弹库/武器，平衡要限；联机需 host |
| 引擎增压 | ✅ 高 | 改本舰 `shipPower`（免 Harmony）或 prefix `Part_Propeller.ProvideThrust` | 推力→航速是非线性的，需要实机标定 |
| 内置调节页 | ✅ 可行 | 自绘 uGUI 面板 + `GraphicRaycaster`，冻结输入、解锁光标、存 JSON | 字体/光标/输入冲突；不要复用游戏设置页 |

四个都**不需要改游戏文件、不需要 Harmony 之外的新依赖**；增压甚至可以零 Harmony。整体属于"插件内部逻辑 + 自绘 UI"，是可控范围。

---

## 1. 维修回血（Repair Party）

### 1.1 数据通路

```
插件计时器 (Update, dt)
   → 目标舰 Ship_Manager
   → hp 钳制：hp = Clamp(hp + healRate*dt, 0, maxHp)
   → Networkhp = hp            // 公开 setter，内部 GeneratedSyncVarSetter
   → 游戏 HUD 自动刷新          // UI_BattleCanvas.UpdateUIData() 每 0.03 s 读 ship.hp / maxHp（:192, :305-339）
```

### 1.2 关键接口

| 用途 | 成员 | 位置 |
|---|---|---|
| 血量（SyncVar） | `public int hp` / `public int maxHp` | `Ship_Manager.cs:585-588` |
| 写入血量（带同步） | `public int Networkhp { set; }` | `Ship_Manager.cs:936-946` |
| 原生回血参考实现 | `ApplyScriptedShipHpDelta(float)`（private，逻辑可照抄） | `Ship_Manager.cs:4210-4223` |
| 存活/沉没 | `isAlive`、`Sunk()` | `Ship_Manager.cs:318, 3475+` |
| 无敌下限 | `invincible` / `invincibleMinHpPercent` | `Ship_Manager.cs:3292-3299` |

`ApplyScriptedShipHpDelta` 的逻辑（可直接在插件里复刻，不需要反射）：

```csharp
Networkhp = Mathf.Clamp(hp + Mathf.RoundToInt(delta), 0, maxHp);
if (invincible && maxHp > 0 && invincibleMinHpPercent > 0f)
    Networkhp = Mathf.Max(Networkhp, Mathf.CeilToInt(maxHp * invincibleMinHpPercent / 100f));
if (hp <= 0 && isAlive) Sunk();
```

注意：**治疗永远朝上，不会触发 `Sunk()`**，除非并发伤害把 hp 打到 0。

### 1.3 设计边界

- **只回总血，不修模块**：模块修复归"损管"，两者分工明确（WoWS 同款）。
- **回血上限**：单次消耗品最多回复 `maxHp × capPercent`（建议 15%），避免"满血复活"。
- **按秒 tick 还是分段**：`hp` 是 SyncVar，逐帧写会产生大量脏标记。建议**每 0.25–0.5 s 写一次**（单机无所谓，联机友好）。
- **死亡/沉没**：`!isAlive` 直接拒绝；不要在沉没动画里回血。
- **暂停语义**：本作 `PauseGame()` 并不停 `Time.timeScale`（`RunTime_Manager.cs:1394-1406` 只切相机/菜单），所以回血会继续；若希望"暂停即停"，用 `RunTime_Manager.instance.gamePaused` 反射或自定义暂停标志（需拍板）。
- **联机**：`hp` 是 SyncVar，只有服务端能写。单机 = host，没问题；联机只有 host 装插件才生效（客户端写会被 `GeneratedSyncVarSetter` 忽略/打回）。

### 1.4 建议默认值（可调）

| 参数 | 默认 | 说明 |
|---|---|---|
| 次数 | 2 | |
| 冷却 | 120 s | 与 WoWS 大保健接近 |
| 持续时间 | 20 s | |
| 每秒回复 | `maxHp × 0.75%` | 20 s 合计 15% |
| 单次总上限 | `maxHp × 15%` | 防止叠加超模 |

---

## 2. 损管（Damage Control）

### 2.1 数据通路

```
插件触发
 ├─ 四个固定类型：SetPartModulesStatus(Engine/Rudder/Propeller/Fin, destroy:false, affectShipHp:false, playDamageEffects:false)
 │    → 内部已分 server/client（[Command]/[ClientRpc]），联机安全
 └─ 其余模块（武器/雷达/弹库/…）：遍历 ship.modules
      status = Normal
      leftRepairTime = 0
      attribute.selfToughness = attribute.maxSelfToughness
      ClearDamageEffects()
```

### 2.2 关键接口

| 用途 | 成员 | 位置 |
|---|---|---|
| 批量修复 + 可选回血 | `SetPartModulesStatus(PartModuleType, bool destroy, bool affectShipHp, bool playDamageEffects)` | `Ship_Manager.cs:4128` |
| 修复实现细节 | `ApplyPartModulesStatus(...)`（restore toughness、清特效、按需补 HP） | `Ship_Manager.cs:4165-4221` |
| 模块枚举 | `PartModuleType { Engine, Rudder, Propeller, Fin }` | `Ship_Manager.cs:252-258` |
| 全部模块 | `public Module[] modules` | `Ship_Manager.cs:538` |
| 模块状态 | `Module.status / leftRepairTime / repairTime` | `Module.cs:5-25` |
| 清火焰/气泡粒子 | `Module.ClearDamageEffects()` | `Module.cs:175` |
| 武器是否可用 | `Weapon_Turrent` 里 `base.status != ModuleStatus.Normal` 会禁火/禁转 | `Weapon_Turrent.cs:204, 458, 754, 774` |
| 弹库（核心区） | `Part_Dyk`（会被 `module is Part_Dyk` 特判并引爆） | `PartAttribute.cs:355-380` |

**重要**：本作**没有火灾/进水的持续伤害**（火焰只是粒子，`Module.SetModuleOnFire` 不掉血），所以"损管"在本作的实际价值是**把被打黑的炮塔/舵/引擎/雷达立刻点亮**，不是灭火。

### 2.3 设计边界与取舍（需要你拍板）

1. **要不要复活弹库（`Part_Dyk`）？**
   弹库被打爆会连锁引爆弹药库并重创（`PartAttribute.PartDamaged` 里 citadel 分支）。如果损管能复活弹库，等于抵消核心区惩罚。建议**排除 `Part_Dyk`**。
2. **要不要回血？**
   `SetPartModulesStatus(affectShipHp:true)` 会把"修复的部件血量"折算进总血。建议损管用 `affectShipHp:false`，保持"损管只修模块、维修只回血"的分工。
3. **武器复活后的装填**
   恢复 `status=Normal` 只解除禁用，`isReady`（装填完成）仍需照常走；不要顺便清零装填，否则损管 = 免费再装填。
4. **联机**
   四个固定类型走原生 RPC 没问题；逐模块恢复只在服务端执行，客户端靠 `RpcAttributeSetHp`/状态同步。v1 建议"仅 host 生效"。

### 2.4 建议默认值

| 参数 | 默认 |
|---|---|
| 次数 | 2 |
| 冷却 | 90 s |
| 生效 | 立即，一次性 |
| 范围 | 全舰模块（排除弹库） |
| 额外 | 清火焰粒子，不给 HP |

---

## 3. 引擎增压（Engine Boost）

### 3.1 先看清原生推进链路

```
Ship_Manager.UpdateThruster()             // Ship_Manager.cs:1917-1985
   gear → gearTarget → gearIndex 平滑逼近
   → Thruster(gearIndex)                   // 2103
        audio / wake / RPM
        num7  = shipPower / 螺旋桨数 / 1000 * (gearIndex * 浸没)
        num10 = num7 * 730 / max(速度,1) * 150
        if (isLocalClient) Part_Propeller.ProvideThrust(num12, rigid)   // Part_Propeller.cs:39
```

### 3.2 三条实现路径对比

| 方案 | 做法 | 优点 | 缺点 | 结论 |
|---|---|---|---|---|
| **A. 改 `shipPower`** | 技能期间 `ship.shipPower = base * k`，结束还原 | 零 Harmony、零补丁、易回滚 | 只影响推力（间接），且 `shipPower` 是公开字段，其他系统若读它可能受轻微影响 | ✅ 首选（MVP） |
| B. prefix `Part_Propeller.ProvideThrust` | 只对本舰把 `power` 乘 k | 精确、只影响推力 | 需要 Harmony；要按 `rigid` 反查舰船 | ✅ 备选（更干净） |
| C. 直接改 `rigid.velocity` | 每帧加速度 | 立竿见影 | 破坏物理、与碰撞/浮力打架、联机不同步 | ❌ 不用 |

**结论**：先做 A（`shipPower`），如果实机发现手感/数值不对，切 B。两者都不改 `gearIndex`，避免与 `UpdateThruster` 的平滑逻辑打架（直接把 `gearIndex` 乘大会被下一帧拉回，产生抖动脉冲）。

### 3.3 推力→航速是非线性的（必须实机标定）

`ProvideThrust` 里 `num3 = (cos²+1)/2`，`Thruster` 里 `num10 ∝ 1/速度`，阻力 ∝ v²，稳态时 **v ∝ sqrt(推力)**。所以：

- 想要 **+15% 航速**，大约需要 **+32% 推力**（`shipPower × 1.32`）；
- 想要 **+20% 航速**，大约 `× 1.44`。

内置调节页里建议直接暴露"目标航速加成 %"，由插件换算成推力系数，避免手动试系数。

### 3.4 边界

- 倒车也乘 → 倒车变快；可只对 `gearIndex > 0` 生效。
- 引擎被打黑时 `num7` 已被 `part_Engine.hpIndex` 衰减，增压不应绕过这个惩罚；若引擎全毁建议禁用该技能或效果减半。
- `isLocalClient` 才施力：单机/自建房没问题；联机里非 host 的客户端各自算自己船的推力，所以要"人人可用"必须每台客户端都装插件（v1 不做）。
- 结束/换船/退出战斗必须还原 `shipPower`，用一个 `Dictionary<Ship_Manager,float> originalPower` 守住。

### 3.5 建议默认值

| 参数 | 默认 |
|---|---|
| 次数 | 3 |
| 冷却 | 60 s |
| 持续时间 | 30 s |
| 目标航速加成 | +15%（换算推力 ×1.32） |
| 只对前进 | 是 |

---

## 4. 内置可调节页面（重点）

### 4.1 三条路线对比

| 路线 | 做法 | 优点 | 缺点 | 结论 |
|---|---|---|---|---|
| **A. 自绘面板（推荐）** | 插件自己的 `Canvas + GraphicRaycaster`，热键开关，滑块/开关/数字 | 完全可控、可中文、可热更新、与消耗品 HUD 共用一套代码 | 要自己做控件与焦点管理 | ✅ |
| B. 复用游戏设置页 | `SettingNew_Manager.OpenSettingCanvas()` 里注入一页 | 风格统一 | 预制体层级/多语言/存档逻辑都在游戏里，更新易碎 | ❌ |
| C. BepInEx ConfigurationManager | 装第三方插件，F1 弹窗 | 零 UI 代码 | 多一个依赖、战斗中体验差、不能即时预览 | 作为调试备用 |

推荐 **A**，并且在 **战斗中**（而不是只在船坞）可开：调完立刻能试手感。

### 4.2 技术要点（都已在本工程验证过可行）

1. **画布层级**：沿用现有 `Canvas`，`renderMode = ScreenSpaceOverlay`、`sortingOrder = 30000`（预览标记就是这么画的，已经压过游戏 HUD）。
2. **可点击**：同一 Canvas 上加 `GraphicRaycaster`；场景里 `EventSystem` 已存在（`Weapon_Camera` 用 `EventSystem.current` 判指针遮挡），无需自建。
3. **冻结操作**：打开时 `RunTime_Manager.instance.disableAllInput = true`（`ProcessInput` 在此直接 return，见 `RunTime_Manager.cs:391`），关闭时还原原值。这样镜头/武器/移动都停，但我们的 UI 点击不受影响（EventSystem 不走这条 gate）。
4. **光标**：战斗里 `Camera_Battle` 会 `Cursor.lockState = Locked`（`Camera_Battle.cs:891, 899, 922, 926`）。打开面板时 `Cursor.visible = true; Cursor.lockState = None`，关闭时按原状态还原。
5. **暂停菜单**：不要调 `PauseGame()`——它只切菜单/相机（`RunTime_Manager.cs:1394`），不真的停时间，还会和我们抢 UI；用 3 的 `disableAllInput` 更干净。
6. **字体**：中文字体用 `Font.CreateDynamicFontFromOSFont("Microsoft YaHei", 14)`；`LegacyRuntime.ttf` 在 `-nographics` 下加载失败（测试日志里已见），实机可用但要有回退。
7. **控件**：`UnityEngine.UI.Slider` 需要 handle/fill 贴图，可从 `Resources.GetBuiltinResource<Sprite>("UI/Skin/Knob.psd")` 取内置资源；若取不到，退化用"点击左右箭头 + 数值文本"的步进控件（更简单、更稳）。
8. **持久化**：一张 JSON（`BepInEx/config/NavalArtConsumables/consumables.json`），面板改动即写盘；另提供"恢复默认"。不用 BepInEx Config 的原因是嵌套结构/数组不方便。
9. **热键冲突**：默认 F7 开面板、1/2/3 触发消耗品；全部可改，并在面板里显示当前键位。

### 4.3 面板信息架构（建议）

```
[消耗品设置]                                        (F7 关闭)
├─ 通用：启用插件 [x]   仅主机生效 [x]   战斗中允许调节 [x]
├─ 维修小组   [x] 启用   次数 2   冷却 120s   持续 20s   回复 0.75%/s   上限 15%
├─ 损管       [x] 启用   次数 2   冷却 90s    修复弹库 [ ]   附带回血 [ ]
├─ 引擎增压   [x] 启用   次数 3   冷却 60s    持续 30s   航速 +15%
└─ [恢复默认]   [导出配置]   [关闭]
```

每个数值旁边给"单位/范围"提示，避免像"0.75"这种看不清是比例还是绝对值。

---

## 5. 统一架构（实现时按这个拆）

```
NavalArtConsumables/
├─ ConsumableConfig.cs        JSON 模型 + 读写 + 默认值 + 迁移
├─ ConsumableRuntime.cs       每舰状态：charges、cooldownEnd、activeUntil、回血累计
├─ ConsumableController.cs    MonoBehaviour：Update 里 tick、处理热键、绑定玩家舰
├─ Effects/
│   ├─ RepairEffect.cs        hp tick + 钳制 + 同步节流
│   ├─ DamageControlEffect.cs 模块恢复（类型批量 + 逐模块）
│   └─ EngineBoostEffect.cs   shipPower 乘子 + 还原表
├─ UI/
│   ├─ ConsumableHud.cs       底部 3 格：图标、剩余次数、冷却环、热键
│   └─ SettingsPanel.cs       滑块/开关/数字 + 保存
└─ Patches/ThrusterPatch.cs   （可选，方案 B 才需要）
```

关键设计：
- **每舰一份运行时状态**，绑定 `Ship_Manager`；战斗结束（场景切换/`Battle_Manager` 销毁）自动清空。
- **效果幂等**：重复触发只刷新持续时间，不叠加系数；结束严格还原原值（`shipPower`、光标、`disableAllInput`）。
- **失败安全**：任何效果入口 try/catch，异常只记日志并自动结束技能，绝不留下"永久增益"。

---

## 6. 测试计划

### 6.1 无头 Unity 测试（复用现有 `verify.ps1` 架构）

构造假舰船 + 假模块，断言：

1. 维修：`hp` 单调上升、封顶 `maxHp`、`!isAlive` 时无效、超过单次上限停止；
2. 损管：所有 `Module.status == Normal`、`selfToughness == maxSelfToughness`、`Part_Dyk` 按配置保持不变；
3. 增压：`shipPower` 在持续期内为 `base*k`，到期精确还原 `base`；重复触发不叠加；
4. 冷却/次数：连点第二次无效；次数耗尽置灰；冷却按时间恢复；
5. 配置：读写 JSON 往返一致；非法值（负数/超范围）被夹紧。

### 6.2 实机清单（需要你配合）

- HUD 三格位置/大小是否挡视野；热键是否与游戏冲突（1/2/3 在游戏里是否已有用途）；
- 面板打开时船确实停手、光标出现、Esc 不误触暂停菜单；
- 增压手感（用内测日志打印"当前航速/基础航速"来标定推力系数）；
- 损管复活炮塔后是否能正常开火、装填是否照常。

---

## 7. 工作量

| 阶段 | 内容 | 估算 |
|---|---|---|
| M0 | 插件骨架 + JSON 配置 + 控制器 + 无头测试台 | 0.5 天 |
| M1 | 维修 + 损管 + 增压三个效果 | 1 天 |
| M2 | 战斗中 HUD（3 格 + 冷却/次数） | 0.5 天 |
| M3 | 调节面板（滑块/开关/保存/输入冻结/光标） | 1 天 |
| M4 | 实机标定与容错（增压系数、热键冲突、边界） | 0.5 天 |

合计 **3–3.5 天**；只做"能用 + 可调"的 MVP 约 2 天（M0–M2）。

---

## 8. 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| 联机只有 host 生效 | 客户端玩家看不到槽位 | v1 明示"仅主机/单人"；要做全端需 `[Command]` + 校验，+50% 工作量 |
| `shipPower` 被其他系统读取 | 增压时其他表现异常 | 先做 A 并观察；异常则切 B（补 `ProvideThrust`） |
| 面板与游戏输入抢占 | 按键穿透、镜头乱动 | `disableAllInput` + 光标托管 + 关闭时严格还原 |
| 游戏更新改成员名 | 编译失败/运行时报错 | 全部走公开 API（本轮选的都是 public 字段/方法），更新后只需重编 |
| 平衡失控 | 单机无碍、联机不公平 | 默认保守数值 + 面板可调 + 联机开关 |

---

## 9. 需要你拍板

1. **损管是否复活弹库（`Part_Dyk`）？** 建议否。
2. **损管是否附带回血？** 建议否（回血交给维修）。
3. **增压手感**：+15% 还是 +20%？换算推力分别约 ×1.32 / ×1.44，实机再微调。
4. **面板放哪**：只在战斗中（F7）够用，还是希望船坞里也能调？
5. **联机**：v1 是否就限定"仅主机/单人"？

确认后我按 M0→M3 实现，先交无头测试结果，再进实机调参。
