# schlieffen V53

- 日期：2026-12-16（补齐交接状态）
- 基线：施里芬 V52（`work/schlieffen_v52`）
- 本轮要求：当前活跃迭代工作区（烟囱、槽位、上层与 V53/V54 候选构造及验收）

## 已落盘

- 构建与修正脚本：`build.py`、`revise.py`、`funnels.py`、`slots.py`、`seats.py`、`seat2.py`、`draft.py`、`model.py`、`geom.py`
- 审计与预览脚本：`audit.py`、`audit54.py`、`check.py`、`newcheck.py`、`preview.py`、`render.py`、`verify.ps1`
- 本地候选存档与预览图（不入 git）：`Schlieffen_V53.na`、`Schlieffen_V54.na`、`V53.png`、`V54.png`

## 续做

- 下一版使用 `navalart new-case schlieffen 54 --from work/schlieffen_v53` 接续；
- 候选写回前通过 `navalart verify <候选.na> --check-seams --check-livery --check-cables` 与 Blender 渲染复核。

## 验收

- [ ] `navalart verify <候选.na> --check-seams --check-livery --check-cables`
- [ ] `navalart compare <基线.na> <候选.na>`
- [ ] `navalart render <候选.na> --out previews`
- [ ] 游戏内实测（加载、碰撞、浮力）由人类监督完成
