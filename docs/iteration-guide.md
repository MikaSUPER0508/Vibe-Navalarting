# 迭代指南：同舰多版本如何接续

仓库里沉淀了大量同舰迭代版本（如 `schlieffen` 46 版、`petro` 26 版、`alaska` 9 版），
这是最有价值的资产，也是最容易让接手的 Agent 迷路的地方。**每一版都必须能被接续。**

## 先看清楚版本链

```powershell
navalart history                 # 列出所有船及其版本链（JSON）
navalart history --ship schlieffen   # 只看一条船
navalart history --check             # 完整性：命名错误判失败；重名/缺 STATE.md 记警告
navalart version-diff schlieffen --markdown diff.md   # 相邻两版差异摘要
navalart version-diff schlieffen --from schlieffen_v52 --to schlieffen_v53 --saves
```

输出包含每版的目录、主/次版本号、后缀、是否有 `STATE.md` 及标题。最新版在
`latest` 字段；所有单舰版本目录统一放在 `work/` 下，根目录不再散放单舰目录或单舰文档。

## 接续一版的固定流程

```powershell
# 1. 找到最新版
navalart history --ship alaska

# 2. 创建下一版目录（把上一版脚本复制过去，避免重写）
navalart new-case alaska 40 --note "补细节，件数上限 3500" `
  --base "work/alaska_v39" --from "work/alaska_v39"

# 3. 读新目录的 STATE.md，同时读上一版 STATE.md 的「续做」与「验收」
```

然后在该版本目录里：

1. **保留输入**：把本轮底稿 `.na` 复制进目录（本地留存，不入库）；记录 SHA-256。
2. **改脚本**：优先复用上一版目录的 `.py`；把改动写进新脚本。
3. **自检**：`navalart verify 候选.na --check-seams --check-livery --check-cables`；
   `navalart compare 基线.na 候选.na --max-parts N --max-added N`。
4. **渲染复核**（人类监督时刚需）：`navalart render 候选.na --out previews`。
5. **回写现场存档**：`navalart publish --candidate … --target … --expected-sha256 … --backup-dir …`。
6. **写 STATE.md**：已落盘（脚本、候选、哈希）、续做（下一步）、验收（是否实测）。
7. **提交**：只提交文本资产；`.na` 本地留存或走 Releases。

## 命名与目录约定

| 形态 | 例 | 含义 |
|---|---|---|
| `<ship>_v<major>` | `alaska_v40` | 主版本 |
| `<ship>_v<major>_<minor>` | `los_angeles_v6_4` | 版内迭代（小数版本） |
| `<ship>_v<major>_<desc>` | `petro_v11_refine_20261121` | 带说明/日期后缀 |
| `work/<ship>_v<major>` | `work/schlieffen_v53/` | 当前进行中的迭代（同样统一放在 `work/`） |

`work/` 下的旧目录是历史归档（见 `docs/repo-index.md`），**只查不通读**；新版本不要覆盖旧目录。

## STATE.md 的作用

`navalart new-case` 生成的模板：

```markdown
# <ship> V<version>
- 日期 / 基线 / 本轮要求
## 已落盘
## 续做
## 验收
```

`STATE.md` 是给下一版 Agent 的交接单：把「我做了什么、下一步做什么、什么还没实测」
写清楚。已经存在带 `STATE.md` 的历史版本（如 `work/alaska_v39/STATE.md`）可直接参考。

## 为什么必须这么做

- **可追溯**：任何一版都能从脚本 + 输入 + STATE 复现；
- **不重复劳动**：`--from` 复制脚本，避免从零重写；
- **可验收**：每版都有 `verify`/`compare` 的 JSON 判据；
- **算力优势**：迭代产生的变体可用 `navalart batch verify` 批量过检（多进程并行）。

## 当前版本链规模（自动统计）

```powershell
navalart history | python -c "import json,sys; d=json.load(sys.stdin); [print(s['ship'], s['count'], s['latest']) for s in d['ships']]"
```
