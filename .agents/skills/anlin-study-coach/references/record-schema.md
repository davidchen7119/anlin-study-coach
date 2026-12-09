# 作业分析记录 Schema v1

One file represents one subject and one coherent assignment batch. Keep `batch_id` stable only for an unchanged record; use a new ID for a revised analysis. All source paths are relative to the homework root.

`images.processing_status`: `reviewed` or `needs_followup`.

`answer_status`: `original_visible`, `corrected_only`, `ambiguous`, or `not_answered`.

`verdict`: `correct`, `incorrect`, `uncertain`, `not_answered` (legacy compatibility only — do not use for new blank questions), or `excluded`.

`confidence`: `high`, `medium`, or `low`.

`difficulty_level` (optional in legacy records; **recommended on every newly graded question**): `L1`, `L2`, `L3`, `L4`, or `null` — graded against the subject-family L1–L4 rubric in `practice-composition-brief.md` to power recency-first × difficulty-tier dynamic mastery evaluation.

`observations.strength`: `single_observation`, `repeated_in_batch`, or `cross_date`.

Use JSON `null` for unknown answers. Do not infer an initial answer from a correction. Every question must reference one or more paths listed in the same batch's images; every evidence question ID must exist in the batch. Merge repeated views of the same question through `source_paths` and one question ID rather than counting it twice.

Blank-question rule: when a homework question's answer area is genuinely blank (not explicitly crossed out or exempted by the teacher, which uses `verdict="excluded"`), set `answer_status="not_answered"`, `initial_answer=null`, `verdict="incorrect"`, include `"未作答/不会做"` in `error_types`, and set `review_required=false`. Blank questions are treated as mistakes and unable-to-solve items.

This v1 record stores AI-reviewed results, not human confirmation. Reports must state this distinction. Unambiguous original answers (`answer_status="original_visible"`) and clearly blank questions (`answer_status="not_answered"`, judged as `verdict="incorrect"` / unable to solve) both contribute to initial-answer statistics. Exclude corrected-only, ambiguous, uncertain, review-required, and excluded items from that denominator. Do not express these small photo samples as a mastery percentage.

Required top-level fields: schema_version (1), batch_id, analyzed_on (ISO date), subject, archive_dates (array of ISO dates), coverage_note, images (array), questions (array), observations (array), followups (array of strings). Optional: assignment_date (ISO date or null).

Each image entry needs: rel_path (relative to homework root, forward slashes), processing_status, note.

Each question entry needs: question_id (unique in batch), source_paths (array referencing image rel_paths in this batch), locator, stem, initial_answer (nullable), teacher_mark (nullable), correction (nullable), answer_status, verdict, correct_answer (nullable), reasoning, knowledge_points (array), error_types (array), confidence, evidence_note, review_required (boolean). Optional (strongly recommended for all newly graded questions): difficulty_level (`"L1"` | `"L2"` | `"L3"` | `"L4"` | `null`).

Each observation entry needs: knowledge_point, finding, evidence_question_ids (array, must exist in this batch's questions), strength, suggested_next_step. `cross_date` strength requires at least two distinct archive_dates in the batch.
