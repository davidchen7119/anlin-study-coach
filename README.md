# 孩子学习顾问 Skill

一套跨工具通用的「作业批改 + 长期学习档案」工作流。支持 Claude Code、OpenAI Codex CLI、Cursor、GitHub Copilot。

> 本仓库已做脱敏处理，不含任何真实作业照片、批改记录或可识别个人身份的信息。

## 目录结构

| 路径 | 作用 |
| --- | --- |
| `.study_core/anlin-study-coach/` | 规则主副本（SKILL.md、references、scripts） |
| `.agents/skills/anlin-study-coach/` | Codex CLI 项目级技能入口（与主副本一致） |
| `AGENTS.md` | Codex / 通用 AI 助手入口 |
| `CLAUDE.md` | Claude Code 入口 |
| `.github/copilot-instructions.md` | GitHub Copilot 入口 |
| `.cursor/rules/anlin-study-coach.mdc` | Cursor 入口 |

维护提示：修改规则时先改 `.study_core/anlin-study-coach/`，再同步到 `.agents/skills/anlin-study-coach/`。

## 安装

### Claude Code

把仓库整个目录复制到任意位置，用 Claude Code 打开该目录即可。`CLAUDE.md` 会自动引导读取技能。若要作为全局 skill 使用：

```bash
cp -r .study_core/anlin-study-coach ~/.claude/skills/anlin-study-coach
```

### OpenAI Codex CLI

方式 A —— 项目级（推荐，开箱即用）：把本仓库作为项目目录用 Codex 打开，`.agents/skills/anlin-study-coach/SKILL.md` 会被自动发现。

方式 B —— 全局：

```bash
cp -r .study_core/anlin-study-coach ~/.codex/skills/anlin-study-coach
```

Codex 的 `AGENTS.md` 入口也已就位，即使不按 skill 方式加载，Codex 也会按其中的指引阅读完整流程。

### Cursor

仓库内 `.cursor/rules/anlin-study-coach.mdc` 会自动生效（已设 `alwaysApply: true`）。

### GitHub Copilot

仓库内 `.github/copilot-instructions.md` 会自动作为仓库指令加载。

## 使用方法

把作业照片按「科目 / YYYYMMDD / 照片」存放，然后对 AI 说：

- “处理新增作业，给我需要关注的几件事。”（会先询问检查哪些科目或全部科目，批改完后强制输出 HTML 多维看板）
- “看看最近数学有哪些反复出现的问题，给出原题依据。”
- “针对英语最近的问题，帮我起草一份《组卷指导意见》（仅方案，不出具体题目）。”
- “总结这一阶段的学习情况，生成学习近况多维看板。”

详细的记录格式（含空白题统一判定为错题/不会做）、掌握度判断规则、多维看板规范、疑问错题核对与 L1–L4 难度对齐的组卷指导意见流程（支持升入初中后的全学科扩展），见 `SKILL.md` 与 `references/`。
