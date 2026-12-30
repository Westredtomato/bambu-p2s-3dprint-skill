# bambu-p2s-3dprint Skill

**拓竹 Bambu Lab P2S（0.4mm 喷嘴）+ AMS 2 Pro** 专属 Agent Skill（开箱即用、纯 Python 零第三方依赖）。

安装后，在 Antigravity / Claude Code 等支持 Agent Skill 的工具中，直接用自然语言即可完成：
- **可爱桌面小摆件程序化建模 + 多色低换色切片**（哆啦A梦、胖企鹅、波克比、胖蓝鲸、小宇航员等，1–1.5 小时免支撑）
- **精准尺寸功能件 / 展示阶梯定制**（可直接量取已有 `.3mf` 真实尺寸）
- **STL 开放边一键水密修复**（纯 Python，无需第三方网页）
- **多盘 `.3mf` 合并为单盘逐件打印（By Object）** 与 **Tripo / MakerWorld 模型 P2S 切片适配**
- **无头 Bambu Studio CLI 切片 + 自动提取预览图自检**，成品直接输出到 `~/Downloads/<模型名>_P2S.3mf`

---

## 前置条件

- macOS 电脑已安装 [Bambu Studio](https://bambulab.com/zh-cn/download/studio)（默认路径 `/Applications/BambuStudio.app`）
- 系统自带 `python3`（纯标准库，**无需安装** `numpy` / `trimesh` / `PIL`）

---

## 一键安装（无需 GitHub 登录 / SSH）

在终端直接复制执行：

```bash
git clone https://github.com/Westredtomato/bambu-p2s-3dprint-skill.git /tmp/bambu-p2s-3dprint-skill \
  && mkdir -p ~/.gemini/config/skills \
  && rm -rf ~/.gemini/config/skills/bambu-p2s-3dprint \
  && cp -R /tmp/bambu-p2s-3dprint-skill/bambu-p2s-3dprint ~/.gemini/config/skills/ \
  && rm -rf /tmp/bambu-p2s-3dprint-skill
```

> 装完后**新开一个对话**即可生效，无需粘贴任何前置提示词。

---

## 怎么用（直接这么说就行）

- *「当前 AMS 是红蓝白黄，帮我生成个可爱桌面小摆件并切好 P2S 的 3mf」*
- *「帮我把下载目录里的 `xxx.3mf` 剩余零件合成一盘逐件打印」*
- *「帮我修复 `xxx.stl` 的开放边，并配好 P2S 树状支撑切片」*
- *「按我下载的这几个小手办尺寸，做一个 6 座立体展示阶梯，打印时间尽量短」*

---

## 目录结构

```text
bambu-p2s-3dprint/
├── SKILL.md                          # Skill 核心说明、建模策略、CLI 避坑与交付规范
├── resources/                        # 已扁平化的 P2S JSON 配置（解决 CLI 不解析 inherits）
│   ├── machine_p2s.json
│   ├── filament_pla_base.json
│   ├── process_by_layer.json
│   └── process_by_object.json
└── scripts/
    ├── slice_p2s.py                  # 一键 CLI 切片 + 颜色映射 + 预览图提取 + 耗时/克重统计
    └── repair_stl.py                 # 纯 Python 二进制 STL 水密修复（封补开放边）
```
