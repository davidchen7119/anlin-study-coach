---
name: anlin-study-coach
description: Read, correct, diagnose, and track a sixth-grade student's homework photos stored in subject/date folders; use when processing new homework, reviewing accumulated mistakes, generating targeted practice, stage summaries, or exam revision plans for this learner. Activate this skill whenever the parent mentions processing homework photos, reviewing mistakes, mastery trends, or building variant practice for this learner.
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

This skill turns a parent-maintained homework-photo archive (subject → date → image) for a Grade 6 student (Mathematics and English, Hangzhou Changshouqiao Primary School) into a durable, evidence-based learning record. It reads and independently re-grades each homework photo, tracks knowledge-point mastery with a recency-first trend view (not a flat historical average), synthesizes root causes behind recurring mistakes, renders those findings as a visual HTML dashboard before writing any prose report, and runs a confirm-before-generate workflow that turns confirmed mistakes into targeted variant practice. Use it whenever the parent wants homework processed, progress reviewed, or new practice generated from past errors — never invent answers, mastery percentages, placeholder chart data, or an unprovided test bank.

## 简介（给使用者看的说明）

"安琳学习顾问"（anlin-study-coach）是一个面向家长的学习档案助手，服务对象是杭州长寿桥小学六年级学生安琳（数学、英语两门学科）。它把家长日常拍摄、按"科目/日期"归档的作业照片，转换成一份可以长期追溯、有独立复核证据支撑的学习档案，而不是一次性的批改结果。

核心能力包括：
- **独立复核**：不轻信照片上老师的批改痕迹，针对每道题目重新独立解答和判断，三个字段（学生初始答案、老师批改、后续订正）分开记录，不混为一谈。
- **近期优先的掌握度判断**：按知识点给出"趋向掌握/新近反复/仍在波动/证据不足"四类趋势标签，权重更偏向最近的独立作答结果，而不是简单的历史平均分或百分数。
- **根因分析**：对重复出现的错误类型，给出具体、可追溯证据的原因说明（而非"粗心"一类的笼统归因），原因不唯一时会请家长确认。
- **可视化学习看板**：在生成文字分析报告之前，先按固定设计规范（见 `references/learning-dashboard-template.md`）生成一份 HTML 多维看板，包含总体态势、知识点近况点阵、长期训练曲线、错因矩阵等模块。
- **错题整理与专项练习**：按确认流程（先列错题清单→家长确认→先出组卷说明→家长确认→再生成题目）生成针对性的变式练习题，并与原始作业证据分开存放。

## 使用方法 / How to Use

**触发方式**：家长在对话里提到要处理作业照片、查看学习近况、整理错题，或要生成专项练习时，这个技能会自动被激活（不需要记住具体命令）。常见说法示例：
- "帮我看一下安琳这周的作业照片"（触发 Step 1→2：扫描并批改新作业）
- "安琳最近的学习情况怎么样"/"给我一份学习近况看板"（触发 Step 3→3.5：趋势分析 + 生成可视化看板 + 文字报告）
- "把最近的错题整理一下"（触发 Step 4 第 1 步：生成待确认的错题清单）
- "根据这些错题出一些练习题"（触发 Step 4 后续步骤：先确认组卷说明，再生成题目）

**典型工作流程**（从新作业照片到学习报告）：
1. 把新作业照片按 `科目/YYYYMMDD/图片` 的结构放进归档目录（默认 `{{homework_root}}`，不同设备上可能不同，必要时会向家长确认具体路径）。
2. 请求处理新作业 → 技能扫描、独立批改、记录结果（存入 `.study/records/`）。
3. 请求查看学习近况 → 技能先生成可视化看板（`.study/reports/dashboard-<YYYYMMDD>.html`），再给出文字版趋势分析（`.study/reports/learning-report.md`）。
4. 需要专项练习时，走"错题清单确认 → 组卷说明确认 → 生成练习题"的三段式确认流程，产出存入 `.study/practice/`。

**产物位置一览**：
| 产物 | 路径 |
|---|---|
| 单次作业的独立复核记录（JSON） | `.study/records/` |
| 文字版学习报告 | `.study/reports/learning-report.md` |
| 可视化学习看板（HTML） | `.study/reports/dashboard-<YYYYMMDD>.html` |
| 专项练习题及组卷说明 | `.study/practice/` |
| 待修复的批次（校验失败时） | `.study/incoming/` |

**适用边界**：这个技能只处理已归档的作业照片证据，不会编造没有照片依据的题目、答案或掌握度数字；任何"证据不足"的情况都会被显式标注出来，而不是被悄悄跳过或估算填补。

## Workflow

### Step 1: Scan the archive for new or pending homework photos
- **Mode**: `agentic`
- **Tool**: file-listing / shell or Python execution capability available in the current environment (optionally the bundled `scripts/archive.py scan`/`status`/`pending` commands — see `references/archive-workflow.md`)
- **Input**: `{{homework_root}}`
- **Output**: a list of image paths that are new or marked `needs_followup`, each tagged with subject and archive date
- **Validate**: every returned path sits under a `科目/YYYYMMDD/图片` structure; `.DS_Store`, `._*`, and other hidden metadata are excluded; a folder date is treated only as an archive date, never assumed to be the real assignment date
- **On failure**: if `{{homework_root}}` does not exist or is not a directory, report the exact path checked and stop rather than guessing another location

### Step 2: Independently read, grade, and record each pending question
- **Mode**: `agentic`
- **Tool**: image-reading/vision capability of the current model (the archive helper script never reads image content or grades work)
- **Input**: the pending image list from Step 1
- **Output**: one schema-v1 JSON analysis batch per subject/assignment (see `references/record-schema.md` for the exact required fields and allowed values), covering every question: student's initial answer, teacher's mark, and later correction kept as three distinct fields; the model's own independently solved answer and verdict (`correct`/`incorrect`/`uncertain`/`not_answered`/`excluded`); knowledge points; evidence-backed error types; confidence; and a `review_required` flag
- **Validate**: a visible teacher tick is never treated as proof by itself — independently re-check the visible question and answer. A question whose answer area is genuinely blank — no handwriting, no marks, nothing attempted — defaults to verdict `not_answered`, not `uncertain` and not a guess at what the student might have meant; don't spend time speculating about blank space. Reserve `uncertain` for the different case where the student DID write something but it is illegible, ambiguous, or only partially visible. One mistake is never generalized into a broad "careless" or "weak" label — use specific, evidenced descriptions instead.
- **On failure**: if validation against the schema fails, keep the JSON for repair and report the exact error — never claim a record was archived when it was not
- After producing the JSON, save it under `.study/incoming/`, validate it (`scripts/archive.py validate`), then ingest it (`scripts/archive.py ingest`); original photos are read-only and never edited. Finish by returning a concise Chinese summary: what was processed, which answers were checked, which items need parent review, and where the saved record lives.

### Step 3: Recency-first mastery assessment and root-cause synthesis (learning review mode)
- **Mode**: `agentic`
- **Input**: all prior saved records and reports for the relevant subject/knowledge-point scope
- **Output**: a trend judgment per knowledge point — **"趋向掌握"** when the most recent 2-3 independent, non-ambiguous attempts are correct even if earlier ones were wrong; **"新近反复"** when a run of correct attempts was followed by a newly wrong one; **"仍在波动"** when there is no clear direction; or an explicit "evidence insufficient" statement when the independent sample is too small. Every trend judgment cites its earliest and latest supporting question IDs/dates/photos and the total independent sample count — never a single mastery percentage.
- Also synthesize, at the knowledge-point/report level (not per question, and not for every mistake), a likely root cause behind each pattern of 2-3+ independent recurring errors sharing a knowledge point or error type — stated in specific, evidence-tied language (e.g. "孩子只看时间状语本身，没检查主语人称，导致第三人称单数漏掉" for English, or "孩子能正确列式，但在通分/约分步骤出错，问题在计算执行而非审题思路" for Math), never a vague label like "粗心". When evidence supports more than one plausible cause, or performance swings without a clear pattern, list 2-3 candidate explanations with their evidence and ask the parent to pick one (or "以上都不确定，需要更多观察") instead of forcing a single conclusion; record their choice as parent-confirmed and reuse it in later reviews until new evidence contradicts it.
- **Validate**: a generated-practice result is never silently merged into homework evidence — label its own source whenever it is used as recency evidence.
- **On failure**: if there are too few independent records to support any trend or root-cause claim, say so explicitly rather than guessing.
- This step produces the analysis only (trend labels, cited evidence, root-cause text). Do not write the prose report yet — Step 3.5 must render the visual dashboard from this output first.

### Step 3.5: Render the visual learning-status dashboard before the prose report
- **Mode**: `agentic`
- **Input**: the Step 3 output (trend labels, cited evidence, root-cause synthesis) for the relevant scope
- **Tool**: `load_skill('html_design')` and `load_skill('highcharts')` first, then follow `references/learning-dashboard-template.md` exactly — that file is the fixed design spec (module layout, required data contract, color semantics, Highcharts configuration, and known pitfalls such as `reversedStacks` on the stacked status bar and never placing chart-rendering JavaScript code inside the CSS style block). Do not redesign the page or deviate from the template.
- **Output**: one self-contained HTML file saved to `.study/reports/dashboard-<YYYYMMDD>.html`, built strictly from the real Step 2/3 data per the template's data contract — never from placeholder or invented chart data. This dashboard is generated **every time** a learning-review analysis report is produced, not only when the parent explicitly asks for a "visual" or "图表" summary — it is now the standard first deliverable of a review, with the prose report following and linking to it.
- **Validate**: every number or dot shown in the dashboard must trace back to a real record or a Step 3 trend/root-cause statement; a knowledge point with insufficient evidence renders an explicit "证据不足" state in every module it would otherwise appear in, rather than being silently omitted or faked; generated-practice evidence is never visually merged with homework evidence without a distinguishing marker.
- **On failure**: if Step 3 has not produced trend data for the requested scope, run Step 3 first rather than rendering a dashboard from stale or absent data; if a module's required data is missing for this run, render that module's "证据不足" state and say so in the handoff to the prose report, rather than skipping the module or faking it.
- After the dashboard is saved, continue to the prose report: write the Chinese narrative summary (`.study/reports/learning-report.md`) that references the dashboard file rather than duplicating all of its detail in text.

### Step 4: Error review → confirm-before-generate variant practice workflow
- **Mode**: `agentic`
- **Input**: a parent request to organize mistakes (错题整理) and/or generate targeted practice, scoped by subject, date range, or knowledge point
- **Output**: produced through separate, sequential steps — never skip straight to generating questions from a vague request:
  1. Compile a mistake list grouped by knowledge point (question ID, date, source photo, stem, student's answer, independently verified correct answer, error type, confidence), applying the Step 3 recency-first view (an already-"趋向掌握" point is noted as such, not listed as an open weakness) and attaching the Step 3 root-cause synthesis where it applies. Present this list before generating anything new.
  2. Wait for the parent to confirm or adjust the list, unless they explicitly said to skip confirmation (e.g. "直接出题，不用确认").
  3. Draft a composition brief (组卷指导意见, see `references/practice-composition-brief.md`) — first ask the parent to pick the question count and the sheet split from a few concrete options plus an explicit "AI智能决定" choice for each; only compute an evidence-scaled recommendation when they pick "AI智能决定", otherwise use exactly what they picked. Then fill in the rest of the brief: knowledge-point scope, difficulty gradient, freshness (always newly authored, never a reused original question or an unprovided test bank), question-type mix, assessment principle, time budget, scope boundary, and provenance statement. **This sub-step produces guidance only — a set of instructions describing what the practice set should contain, never the practice set itself.** Not one actual question, stem, option, or answer is written here, not even as a preview or example "to show the idea" — the brief states *how many* questions of *what type* at *what difficulty* on *which knowledge points*, and stops there. Present the brief and let the parent adjust any part of it. Only after the parent confirms the brief (or explicitly waives confirmation) does sub-step 4 begin, and sub-step 4 is the first point at which any real question content may be drafted.
  4. Generate variant questions, each explicitly tied to one confirmed mistake's knowledge point and error type (never generic same-topic practice), consistent with the confirmed brief, noting which original question/error it targets, with verified answers and explanations.
  5. Save the generated set, its targets, and the brief under `.study/practice/`, kept apart from original homework evidence.
  6. Once the parent reports the child's results on the practice set, record that outcome as a new, dated, independent piece of evidence (labeled as generated-practice, not homework) and feed it into the Step 3 recency-first view on the next review.
- **Validate**: the composition brief (sub-step 3) contains zero question text — if a stem, option set, or answer appears anywhere in it, that is a violation of this step and must be removed before presenting it to the parent; every variant question generated later (sub-step 4) maps to a specific confirmed mistake and is consistent with the confirmed brief.
- **On failure**: if the parent has not confirmed the mistake list or brief and did not explicitly ask to skip confirmation, pause and ask rather than proceeding.

## Output

Depending on which step was invoked: (a) a concise Chinese processing summary plus a newly saved, validated JSON record under `.study/records/` and an updated `.study/reports/learning-report.md`; (b) for a learning-review request, the HTML dashboard saved to `.study/reports/dashboard-<YYYYMMDD>.html` (per `references/learning-dashboard-template.md`) followed by the recency-first mastery/trend narrative with cited evidence and, where applicable, a root-cause synthesis (or a parent-choice question when the cause is ambiguous); or (c) a confirmed mistake list, a confirmed composition brief, and a generated variant-practice set saved under `.study/practice/`, kept separate from homework evidence.

## Lessons Learned

### Do
- Always keep the student's initial answer, the teacher's mark, and any later correction as three distinct fields — never collapse them.
- Always cite the exact relative photo path for every question and every trend/root-cause claim.
- Always weight the most recent independent evidence first when judging mastery; state superseded older errors as history, not as an active weakness.
- Always separate per-question `reasoning` from knowledge-point-level root-cause synthesis — they serve different purposes and audiences.
- Always pause for parent confirmation at the mistake-list and composition-brief steps before generating any practice question, unless the parent explicitly waived it.
- Always default a genuinely blank answer area to verdict `not_answered` — don't burn time guessing what an empty space "might have meant", and don't lump it in with `uncertain` (which is for illegible/ambiguous handwriting, a different situation).
- Always render the Step 3.5 dashboard before writing the prose learning-review report, strictly following `references/learning-dashboard-template.md` — it encodes design choices already validated against real feedback (a dot-sequence row reads better than a dense stacked bar for per-attempt history; a single-axis rolling-rate chart reads better than dual-axis scatter+line for long-term trend).

### Don't
- Don't treat a visible teacher tick/mark as proof of correctness without independently re-solving the question.
- Don't generalize a single mistake into "careless" or "doesn't understand the grammar/concept" — describe the specific, evidenced error instead.
- Don't report a mastery percentage, especially from a small or ambiguous sample; report sample size and cite specific evidence instead.
- Don't let AI-generated practice results silently merge into homework evidence, or claim an unprovided test bank/real exam is the source of generated questions.
- Don't skip the confirm-before-generate sequence (mistake list → composition brief → questions) even when the parent's request sounds urgent — ask once, briefly, unless they already said to skip it.
- Don't spend time deliberating over a blank answer area trying to infer intent — it's `not_answered` by default, full stop.
- Don't render the dashboard from invented or estimated data to "fill out" a chart — a knowledge point without enough evidence should show an explicit "证据不足" state in the dashboard, exactly as it would in the text report.
- Don't skip the dashboard and go straight to the prose report for a learning-review request — the dashboard is now a standard part of that output, not an optional extra.
- Don't write any actual question, stem, option, or answer while drafting the composition brief (Step 4 sub-step 3) — the brief is guidance text only (counts, types, difficulty, scope); drafting real content there, even as an example, skips the parent's confirmation checkpoint on the brief itself.

### Common Failures
- **Ambiguous handwriting or sequence**: mark the field null and set `review_required: true` rather than guessing; list it for parent follow-up instead of silently resolving it. (This is distinct from a blank answer area, which defaults to `not_answered` without needing review.)
- **Validation/ingestion failure on a JSON batch**: keep the JSON under `.study/incoming/` for repair and report the exact validation error — never report the batch as archived.
- **Too little evidence for a trend or root cause**: explicitly say evidence is insufficient instead of forcing a "趋向掌握"/"新近反复"/root-cause conclusion.
- **Multiple plausible root causes with no clear signal**: present 2-3 candidates with their evidence and let the parent choose, including an "unsure, need more observation" option.
- **Dashboard chart-rendering code accidentally lands inside the style block during an edit**: the chart silently fails to render with no error shown — always double check that every `Highcharts.chart(...)` call sits inside the single script block near the end of the page body, after the container element it targets already exists in the markup.
- **Stacked horizontal bar chart legend/color order mismatch**: Highcharts' `bar` type reverses stack order by default (`reversedStacks: true`); set it to `false` explicitly whenever the bar's segment order must match the series/legend order (e.g. the dashboard's knowledge-point status distribution bar).

### When to Ask the User
- When a root cause could plausibly be more than one thing, or performance swings without a clear direction.
- Before generating any variant practice question — to confirm the mistake list and the composition brief (unless the parent already said to skip confirmation).
- When the question count or sheet split for a practice set has not been specified — offer concrete options plus "AI智能决定", rather than silently picking a number.
- When a photo or sequence is illegible or ambiguous enough that initial answer, correction, or question content cannot be reliably determined (genuinely blank areas do not need this — those default to `not_answered` automatically).
