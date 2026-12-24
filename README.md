# special-info-hunter

特殊信息猎手 Skill：为视频 / 口播 / 视频流内容收集「特殊信息」——反差数字与反常识事实、人物轶事与创业故事、名场面与争议冲突、金句 / 比喻 / 历史对照——并封装成「信息卡 + 可直接念的钩子文案」，让视频内容生动。不限题材（公司 / 财经 / 人物 / 科技 / 历史 / 热点通用），可与 [company-market-research](https://github.com/Zy-lllll/company-market-research) 产出的调研目录直接衔接。

## 它解决什么

写短视频 / 口播稿时，素材不缺，缺的是"没想到、记得住、想转发"的料。这个 skill 把「找特殊的料 → 核实 → 变成能念的钩子」固化为 5 步：

1. **定题材与口味**：题材一句话 + 输出目录 + 视频定位（默认竖屏短视频 60–120 秒、快节奏口语化）
2. **搭骨架**：有调研材料先读 `company_materials.md` / `summary.md`，抄下 6–10 条硬事实；没有就 2–3 条 WebSearch 确认基础事实
3. **四路收集**：A 反差数字（脚本挖 + 手算衍生）、B 人物轶事、C 名场面、D 金句对照
4. **核实与贴标签**：每张卡标可信度（官方 / 媒体 / 估算 / 传闻 / 引语 / 自拟）、口径（前复权、截止日、算法）
5. **封装交付**：`special_info.md` 信息卡流 + `special_info.json` 结构化版 + `hooks.md` 可直接念的钩子文案（开场自带反差 + 60 秒分镜）

## 四类特殊信息

| 代码 | 类型 | 合格标准 | 例（中际旭创 300308） |
|---|---|---|---|
| A | 反差数字 / 反常识事实 | 数字可算 / 可溯源 + 口径截止日 + 写明"反"在哪 | 9 个月营收 695 亿、净利 222 亿，股价却从 1414.70 跌到 375.83（-73.4%），PE 从约 102 倍到 16 倍 |
| B | 人物轶事 / 创业故事 | 时间 + 地点 / 人物 + 细节数字，不写空话 | 1987 年王伟修 23 万元在龙口起家，做的是"造洗衣机的机器" |
| C | 名场面 / 争议冲突 | 时间线：发生了什么 → 怎么回应 → 结果 + 当时股价 / 背景 | 2026-12-23 跌 6.38% 后 127 家机构电话会辟谣"砍单" |
| D | 金句 / 比喻 / 历史对照 | 引语必须原文 + 出处；自拟标「自拟」；对照写清"像在哪、不像在哪" | "Innovation Lights Our Future"；光互连占 AI 资本开支 5%→10%+ |

## 目录结构

```
special-info-hunter/
├── SKILL.md                        # 触发词 / 四类定义 / 工作流 / 常见坑
├── scripts/
│   └── mine_stats.py               # 从 daily_qfq.csv 自动挖「反差数字」候选（纯标准库）
└── references/
    ├── query-playbook.md           # 四类特殊信息的检索模板、来源优先级、引语三档
    └── output-template.md          # special_info.md / .json / hooks.md 模板 + 自检清单
```

## 安装

把 `special-info-hunter/` 目录复制到 `~/.qoder-cn/skills/`（Qoder）或 `~/.workbuddy/skills/`（WorkBuddy）下即可，会按 `SKILL.md` 的 description 自动触发；也可用 `/special-info-hunter` 直接调用。

## 用法

一句话触发示例：

- 「给中际旭创找点特殊信息，我要做短视频」→ 读已有调研 + 脚本挖数字 + 检索 + 产出信息卡与钩子
- 「这份调研材料内容不够生动，缺钩子」→ 基于 `company_materials.md` 提炼四类卡 + `hooks.md`
- 「给我几个开场钩子」→ 3 条可直接念的候选钩子（注明用哪张卡）
- 「帮我做视频素材，题材是 ___」（非公司题材通用）

单独跑脚本（从 company-market-research 产出的 `daily_qfq.csv` 挖反差数字候选）：

```bash
PY="D:/pycharm666/.venv/Scripts/python.exe"   # 或任何 python 3.8+（脚本只用标准库）
SK="$HOME/.qoder-cn/skills/special-info-hunter/scripts/mine_stats.py"

# A 股 lot=100；美股用 --lot 1；--json 另存结构化结果
$PY "$SK" --dir ./research_data/300308 --lot 100 \
    --json ./research_data/300308/video_special/mine_stats.json
```

脚本输出覆盖：上市以来倍数、历史高低、最低→之后最高、收盘 / 盘中最大回撤、52 周区间、年内与年度收益、单日最大涨跌、单日最大成交额、市值峰值→蒸发、最贵一手、首次站上整数关口。

## 输出（`<调研目录>/video_special/` 或 `./video_special/<slug>/`）

| 文件 | 内容 |
|---|---|
| `special_info.md` | 信息卡流：最"炸"的 5 张表 + A/B/C/D 分组卡片（钩子句 / 事实数字 / 为什么特殊 / 画面建议 / 建议位置 / 可信度 / 来源 / 数据截至）+ 缺口与提醒 |
| `special_info.json` | 同一套卡片的结构化版：`topic`、`generated_at`、`video_profile`、`cards[]`（id / type / title / hook / facts / why_special / visual / placement / credibility / sources / as_of） |
| `hooks.md` | 可直接念：开场钩子 3 选 1（≤40 字，每条自带反差）+ 转折句 2–3、高潮反差句 1–2、结尾金句 1–2、60 秒分镜（开场 0–8s 反差三拍） |
| `mine_stats.json` | 可选：`mine_stats.py --json` 导出的反差数字候选 |

## 核实原则（写卡前必守）

- **开场必须有反差感**：先扬后抑 / 先抑后扬 / 数字对撞 / 同日反差；前 8 秒完成“扬 → 抑 → 反差锤”三拍，禁止先铺背景、先报公司名
- **有出处才叫特殊信息**：每张卡带来源 URL；数字卡写清口径（前复权 / 截止日 / 算法）；查不到就删卡，不凑数
- **宁缺毋滥**：每类 3–6 张、共 12–20 张；某类凑不出就写「缺口」
- **引语三档**：原文引语（引号 + 出处 + 时间）> 转述（不加引号）> 自拟比喻（标「自拟」并写"像在哪、不像在哪"）
- **传闻不洗白**：可当名场面素材，但必须写「未经证实」+ 公司是否已澄清 / 否认
- **数字口径**：涨跌一律前复权；"是原来的 N 倍"和"涨幅 +X%"分开写；A+H 公司两口径并列
- **不用标题党极限词**："史上最 / 震惊 / 绝对"之类无证据词不用，用数字代替

## 相关

- [company-market-research](https://github.com/Zy-lllll/company-market-research)：公司与市场信息获取 skill，产出的调研目录是 special-info-hunter 的现成骨架
