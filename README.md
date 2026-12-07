# 孩子学习顾问 Skill（anlin-study-coach）

一套跨工具通用的「作业照片独立批改 + 长期学习档案 + 强制 HTML 多维学习看板 + L1–L4 难度对齐《组卷指导意见》（仅方案、严禁出题）」工作流。支持 **Antigravity、Claude Code、OpenAI Codex CLI、Cursor、GitHub Copilot、QoderWork**，并原生支持从小学高段平滑扩展至初中全学科。

> 本仓库已做脱敏处理，不含任何真实作业照片、批改记录或可识别个人身份的信息。

## 核心规则一览

- **检查前先确认科目（动态支持初中多学科）**：开始批改前先扫描归档目录中存在的科目文件夹（如数学、英语，升入初中新增语文、科学/理化生、历史与社会/道法/地理后自动识别），询问家长检查哪一科还是全部科目。
- **独立复核 + 空白题统一判错/不会做**：不盲信照片上老师的批注，学生初答、老师批注、后续订正三字段独立记录；答题区真正空白的题目（老师明确划掉/免做除外）统一判定为错题和不会做的题（`verdict: "incorrect"`、`answer_status: "not_answered"`、`error_types: ["未作答/不会做"]`），计入错题统计、趋势、看板与组卷候选池。
- **每次检查完作业后强制输出 HTML 多维看板**：批改入库后自动执行近期优先趋势判断（趋向掌握 / 新近反复 / 仍在波动 / 证据不足）与证据绑定根因归纳，强制输出 `.study/reports/dashboard-<YYYYMMDD>.html` 可视化多维看板（含总体态势、指标卡、知识点近况点阵、长期滚动正确率曲线与错因热力矩阵）。
- **错题清单只列疑问项**：组卷前不再全量罗列无争议错题（仅一句话汇总自动锁定池），只列出字迹涂改存疑、根因不唯一或纳入边界有争议的条目供家长确认。
- **多维组卷方向 + 四层难度对齐（每次强制呈现 L1–L4 难度表）**：
  - 提供 6 大跨学科组卷方向（基础巩固与错因清零、同知识点变式与题型拓展、跨知识点综合与混合实战、易混辨析与防陷阱专练、限时节奏与考场实战模拟、思维拔高与能力拓展 + `AI智能推荐`），支持单选或组合配比；
  - 每次组卷对话及最终文件中**强制完整呈现针对当前学段与学科族的 L1–L4 难度对照表**（家长校内考卷锚点 + 下游模型硬指标），配套 4 套体感难度套餐（含预期正确率）、原错题相对坐标与**单因子升维铁律**、按趋势封顶、反伪难度禁区、下游命题自检清单，以及 `.study/profile.json` 跨轮分学科体感校准。
- **强制红线：严禁出题，严格止步于《组卷指导意见》**：本 Skill 绝不编写任何具体题干、算式、选项、答案或示例题，最终只交付可直接移交老师或外部出题工具执行的结构化《组卷指导意见》。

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

## 作业归档产物一览（保存在作业目录 `.study/` 下）

| 产物 | 路径 |
| --- | --- |
| 单次作业独立复核记录（JSON） | `.study/records/` |
| 文字版学习档案摘要 | `.study/reports/learning-report.md` |
| 每次批改后强制生成的 HTML 多维看板 | `.study/reports/dashboard-<YYYYMMDD>.html` |
| 组卷指导意见（仅方案，不含具体题目） | `.study/practice/brief-<YYYYMMDD>-<subject>.md` |
| 学段/科目与分学科个人难度校准档案 | `.study/profile.json` |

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

把作业照片按「`科目 / YYYYMMDD / 照片`」存放，然后直接对 AI 说（或在支持斜杠命令的工具中输入 `/anlin-study-coach`）：

- “处理新增作业，给我需要关注的几件事。”（会先询问检查哪些科目或全部科目，批改完后强制输出 HTML 多维看板）
- “看看最近数学有哪些反复出现的问题，给出原题依据。”
- “针对英语最近的问题，帮我起草一份《组卷指导意见》。”（仅核对疑问错题，展示 L1–L4 难度表与组卷方向供选择，严格止步于指导意见、不出具体题目）
- “总结这一阶段的学习情况，生成学习近况多维看板。”

## 本地验证测试

```bash
python3 .study_core/anlin-study-coach/scripts/tests_archive.py
```

详细的记录格式、掌握度判断规则、多维看板规范与组卷指导意见模板，见 `.study_core/anlin-study-coach/SKILL.md` 与 `references/`。
