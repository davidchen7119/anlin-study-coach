# 孩子学习顾问 Skill（anlin-study-coach）

一套跨工具通用的「作业照片增量批改与永久留存 + 长期学习档案 + 一键输出到可见目录 `学习报告与组卷/`（HTML 多维看板 + 文字学习报告 + L1–L4 难度对齐《组卷指导意见》，仅方案、严禁出题）」工作流。支持 **Antigravity、Claude Code、OpenAI Codex CLI、Cursor、GitHub Copilot、QoderWork**，原生面向小学高段至初中多年海量图片归档与跨设备迁移设计。

> 本仓库已做脱敏处理，不含任何真实作业照片、批改记录或可识别个人身份的信息。

## 核心规则一览

- **一次读取、永久留存、绝不重复读旧图（多年海量图片 & 跨机可迁移）**：
  - 照片目录兼容 `科目/YYYYMMDD/图片` 与多年归档 `科目/YYYY/YYYYMMDD/图片`；
  - `archive.py scan` 采用 **Stat 快速缓存 + SHA-256 双层指纹**，未变动的老照片毫秒级跳过，仅对新增或变更图片计算哈希；读过入库的照片锁定为 `reviewed`（模糊旧图可通过 `close-followup` 关闭），大模型**永不重复识图**；
  - 识别内容永久按年份保存在纯文本 `.study/records/<YYYY>/<batch-id>.json`（全程相对路径，整目录拷贝即可跨电脑/硬盘/NAS 无缝迁移），SQLite 缓存随时可 `rebuild`；
  - 历史分析通过本机 `archive.py summary --json` 秒级聚合紧凑 JSON，几年积累上千道题也不撑爆上下文；
  - 多年后可将早期年份原图移至冷备份盘并在 `.study/profile.json` 标记 `cold_archived_years`，历史记录完整保留且不报失联告警。
- **检查前先确认科目（动态支持初中多学科）**：只读扫描待查队列，动态列出有新增照片的科目（如数学、英语，升入初中新增语文、科学/理化生、史地政后自动识别），询问家长检查哪一科还是全部科目。
- **独立复核 + 逐题 L1–L4 难度标注 + 空白题统一判错/不会做**：不盲信原图老师批注，初答、批注、订正三字段分离，同时逐题标注 `difficulty_level`（`L1–L4`）；答题区真正空白的题目（老师明确免做除外）统一判定为错题和不会做的题（`verdict: "incorrect"`、`answer_status: "not_answered"`、`error_types: ["未作答/不会做"]`）。
- **「竖向四阶梯 L1→L4（0.0–4.0 阶）× 错因严重度分级 × 时间倒序」动态掌握评估（按日期统一统计，不分考卷与平时作业）**：完全基于按日上传的真实照片动态判定（严格忽略 `学习报告与组卷/` 与 `.study/practice/`，不做外部练习卷回流），由 `archive.py`（`compute_four_tier_ladder` + `classify_error_severity`）统一算分：
  - **L1–L4 逐级点亮，未测高阶自然留白**：1.0=L1 稳 / 2.0=L2 稳 / 3.0=L3 毕业考过关 / 4.0=L4 拔尖，高阶作答向下验证低阶，未测高阶显式展示 `未测` 不乱猜；
  - **错误严重程度 5 级分级计分（仅用于掌握度阶梯估值）**：做对 `1.00` / 轻度笔误 `0.75` / 审题规范 `0.50` / 概念语法错 `0.15` / 空白不会 `0.00`；既不把笔误冤枉成不会，又在错题清单、原图弹窗与组卷池中严格保持凡错必录、空白必算错；
  - **题量积累 + 14 天时间倒序衰减 + 已稳旧错淡化（`×0.25`）**：0 错小样本呈天蓝色「0 错积累中」（不硬切样本不足区），近期翻盘掌握的知识点自然回升，错因占比同步按时间加权聚焦当下短板。
- **三件套输出前先询问 + 一次性输出到可见目录 `学习报告与组卷/`（锁定「目标分 ↔ 同轴标尺 ↔ 竖向四阶梯」全闭环版式）**：
  - 新图批改留存入库（`ingest --no-report`）后，先给简明批改小结，再询问家长是否**一次性输出三件套（HTML 多维看板 + 文字学习报告 +《组卷指导意见》）**、仅输出看板+报告、还是本次仅留存；
  - HTML 看板零外部 CDN 依赖、纯静态离线秒开，严格锁定 `references/learning-dashboard-template.md` 固定版式：小学六年级默认锚定**小升初 300 分制（`分班考拔尖档 288` / `毕业考优秀档 276` 一键切换）**，采用**通用 4 顶卡（不写死语数英分科以适配未来增科）** + **单科 60–100 分 & 总分 180–300 分合并同轴对齐标尺（四档线同时可见 + 孩子当前橙点 + 红虚线分差）** + **精简 5 列可点切科各科进度表** + **非对称宽栏（`1.65fr 1fr`）板块掌握度**（左列极简三行含卷面分值与 5 枚可点卡片 / 中列 `L1→L4` 竖向宽进度条与动态目标黑竖线 / 右列阶段徽章、卷面约扣分、阶梯对照与下一步 + 表尾合计行与上方精确闭环）；点击任意卡片或进度条弹窗直查错题严重度、时间权重与页内原图预览；右侧 4 圈纯内联 SVG 素养雷达与 0.0–4.0 阶梯同轴对齐；升入初中后按 `.study/profile.json` 平滑升级为中考 650 分制；
  - 确认后所有面向家长的文件统一输出到作业根目录的非隐藏文件夹 **`学习报告与组卷/`**（Mac 访达 / Windows 资源管理器直接可见可双击），同时在 `.study/` 保留归档镜像。
- **疑问错题核对 + 交互点选式多维组卷指导意见 + L1–L4 难度表（严禁出题）**：
  - 选了输出《组卷指导意见》后，严格完成必问环节：错题清单**只列疑问项**，**强制完整呈现针对当前学段与学科族的 L1–L4 难度对照表**，并通过交互式单选/多选卡片支持一键 AI 规划、统一配比与双卷差异化精细定制（6 大组卷方向、4 套体感难度套餐、单因子升维与反伪难度禁区）；
  - **强制红线：严禁出题**，最终交付物严格止步于零题目正文的《组卷指导意见》。

## 目录结构

| 路径 | 作用 |
| --- | --- |
| `.study_core/anlin-study-coach/` | 规则主副本（`SKILL.md`、`README.md`、`agents/`、`references/`、`scripts/`） |
| `.agents/skills/anlin-study-coach/` | 跨工具标准技能入口（与主副本完全一致） |
| `AGENTS.md` | Codex / 通用 AI 助手入口 |
| `CLAUDE.md` | Claude Code 入口 |
| `.github/copilot-instructions.md` | GitHub Copilot 入口 |
| `.cursor/rules/anlin-study-coach.mdc` | Cursor 入口 |
| `使用说明-给家长看.md` | 家长迁移与上手指南 |
| `学习档案使用说明.md` | 日常使用话术与档案结构说明 |

> 维护提示：修改规则时先改 `.study_core/anlin-study-coach/`，再同步到 `.agents/skills/anlin-study-coach/`，并运行 `python3 .study_core/anlin-study-coach/scripts/tests_archive.py` 校验通过。

## 作业归档产物一览

**1. 家长直接查看的可见文件夹（非隐藏，位于作业根目录）：**
| 产物 | 路径 |
| --- | --- |
| HTML 多维学习看板 | `学习报告与组卷/dashboard-<YYYYMMDD>.html` |
| 文字版学习档案报告 | `学习报告与组卷/learning-report.md` |
| 《组卷指导意见》（仅方案，含 L1–L4 难度表，零具体题目） | `学习报告与组卷/brief-<YYYYMMDD>-<subject>.md` |

**2. 长期留存与可迁移底座（位于作业根目录 `.study/` 下）：**
| 产物 | 路径 |
| --- | --- |
| 按年分桶的不可变批改记录（JSON） | `.study/records/<YYYY>/<batch-id>.json` |
| 图片指纹与增量状态缓存（防重复读图） | `.study/manifest.json` |
| 本地 SQLite 查询缓存（可随时 `rebuild` 重建） | `.study/learning.db` |
| 学段、科目、难度校准与冷归档年份配置 | `.study/profile.json` |
| 已关闭模糊旧图核对日志 | `.study/followup_resolutions.json` |
| 内部归档镜像（看板/报告与组卷方案） | `.study/reports/` 与 `.study/practice/` |

## 安装

### Antigravity / QoderWork / 通用全局 Skills
```bash
cp -r .agents/skills/anlin-study-coach ~/.gemini/config/skills/anlin-study-coach
```

### Claude Code
把仓库整个目录复制到任意位置，用 Claude Code 打开即可（`CLAUDE.md` 会自动引导读取技能）。全局安装：
```bash
cp -r .study_core/anlin-study-coach ~/.claude/skills/anlin-study-coach
```

### OpenAI Codex CLI
方式 A —— 项目级（开箱即用）：把本仓库作为项目目录用 Codex 打开，`.agents/skills/anlin-study-coach/SKILL.md` 会被自动发现。

方式 B —— 全局：
```bash
cp -r .study_core/anlin-study-coach ~/.codex/skills/anlin-study-coach
```

### Cursor & GitHub Copilot
- **Cursor**：仓库内 `.cursor/rules/anlin-study-coach.mdc` 自动生效（`alwaysApply: true`）。
- **GitHub Copilot**：仓库内 `.github/copilot-instructions.md` 自动作为仓库指令加载。

## 使用方法

把作业照片按「`科目 / YYYYMMDD / 照片`」或多年结构「`科目 / YYYY / YYYYMMDD / 照片`」存放，然后对 AI 说（或在支持斜杠命令的工具中输入 `/anlin-study-coach`）：

- “处理新增作业。”（增量扫描绝不重读旧图 → 先问检查哪科 → 批改留存入库 → 询问是否一次性输出三件套到 `学习报告与组卷/`）
- “看看最近数学有哪些反复出现的问题，给出原题依据。”
- “针对英语最近的问题，帮我起草一份《组卷指导意见》。”（仅核对疑问错题，强制展示 L1–L4 难度表与组卷方向，严禁出具体题目）
- “总结这一阶段的学习情况，生成学习近况多维看板。”

## 本地验证测试

```bash
python3 .study_core/anlin-study-coach/scripts/tests_archive.py
```

详细的记录格式、增量聚合命令、冷热分离迁移规范、多维看板规范与组卷指导意见模板，见 `.study_core/anlin-study-coach/SKILL.md` 与 `references/`。
