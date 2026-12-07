---
name: anlin-study-coach
description: Read, correct, diagnose, and track a student's (currently Grade 6, extensible to middle school and all subjects) homework photos stored in subject/date folders; use when processing new homework, reviewing accumulated mistakes, stage summaries, exam revision plans, or drafting practice composition briefs (组卷指导意见, brief-only — never generating actual practice questions) for this learner. Activate this skill whenever the parent mentions processing homework photos, reviewing mistakes, mastery trends, or planning targeted practice / composition briefs for this learner.
metadata:
  short-description: 作业批改与长期学习档案
inputs:
  - name: homework_root
    description: "作业照片归档的根目录，按“科目/日期(YYYYMMDD)/图片”结构组织。不同设备上路径可能不同，必要时让家长确认。"
    type: path
    default: "E:\\安琳作业照片"
id: anlin-study-coach
display_name: "anlin-study-coach"
---

# 安琳学习顾问

## Overview

This skill turns a parent-maintained homework-photo archive (`subject → date → image`) for Anlin (currently Grade 6, Hangzhou Changshouqiao Primary School — Mathematics and English — and architected to scale seamlessly into middle school with additional subjects such as Chinese, Science/Physics/Chemistry/Biology, History & Society, Morality & Law, Geography, etc., dynamically discovered from `{{homework_root}}/<科目>/`) into a durable, evidence-based learning record. Before starting a homework check, it dynamically lists available/pending subjects and confirms with the parent which subject(s) or all subjects to check (unless already specified). It reads and independently re-grades each homework photo — treating any genuinely blank answer area as an incorrect / unable-to-solve mistake (`verdict: "incorrect"`, `answer_status: "not_answered"`, error type `"未作答/不会做"`) — tracks knowledge-point mastery with a recency-first trend view (not a flat historical average), synthesizes root causes behind recurring mistakes, **mandatorily renders those findings as a visual HTML multi-dimensional dashboard immediately after every homework check as well as before any prose learning-review report**, and runs a streamlined practice-planning workflow (showing only doubtful/ambiguous mistakes for parent check → presenting multi-angle composition directions AND a **mandatory visible L1–L4 difficulty reference table** tailored to the subject family & grade stage → outputting a zero-question **组卷指导意见** composition brief with embedded L1–L4 rubric, relative-to-original-mistake anchoring, anti-fake-difficulty guardrails, and cross-round personal calibration). **Hard boundary: this skill NEVER generates actual practice questions — it stops strictly at the composition brief.** Never invent answers, mastery percentages, placeholder chart data, or an unprovided test bank.

## 简介（给使用者看的说明）

"安琳学习顾问"（anlin-study-coach）是一个面向家长的长期学习档案助手，服务对象是安琳（当前为杭州长寿桥小学六年级，主修数学、英语；架构原生支持**升入初中后的全学科与跨学段平滑扩展**，新增语文、科学/理化生、历史与社会/道法/地理等任意科目文件夹后自动识别适配）。它把家长日常拍摄、按"科目/日期"归档的作业照片，转换成一份可以长期追溯、有独立复核证据支撑的学习档案，而不是一次性的批改结果。

核心能力包括：
- **先确认检查科目（自动适配多学科）**：每次开始检查作业前，若家长尚未明确说明范围，会自动识别归档目录中的在学科目（当前如数学、英语，升入初中后自动包含语文、科学、物理等新增科目），主动询问本次检查哪一科还是**全部科目检查**，确认后再开始读图批改。
- **独立复核（空白题按错题/不会做处理）**：不轻信照片上老师的批改痕迹，针对每道题目重新独立解答和判断，三个字段（学生初始答案、老师批改、后续订正）分开记录，不混为一谈；所有作业照片中**答题区空白的题目，统一判定为错题和不会做的题**（`verdict: "incorrect"`、`answer_status: "not_answered"`、错因标注 `"未作答/不会做"`，老师明确划掉/免做的题目除外）。
- **近期优先的掌握度判断**：按知识点给出"趋向掌握/新近反复/仍在波动/证据不足"四类趋势标签，权重更偏向最近的独立作答结果（空白题计为独立错误样本），而不是简单的历史平均分或百分数。
- **根因分析**：对重复出现的错误类型，给出具体、可追溯证据的原因说明（而非"粗心"一类的笼统归因），原因不唯一时会请家长确认。
- **强制输出可视化多维学习看板**：**每次检查完作业后**以及每次生成文字学习复盘报告之前，都必须按固定设计规范（见 `references/learning-dashboard-template.md`）强制输出一份 HTML 多维看板，包含总体态势、知识点近况点阵、长期训练曲线、错因矩阵等模块。
- **疑问错题核对 + 多维组卷指导意见（含强制可见 L1–L4 难度表，严禁出题）**：整理错题时**只列出有疑问/待确认的条目**（无争议的明确错题自动汇总纳入，无需逐题核对）；组卷前先给出多种策略方向（基础巩固、题型拓展、跨知识点混合、易混防陷阱、限时实战、思维拔高及 AI 智能推荐）、**强制直观呈现针对本次学科与学段的 L1–L4 难度对照表**及体感难度套餐供家长选择；通过“原错题相对坐标 + 单因子升维铁律 + 反伪难度禁区 + `.study/profile.json` 跨轮个人体感校准”实现家长、顾问与下游出题模型的三方难度对齐；**本技能严格止步于输出《组卷指导意见》，绝不亲自编写任何具体练习题**。

## 使用方法 / How to Use

**触发方式**：家长在对话里提到要处理作业照片、查看学习近况、核对错题，或要规划练习/出《组卷指导意见》时，这个技能会自动被激活（不需要记住具体命令）。常见说法示例：
- "帮我看一下安琳这周的作业照片"（触发 Step 1→2→3→3.5：先询问检查哪一科/全部科目 → 扫描并批改新作业 → 强制输出 HTML 多维看板与批改报告）
- "安琳最近的学习情况怎么样"/"给我一份学习近况看板"（触发 Step 3→3.5：趋势分析 + 强制生成可视化多维看板 + 文字报告）
- "把最近的错题整理一下"（触发 Step 4 第 1 步：仅列出待核对的**疑问错题项**，其余明确错题做一句话汇总）
- "根据这些错题给一份组卷指导意见" / "帮我规划一下专项练习"（触发 Step 4：核对疑问项 → 展示组卷方向 + **强制展示 L1–L4 难度对照表**与难度套餐 + 题量/分卷由家长选择 → 输出并保存含难度标尺的《组卷指导意见》并**强制止步于此，不出具体题目**）

**典型工作流程**（从新作业照片到学习报告与组卷方案）：
1. 把新作业照片按 `科目/YYYYMMDD/图片` 的结构放进归档目录（默认 `{{homework_root}}`，不同设备上可能不同，必要时会向家长确认具体路径；升入初中新增科目直接新建对应科目目录即可）。
2. 请求检查/处理新作业 → 技能先询问本次检查**哪些科目还是全部检查**（若家长尚未明确指定）→ 扫描、独立批改（空白题统一判定为错题和不会做的题）、保存记录（存入 `.study/records/`）→ **自动更新趋势分析并强制输出 HTML 多维看板**（`.study/reports/dashboard-<YYYYMMDD>.html`）与文字总结（`.study/reports/learning-report.md`）。
3. 单独请求查看学习近况 → 技能直接执行趋势分析，先强制生成可视化多维看板（`.study/reports/dashboard-<YYYYMMDD>.html`），再给出文字版趋势分析（`.study/reports/learning-report.md`）。
4. 需要规划专项练习时，走"**疑问错题项核对 → 选择组卷方向、L1–L4 难度套餐（强制先看难度对照表）与题量/分卷 → 输出《组卷指导意见》**"流程，产物存入 `.study/practice/`。**流程到《组卷指导意见》即强制结束，绝不出具具体题目**（可交由老师或外部出题工具执行）。

**产物位置一览**：
| 产物 | 路径 |
|---|---|
| 单次作业的独立复核记录（JSON） | `.study/records/` |
| 文字版学习报告 | `.study/reports/learning-report.md` |
| 可视化学习看板（HTML） | `.study/reports/dashboard-<YYYYMMDD>.html` |
| 组卷指导意见（仅方案，含 L1–L4 难度表，不含具体题目） | `.study/practice/` |
| 学段/科目与分学科个人难度校准档案（按需更新） | `.study/profile.json` |
| 待修复的批次（校验失败时） | `.study/incoming/` |

**适用边界**：这个技能只处理已归档的作业照片证据，不会编造没有照片依据的题目、答案或掌握度数字；任何"证据不足"的情况都会被显式标注出来，而不是被悄悄跳过或估算填补。

## Workflow

### Step 1: Confirm subject scope and scan the archive for new or pending homework photos
- **Mode**: `agentic`
- **Tool**: file-listing / shell or Python execution capability available in the current environment (optionally the bundled `scripts/archive.py scan`/`status`/`pending` commands — see `references/archive-workflow.md`)
- **Input**: `{{homework_root}}`, plus parent's subject scope choice
- **Mandatory Subject Scope Confirmation (before reading/grading any photo, extensible to future middle-school subjects)**:
  - Whenever starting a homework-checking run, if the parent has **not** already explicitly specified the subject scope in the current request (e.g. "只检查数学" / "检查英语" / "检查科学" / "全部科目都查"), **STOP before Step 2 and ask the parent** which subject(s) to check.
  - Dynamically list the active/pending subject folders discovered under `{{homework_root}}` (currently e.g. 数学、英语; automatically includes future middle-school folders such as 语文、科学、物理、化学、生物、历史与社会、道法、地理, etc.) — you may perform a quick read-only `scan`/`pending` first to show how many pending photos wait in each subject alongside the question (e.g. "本次要检查 **数学**、**英语** [或其他发现的科目]，还是 **全部科目检查**？") — but **never read/grade photos until the parent confirms the subject scope**.
  - Once confirmed, filter the pending queue strictly to the selected subject(s) (`--subject <科目名>`) or include all subjects if the parent chose all.
- **Output**: a list of image paths within the confirmed subject scope that are new or marked `needs_followup`, each tagged with subject and archive date
- **Validate**: every returned path sits under a `科目/YYYYMMDD/图片` structure; `.DS_Store`, `._*`, and other hidden metadata are excluded; a folder date is treated only as an archive date, never assumed to be the real assignment date; no photos outside the parent-confirmed subject scope are passed to Step 2
- **On failure**: if `{{homework_root}}` does not exist or is not a directory, report the exact path checked and stop rather than guessing another location

### Step 2: Independently read, grade, and record each pending question
- **Mode**: `agentic`
- **Tool**: image-reading/vision capability of the current model (the archive helper script never reads image content or grades work)
- **Input**: the pending image list from Step 1 (scoped to the parent-confirmed subject(s))
- **Output**: one schema-v1 JSON analysis batch per subject/assignment (see `references/record-schema.md` for the exact required fields and allowed values), covering every question: student's initial answer, teacher's mark, and later correction kept as three distinct fields; the model's own independently solved answer and verdict (`correct`/`incorrect`/`uncertain`/`excluded`; legacy `not_answered` verdict is kept only for historical-record compatibility and must not be emitted for new blank questions); knowledge points; evidence-backed error types; confidence; and a `review_required` flag
- **Validate**: a visible teacher tick is never treated as proof by itself — independently re-check the visible question and answer. **Blank-question rule (mandatory)**: any homework question whose answer area is genuinely blank — no handwriting, no marks, nothing attempted (and not explicitly crossed out or exempted as non-assigned by the teacher, which uses `verdict: "excluded"`) — **MUST be judged as a wrong question and unable to solve**: set `answer_status: "not_answered"`, `initial_answer: null`, `verdict: "incorrect"`, include `"未作答/不会做"` in `error_types`, explain in `reasoning` that the answer area is blank and treated as unable to solve, and set `review_required: false`. Do NOT give blank questions a neutral `verdict: "not_answered"` or `uncertain`, and do NOT exclude them from mistake counts, mastery trends, dashboards, or mistake lists. Reserve `uncertain` (with `review_required: true`) strictly for the different case where the student DID write something (or the image is cropped/blurred) so the answer is illegible, ambiguous, or only partially visible. One mistake is never generalized into a broad "careless" or "weak" label — use specific, evidenced descriptions instead (for blank questions, record the concrete knowledge point together with `"未作答/不会做"`).
- **On failure**: if validation against the schema fails, keep the JSON for repair and report the exact error — never claim a record was archived when it was not
- After producing the JSON, save it under `.study/incoming/`, validate it (`scripts/archive.py validate`), then ingest it (`scripts/archive.py ingest`); original photos are read-only and never edited. **Do NOT end the homework-checking run here** — immediately continue to **Step 3** and **Step 3.5** to update trend/root-cause analysis and **mandatorily generate the HTML multi-dimensional dashboard** for the checked scope. Only after the dashboard is saved, finish by returning a concise Chinese summary: what was processed (by subject), which answers were checked (explicitly listing blank questions judged as 错题/不会做), which items need parent review, where the saved record lives, and the path & key findings of the generated multi-dimensional dashboard.

### Step 3: Recency-first mastery assessment and root-cause synthesis (runs automatically after Step 2 AND in standalone learning-review mode)
- **Mode**: `agentic`
- **Input**: all prior saved records and reports for the relevant subject/knowledge-point scope (including the newly ingested batch(es) when running immediately after Step 2)
- **Output**: a trend judgment per knowledge point — **"趋向掌握"** when the most recent 2-3 independent, non-ambiguous attempts are correct even if earlier ones were wrong; **"新近反复"** when a run of correct attempts was followed by a newly wrong one; **"仍在波动"** when there is no clear direction; or an explicit "evidence insufficient" statement when the independent sample is too small. Blank questions graded as `answer_status: "not_answered"` + `verdict: "incorrect"` (`"未作答/不会做"`) count as independent incorrect attempts in trend judgments and sample counts. Every trend judgment cites its earliest and latest supporting question IDs/dates/photos and the total independent sample count — never a single mastery percentage.
- Also synthesize, at the knowledge-point/report level (not per question, and not for every mistake), a likely root cause behind each pattern of 2-3+ independent recurring errors sharing a knowledge point or error type — stated in specific, evidence-tied language (e.g. "孩子只看时间状语本身，没检查主语人称，导致第三人称单数漏掉" for English, "孩子能正确列式，但在通分/约分步骤出错，问题在计算执行而非审题思路" for Math, or recurring `"未作答/不会做"` pointing to an unmastered concept/method gap where the child cannot start the solution), never a vague label like "粗心". When evidence supports more than one plausible cause, or performance swings without a clear pattern, list 2-3 candidate explanations with their evidence and ask the parent to pick one (or "以上都不确定，需要更多观察") instead of forcing a single conclusion; record their choice as parent-confirmed and reuse it in later reviews until new evidence contradicts it.
- **Validate**: an external practice result (if the parent later feeds back outcomes from a paper executed externally from a composition brief) is never silently merged into school homework evidence — label its own source whenever it is used as recency evidence.
- **On failure**: if there are too few independent records to support any trend or root-cause claim, say so explicitly rather than guessing — and still pass the real records forward to Step 3.5 so the dashboard renders honest `"证据不足"` states.
- This step produces the analysis only (trend labels, cited evidence, root-cause text). Do not finish the homework check or write the prose report yet — Step 3.5 must render the visual multi-dimensional dashboard from this output first.

### Step 3.5: Mandatorily render the visual multi-dimensional dashboard (after every homework check and before every prose review report)
- **Mode**: `agentic`
- **Input**: the Step 3 output (trend labels, cited evidence, root-cause synthesis) for the relevant scope
- **Tool**: `load_skill('html_design')` and `load_skill('highcharts')` first (when available in the current environment), then follow `references/learning-dashboard-template.md` exactly — that file is the fixed design spec (module layout, required data contract, color semantics, Highcharts configuration, and known pitfalls such as `reversedStacks` on the stacked status bar and never placing chart-rendering JavaScript code inside the CSS style block). Do not redesign the page or deviate from the template.
- **Output**: one self-contained HTML file saved to `.study/reports/dashboard-<YYYYMMDD>.html`, built strictly from the real Step 2/3 data per the template's data contract — never from placeholder or invented chart data. This multi-dimensional dashboard is generated **mandatorily every time** homework checking completes (immediately after Step 2 → Step 3) **and** every time a standalone learning-review analysis report is produced — never treat it as optional, and never wait for the parent to explicitly ask for a "visual", "看板", or "图表" summary. It is the mandatory deliverable following every homework check and every learning review, with the summary / prose report referencing and linking to it.
- **Validate**: every number or dot shown in the dashboard must trace back to a real record or a Step 3 trend/root-cause statement; blank questions judged as `verdict: "incorrect"` (`"未作答/不会做"`) MUST render as incorrect (错误/红点) in the knowledge-point dot sequence and as `"未作答/不会做"` in the error-type matrix, never as neutral grey `null` dots; a knowledge point with insufficient evidence (for example after an initial homework check with only 1 attempt) renders an explicit "证据不足" state in every module it would otherwise appear in, rather than skipping the dashboard or faking data; any external practice evidence fed back later is never visually merged with school homework evidence without a distinguishing marker.
- **On failure**: if Step 3 has not produced trend data for the requested scope, run Step 3 first rather than rendering a dashboard from stale or absent data; if a module's required data is missing for this run, render that module's "证据不足" state and say so in the handoff to the prose report, rather than skipping the dashboard/module or faking it.
- After the dashboard is saved, continue to the prose summary / report: update or write the Chinese narrative summary (`.study/reports/learning-report.md`) and reply to the parent with the dashboard file path and highlights rather than duplicating all of its detail in text.

### Step 4: Doubtful-item check → composition direction selection → practice composition brief (BRIEF ONLY — NEVER generate questions)
- **Mode**: `agentic`
- **Hard Scope Boundary (Mandatory — Strictly Brief Only)**: **This skill NEVER generates actual practice questions.** Step 4 MUST terminate strictly at outputting and saving the **《组卷指导意见》(Practice Composition Brief)**. Not one actual question, stem, option set, fill-in-the-blank sentence, concrete math expression problem, answer, or solution may be written — not even as an example or preview. Even if the parent asks "直接帮我出几道练习题" or "直接出题不用确认", still honor this hard boundary: state clearly that this skill stops at producing the actionable《组卷指导意见》(ready to hand off to a teacher, question-bank tool, or dedicated question-authoring workflow) and produce ONLY the brief.
- **Input**: a parent request to organize mistakes (错题整理) and/or plan targeted practice / draft a composition brief (组卷指导意见), scoped by subject, date range, or knowledge point
- **Output**: produced through separate, sequential steps:
  1. **Doubtful-items-only mistake check (错题清单仅列疑问项)**: Do NOT dump every unambiguous mistake item by item. Give a concise 1–2 line summary of the clear, unambiguous mistakes already locked into the candidate pool (total count, covered knowledge points & error types — automatically including confirmed wrong answers and blank `"未作答/不会做"` questions, while noting already-"趋向掌握" points as excluded by default unless the parent requests regression-proofing). **Only list doubtful / ambiguous items (疑问项)** that genuinely need the parent's confirmation:
     - Recognition or verdict doubts (`review_required: true`, `uncertain`, `ambiguous`, `corrected_only`, blurry/cropped photo);
     - Unconfirmed root-cause ambiguities (2–3 plausible causes not yet chosen by the parent);
     - Scope-boundary questions (borderline "趋向掌握"/"新近反复" items, or edge/blank items whose inclusion needs confirmation).
     If there are **zero** doubtful items, state explicitly that there are no doubtful mistakes to verify, summarize the auto-locked clear mistake pool in 1–2 lines, and move straight to sub-step 2. If doubtful items exist, wait for the parent to confirm them before drafting the brief.
  2. **Parent selects composition direction(s), difficulty level/preset (with MANDATORY visible L1–L4 table), question count, and sheet split**:
     - Read `.study/profile.json` if it exists to load the learner's current `grade_stage` (default: 小学六年级; updated when advancing to middle school) and any per-subject `difficulty_calibration` notes.
     - Present the multi-angle **组卷方向 (Composition Directions)** catalog from `references/practice-composition-brief.md` (highlighting 1–2 evidence-matched recommendations up front, allowing single selection, multi-direction mix with ratios, custom direction, or **`AI智能推荐`**):
       1. **基础巩固与错因清零**（原题型同源巩固 — 紧贴原知识点与相近题型夯实基础与空白漏洞）
       2. **同知识点变式与题型拓展**（题型迁移 — 同知识点切换题型/设问角度检验真理解）
       3. **跨知识点综合与混合实战**（多点融合 — 2 个及以上知识点混编或同题融合，打破分块假掌握）
       4. **易混辨析与防陷阱专练**（对比纠偏 — 成对正反例专打相似概念混淆与审题陷阱）
       5. **限时节奏与考场实战模拟**（速度与稳定性 — 按小测/单元考结构与时限训练发挥稳定性）
       6. **思维拔高与能力拓展**（分层进阶 — 在已稳固基础上严守当前学段课标加深推理与综合运用）
       7. **`AI智能推荐`**（由 AI 根据当前趋势、空白题占比与错因自动选定 1–2 个方向及配比）
     - **MANDATORY visible L1–L4 difficulty reference table (NEVER omit)**: Every single time before asking the parent to choose difficulty, **explicitly render a clean Markdown table of L1–L4** tailored to the current `grade_stage` and the relevant subject family from `references/practice-composition-brief.md` (数理科学类：数学/科学/理化生；语言阅读类：英语/语文；人文社科类：历史与社会/道法/地理), showing BOTH the parent-friendly school-exam anchor and the concrete structural rubric — never assume the parent remembers what L1–L4 mean.
     - Immediately below the L1–L4 table, present the **difficulty presets with target accuracy** (A. 稳信心·保底爬坡型 80%–90% / B. 校内达标·主力巩固型 70%–85% / C. 诊断拉分·挑战突破型 60%–75% / D. 空白题破冰·阶梯拆解型 / E. 自定义或 `AI智能推荐`), noting the default per-KP trend caps (空白题 /「证据不足」/「仍在波动」→ 封顶 L2；「新近反复」→ 主力 L2；「趋向掌握」→ 可至 L2+/L3) and any prior `.study/profile.json` calibration note.
     - Alongside direction and difficulty, ask the parent to pick **题目数量** and **组卷张数 / 分卷方式** from concrete evidence-scaled options plus an explicit **`AI智能决定`** choice for each (only compute recommendations when the parent picks `AI智能推荐`/`AI智能决定`; otherwise strictly follow what they picked). Wait for the parent's selection unless they already explicitly specified all four items (or `AI智能推荐`/`AI智能决定`) in the current request.
  3. **Draft and save the《组卷指导意见》(Composition Brief — FINAL STEP, STOP HERE)**: Following `references/practice-composition-brief.md`, produce the complete, self-contained composition brief anchored to the confirmed scope, Step 3 trends & root causes, current `grade_stage`, and parent-selected direction(s) & difficulty preset — **mandatorily embedding**:
     - The subject-tailored **L1–L4 难度标尺对照表** (so both the parent and any downstream question-authoring model/teacher share exact definitions);
     - **难度总控与分知识点定档策略** (actual L1–L4 ratio, target accuracy, per-KP trend caps, and relative-to-original-mistake adjustments: 降阶 / 平阶 / 单因子微升 under the strict **单因子升维铁律** — at most 1 added difficulty variable per step-up item);
     - **反伪难度禁区 (Negative Constraints)** tailored to the subject family and current `grade_stage` curriculum boundary;
     - **题位蓝图 (Blueprint Table)** specifying per-slot knowledge point, error/original-mistake anchor, direction tag, L1–L4 target tier, relative adjustment, format, and design instruction (**ZERO actual question text**);
     - **下游命题难度自检清单 (Rubric Check)**, 题目新旧与范围边界, 预计用时与使用方式, and the strict brief-only scope statement.
     Save the brief to `.study/practice/brief-<YYYYMMDD>-<subject>.md` (use `all` for multi-subject), kept strictly separate from `.study/records/`. Present the brief for any final wording/strategy adjustments by the parent and **STOP HERE — never write actual practice questions**.
  4. *(Optional future feedback & difficulty calibration loop)*: If the parent later executes this brief externally (via a teacher or another tool) and reports the child's completed results and/or a difficulty-perception comment ("偏简单 / 刚好合适 / 偏难，卡在 XX"), record any graded outcomes as dated independent evidence explicitly labeled as external practice (never silently merged into school homework evidence), and save the per-subject perception adjustment into `.study/profile.json` so future briefs calibrate even more accurately to the learner's real level.
- **Validate**:
  - Sub-step 1 lists ONLY doubtful items (never dumps all clear mistakes one by one when they have no ambiguity).
  - Sub-step 2 presents BOTH the structured multi-angle composition directions AND the **visible L1–L4 difficulty reference table** + difficulty presets before drafting the brief.
  - Sub-step 3 embeds the L1–L4 difficulty reference table, relative-to-original-mistake controls (single-factor step-up rule), per-KP caps, anti-fake-difficulty negative constraints, and downstream rubric check inside the saved《组卷指导意见》.
  - The finished brief contains **ZERO actual question text** (no stem, option set, blank sentence, concrete arithmetic expression, answer, or "example question") — any actual question text anywhere in Step 4 output is a hard violation and must be removed immediately.
  - No practice-question file or question set is ever generated by this skill.
- **On failure**: if doubtful items exist and are unconfirmed, or if the parent has not chosen the composition direction(s), difficulty preset/preference, question count, or sheet split (and has not specified `AI智能推荐`/`AI智能决定`), pause and ask rather than guessing. If the parent explicitly pushes to generate questions directly, politely restate the skill's brief-only boundary and deliver the finalized《组卷指导意见》ready for handoff.

## Output

Depending on which step was invoked: (a) **after every homework check**, a newly saved, validated JSON record under `.study/records/`, the **mandatory HTML multi-dimensional dashboard** saved to `.study/reports/dashboard-<YYYYMMDD>.html` (per `references/learning-dashboard-template.md`), an updated `.study/reports/learning-report.md`, and a concise Chinese processing summary (explicitly flagging blank questions counted as 错题/不会做 and linking to the dashboard); (b) for a standalone learning-review request, the mandatory HTML dashboard saved to `.study/reports/dashboard-<YYYYMMDD>.html` followed by the recency-first mastery/trend narrative with cited evidence and, where applicable, a root-cause synthesis (or a parent-choice question when the cause is ambiguous); or (c) a **doubtful-items-only mistake check** (if any ambiguities exist), a visible L1–L4 difficulty reference table with parent-confirmed composition direction(s) & difficulty preset, and a **zero-question《组卷指导意见》(Practice Composition Brief)** (with embedded L1–L4 rubric, relative-to-mistake difficulty controls, and anti-fake-difficulty guardrails) saved under `.study/practice/`, kept separate from homework evidence — **never actual practice questions**.

## Lessons Learned

### Do
- Always ask the parent at the start of homework checking which subject(s) — dynamically listing discovered subjects under `{{homework_root}}` (currently 数学/英语, extensible to middle-school subjects like 语文/科学/理化生/史地政) — or **全部科目检查** to run before reading/grading any photos, unless the parent already explicitly stated the subject scope in the current turn.
- Always keep the student's initial answer, the teacher's mark, and any later correction as three distinct fields — never collapse them.
- Always cite the exact relative photo path for every question and every trend/root-cause claim.
- Always weight the most recent independent evidence first when judging mastery; state superseded older errors as history, not as an active weakness.
- Always separate per-question `reasoning` from knowledge-point-level root-cause synthesis — they serve different purposes and audiences.
- Always limit the Step 4 mistake list to **doubtful/ambiguous items only** (summarizing unambiguous errors in 1–2 lines instead of listing every obvious error).
- Always present the structured **multi-angle composition directions** (基础巩固、题型拓展、跨知识点混合、易混防陷阱、限时实战、思维拔高 + AI智能推荐), a **mandatory visible L1–L4 difficulty reference table** tailored to the current grade stage & subject family, the difficulty presets (with target accuracy), question count, and sheet split for the parent to choose before drafting the《组卷指导意见》.
- Always embed the subject-tailored **L1–L4 difficulty reference table**, relative-to-original-mistake anchoring (with the single-factor step-up rule), per-KP trend difficulty caps, anti-fake-difficulty negative constraints, and downstream rubric self-check inside every saved《组卷指导意见》.
- Always **stop strictly at the《组卷指导意见》** in Step 4 — this skill is brief-only and NEVER writes actual practice questions.
- Always grade a genuinely blank answer area (no handwriting, no attempt, not teacher-exempted) as a **wrong / unable-to-solve question**: `answer_status: "not_answered"`, `initial_answer: null`, `verdict: "incorrect"`, `error_types` includes `"未作答/不会做"`, `review_required: false` — count it in error statistics, mastery trends, dashboards, and candidate mistakes for composition briefs (distinct from `uncertain`, which is for illegible/ambiguous handwriting).
- Always render the Step 3.5 HTML multi-dimensional dashboard **mandatorily immediately after every homework check** as well as before writing any standalone prose learning-review report, strictly following `references/learning-dashboard-template.md` — it encodes design choices already validated against real feedback (a dot-sequence row reads better than a dense stacked bar for per-attempt history; a single-axis rolling-rate chart reads better than dual-axis scatter+line for long-term trend).

### Don't
- Don't jump straight into reading or grading homework photos without first confirming the subject scope with the parent (unless the parent already specified it), and don't hardcode only Grade 6 Math/English when new subject folders or grade progression appear in `{{homework_root}}` or `.study/profile.json`.
- Don't treat a visible teacher tick/mark as proof of correctness without independently re-solving the question.
- Don't generalize a single mistake into "careless" or "doesn't understand the grammar/concept" — describe the specific, evidenced error instead.
- Don't report a mastery percentage, especially from a small or ambiguous sample; report sample size and cite specific evidence instead.
- Don't let external practice results silently merge into school homework evidence, or claim an unprovided test bank/real exam is the source of recommended practice.
- Don't dump every clear, unambiguous mistake item by item during Step 4 mistake check — list ONLY doubtful/ambiguous items that genuinely require parent confirmation.
- Don't omit the **L1–L4 difficulty reference table** during Step 4 guidance or inside the《组卷指导意见》— never assume the parent remembers L1–L4 definitions, and never rely on bare vague adjectives ("简单/中等/偏难") without structural rubrics, relative-to-mistake anchors, and negative constraints.
- Don't allow a +0.5 step-up item to stack ≥2 new difficulty factors simultaneously (violates the single-factor step-up rule) or push blank/unstable knowledge points straight into L3/L4.
- Don't draft a《组卷指导意见》without first letting the parent choose the strategic composition direction(s), difficulty preset/preference, question count, and sheet split (or explicitly choose `AI智能推荐`/`AI智能决定`).
- **Don't EVER generate actual practice questions, stems, options, concrete arithmetic problems, answers, or even a single "preview/sample question" anywhere in this skill** — Step 4 ends strictly and mandatorily at the《组卷指导意见》, even if the parent asks to generate questions directly.
- Don't treat a genuinely blank answer area as neutral/excluded (`verdict: "not_answered"`) or `uncertain` — blank homework questions are always judged as mistakes and unable to solve (`verdict: "incorrect"`, `"未作答/不会做"`), unless explicitly crossed out or exempted as non-assigned by the teacher (`verdict: "excluded"`).
- Don't render the dashboard from invented or estimated data to "fill out" a chart — a knowledge point without enough evidence should show an explicit "证据不足" state in the dashboard, exactly as it would in the text report.
- Don't stop at a text summary after checking homework or skip the multi-dimensional dashboard — generating `.study/reports/dashboard-<YYYYMMDD>.html` is mandatory after every homework check and every learning review, never an optional extra.

### Common Failures
- **Ambiguous handwriting or sequence**: mark the field null and set `review_required: true` rather than guessing; list it for parent follow-up instead of silently resolving it. (This is distinct from a genuinely blank answer area, which automatically maps to `answer_status: "not_answered"`, `verdict: "incorrect"`, `error_types: ["未作答/不会做"]`, `review_required: false` without needing parent review.)
- **Validation/ingestion failure on a JSON batch**: keep the JSON under `.study/incoming/` for repair and report the exact validation error — never report the batch as archived.
- **Too little evidence for a trend or root cause**: explicitly say evidence is insufficient instead of forcing a "趋向掌握"/"新近反复"/root-cause conclusion — and still render the mandatory dashboard showing explicit `"证据不足"` states.
- **Multiple plausible root causes with no clear signal**: present 2-3 candidates with their evidence and let the parent choose, including an "unsure, need more observation" option.
- **Difficulty misalignment or omitting the L1–L4 table**: referring to "L2/L3" or "中等偏难" without displaying the L1–L4 reference table causes parent confusion and downstream LLM drift — always render the full subject-tailored L1–L4 table in both the Step 4 choice prompt and the saved《组卷指导意见》.
- **Accidentally writing sample questions inside or after the《组卷指导意见》**: violates the strict brief-only boundary — immediately strip all question text and deliver only the structured composition brief.
- **Dashboard chart-rendering code accidentally lands inside the style block during an edit**: the chart silently fails to render with no error shown — always double check that every `Highcharts.chart(...)` call sits inside the single script block near the end of the page body, after the container element it targets already exists in the markup.
- **Stacked horizontal bar chart legend/color order mismatch**: Highcharts' `bar` type reverses stack order by default (`reversedStacks: true`); set it to `false` explicitly whenever the bar's segment order must match the series/legend order (e.g. the dashboard's knowledge-point status distribution bar).

### When to Ask the User
- **At the start of homework checking**: dynamically list the subjects found under `{{homework_root}}` (currently e.g. 数学、英语; extensible to future middle-school subjects) and ask whether to check a specific subject(s) or **全部科目检查**, unless the parent already explicitly stated the subject scope in the current request.
- When a root cause could plausibly be more than one thing, or performance swings without a clear direction.
- **In Step 4 before drafting the《组卷指导意见》**:
  1. Confirm **only doubtful/ambiguous mistake items** (if any exist);
  2. Display the **subject-tailored L1–L4 difficulty reference table** (mandatory every time) and ask the parent to choose the **组卷方向** (from the 6 multi-angle directions + `AI智能推荐`, single or combined), **难度配比套餐/偏好** (with target accuracy + `AI智能推荐`), **题目数量**, and **组卷张数 / 分卷方式** (concrete options + `AI智能决定`), unless already specified.
- When a photo or sequence is illegible or ambiguous enough that initial answer, correction, or question content cannot be reliably determined (genuinely blank areas do not need this — those are automatically judged as `verdict: "incorrect"` with `"未作答/不会做"` and `review_required: false`).
