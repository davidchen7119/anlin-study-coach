# 本地档案工作流程

The helper lives in `scripts/archive.py`. Use the Python runtime available on the current machine; it uses only the standard library.

For the default folder (adjust `$root` to the actual homework_root on this machine):

```powershell
$root = 'E:\安琳作业照片'
$helper = Join-Path $root '.study_core\anlin-study-coach\scripts\archive.py'
python $helper --root $root scan --json
python $helper --root $root status --json
python $helper --root $root pending --json
```

Filter pending work with `--subject 数学` (or any subject folder present under `{{homework_root}}`, such as `英语`, `语文`, `科学`, `物理`, etc.) or `--date 2026-11-18`. Before reading or grading any photos, dynamically list the discovered subjects and confirm with the parent which subject(s) or all subjects to check (unless the parent already specified the subject scope in the current turn), then pass `--subject` accordingly or process all subjects. Dates are ISO format in output. Scan is read-only with respect to source images; it updates only the archive index. It excludes macOS sidecars and recognizes content by SHA-256 so aliases of identical bytes are not independent questions.

Read pending images with the model's image-viewing capability. The helper cannot see image content. When there are many images, process one subject/date batch at a time to keep every judgment auditable. Any genuinely blank answer area (not teacher-exempted) must be recorded as `answer_status="not_answered"`, `initial_answer=null`, `verdict="incorrect"`, `error_types` containing `"未作答/不会做"`, and `review_required=false`.

Save one complete schema-v1 analysis JSON to `.study/incoming/<batch-id>.json`. Validate before ingestion:

```powershell
python $helper --root $root validate "$root\.study\incoming\<batch-id>.json"
python $helper --root $root ingest "$root\.study\incoming\<batch-id>.json"
python $helper --root $root report
```

After ingesting a newly checked homework batch, do not stop at `learning-report.md` — always run Step 3 (recency-first trend & root-cause update) and Step 3.5 to mandatorily generate/update the HTML multi-dimensional dashboard `.study/reports/dashboard-<YYYYMMDD>.html`.

The exact required fields and permitted values are in [record-schema.md](record-schema.md). `ingest` must validate the entire record before writing; do not hand-edit database rows. Analysis JSON and generated reports are local records. Do not delete them when rebuilding the query database.

If the SQLite query cache is missing or needs recovery, run `rebuild`; it reconstructs the cache from the manifest and immutable analysis records. A missing source photo must stay explicitly missing while its historical analysis remains available. Do not interpret cache recovery as new homework or a new attempt.

For learning review, call `report` first and read the immutable records under `.study/records/` for question-level evidence. Keep practice composition briefs (under `.study/practice/`, brief-only — no generated questions) and any later external practice results distinct from original homework evidence.
