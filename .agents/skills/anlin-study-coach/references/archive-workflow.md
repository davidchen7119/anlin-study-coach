# 本地档案工作流程（多年期增量留存与跨设备迁移规范）

The helper lives in `scripts/archive.py`. Use the Python runtime available on the current machine; it uses only the standard library.

## 1. 兼容的照片归档目录结构

Supports BOTH flat and year-grouped structures under `{{homework_root}}`:
- `<科目>/<YYYYMMDD>/<图片>`（例如 `数学/20261207/page1.jpg`）
- `<科目>/<YYYY>/<YYYYMMDD>/<图片>`（多年归档推荐，例如 `科学/2027/20270905/lab.jpg`）

The visible non-hidden output folder `{{homework_root}}/学习报告与组卷/` is explicitly reserved and never scanned as a subject.

## 2. 增量扫描与防重复读图

For the default folder (adjust `$root` to the actual `homework_root` on this machine):

```powershell
$root = 'E:\安琳作业照片'
$helper = Join-Path $root '.study_core\anlin-study-coach\scripts\archive.py'
python $helper --root $root scan --json
python $helper --root $root status --json
python $helper --root $root pending --json
```

- **Stat fast-path + SHA-256**: `scan` reuses cached `image_sha256` whenever `(rel_path, size_bytes, mtime_ns)` is unchanged, making multi-year archives with thousands of photos scan in milliseconds. Pass `--full-verify` after copying to a new drive if you want a full byte-level integrity re-hash.
- **Zero vision re-reading**: `pending` returns ONLY `new` and unresolved `needs_followup` images. Once an image's SHA-256 is marked `reviewed` (or closed via `close-followup`), it is never re-read by the vision model — even if copied to another folder or transferred to a new computer.
- Filter pending work with `--subject 数学` (or any discovered subject such as `英语`, `语文`, `科学`, `物理`, etc.) or `--date 2026-11-18`. Before reading or grading any photos, dynamically list discovered pending subjects and confirm with the parent which subject(s) or all subjects to check (unless already specified).

## 3. 批改校验、按年留存入库与延迟输出

Read pending images with the model's vision capability (the helper never reads image content). Any genuinely blank answer area (not teacher-exempted) must be recorded as `answer_status="not_answered"`, `initial_answer=null`, `verdict="incorrect"`, `error_types` containing `"未作答/不会做"`, and `review_required=false`.

Save one complete schema-v1 analysis JSON to `.study/incoming/<batch-id>.json`. Validate, then ingest with **`--no-report`** so recognized text evidence is permanently retained under `.study/records/<YYYY>/<batch-id>.json` and indexed in `.study/learning.db` BEFORE asking the parent whether to output the deliverable bundle:

```powershell
python $helper --root $root validate "$root\.study\incoming\<batch-id>.json"
python $helper --root $root ingest "$root\.study\incoming\<batch-id>.json" --no-report
```

If the parent resolves or decides to skip a blurry/ambiguous `needs_followup` image without re-analyzing it, close it cleanly so it stops reappearing:

```powershell
python $helper --root $root close-followup --image "数学/20261207/page1.jpg" --note "家长确认跳过涂改页"
```

## 4. 本地紧凑聚合（防多年历史撑爆大模型上下文）与可见输出

Before generating trends, dashboards, reports, or composition briefs, run `summary --json` instead of reading dozens/hundreds of historical raw JSON files:

```powershell
python $helper --root $root summary --subject 数学 --weeks 8 --json
# Optional semester/grade cutoff:
python $helper --root $root summary --subject 数学 --since 2026-09-01 --weeks 8 --json
```

When the parent confirms output (all 3 deliverables in one shot, or dashboard + report):
- Run `python $helper --root $root report` — automatically updates `.study/reports/learning-report.md` AND mirrors a portable copy to the non-hidden visible directory **`{{homework_root}}/学习报告与组卷/learning-report.md`** (with working relative photo links).
- Save `dashboard-<YYYYMMDD>.html` and `brief-<YYYYMMDD>-<subject>.md` into **`{{homework_root}}/学习报告与组卷/`** and mirror them to `.study/reports/` & `.study/practice/`.

## 5. 长期保存、冷热分离与跨设备迁移

- **Source of truth**: pure UTF-8 text files under `.study/records/<YYYY>/`, `.study/manifest.json`, `.study/profile.json`, and `.study/followup_resolutions.json` using root-relative POSIX paths only. Copying the whole directory to another Mac/Windows machine/NAS works immediately.
- **SQLite recovery**: if `.study/learning.db` is missing or conflicted during cloud sync, run `python $helper --root $root rebuild` to reconstruct it losslessly from immutable records.
- **Cold archiving old photo years**: to free disk space after several years, move older photo folders (e.g. `2026/`) to an external archive drive and add `"2026"` to `"cold_archived_years"` in `.study/profile.json`. `scan` marks those moved paths as `cold_archived` (zero false missing alerts) while retaining 100% of their historical analysis records and trend data.
- **Strict archive boundary**: `学习报告与组卷/` and `.study/practice/` are output-only directories strictly ignored by scanning and mastery evaluation; recency-first × difficulty-tier (`L1–L4`) dynamic mastery assessment is computed solely from archived homework/exam photos.
