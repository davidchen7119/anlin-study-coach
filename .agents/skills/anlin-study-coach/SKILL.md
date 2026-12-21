---
name: anlin-study-coach
description: 作业照片增量独立批改与永久留存、防重复读图、本地聚合长期学习档案，并在确认后一次性向可见目录「学习报告与组卷/」输出 HTML 多维看板、文字学习报告与《组卷指导意见》（仅方案、严禁出题，支持小学六年级平滑扩展至初中全学科）。检查前先确认科目，空白题统一判定为错题与不会做，组卷前只列疑问错题并强制展示 L1–L4 难度对照表。Use when processing homework photos, reviewing mistakes, tracking mastery trends, generating learning dashboards, or drafting practice composition briefs.
description_zh: 作业照片增量批改与长期留存（绝不重复读旧图）、一键输出到可见文件夹「学习报告与组卷/」（多维看板 + 文字报告 + L1–L4 组卷指导意见，严禁出题），原生支持升初中全学科与多年归档迁移。
metadata:
  short-description: 增量批改留存、可见目录三件套输出与 L1–L4 组卷指导（不出题）
---

# 安琳学习顾问

## Inputs

- `homework_root`（path，默认 `E:\安琳作业照片`）：作业照片归档的根目录，兼容 `科目/日期(YYYYMMDD)/图片` 与多年归档结构 `科目/年份(YYYY)/日期(YYYYMMDD)/图片`。不同设备上路径可能不同，必要时先向家长确认；升入初中新增科目文件夹后自动识别。根目录下的 `学习报告与组卷/` 为保留的非隐藏输出目录，不会被当作科目扫描。

## Overview

This skill turns a parent-maintained homework-photo archive (`subject → [YYYY →] date → image`) for Anlin (currently Grade 6, Hangzhou Changshouqiao Primary School — Mathematics and English — and architected to scale cleanly over many years into middle school with additional subjects such as Chinese, Science/Physics/Chemistry/Biology, History & Society, Morality & Law, Geography, etc.) into a durable, portable, evidence-based learning archive.

- **Zero Re-Reading & Long-Term Portability**: Every image is fingerprinted with a stat fast-path + SHA-256 (`scripts/archive.py scan`), and once graded its complete text evidence is permanently retained as year-bucketed, root-relative immutable JSON under `.study/records/<YYYY>/` plus an indexed SQLite projection (`.study/learning.db`). Already-`reviewed` photos are NEVER re-read by the vision model; multi-year reviews use `scripts/archive.py summary --json` to pull compact local aggregations instead of stuffing hundreds of raw historical JSONs into context; older photo years can be moved to cold storage (`cold_archived_years` in `.study/profile.json`) without losing history or triggering false missing-file warnings.
- **Subject Confirmation, Difficulty Tagging & Blank-as-Incorrect Grading**: Before reading/grading any photos, dynamically list pending subjects and confirm which subject(s) or all subjects to check. Independently grade each question, tag its `difficulty_level` (`L1`/`L2`/`L3`/`L4` per the subject-family rubric), and treat any genuinely blank answer area (not teacher-exempted) as an incorrect / unable-to-solve mistake (`verdict: "incorrect"`, `answer_status: "not_answered"`, error type `"未作答/不会做"`).
- **Recency-First × Difficulty-Tier (`L1–L4`) Dynamic Mastery (Unified Daily Upload — No Homework/Exam Split)**: Parents upload daily homework and exam papers together by date without separating them; therefore mastery MUST NEVER be computed as a flat historical average or by separating homework vs. exam folders. Solely from archived photos (`学习报告与组卷/` and `.study/practice/` strictly ignored), `scripts/archive.py` evaluates every knowledge point, block, radar axis, and error cause via two explicit factors: **(1) Difficulty stratification (`L1` 25% / `L2` 45% / `L3` 20% / `L4` 10%) + unverified-higher-tier ceiling caps (`L1`-only ≤ 75%, up to `L2` ≤ 88%, up to `L3` ≤ 95%, `L4` ≤ 100%)** so easy `L1` drills never inflate mastery and `L4` bonus misses never collapse a solid `L1–L3` foundation; and **(2) Exponential recency decay (10-day half-life) + superseded-error dampening (`×0.25`)** so recent passes at `L2+` dynamically flip earlier weaknesses to mastered (`趋向掌握`) and older errors naturally fade.
- **Ask-Before-Bundle One-Shot Output to Visible Folder `学习报告与组卷/`**: After new photos are graded and permanently retained (`ingest --no-report`), give a concise grading summary and **ask the parent** whether to output the full 3-file bundle (**HTML multi-dimensional dashboard + Markdown learning report + zero-question《组卷指导意见》**), only dashboard + report, or archive-only. When the bundle includes《组卷指导意见》, still run all mandatory pre-brief alignment checks (doubtful items only + **mandatory visible L1–L4 difficulty table** + **interactive single/multi-select choice cards** whenever the host environment provides a question/picker UI tool, covering one-click AI presets, unified config, or per-sheet differentiated A/B customization so the parent never has to type long replies), then output all selected deliverables **together in one go** directly into the non-hidden visible directory `{{homework_root}}/学习报告与组卷/` (with archival copies kept under `.study/`). **Hard boundary: this skill NEVER generates actual practice questions — it stops strictly at the composition brief.** Never invent answers, mastery percentages, placeholder chart data, or an unprovided test bank.

## 简介（给使用者看的说明）

"安琳学习顾问"（anlin-study-coach）是一个面向家长的多年期学习档案助手，服务对象是安琳（当前为杭州长寿桥小学六年级，主修数学、英语；架构原生支持**升入初中后的全学科、多年期海量照片留存与跨设备无缝迁移**）。

核心能力包括：
- **一次读取、永久留存、绝不重复读旧图**：每张照片经 stat 快速缓存 + SHA-256 内容去重，读过入库后其完整识别与解析内容永久按年份保存在 `.study/records/<YYYY>/` 纯文本 JSON 中；以后文件夹持续新增照片、跨电脑拷贝或将旧年份原图冷备份移走（在 `.study/profile.json` 标记 `cold_archived_years`），均**不会重复识图**，且历史数据通过本地 `archive.py summary` 秒级聚合，不会随着年份增加撑爆大模型上下文。
- **先确认检查科目（自动适配多学科）**：每次开始检查作业前，若家长尚未明确说明范围，会自动识别归档目录中有新增照片的科目（当前如数学、英语，升入初中自动支持语文、科学/理化生、史地政等），主动询问本次检查哪一科还是**全部科目检查**。
- **独立复核 + 逐题标注 L1–L4 难度 + 空白题判错/不会做**：不轻信照片上老师的批改痕迹，学生初始答案、老师批改、后续订正三字段分开记录，同时为每道新批改题目评定 `difficulty_level`（`L1–L4`）；所有答题区真正空白的题目（老师明确划掉/免做除外），统一判定为错题和不会做的题（`verdict: "incorrect"`、`answer_status: "not_answered"`、错因标注 `"未作答/不会做"`）。
- **时间倒序 × 难度梯级（L1–L4）动态评估（按日期统一统计，不区分考卷与平时作业）**：家长按日期每日上传作业和考卷，不人为拆分卷别，而是由 `archive.py` 与看板通过两大核心维度统一动态衡量掌握度：① **题目难易度分层**（`L1` 25% / `L2` 45% / `L3` 20% / `L4` 10%，并对未验证高阶难度设上限封顶：仅 L1 ≤ 75%、至 L2 ≤ 88%、至 L3 ≤ 95%、L4 ≤ 100%），绝不让简单送分题拉出虚高掌握度，也不让个别压轴拔高题误伤基础判断；② **时间倒序动态衰减**（10 天半衰期 + 已翻盘掌握知识点的历史旧错自动淡化 `×0.25`），半个月前弱但近期已稳的知识点动态回升并移出日常补漏，错因占比也同步按时间加权聚焦当下真正短板。
- **三件套输出前先询问 + 一次性输出到可见目录 `学习报告与组卷/`（看板采用「小升初目标地图 · 升初中平滑升级中考」模板）**：新作业批改入库后，先给出简明批改结果并询问家长是否需要**一次性输出三件套（目标锚定版 HTML 多维看板 + 文字学习报告 +《组卷指导意见》）**、仅输出看板与报告、还是本次仅留存。其中 HTML 看板严格以 `references/learning-dashboard-template.md` 为模板，纯静态零外链离线秒开：小学六年级默认锚定**小升初（毕业考与初一分班考 · 语数英 300 分制：`分班考拔尖档 288` / `毕业考优秀档 276` 可一键切换）**，板块掌握度、纯内联 SVG 素养雷达、100 分单卷错因容错预算、个性化建议与推荐练习方向（严禁出题）全面对齐小学六年级要求，并附可折叠的最新试卷错题速查与细粒度知识点点阵；升入初中后按 `.study/profile.json` 自动切换为杭州中考 650 分制六科锚定。家长确认后，所有面向家长的文件统一输出到作业根目录下的非隐藏文件夹 **`学习报告与组卷/`**（Mac 访达 / Windows 资源管理器直接可见可双击），同时在 `.study/` 保留归档副本。
- **疑问错题核对 + 交互点选式多维组卷指导意见（强制展示 L1–L4 难度表，严禁出题）**：一旦选择输出《组卷指导意见》，仍严格执行组卷前必问环节——错题清单**只列有疑问/待确认项**，**先展示针对当前学段与学科族的 L1–L4 难度对照表**，再优先通过**单选/多选交互选择卡片**（支持一键 AI 省心推荐、统一配比，以及**多卷/双卷差异化精细定制**如 A/B 卷分别勾选不同方向、难度、题量与同日/隔天节奏）让家长直接点选确认、告别繁琐打字；**本技能严格止步于输出《组卷指导意见》，绝不亲自编写任何具体练习题**。

## 使用方法 / How to Use

**触发方式**：家长在对话里提到要处理作业照片、查看学习近况、核对错题，或要规划练习/出《组卷指导意见》时自动激活。常见说法示例：
- "帮我看一下安琳最近新放进去的作业照片"（触发 Step 1→2→输出前询问：增量扫描只查新图 → 询问检查哪科 → 批改留存入库 → 询问是否一次性输出三件套到 `学习报告与组卷/`）
- "安琳最近的学习情况怎么样" / "给我一份学习近况看板"（独立触发 Step 3→3.5：调用 `archive.py summary` → 输出 HTML 看板与文字报告到 `学习报告与组卷/`）
- "把最近的错题整理一下" / "给一份组卷指导意见"（独立触发 Step 4：仅列疑问错题 → 强制展示 L1–L4 难度表与方向选择 → 输出《组卷指导意见》到 `学习报告与组卷/`，**严禁出具体题目**）

**典型工作流程**：
1. 把新作业照片按 `科目/YYYYMMDD/图片`（或多年归档 `科目/YYYY/YYYYMMDD/图片`）放入归档目录 `{{homework_root}}`。
2. 请求检查新作业 → 技能执行极速增量扫描（绝不重复读旧图）→ 询问本次检查**哪些科目还是全部检查**（若未提前指定）→ 仅对新增照片独立批改（空白题判定为错题/不会做）并永久留存入 `.study/records/<YYYY>/`。
3. 给出简明批改小结后，**询问家长是否需要一次性输出三件套**（多维看板 + 文字报告 +《组卷指导意见》）、仅出看板+报告，还是仅存档。
4. 若家长选择包含《组卷指导意见》的三件套 → 先完成组卷必问环节（疑问错题核对 + 强制展示 L1–L4 难度表 + 选方向/难度套餐/题量分卷）→ **一次性把全部 3 份文件输出到可见目录 `学习报告与组卷/`**（并同步归档副本到 `.study/`），流程严格止步于此，绝不出具体题目。

**产物位置一览**：

*A. 家长直接查看的可见文件夹（非隐藏，访达 / 资源管理器直达）：*
| 产物 | 路径 |
|---|---|
| 可视化多维学习看板（HTML） | `学习报告与组卷/dashboard-<YYYYMMDD>.html` |
| 文字版学习档案报告 | `学习报告与组卷/learning-report.md` |
| 组卷指导意见（仅方案，含 L1–L4 难度表，零具体题目） | `学习报告与组卷/brief-<YYYYMMDD>-<subject>.md` |

*B. 长期留存与可迁移底座（位于 `.study/`，纯文本相对路径，整目录复制即可换机迁移）：*
| 产物 | 路径 |
|---|---|
| 不可变逐题批改留存记录（按年分桶 JSON） | `.study/records/<YYYY>/<batch-id>.json` |
| 图片指纹与增量状态缓存（防重复读图） | `.study/manifest.json` |
| 本地查询缓存数据库（可随时 `rebuild` 重建） | `.study/learning.db` |
| 学段、在学科目、个人难度校准与冷归档年份配置 | `.study/profile.json` |
| 已关闭/跳过模糊旧图的核对日志 | `.study/followup_resolutions.json` |
| 内部镜像副本（报告/看板与组卷方案） | `.study/reports/` 与 `.study/practice/` |
| 待校验/待修复中转草稿 | `.study/incoming/` |

**适用边界**：这个技能只处理已归档的作业照片证据，不会编造没有照片依据的题目、答案或掌握度数字；任何"证据不足"的情况都会被显式标注出来，而不是被悄悄跳过或估算填补。

## Workflow

### Step 1: Fast incremental scan (zero re-read of old photos) and confirm subject scope
- **Mode**: `agentic`
- **Tool**: `scripts/archive.py scan` and `scripts/archive.py pending --json` (see `references/archive-workflow.md`)
- **Input**: `{{homework_root}}`, plus parent's subject scope choice
- **Incremental Retention Guarantee**:
  - `scripts/archive.py scan` uses a stat fast-path (`rel_path + size_bytes + mtime_ns`) to skip unchanged old photos in milliseconds and computes SHA-256 only for new or changed files. Photos whose SHA-256 already has state `reviewed` (or were explicitly closed via `close-followup`) are **never** returned by `pending` and **never** re-read by the vision model — even across years, thousands of images, or copies/moves to another computer.
  - Supports both `科目/YYYYMMDD/图片` and multi-year `科目/YYYY/YYYYMMDD/图片`; automatically ignores hidden files and the reserved visible output folder `学习报告与组卷/`.
  - Respects `cold_archived_years` in `.study/profile.json`: moved-out cold-archived years do not trigger false missing-file warnings while keeping all historical records intact.
- **Mandatory Subject Scope Confirmation (before reading/grading any photo, extensible to future middle-school subjects)**:
  - Whenever starting a homework-checking run, if the parent has **not** already explicitly specified the subject scope in the current request (e.g. "只检查数学" / "检查英语" / "检查科学" / "全部科目都查"), **STOP before Step 2 and ask the parent** which subject(s) to check.
  - Dynamically list the active/pending subjects discovered from `pending --json` (showing how many new / `needs_followup` photos wait in each subject — e.g. 数学、英语, or future middle-school folders such as 语文、科学、物理、化学、生物、历史与社会、道法、地理) and ask whether to check specific subject(s) or **全部科目检查** — **never read/grade photos until confirmed**.
  - Once confirmed, filter strictly to the chosen subject(s) (`--subject <科目名>` or all).
- **Output**: a list of ONLY `new` or unresolved `needs_followup` image paths within the confirmed subject scope
- **Validate**: every path matches `科目/YYYYMMDD/图片` or `科目/YYYY/YYYYMMDD/图片`; zero already-`reviewed` photos are passed to Step 2; zero photos outside the confirmed subject scope are passed to Step 2
- **On failure**: if `{{homework_root}}` does not exist or is not a directory, report the exact path checked and stop rather than guessing another location; if `pending` returns 0 images for the chosen scope, inform the parent that all existing photos are already retained (no re-reading needed) and ask if they want to view a dashboard/report or draft a composition brief from archived records.

### Step 2: Independently read, grade, and permanently retain ONLY new/pending photos → Output Confirmation Gate
- **Mode**: `agentic`
- **Tool**: image-reading/vision capability of the current model (the archive helper script never reads image content or grades work)
- **Input**: the pending image list from Step 1 (scoped to the parent-confirmed subject(s); **strictly new/pending photos only**)
- **Output**: one schema-v1 JSON analysis batch per subject/assignment (see `references/record-schema.md`), covering every question: student's initial answer, teacher's mark, and later correction kept as three distinct fields; the model's own independently solved answer and verdict (`correct`/`incorrect`/`uncertain`/`excluded`; legacy `not_answered` verdict is kept only for historical-record compatibility and must not be emitted for new blank questions); **`difficulty_level` (`"L1"`/`"L2"`/`"L3"`/`"L4"`, graded strictly against the current grade-stage & subject-family rubric in `references/practice-composition-brief.md`)**; knowledge points; evidence-backed error types; confidence; and a `review_required` flag
- **Validate**: a visible teacher tick is never treated as proof by itself — independently re-check the visible question and answer. **Blank-question rule (mandatory)**: any homework question whose answer area is genuinely blank — no handwriting, no marks, nothing attempted (and not explicitly crossed out or exempted as non-assigned by the teacher, which uses `verdict: "excluded"`) — **MUST be judged as a wrong question and unable to solve**: set `answer_status: "not_answered"`, `initial_answer: null`, `verdict: "incorrect"`, include `"未作答/不会做"` in `error_types`, explain in `reasoning` that the answer area is blank and treated as unable to solve, and set `review_required: false`. Do NOT give blank questions a neutral `verdict: "not_answered"` or `uncertain`, and do NOT exclude them from mistake counts, mastery trends, dashboards, or mistake lists. Reserve `uncertain` (with `review_required: true`) strictly for the different case where the student DID write something (or the image is cropped/blurred) so the answer is illegible, ambiguous, or only partially visible. One mistake is never generalized into a broad "careless" or "weak" label — use specific, evidenced descriptions instead.
- **Permanent Retention**: Save the JSON under `.study/incoming/`, validate it (`scripts/archive.py validate`), then ingest it with **`scripts/archive.py ingest <file> --no-report`** so the recognized content is permanently retained under `.study/records/<YYYY>/<batch-id>.json` and indexed in `.study/learning.db` without prematurely dumping reports before asking the parent. Original photos remain read-only and never modified.
- **On failure**: if validation against the schema fails, keep the JSON under `.study/incoming/` for repair and report the exact error — never claim a record was archived when it was not.
- **Mandatory Output Confirmation Gate (输出前先询问)**:
  - After successful retention, present a concise Chinese grading summary (how many new photos were processed per subject, correct / incorrect / blank-as-incorrect / doubtful counts, and where the permanent record was retained).
  - **Pause and ask the parent whether to output the deliverables now** (unless the parent already explicitly requested the bundle or skipped outputting in their prompt):
    1. **三件套全部一次性输出（推荐）**：HTML 多维学习看板 + 文字版学习报告 +《组卷指导意见》（不出具体题目），统一输出到可见文件夹 `学习报告与组卷/`
    2. **仅输出诊断双件套**：HTML 多维学习看板 + 文字版学习报告（输出到 `学习报告与组卷/`）
    3. **本次仅入库留存**：暂不输出报告、看板或组卷文件（数据已永久留存，下次随时可生成）
  - Branch strictly on the parent's reply:
    - **Choice 3**: stop cleanly.
    - **Choice 2**: execute **Step 3 → Step 3.5 + `archive.py report`** and deliver dashboard + report together into `学习报告与组卷/`.
    - **Choice 1 (One-Shot 3-File Bundle)**: first run `archive.py summary --subject ... --json`, then complete **Step 4.1 & Step 4.2** (ask the mandatory composition questions: doubtful items + visible L1–L4 difficulty table + direction/difficulty preset/count/split), and once confirmed, execute **Step 3 + Step 3.5 + `archive.py report` + Step 4.3 together in one shot** so all 3 files land cleanly in `学习报告与组卷/` at once!

### Step 3: Compact local aggregation, recency-first × difficulty-tier (`L1–L4`) dynamic mastery, and root-cause synthesis
- **Mode**: `agentic`
- **Tool**: **ALWAYS run `scripts/archive.py summary --subject <科目> --weeks 8 --json` first** (optionally `--since <YYYY-MM-DD>` for current grade/semester window) — do NOT brute-force load dozens/hundreds of historical raw JSON files from `.study/records/` into context! Only spot-read a specific `.study/records/<YYYY>/<batch-id>.json` when exact wording/reasoning of a specific question is needed.
- **Input**: the compact JSON output of `scripts/archive.py summary --json` for the relevant scope (plus `.study/profile.json` embedded inside it)
- **Output**: a **recency-first × difficulty-tier (`L1–L4`) dynamic mastery judgment** per knowledge point — combining one of the 4 canonical trend labels (**"趋向掌握"** / **"新近反复"** / **"仍在波动"** / **"证据不足"**) WITH its exact tier status (`highest_mastered_tier`, `blocking_tier`, `tier_mastery`, `tier_breakdown`) computed reverse-chronologically from the newest homework/exam records:
  - **Higher-tier passes validate lower tiers**: 2–3 consecutive recent independent passes at tier `T` or harder (`>= T`, even if earlier attempts weeks ago were wrong) dynamically flip tier `T` to mastered (`已稳`).
  - **`L2+` mastered vs. `L1`-only mastered**: Only when `highest_mastered_tier` reaches **`L2` (校内主力) or above** with no relapse is the knowledge point treated as solidly mastered (`mastered_kps_excluded_by_default`, automatically retired from routine remediation). If only `L1` is mastered (`仅 L1 基础已稳（L2 校内主力待验证）`), do NOT prematurely dismiss it as fully mastered — surface it in `pending_tier_upgrade_kps` for L2 verification; if `L1` is steady while `L2` fails, judge as **"仍在波动"** (`L1 基础已稳 · 卡在 L2 校内主力`).
  - **Distinguish true relapse from stepping up to a harder tier**: Failing a strictly harder tier (e.g. missing `L3` after `L2` is mastered) does **NOT** erase `L2` mastery or falsely trigger **"新近反复"** — report **"趋向掌握"** with `tier_mastery: "L2 校内主力已稳 · L3 校内拉分进阶遇阻"` (listed in `advancement_kps`). Conversely, slipping on a tier **at or below** a previously mastered tier (`<= highest_mastered_tier`) triggers true **"新近反复"**.
  - Blank questions graded as `answer_status: "not_answered"` + `verdict: "incorrect"` (`"未作答/不会做"`) count as independent incorrect attempts at their tagged `difficulty_level`. Legacy records without `difficulty_level` seamlessly fall back to pure recency-first evaluation. Every judgment cites its earliest and latest supporting question IDs/dates/photos and total independent sample count `n` — never a single mastery percentage.
- Also synthesize, at the knowledge-point/report level (not per question, and not for every mistake), a likely root cause behind each pattern of 2-3+ independent recurring errors sharing a knowledge point or error type — stated in specific, evidence-tied language (e.g. "孩子只看时间状语本身，没检查主语人称，导致第三人称单数漏掉" for English, "孩子能正确列式，但在通分/约分步骤出错，问题在计算执行而非审题思路" for Math, or recurring `"未作答/不会做"` pointing to an unmastered concept/method gap where the child cannot start the solution), never a vague label like "粗心". When evidence supports more than one plausible cause, or performance swings without a clear pattern, list 2-3 candidate explanations with their evidence and ask the parent to pick one (or "以上都不确定，需要更多观察") instead of forcing a single conclusion; record their choice as parent-confirmed and reuse it in later reviews until new evidence contradicts it.
- **Validate**: dynamic mastery evaluation uses **ONLY** real archived homework/exam photos under subject folders — `学习报告与组卷/` and `.study/practice/` are output-only and strictly ignored (never ingest or merge external practice folders).
- **On failure**: if there are too few independent records to support any trend or root-cause claim, say so explicitly rather than guessing — and still pass the real records forward to Step 3.5 so the dashboard renders honest `"证据不足"` states.

### Step 3.5: Render the stage-aware Goal-Anchored HTML learning dashboard & Markdown learning report (to visible `学习报告与组卷/` + `.study/reports/`)
- **Mode**: `agentic`
- **Input**: the Step 3 output (trend labels, `tier_mastery`, cited evidence, root-cause synthesis, latest-batch mistake details, and actionable coaching advice) and `scripts/archive.py summary --json` data (including `.study/profile.json`'s `grade_stage` to select the exact stage targets)
- **Tool**: follow `references/learning-dashboard-template.md` strictly — zero external JS/CDN dependencies (no Highcharts needed), pure semantic HTML + CSS variables + inline SVG radar chart + vanilla JS in one `<script>` block at the end of `<body>` (never placing JS inside `<style>`). Auto-match `grade_stage` (default **小学六年级 → 小升初 300 分制语数英：`分班考拔尖档 288` / `毕业考优秀档 276`** with Grade 6 curriculum blocks, primary-school core competency radar, 100-point paper error budgets, and Grade 6 Xiaoshengchu advice; automatically upgrades to **杭州中考 650 分制：`10强重高 625` / `优高 595`** when `grade_stage` enters 初中). Must retain all template modules:
  1. Top scope notice banner (`.notice`) & header with interactive two-tier target switcher (**`分班考拔尖档 288`** / **`毕业考优秀档 276`** in Grade 6; **`10强重高 625`** / **`优高 595`** in middle school);
  2. 4-card core target metrics (`.metrics`) & stage reference score-line scale (`210–300` with `良好线 240` / `毕业优良 260` / `毕业优秀档 276` / `分班考拔尖档 288` in Grade 6; `500–650` Hangzhou Zhongkao lines in middle school) — NEVER fabricate a fake total-score red marker when any target subject is unarchived or only daily homework exists;
  3. Subject target score breakdown table (Grade 6: 语文 100 / 数学 100 / 英语 100 = 300; Middle school: 6 subjects = 650) with allowable-loss pills and live archive coverage status;
  4. Two-column core diagnostics: **板块掌握度 · 目标 vs 当前** (aligned to current grade-stage curriculum blocks with dynamic subject tabs, using **`archive.py`'s unified recency-decayed × L1–L4 difficulty-stratified dynamic mastery score** — NEVER flat historical averages and NEVER separating homework vs. exam papers — showing black goal vertical marker, colored dynamic progress bar, compact inline `L1`/`L2`/`L3`/`L4` tier chips, dynamic trend delta, ceiling-cap indicator when higher tiers are unverified, and gap) + **纯内联 SVG 素养雷达 · 目标轮廓 vs 当前轮廓** (aligned to current grade-stage core competencies using the exact same dynamic score model, blue dashed goal polygon, orange solid current polygon, grey ungraded axes for insufficient evidence, dynamic vertex count matching `list.length`, `viewBox="0 0 390 310"` so Chinese labels never clip);
  5. Two-column error & action panel: **错因对照 · 当前 vs 单卷容错预算** (using **recency-decayed + superseded-dampened dynamic error shares** paired with `近14天 X 题 / 累计 Y 题`, aligned to 100-point primary papers in Grade 6 / 120-point Zhongkao papers in middle school, including `确实不会（含空白未作答）`, allowable budget pills, `超预算`/`需压降`/`可接受` tags, and highlighted `.concl` takeaway box) + **个性化建议** (numbered prioritized coaching cards tailored to current grade-stage exam pacing);
  6. **推荐练习方向卡片** (`.rec` 2-column cards targeting the top 3 weak blocks with format, plain-language L1–L4 difficulty tier, volume/frequency, and rationale — **strictly direction guidance only, ZERO actual practice questions**);
  7. Collapsible appendices (`<details>`) for **本轮最新试卷错题速查** (highlighting `老师打勾漏判` / `未批改漏判` / `空着没写（算错）` / `红笔已圈错` with clickable relative photo links: `../` in `学习报告与组卷/`, `../../` in `.study/reports/`) and **细粒度知识点近期对错点阵** (green/red/grey dots with blank questions as red dots, `做对 X/N 题`, and translated `tier_mastery`);
  8. Bottom amber warning box (`.notice.warn`) **「必须说清的三点」**.
  Run `scripts/archive.py report` to refresh the Markdown report alongside the dashboard.
- **Output**:
  1. One self-contained, zero-CDN offline HTML dashboard saved to **`{{homework_root}}/学习报告与组卷/dashboard-<YYYYMMDD>.html`** AND mirrored to `.study/reports/dashboard-<YYYYMMDD>.html`, built strictly from real archived data — NEVER leaving sample placeholder numbers or invented chart values in a real run.
  2. Refreshed Markdown learning report saved to **`{{homework_root}}/学习报告与组卷/learning-report.md`** AND `.study/reports/learning-report.md` (with portable relative photo links, `difficulty_level` column, and reference to the dashboard file).
  - Triggered whenever the parent confirms output at the Step 2 Output Confirmation Gate (Choice 1 one-shot 3-file bundle or Choice 2 dashboard+report) OR whenever the parent makes a standalone learning-review request.
- **Validate**: every number, progress bar, radar vertex, error share, and mistake row traces back to a real archived homework/exam record; blocks/radar axes with `n == 0` render `证据不足 · 暂不评分` (grey radar axis, `null` value), and small samples (`1 <= n < 5`) display honest `样本偏少（做对 A/N 题）` instead of inflated `100%` bars; `L1`-only blocks are never marked `达标`; blank questions (`verdict: "incorrect"`, `"未作答/不会做"`) count into block errors, into `确实不会（含空白未作答）` in the error-budget table, as `空着没写（算错）` in the latest-mistakes appendix, and as red dots in fine-grained dot rows; module 8 practice recommendation cards contain zero actual question text; inline JS passes syntax validation (`node --check`) with zero external CDN dependencies.
- **On failure**: if Step 3 has not produced trend data for the requested scope, run `scripts/archive.py summary --json` and Step 3 first; if a block or radar axis lacks enough records, render its explicit grey `证据不足` state rather than skipping or faking it.

### Step 4: Doubtful-item check → composition direction & L1–L4 difficulty alignment → practice composition brief (BRIEF ONLY — NEVER generate questions)
- **Mode**: `agentic`
- **Hard Scope Boundary (Mandatory — Strictly Brief Only)**: **This skill NEVER generates actual practice questions.** Step 4 MUST terminate strictly at outputting and saving the **《组卷指导意见》(Practice Composition Brief)**. Not one actual question, stem, option set, fill-in-the-blank sentence, concrete math expression problem, answer, or solution may be written — not even as an example or preview. Even if the parent asks "直接帮我出几道练习题" or "直接出题不用确认", still honor this hard boundary: state clearly that this skill stops at producing the actionable《组卷指导意见》(ready to hand off to a teacher, question-bank tool, or dedicated question-authoring workflow) and produce ONLY the brief.
- **Input**: either Choice 1 from the Step 2 Output Confirmation Gate (one-shot 3-file bundle) OR a standalone parent request to review mistakes / draft a composition brief; powered by `scripts/archive.py summary --json`
- **Output**: produced through separate, sequential steps:
  1. **Doubtful-items-only mistake check (错题清单仅列疑问项)**: Do NOT dump every unambiguous mistake item by item. Give a concise 1–2 line summary of the clear, unambiguous mistakes already locked into the candidate pool from `summary.active_mistakes_by_kp` (total count, covered knowledge points & error types — automatically including confirmed wrong answers and blank `"未作答/不会做"` questions, while noting `summary.mastered_kps_excluded_by_default` as excluded by default unless the parent requests regression-proofing). **Only list doubtful / ambiguous items (疑问项)** from `summary.doubtful_items` or unconfirmed root causes:
     - Recognition or verdict doubts (`review_required: true`, `uncertain`, `ambiguous`, `corrected_only`, blurry/cropped photo — if the parent chooses to skip a blurry photo, close it with `scripts/archive.py close-followup --image <id_or_path> --note "..."` so it stops reappearing in future scans!);
     - Unconfirmed root-cause ambiguities (2–3 plausible causes not yet chosen by the parent);
     - Scope-boundary questions (borderline "趋向掌握"/"新近反复" items, or edge/blank items whose inclusion needs confirmation).
     If there are **zero** doubtful items, state explicitly that there are no doubtful mistakes to verify, summarize the auto-locked clear mistake pool in 1–2 lines, and move straight to sub-step 2.
  2. **Interactive Choice Alignment (点选式确认：先呈 L1–L4 标尺表，再用单选/多选卡片覆盖多元需求)**:
     - Read `.study/profile.json` (included in `summary.profile`) to load the learner's current `grade_stage` (default: 小学六年级; updated when advancing to middle school) and any per-subject `difficulty_calibration` notes.
     - **Context-Before-Picker (Mandatory Visible Reference First)**: Before triggering the interactive choice UI (or in the visible message accompanying it), ALWAYS render:
       1. The concise Step 4.1 summary (locked clear mistake pool + ONLY doubtful/ambiguous items, plus any constraints the parent already stated so they are NOT asked again — **Smart Pre-fill**);
       2. The **MANDATORY visible L1–L4 difficulty reference table (NEVER omit)** tailored to the current `grade_stage` and relevant subject family from `references/practice-composition-brief.md` (数理科学类 / 语言阅读类 / 人文社科类), showing BOTH the parent-friendly school-exam anchor and concrete structural rubric — never assume the parent remembers what L1–L4 mean.
     - **Interactive Single/Multi-Select Choice Mode (Mandatory when tool is available)**: Whenever the host environment provides an interactive question/picker tool (e.g., `ask_question`, `AskUserQuestion`, or equivalent UI widget), **MUST invoke that tool so the parent can click single-select / multi-select options instead of typing long text replies** (leveraging each question's built-in "Other / 自定义" field for exact ratios or special notes). Only fall back to a compact numbered quick-reply menu when running in a plain-text environment without an interactive picker tool.
     - **Two-Stage Adaptive Branching for Diverse Parent Needs** (per `references/practice-composition-brief.md` Section 一.0 — avoid one-size-fits-all AND avoid dumping 10 questions at once):
       - **Round 1 Interactive Card (2–4 questions, omitting anything the parent already specified)**:
         - *Config Mode (single-select)*: put evidence-matched recommendation first — e.g., ① **一键 AI 智能规划并直接出《组卷指导意见》** (skip Round 2), ② **统一配置** (1 sheet, or multiple sheets sharing the same direction/difficulty), ③ **双卷/多卷差异化精细定制** (configure Sheet A and Sheet B independently — e.g., different directions, different difficulty presets, different question counts), or ④ **多学科分科独立定档** (when multi-subject).
         - *Doubtful Items & Scope Boundaries (multi-select, omit if none)*: skip all mastered/ambiguous old doubtful items & focus on recent core weaknesses; close historical blurry/cropped photo reminders (`close-followup`); include `"L2 已稳 · L3 遇阻"` KPs for targeted advancement; include specific non-mastered doubtful items / early single-item blanks.
         - *Sheet Split & Completion Pacing (single-select, omit if already fully specified)*: single sheet / 2 themed sheets (方案甲) spread across 1–2 days / 2 themed sheets (方案甲) **same-day morning+afternoon** / 2 progressive sheets (方案乙: foundation → mixed) / 3+ short drills / `AI智能决定`.
         - *Duration & Special Preferences (multi-select, omit if already fully specified)*: ~30 min per sheet (with 3-min self-check) / lightweight 15–20 min / emphasize anti-mistake habit checkpoints (table refill, copy-check, explicit comparison step) / strictly ban L4 & above-grade tricks / no extra constraints.
       - **Round 2 Interactive Card (triggered only when needed; max 3–4 questions per round)**:
         - If parent chose **一键 AI 智能规划** → **stop asking immediately** and draft/save the brief.
         - If parent chose **统一配置** → launch 1 card with: ① **组卷方向 (multi-select)** from the 6 multi-angle directions + `AI智能推荐` (with top 1–2 evidence-matched directions marked recommended; multi-select defaults to evidence-balanced ratios unless exact ratios are entered in "Other"), ② **难度配比套餐 (single-select)** (A. 稳信心 80%–90% / B. 校内达标 70%–85% / C. 诊断拉分 60%–75% / D. 空白题破冰阶梯 / `AI智能推荐`, aligned with Step 3 per-KP tiered targeting), ③ **题目数量档位 (single-select)** scaled to target duration + `AI智能决定`.
         - If parent chose **双卷/多卷差异化精细定制** → launch clean per-sheet cards (e.g., **Round 2a for Sheet A**: direction multi-select + difficulty single-select + question-count single-select; **Round 2b for Sheet B**: direction multi-select + difficulty single-select + question-count single-select) so complex differentiated setups (e.g. A 卷 1+4 / B 套餐 / 12–13 题 vs B 卷 2+3+6 / C 套餐 / 15–16 题) are completed purely by clicking.
     - Wait for the parent's selection unless they already explicitly specified all required items (or `AI智能推荐`/`AI智能决定`) in the current request.
  3. **Draft and save the《组卷指导意见》(and deliver the complete 3-file bundle in one shot when coming from Choice 1 — FINAL STEP, STOP HERE)**: Following `references/practice-composition-brief.md`, produce the complete, self-contained composition brief anchored to the confirmed scope, Step 3 tiered mastery & root causes, current `grade_stage`, and parent-selected direction(s) & difficulty preset — **mandatorily embedding**:
     - The subject-tailored **L1–L4 难度标尺对照表**;
     - **难度总控与分知识点定档策略** (actual L1–L4 ratio, target accuracy, per-KP tiered targeting & caps, and relative-to-original-mistake adjustments: 降阶 / 平阶 / 单因子微升 under the strict **单因子升维铁律**);
     - **反伪难度禁区 (Negative Constraints)** tailored to the subject family and current `grade_stage` curriculum boundary;
     - **题位蓝图 (Blueprint Table)** specifying per-slot knowledge point, error/original-mistake anchor, direction tag, L1–L4 target tier, relative adjustment, format, and design instruction (**ZERO actual question text**);
     - **下游命题难度自检清单 (Rubric Check)**, 题目新旧与范围边界, 预计用时与使用方式, and the strict brief-only scope statement.
     Save the brief to **`{{homework_root}}/学习报告与组卷/brief-<YYYYMMDD>-<subject>.md`** (use `all` for multi-subject) AND mirror to `.study/practice/brief-<YYYYMMDD>-<subject>.md`, kept strictly separate from `.study/records/`.
     - When running as **Choice 1 (One-Shot 3-File Bundle)**, generate and save **all three files together right here** (`学习报告与组卷/dashboard-<YYYYMMDD>.html`, `学习报告与组卷/learning-report.md`, and `学习报告与组卷/brief-<YYYYMMDD>-<subject>.md`) and present all three paths & key highlights in a single unified response. **STOP HERE — never write actual practice questions and never ingest external practice folders into mastery evidence.**
- **Validate**:
  - Sub-step 1 lists ONLY doubtful items (never dumps all clear mistakes one by one when they have no ambiguity).
  - Sub-step 2 visibly renders the **subject-tailored L1–L4 difficulty reference table** FIRST, then invokes the host environment's **interactive single/multi-select choice tool** (when available) with smart pre-fill and adaptive support for both 1-click AI presets and per-sheet differentiated A/B customization — never forcing the parent to manually type long multi-parameter replies when a picker tool exists.
  - Sub-step 3 embeds the L1–L4 difficulty reference table, relative-to-original-mistake controls (single-factor step-up rule), per-KP caps, anti-fake-difficulty negative constraints, and downstream rubric check inside the saved《组卷指导意见》, and saves user-facing files into the non-hidden visible directory `{{homework_root}}/学习报告与组卷/`.
  - The finished brief contains **ZERO actual question text** (no stem, option set, blank sentence, concrete arithmetic expression, answer, or "example question") — any actual question text anywhere in Step 4 output is a hard violation and must be removed immediately.
  - No practice-question file or question set is ever generated by this skill.
- **On failure**: if doubtful items exist and are unconfirmed, or if the parent has not chosen the composition direction(s), difficulty preset/preference, question count, or sheet split (and has not specified `AI智能推荐`/`AI智能决定`), pause and present the interactive choice card (after showing the L1–L4 reference table) rather than guessing or dumping a long text-only questionnaire. If the parent explicitly pushes to generate questions directly, politely restate the skill's brief-only boundary and deliver the finalized《组卷指导意见》ready for handoff.

## Output

Depending on what the parent confirmed:
- **After Step 2 retention only (Choice 3)**: immutable JSON retained under `.study/records/<YYYY>/<batch-id>.json`, SQLite updated, and a concise Chinese grading summary (zero premature report/dashboard files created).
- **One-Shot 3-File Bundle (Choice 1 — recommended)**: all three user-facing deliverables saved together in the non-hidden visible directory **`{{homework_root}}/学习报告与组卷/`** (and mirrored under `.study/reports/` & `.study/practice/`):
  1. `学习报告与组卷/dashboard-<YYYYMMDD>.html`（HTML 多维学习看板）
  2. `学习报告与组卷/learning-report.md`（文字版学习报告，含相对图片链接与看板引用）
  3. `学习报告与组卷/brief-<YYYYMMDD>-<subject>.md`（零题目正文、内嵌 L1–L4 难度表与题位蓝图的《组卷指导意见》）
- **Diagnostic 2-File Bundle (Choice 2) or standalone learning review**: `学习报告与组卷/dashboard-<YYYYMMDD>.html` + `学习报告与组卷/learning-report.md` (mirrored under `.study/reports/`).
- **Standalone composition brief**: `学习报告与组卷/brief-<YYYYMMDD>-<subject>.md` (mirrored under `.study/practice/`), strictly zero actual practice questions.

## Lessons Learned

### Do
- Always run `scripts/archive.py scan` + `pending --json` first so unchanged historical photos are skipped in O(1) via stat cache and already-`reviewed` photos are NEVER re-read by the vision model.
- Always use `scripts/archive.py summary --json` to pull compact local aggregations for Step 3 / 3.5 / 4 instead of loading dozens or hundreds of raw historical JSON files into context.
- Always ask the parent at the start of homework checking which subject(s) — dynamically listing discovered pending subjects under `{{homework_root}}` (currently 数学/英语, extensible to middle-school subjects like 语文/科学/理化生/史地政) — or **全部科目检查** to run before reading/grading any photos, unless already explicitly stated.
- Always ingest new homework with `scripts/archive.py ingest <file> --no-report` into year-bucketed `.study/records/<YYYY>/`, summarize what was graded/retained, and **ask the parent before outputting** whether they want the full 3-file bundle (dashboard + report + composition brief), only dashboard + report, or archive-only.
- Always output user-facing deliverables directly into the non-hidden visible folder **`{{homework_root}}/学习报告与组卷/`** (while keeping `.study/` archival mirrors) so parents can immediately see and open them in Finder / File Explorer.
- Always keep the student's initial answer, the teacher's mark, and any later correction as three distinct fields — never collapse them.
- Always cite the exact relative photo path for every question and every trend/root-cause claim.
- Always tag `difficulty_level` (`L1`/`L2`/`L3`/`L4`) on every newly graded question and apply **recency-first × difficulty-tier dynamic mastery** — higher-tier passes validate lower tiers, `L1`-only passes do not prematurely close `L2`, and failing a strictly harder tier (`L3`/`L4`) after mastering `L2` does not falsely trigger a foundational relapse.
- Always weight the most recent independent evidence first when judging mastery; state superseded older errors as history, not as an active weakness.
- Always separate per-question `reasoning` from knowledge-point-level root-cause synthesis — they serve different purposes and audiences.
- Always render the HTML dashboard strictly following the **stage-aware Goal-Anchored template** (`references/learning-dashboard-template.md`, defaulting to **小学六年级·小升初 300 分制：`分班考拔尖档 288 / 毕业考优秀档 276`** with Grade 6 curriculum blocks, primary-school competency radar, 100-point paper error budgets, and Xiaoshengchu advice, and auto-upgrading to Hangzhou Zhongkao 650-point when `profile.json` moves to 初中) with zero external JS/CDN dependencies, pure inline SVG radar chart, error-vs-budget table (including `确实不会（含空白未作答）`), prioritized advice cards, practice-direction cards (zero actual questions), bottom 「必须说清的三点」 disclaimer, and collapsible latest-mistakes (with photo links) + fine-grained dot details — using plain parent-friendly wording and strictly real archived data.
- Always limit the Step 4 mistake list to **doubtful/ambiguous items only** (summarizing unambiguous errors in 1–2 lines instead of listing every obvious error); if the parent decides to skip a blurry/ambiguous page, close it with `scripts/archive.py close-followup` so it stops resurfacing.
- Always render the **mandatory visible L1–L4 difficulty reference table** (tailored to current grade stage & subject family) FIRST, then invoke the host environment's **interactive single/multi-select choice UI tool** (e.g., `ask_question` / `AskUserQuestion`, falling back to compact short-code menus only if no picker tool exists) with **smart pre-fill** (never re-asking already-stated constraints) and **two-stage adaptive branching** (one-click AI quick path, unified config, or per-sheet differentiated A/B customization with multi-select directions & single-select difficulty/count/pacing) so the parent can select by clicking instead of typing long replies.
- Always embed the subject-tailored **L1–L4 difficulty reference table**, relative-to-original-mistake anchoring (with the single-factor step-up rule), per-KP trend difficulty caps, anti-fake-difficulty negative constraints, and downstream rubric self-check inside every saved《组卷指导意见》.
- Always **stop strictly at the《组卷指导意见》** in Step 4 — this skill is brief-only and NEVER writes actual practice questions.
- Always grade a genuinely blank answer area (no handwriting, no attempt, not teacher-exempted) as a **wrong / unable-to-solve question**: `answer_status: "not_answered"`, `initial_answer: null`, `verdict: "incorrect"`, `error_types` includes `"未作答/不会做"`, `review_required: false` — count it in error statistics, mastery trends, dashboards, and candidate mistakes for composition briefs (distinct from `uncertain`, which is for illegible/ambiguous handwriting).

### Don't
- Don't re-read already-`reviewed` homework photos with the vision model — rely on `manifest.json` SHA-256 deduplication and permanently retained `.study/records/<YYYY>/` JSON files.
- Don't stuff dozens or hundreds of raw historical `.study/records/` JSON files into context when `scripts/archive.py summary --json` already provides the compact multi-year aggregation.
- Don't jump straight into reading or grading homework photos without first confirming the subject scope with the parent (unless the parent already specified it), and don't hardcode only Grade 6 Math/English when new subject folders or grade progression appear in `{{homework_root}}` or `.study/profile.json`.
- Don't dump report/dashboard/brief files without first asking the parent at the Step 2 Output Confirmation Gate whether they want the full 3-file bundle, diagnostic 2-file bundle, or archive-only (unless they already explicitly asked in the current turn).
- Don't hide the parent's deliverables exclusively inside dot-hidden `.study/` — always output user-facing copies into visible `{{homework_root}}/学习报告与组卷/`.
- Don't treat a visible teacher tick/mark as proof of correctness without independently re-solving the question.
- Don't generalize a single mistake into "careless" or "doesn't understand the grammar/concept" — describe the specific, evidenced error instead.
- Don't report a mastery percentage, especially from a small or ambiguous sample; report sample size and cite specific evidence instead.
- Don't scan or ingest `学习报告与组卷/` or `.study/practice/` (or external practice folders) into homework mastery evidence, and never claim an unprovided test bank/real exam as the source of recommended practice.
- Don't judge mastery solely by flat historical averages or ignore difficulty tiers — failing an `L3` challenge after mastering `L2` is an advancement ceiling, not a foundational relapse, and passing only `L1` does not prove `L2` mastery.
- Don't dump every clear, unambiguous mistake item by item during Step 4 mistake check — list ONLY doubtful/ambiguous items that genuinely require parent confirmation.
- Don't omit the **L1–L4 difficulty reference table** during Step 4 guidance or inside the《组卷指导意见》— never assume the parent remembers L1–L4 definitions, and never rely on bare vague adjectives ("简单/中等/偏难") without structural rubrics, relative-to-mistake anchors, and negative constraints.
- Don't allow a +0.5 step-up item to stack ≥2 new difficulty factors simultaneously (violates the single-factor step-up rule) or push blank/unstable knowledge points straight into L3/L4.
- Don't draft a《组卷指导意见》without first letting the parent choose the strategic composition direction(s), difficulty preset/preference, question count, and sheet split (or explicitly choose `AI智能推荐`/`AI智能决定`).
- Don't force the parent to manually type long multi-parameter replies during Step 4 when the host environment provides an interactive single/multi-select choice tool (`ask_question` / `AskUserQuestion` or equivalent) — render the concise doubtful-items list and L1–L4 table first, then invoke interactive choice cards that skip already-stated constraints and support one-click AI presets, unified setups, and per-sheet differentiated A/B customization.
- **Don't EVER generate actual practice questions, stems, options, concrete arithmetic problems, answers, or even a single "preview/sample question" anywhere in this skill** — Step 4 ends strictly and mandatorily at the《组卷指导意见》, even if the parent asks to generate questions directly.
- Don't treat a genuinely blank answer area as neutral/excluded (`verdict: "not_answered"`) or `uncertain` — blank homework questions are always judged as mistakes and unable to solve (`verdict: "incorrect"`, `"未作答/不会做"`), unless explicitly crossed out or exempted as non-assigned by the teacher (`verdict: "excluded"`).
- Don't dump raw analyst jargon (`可判独立首答`, `时间倒序×难度梯级动态评估`, raw `W51`, bare `L2 校内主力进阶遇阻`) into the parent-facing HTML dashboard, and never copy placeholder numbers from sample pages, extrapolate fake total scores from partial-subject homework, or show inflated `100%` bars for tiny samples (`n < 5`) — always pair percentages (`n >= 5`) with honest `做对 A/N 题` counts and render `证据不足 · 暂不评分` (grey axis) when data is missing.
- Don't render the dashboard from invented or estimated data to "fill out" a radar chart or block table — a block or radar axis without enough evidence must remain explicitly marked grey (`证据不足 · 暂不评分`, `null` value) rather than being fabricated or deleted.

### Common Failures
- **Ambiguous handwriting or sequence**: mark the field null and set `review_required: true` rather than guessing; list it for parent follow-up instead of silently resolving it. Once the parent resolves or decides to skip a blurry image, call `scripts/archive.py close-followup` so it does not keep surfacing on every future run. (This is distinct from a genuinely blank answer area, which automatically maps to `answer_status: "not_answered"`, `verdict: "incorrect"`, `error_types: ["未作答/不会做"]`, `review_required: false` without needing parent review.)
- **Validation/ingestion failure on a JSON batch**: keep the JSON under `.study/incoming/` for repair and report the exact validation error — never report the batch as archived.
- **Too little evidence for a trend or root cause**: explicitly say evidence is insufficient instead of forcing a "趋向掌握"/"新近反复"/root-cause conclusion — and still render the dashboard showing explicit `"证据不足"` states.
- **Multiple plausible root causes with no clear signal**: present 2-3 candidates with their evidence and let the parent choose, including an "unsure, need more observation" option.
- **Difficulty misalignment or omitting the L1–L4 table**: referring to "L2/L3" or "中等偏难" without displaying the L1–L4 reference table causes parent confusion and downstream LLM drift — always render the full subject-tailored L1–L4 table in both the Step 4 choice prompt and the saved《组卷指导意见》.
- **Accidentally writing sample questions inside or after the《组卷指导意见》**: violates the strict brief-only boundary — immediately strip all question text and deliver only the structured composition brief.
- **Dashboard rendering code accidentally lands inside the style block or relies on external CDNs**: keep the stage-aware Goal-Anchored dashboard 100% offline with zero external libraries (no Highcharts CDN), put all data + DOM/SVG rendering functions inside the single `<script>` block at the end of `<body>` after all container elements, and dynamically size the SVG radar grid polygon to `list.length` (never hardcode 6 vertices when a future subject has 5 axes).
- **Leaving test-page placeholder data or extrapolating fake total scores in a real dashboard**: always replace every `cur` / `CAUSES` / `advice` / `recommend` entry strictly from `archive.py summary --json`, omit the red total-score marker when no real full-subject mock exam score exists, and mark `n == 0` axes/blocks grey (`证据不足 · 暂不评分`) and `1 <= n < 5` as `样本偏少（做对 A/N 题）`.
- **Step 4 questionnaire forces heavy typing or fails to support differentiated multi-sheet choices**: always invoke the host interactive single/multi-select picker tool (`ask_question` / `AskUserQuestion`) after displaying the L1–L4 table, pre-fill and omit already-stated constraints, use multi-select for directions/scope/preferences and single-select for mutually exclusive tiers/modes, and offer a dedicated "双卷/多卷差异化精细定制" branch so A/B sheets can each get independent clicked choices.

### When to Ask the User
- **At the start of homework checking (Step 1)**: dynamically list pending subjects discovered under `{{homework_root}}` (currently e.g. 数学、英语; extensible to future middle-school subjects) and ask whether to check specific subject(s) or **全部科目检查**, unless already explicitly stated.
- **Right after Step 2 retention (Output Confirmation Gate)**: ask whether to output **all 3 files in one shot** (`学习报告与组卷/`：多维学习看板 + 文字学习报告 +《组卷指导意见》), **only dashboard + report**, or **archive-only for now** (unless already explicitly specified).
- When a root cause could plausibly be more than one thing, or performance swings without a clear direction.
- **Whenever outputting《组卷指导意见》(Step 4)** (preferring **interactive single/multi-select choice cards** whenever the host tool exists, after displaying the concise doubtful-items list & mandatory L1–L4 table):
  1. Confirm **only doubtful/ambiguous mistake items & scope boundaries** (via multi-select toggles, skipping already-mastered old items by default);
  2. Display the **subject-tailored L1–L4 difficulty reference table** (mandatory every time), pre-fill any constraints already stated by the parent, and use two-stage adaptive interactive cards to choose: **配置模式** (1-click AI quick path / unified config / **per-sheet differentiated A/B customization**), **组卷方向** (multi-select from the 6 directions + `AI智能推荐`), **难度配比套餐** (single-select with target accuracy + `AI智能推荐`), **题目数量与时长档位** (single-select), and **分卷方式与完成节奏** (single-select, e.g., same-day vs multi-day + `AI智能决定`), plus optional multi-select special preferences.
- When a photo or sequence is illegible or ambiguous enough that initial answer, correction, or question content cannot be reliably determined (genuinely blank areas do not need this — those are automatically judged as `verdict: "incorrect"` with `"未作答/不会做"` and `review_required: false`).
