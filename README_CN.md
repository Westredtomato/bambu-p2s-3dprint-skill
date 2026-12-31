# bambu-p2s-3dprint-skill

[English](./README.md) | **中文**

**拓竹 Bambu Lab P2S（0.4mm 喷嘴）+ AMS 2 Pro** 3D 打印 Agent Skill（纯 Python 零第三方依赖）。整理自日常本地建模、修模与无头切片的实践经验。

安装后，在支持 `SKILL.md` 的 Agent 工具（Claude Code、Cursor、Antigravity、Codex CLI 等）中，直接用自然语言即可完成从建模到切片交付的本地闭环：

- **可爱桌面小摆件程序化建模 + 低换色切片**：通过分层浮雕结构把 4 色 AMS 打印控制在 15–35 次换色、免支撑、1–1.5 小时出成品。
- **精准尺寸功能件 / 展示阶梯定制**：可直接量取已有 `.3mf` 里的真实 bbox 尺寸，生成贴合的支架或收纳件。
- **STL 开放边本地一键修复**：纯 Python 封补开放边，无需上传第三方网页。
- **多盘 `.3mf` 合并逐件打印（By Object）与模型适配**：把多盘小件合到单盘逐件打印，或把 MakerWorld / Tripo 等下载的 `.stl`/`.3mf` 适配为 P2S 树状支撑切片。
- **无头 Bambu Studio CLI 切片 + 预览图自检**：静默切片、校验 `result.json`、提取 `Metadata/plate_1.png` 视觉确认，成品输出到 `~/Downloads/`。

---

## 前置条件

- 已安装 [Bambu Studio](https://bambulab.com/zh-cn/download/studio)（自动识别 macOS / Linux / Windows 默认路径，也可通过环境变量 `BAMBU_STUDIO_BIN` 指定）
- 系统自带 `python3`（纯标准库，**无需安装** `numpy` / `trimesh` / `PIL`）

---

## 一键安装

将 `bambu-p2s-3dprint/` 目录放入你的 Agent Skill 目录即可。

**Antigravity**（`~/.gemini/config/skills/`）：

```bash
git clone https://github.com/Westredtomato/bambu-p2s-3dprint-skill.git /tmp/bambu-p2s-3dprint-skill \
  && mkdir -p ~/.gemini/config/skills \
  && rm -rf ~/.gemini/config/skills/bambu-p2s-3dprint \
  && cp -R /tmp/bambu-p2s-3dprint-skill/bambu-p2s-3dprint ~/.gemini/config/skills/ \
  && rm -rf /tmp/bambu-p2s-3dprint-skill
```

**Claude Code**（`~/.claude/skills/`）：

```bash
git clone https://github.com/Westredtomato/bambu-p2s-3dprint-skill.git /tmp/bambu-p2s-3dprint-skill \
  && mkdir -p ~/.claude/skills \
  && rm -rf ~/.claude/skills/bambu-p2s-3dprint \
  && cp -R /tmp/bambu-p2s-3dprint-skill/bambu-p2s-3dprint ~/.claude/skills/ \
  && rm -rf /tmp/bambu-p2s-3dprint-skill
```

> 装完后**新开一个对话**即可生效。

---

## 使用示例

- *「当前 AMS 是红蓝白黄，帮我生成个可爱桌面小摆件并切好 P2S 的 3mf，1.5 小时内免支撑」*
- *「帮我把下载目录里的 `xxx.3mf` 剩余零件合成一盘逐件打印」*
- *「帮我修复 `xxx.stl` 的开放边，并配好 P2S 0.16mm 细树状支撑切片」*
- *「按我下载的这几个小手办尺寸，做一个 6 座立体展示阶梯，打印时间尽量短」*

---

## 目录结构

```text
bambu-p2s-3dprint/
├── SKILL.md                          # 工作流说明、建模策略、CLI 避坑经验与交付规范
├── resources/                        # 已扁平化的 P2S JSON 配置（解决 CLI 不解析 inherits）
│   ├── machine_p2s.json
│   ├── filament_pla_base.json
│   ├── process_by_layer.json
│   └── process_by_object.json
└── scripts/
    ├── slice_p2s.py                  # 一键 CLI 切片 + 颜色映射 + 预览图提取 + 耗时/克重统计
    └── repair_stl.py                 # 纯 Python 二进制 STL 水密修复（封补开放边）
```
