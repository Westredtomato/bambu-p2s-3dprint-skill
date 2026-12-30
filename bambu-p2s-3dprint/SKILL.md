---
name: bambu-p2s-3dprint
description: >-
  使用拓竹 Bambu Lab P2S（0.4mm 喷嘴）+ AMS 2 Pro 进行 3D 打印建模、修模、合盘与无头 CLI 切片。
  当用户提到 3D 打印、拓竹 P2S、AMS 多色配色/切片、生成可爱桌面小摆件/展示阶梯/实用收纳件、
  修补 STL 开放边、把多盘 .3mf 合并为单盘逐件打印、或将 Tripo / MakerWorld 下载的 .stl/.3mf 转为 P2S 可打印成品时使用。
---

# 拓竹 Bambu Lab P2S + AMS 2 Pro 3D 打印工作流

本 Skill 让 Agent 直接在本地完成「**纯 Python 程序化建模 / STL 修模 / .3mf 拆合盘 → Bambu Studio CLI 静默切片 → 预览图视觉自检 → 交付 `~/Downloads/<模型名>_P2S.3mf`**」全流程，无需手工点击切片软件界面。

---

## 一、打印机规格与使用规范

- **机型**：Bambu Lab P2S（0.4 mm 喷嘴，热床 `256 × 256 × 256 mm`）+ AMS 2 Pro
- **连接配置**：首次使用请在 Bambu Studio「设备」页按你所在团队或个人打印机的局域网 IP / 访问码 / SN 完成绑定。
- **共享设备规范**：
  - **严禁**建议用户私自拆喷嘴、拆挤出机或修改打印机底层硬件设置；遇到堵头/硬件或网络问题请联系设备管理员；
  - 共享打印机优先推荐 **1–2 小时左右** 的小件；超过 4 小时的大件提醒用户选下班前或空闲时段打印。

---

## 二、先选对路线：代码建模 vs AI 3D 生成

不要一刀切地把所有需求都推给外部 3D 生成平台，按模型类型路由：

| 需求类型 | 推荐路线 | 原因 |
| --- | --- | --- |
| **可爱桌面 Q 版小摆件**（哆啦A梦、胖企鹅、波克比、小蓝鲸、宇航员、超级星星、小黄鸭等） | **纯 Python 直接建模 + CLI 切片** | 可按分层浮雕结构把换色压到 15–35 次、完全免支撑、1–1.5 小时出成品 |
| **精准尺寸的功能件 / 展示架 / 阶梯 / 支架** | **纯 Python 直接建模 + CLI 切片** | 可直接量取已有 `.3mf` 里的真实 bbox，毫米级贴合，0 换色、~1 小时打完 |
| **已有 `.stl` / `.3mf`（含 Tripo / MakerWorld 下载）** | **直接修模 / 拆盘 / 合盘 + CLI 切片** | 自动补开放边、调整 P2S 参数、配树状支撑或合并为 `by object` 逐件单盘 |
| **高度写实/复杂有机 3D 雕塑**（写实人物、复杂二次元手办、精细毛发衣褶） | **建议先用 Tripo 等 AI 3D 工具生成，再回来做 P2S 切片适配** | 复杂有机曲面适合 AI 3D 生成，拿回 `.glb`/`.obj`/`.stl` 后再由本 Skill 修水密、切平底面、配支撑与分盘 |

---

## 三、本 Skill 内置资源与脚本（开箱即用）

> **关键坑点**：Bambu Studio CLI **不会递归解析 JSON 的 `inherits`/`include`**，必须使用已扁平化的 JSON 配置文件。本 Skill 已在 `resources/` 目录内置全部扁平化配置，**不要引用系统默认预设目录**。

- **扁平化配置目录**（相对于本 `SKILL.md` 所在目录）：
  - `resources/machine_p2s.json` — Bambu Lab P2S 0.4 mm 机型配置
  - `resources/filament_pla_base.json` — Bambu PLA Basic @BBL P2S 耗材模板
  - `resources/process_by_layer.json` — 0.20 mm 逐层多色（免支撑、35 mm 擦料塔）
  - `resources/process_by_object.json` — 0.20 mm 逐件打印（免支撑、无擦料塔）
- **内置脚本**：
  - `scripts/slice_p2s.py` — 一键调用 `/Applications/BambuStudio.app/Contents/MacOS/BambuStudio` 完成配色映射、自动排布、切片导出 `.3mf`、提取 `Metadata/plate_1.png` 并输出耗时/克重/换色统计。
  - `scripts/repair_stl.py` — 纯 Python 二进制 STL 水密修复工具（自动检测并封补开放边/缺失三角面片）。

### 快速调用示例

**1. 多色装配体（逐层多色，如 4 色 Q 版摆件）：**
```bash
python3 <SKILL_DIR>/scripts/slice_p2s.py \
  --mode by_layer \
  --assemble \
  --colors red,blue,white,yellow \
  --out ~/Downloads/哆啦A梦_红蓝白黄_P2S.3mf \
  red.stl blue.stl white.stl yellow.stl
```

**2. 单色展示架 / 功能件（极速免支撑）：**
```bash
python3 <SKILL_DIR>/scripts/slice_p2s.py \
  --mode single \
  --colors blue \
  --layer-height 0.28 \
  --infill 8% \
  --infill-pattern grid \
  --out ~/Downloads/展示阶梯_P2S.3mf \
  stand.stl
```

**3. 复杂手办（精细 0.16 mm + 细树状支撑 + 闪电填充 + 外裙边）：**
```bash
python3 <SKILL_DIR>/scripts/slice_p2s.py \
  --mode single \
  --colors white \
  --layer-height 0.16 \
  --support tree_slim \
  --infill 12% \
  --infill-pattern lightning \
  --brim outer_only \
  --out ~/Downloads/手办主体_P2S.3mf \
  figurine.stl
```

**4. 修复 STL 开放边（如 Bambu Studio 提示「发现 N 个开放边」）：**
```bash
python3 <SKILL_DIR>/scripts/repair_stl.py input.stl output_watertight.stl
```

---

## 四、程序化建模与多色设计最佳实践（纯 Python）

系统自带 `python3` 通常未安装 `numpy`/`trimesh`/`PIL`，写建模脚本时**只用标准库 `math` + `struct`** 输出二进制 STL：

1. **低换色分层浮雕结构（把 4 色摆件压进 1–1.5 小时）**：
   - 底部主体（`Z = 0.0 → 8.6 mm`）：100% 单色底壳（43 层 **0 次换色**），平背贴热床、**免支撑**；
   - 中层大块面（`Z = 8.6 → 10.2 mm`）：第二色（如脸/肚皮/手脚），仅需 1–7 层；
   - 顶层细节（`Z = 10.0 → 12.2 mm`）：五官/领结/铃铛/皇冠，仅在顶层 8–10 层换色；
   - 整盘换色控制在 **19–35 次**，预估耗时 **65–95 分钟**，总克重 **23–35 g**。
2. **避免悬空告警**：
   - 所有上层装饰件（如围巾、项圈、手套）的 XY 投影必须完全落在下层本体轮廓内，或向下延伸至下层实体顶面嵌入 `0.2 mm`，避免触发 `floating cantilever` 告警。
3. **无黑色时的配色技巧**：
   - 若 AMS 里只有 **红 / 蓝 / 白 / 黄**，优先选不需要黑色的角色（哆啦A梦、红围巾胖企鹅、蛋壳波克比、皇冠胖蓝鲸、抱星小宇航员），用**蓝色**替代黑色做眼珠/描边/底座压重心。

---

## 五、Bambu Studio CLI 避坑清单

1. **校验标准**：以输出目录 `result.json` 中 `return_code == 0` 为准；`stderr` 中常见的 `Invalid T command (T65535)` 是 P2S 官方结束 G-code 的无害告警，不要误判失败。
2. **`--export-3mf` 路径陷阱**：`--export-3mf` 参数**只能填文件名**（相对 `--outputdir`），传入绝对路径会导致路径拼接重复而导出失败。
3. **耗材颜色双字段**：修改耗材颜色 JSON 时，必须**同时修改 `default_filament_colour` 和 `filament_colour`**，只改前者会导致预览图全部显示原默认色。
4. **预览图获取**：**不要**把 `--export-png` 与 `--slice` 混用；切片完成后直接 `unzip -o <out.3mf> Metadata/plate_1.png` 解压并用图片查看工具目视检查。
5. **跨机型迁移**：若从大热床机型（如 Snapmaker U1）转换 `.3mf` 到 P2S，务必重设 `wipe_tower_x`/`wipe_tower_y`（如 `180, 180`）并加 `--arrange 1`。
6. **合盘逐件打印（`by object`）**：合并多盘小件时，把 `print_sequence` 设为 `"by object"`、`enable_prime_tower` 设为 `"0"`，并配合 `--arrange 1` 让 Bambu Studio 自动计算防碰撞间距和由矮到高的打印顺序。

---

## 六、交付标准（每次交付必须完成）

1. **切片校验**：确认 `result.json` 中 `return_code == 0`，检查 `warning_message`（如有可修复告警则先修再交）。
2. **视觉检查**：必须解压并实际查看 `Metadata/plate_1.png`，确认造型、配色、位置、比例无误后再交付。
3. **保存与汇报**：
   - 将成品复制到 `~/Downloads/<模型名>_P2S.3mf`（如需直接帮用户打开，可执行 `open -a BambuStudio ~/Downloads/<模型名>_P2S.3mf`）；
   - 向用户提供：文件点击链接、尺寸、**预估耗时**、**总克重（含本体克重）**、**换色次数**、以及 **AMS 槽位颜色映射表**。
