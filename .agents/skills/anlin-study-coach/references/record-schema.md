# 作业分析记录 Schema v1

One file represents one subject and one coherent assignment batch. Keep `batch_id` stable only for an unchanged record; use a new ID for a revised analysis. All source paths are relative to the homework root.

```json
{
  "schema_version": 1,
  "batch_id": "math-2026-11-18-v1",
  "analyzed_on": "2026-11-18",
  "subject": "数学",
  "archive_dates": ["2026-11-18"],
  "assignment_date": null,
  "coverage_note": "实际检查范围与缺页情况",
  "images": [
    {
      "rel_path": "数学/20261118/IMG_9784.jpg",
      "processing_status": "reviewed",
      "note": "清晰度、页面完整性或需要跟进的说明"
    }
  ],
  "questions": [
    {
      "question_id": "math-2026-11-18-v1-q1",
      "source_paths": ["数学/20261118/IMG_9784.jpg"],
      "locator": "第30页第4题第(1)小题",
      "stem": "题目文字；看不清处明确标出",
      "initial_answer": null,
      "teacher_mark": null,
      "correction": null,
      "answer_status": "ambiguous",
      "verdict": "uncertain",
      "correct_answer": null,
      "reasoning": "判题依据或不确定原因",
      "knowledge_points": ["具体知识点"],
      "error_types": [],
      "confidence": "low",
      "evidence_note": "可见笔迹及位置等证据",
      "review_required": true
    }
  ],
  "observations": [
    {
      "knowledge_point": "具体知识点",
      "finding": "只描述当前样本支持的发现",
      "evidence_question_ids": ["math-2026-11-18-v1-q1"],
      "strength": "single_observation",
      "suggested_next_step": "下一步验证方式"
    }
  ],
  "followups": ["需要家长确认的问题"]
}
```

`images.processing_status`: `reviewed` or `needs_followup`.

`answer_status`: `original_visible`, `corrected_only`, `ambiguous`, or `not_answered`.

`verdict`: `correct`, `incorrect`, `uncertain`, `not_answered`, or `excluded`.

`confidence`: `high`, `medium`, or `low`.

`observations.strength`: `single_observation`, `repeated_in_batch`, or `cross_date`.

Use JSON `null` for unknown answers. Do not infer an initial answer from a correction. Every question must reference one or more paths listed in the same batch's images; every evidence question ID must exist in the batch. Merge repeated views of the same question through `source_paths` and one question ID rather than counting it twice.

This v1 record stores AI-reviewed results, not human confirmation. Reports must state this distinction. Only unambiguous original answers may contribute to initial-answer statistics. Exclude corrected-only, ambiguous, uncertain, review-required, not-answered, and excluded items from that denominator. Do not express these small photo samples as a mastery percentage.

