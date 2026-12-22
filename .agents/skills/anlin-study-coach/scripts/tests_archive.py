from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


MODULE_PATH = Path(__file__).with_name("archive.py")
SPEC = importlib.util.spec_from_file_location("child_archive", MODULE_PATH)
archive = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(archive)


def minimal_record(root: Path, batch_id: str = "math-2026-06-01") -> dict:
    image = root / "数学" / "20260601" / "page.jpg"
    image.parent.mkdir(parents=True, exist_ok=True)
    image.write_bytes(b"fake-jpeg-content")
    return {
        "schema_version": 1,
        "batch_id": batch_id,
        "analyzed_on": "2026-06-02",
        "subject": "数学",
        "archive_dates": ["2026-06-01"],
        "coverage_note": "一页作业",
        "images": [
            {"rel_path": "数学/20260601/page.jpg", "processing_status": "reviewed", "note": "清晰"}
        ],
        "questions": [
            {
                "question_id": "q1",
                "source_paths": ["数学/20260601/page.jpg"],
                "locator": "第1题",
                "stem": "分数计算",
                "initial_answer": "1/2",
                "teacher_mark": None,
                "correction": None,
                "answer_status": "original_visible",
                "verdict": "uncertain",
                "correct_answer": "1/2",
                "reasoning": "图像中的符号不够清晰",
                "knowledge_points": ["分数运算"],
                "error_types": [],
                "confidence": "low",
                "evidence_note": "运算符有歧义",
                "review_required": True,
            }
        ],
        "observations": [],
        "followups": [],
    }


class ArchiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_repeated_scan_and_ingest_are_idempotent(self) -> None:
        record = minimal_record(self.root)
        first_scan = archive.scan_archive(self.root)
        second_scan = archive.scan_archive(self.root)
        self.assertEqual(first_scan["unique_images"], 1)
        self.assertEqual(second_scan["unique_images"], 1)

        normalized = archive.normalize_and_validate_record(self.root, record)
        first_ingest = archive.persist_record(self.root, normalized)
        second_ingest = archive.persist_record(self.root, normalized)
        self.assertFalse(first_ingest["already_ingested"])
        self.assertTrue(second_ingest["already_ingested"])
        self.assertEqual(len(archive.load_records(self.root)), 1)

    def test_identical_content_aliases_are_grouped(self) -> None:
        minimal_record(self.root)
        alias = self.root / "数学" / "20260601" / "copy.jpg"
        alias.write_bytes((self.root / "数学" / "20260601" / "page.jpg").read_bytes())
        result = archive.scan_archive(self.root)
        self.assertEqual(result["discovered_paths"], 2)
        self.assertEqual(result["unique_images"], 1)
        self.assertEqual(result["duplicate_content_paths"], 1)
        self.assertEqual(len(result["images"][0]["rel_paths"]), 2)

    def test_replacement_gets_new_hash_and_old_path_becomes_missing(self) -> None:
        minimal_record(self.root)
        before = archive.scan_archive(self.root)
        old_sha = before["images"][0]["image_sha256"]
        original = self.root / "数学" / "20260601" / "page.jpg"
        original.write_bytes(b"replacement-content")
        after = archive.scan_archive(self.root)
        new_sha = archive.archive_date_from_folder("20260601")
        self.assertNotEqual(old_sha, after["images"][0]["image_sha256"])
        self.assertEqual(after["missing_paths"], 1)
        self.assertEqual(new_sha, "2026-06-01")

    def test_missing_image_is_detected_after_move(self) -> None:
        minimal_record(self.root)
        archive.scan_archive(self.root)
        original = self.root / "数学" / "20260601" / "page.jpg"
        original.unlink()
        next_scan = archive.scan_archive(self.root)
        self.assertEqual(next_scan["unique_images"], 0)
        self.assertEqual(next_scan["missing_paths"], 1)
        status = archive.indexed_images(self.root)
        item = next(iter(status.values()))
        self.assertEqual(item["missing_paths"], ["数学/20260601/page.jpg"])

    def test_validation_failure_does_not_create_archive_records(self) -> None:
        record = minimal_record(self.root)
        record["questions"][0]["source_paths"] = ["数学/20260601/other.jpg"]
        with self.assertRaises(archive.ArchiveError):
            archive.normalize_and_validate_record(self.root, record)
        self.assertFalse((self.root / ".study" / "records").exists())
        self.assertFalse((self.root / ".study" / "learning.db").exists())

    def test_uncertain_answer_is_not_counted_as_initial_correct_or_incorrect(self) -> None:
        record = minimal_record(self.root)
        normalized = archive.normalize_and_validate_record(self.root, record)
        archive.persist_record(self.root, normalized)
        report = archive.render_report(self.root)
        self.assertIn("AI 初判：正确 0 题、错误 0 题", report)
        self.assertIn("不确定或需要复核：1", report)
        self.assertIn("人工确认：0/1", report)
        self.assertNotIn("100%", report)

    def test_changed_batch_content_is_refused(self) -> None:
        record = minimal_record(self.root)
        normalized = archive.normalize_and_validate_record(self.root, record)
        archive.persist_record(self.root, normalized)
        changed = json.loads(json.dumps(record))
        changed["coverage_note"] = "内容发生变化"
        changed_normalized = archive.normalize_and_validate_record(self.root, changed)
        with self.assertRaises(archive.ArchiveError):
            archive.persist_record(self.root, changed_normalized)

    def test_rebuild_preserves_history_when_original_disappears(self) -> None:
        record = minimal_record(self.root)
        archive.persist_record(self.root, archive.normalize_and_validate_record(self.root, record))
        (self.root / "数学" / "20260601" / "page.jpg").unlink()
        (self.root / ".study" / "learning.db").unlink()
        result = archive.database_rebuild(self.root)
        self.assertEqual(result, {"batches": 1, "questions": 1})

    def test_later_review_can_resolve_followup_queue(self) -> None:
        record = minimal_record(self.root)
        archive.scan_archive(self.root)
        record["images"][0]["processing_status"] = "needs_followup"
        first = archive.normalize_and_validate_record(self.root, record)
        archive.persist_record(self.root, first)
        indexed = archive.indexed_images(self.root)
        self.assertEqual(next(iter(indexed.values()))["state"], "needs_followup")
        record["batch_id"] = "math-2026-06-02-followup"
        record["analyzed_on"] = "2026-06-03"
        record["images"][0]["processing_status"] = "reviewed"
        second = archive.normalize_and_validate_record(self.root, record)
        archive.persist_record(self.root, second)
        indexed = archive.indexed_images(self.root)
        self.assertEqual(next(iter(indexed.values()))["state"], "reviewed")

    def test_reanalysis_is_not_counted_as_a_new_independent_attempt(self) -> None:
        record = minimal_record(self.root)
        record["questions"][0]["verdict"] = "incorrect"
        record["questions"][0]["review_required"] = False
        archive.persist_record(self.root, archive.normalize_and_validate_record(self.root, record))
        record["batch_id"] = "math-2026-06-02-recheck"
        record["questions"][0]["verdict"] = "correct"
        record["analyzed_on"] = "2026-06-03"
        archive.persist_record(self.root, archive.normalize_and_validate_record(self.root, record))
        report = archive.render_report(self.root)
        self.assertIn("题目记录条目（含题组，按图片内容与题目位置合并）：1", report)
        self.assertIn("已合并重复分析：1 条", report)
        self.assertIn("AI 初判：正确 1 题、错误 0 题", report)

    def test_inconsistent_answer_status_is_rejected(self) -> None:
        record = minimal_record(self.root)
        record["questions"][0]["answer_status"] = "original_visible"
        record["questions"][0]["initial_answer"] = None
        with self.assertRaises(archive.ArchiveError):
            archive.normalize_and_validate_record(self.root, record)

    def test_cross_date_observation_requires_multiple_archive_dates(self) -> None:
        record = minimal_record(self.root)
        record["observations"] = [{
            "knowledge_point": "分数运算",
            "finding": "待验证",
            "evidence_question_ids": ["q1"],
            "strength": "cross_date",
            "suggested_next_step": "隔日复测",
        }]
        with self.assertRaises(archive.ArchiveError):
            archive.normalize_and_validate_record(self.root, record)

    def test_blank_question_counts_as_incorrect(self) -> None:
        record = minimal_record(self.root)
        record["questions"][0].update(
            {
                "initial_answer": None,
                "answer_status": "not_answered",
                "verdict": "incorrect",
                "error_types": ["未作答/不会做"],
                "reasoning": "答题区完全空白，按错题/不会做处理",
                "confidence": "high",
                "evidence_note": "答题区无笔迹",
                "review_required": False,
            }
        )
        normalized = archive.normalize_and_validate_record(self.root, record)
        archive.persist_record(self.root, normalized)
        report = archive.render_report(self.root)
        self.assertIn("AI 初判：正确 0 题、错误 1 题", report)
        self.assertIn("空白未作答（已计入错题/不会做）：1", report)
        self.assertIn("空白未作答(计错)", report)

    def test_legacy_not_answered_verdict_is_compatible_and_counts_as_incorrect(self) -> None:
        record = minimal_record(self.root)
        record["questions"][0].update(
            {
                "initial_answer": None,
                "answer_status": "not_answered",
                "verdict": "not_answered",
                "error_types": [],
                "confidence": "high",
                "review_required": False,
            }
        )
        normalized = archive.normalize_and_validate_record(self.root, record)
        archive.persist_record(self.root, normalized)
        report = archive.render_report(self.root)
        self.assertIn("AI 初判：正确 0 题、错误 1 题", report)
        self.assertIn("空白未作答（已计入错题/不会做）：1", report)

    def test_blank_question_cannot_be_marked_correct(self) -> None:
        record = minimal_record(self.root)
        record["questions"][0].update(
            {
                "initial_answer": None,
                "answer_status": "not_answered",
                "verdict": "correct",
                "review_required": False,
            }
        )
        with self.assertRaises(archive.ArchiveError):
            archive.normalize_and_validate_record(self.root, record)

    def test_stat_fast_path_reuses_hash_and_full_verify_rehashes(self) -> None:
        minimal_record(self.root)
        first = archive.scan_archive(self.root)
        self.assertEqual(first["hashed_paths"], 1)
        self.assertEqual(first["hash_reused_paths"], 0)
        second = archive.scan_archive(self.root)
        self.assertEqual(second["hashed_paths"], 0)
        self.assertEqual(second["hash_reused_paths"], 1)
        verified = archive.scan_archive(self.root, full_verify=True)
        self.assertEqual(verified["hashed_paths"], 1)
        self.assertEqual(verified["hash_reused_paths"], 0)

    def test_year_grouped_photo_directory_year_bucket_and_reserved_output_dir(self) -> None:
        nested = self.root / "科学" / "2027" / "20270905" / "lab.jpg"
        nested.parent.mkdir(parents=True, exist_ok=True)
        nested.write_bytes(b"science-lab-photo")
        # Reserved visible output dir must never be scanned as a subject even if it contains dated folders
        ignored = self.root / archive.VISIBLE_OUTPUT_DIR / "20270905" / "preview.png"
        ignored.parent.mkdir(parents=True, exist_ok=True)
        ignored.write_bytes(b"not-a-subject-photo")

        scanned = archive.scan_archive(self.root)
        self.assertEqual(scanned["unique_images"], 1)
        self.assertEqual(scanned["images"][0]["subject"], "科学")
        self.assertEqual(scanned["images"][0]["archive_date"], "2027-09-05")

        record = {
            "schema_version": 1,
            "batch_id": "sci-2027-09-05",
            "analyzed_on": "2027-09-06",
            "subject": "科学",
            "archive_dates": ["2027-09-05"],
            "coverage_note": "初一科学实验作业",
            "images": [{"rel_path": "科学/2027/20270905/lab.jpg", "processing_status": "reviewed", "note": "清晰"}],
            "questions": [
                {
                    "question_id": "q1",
                    "source_paths": ["科学/2027/20270905/lab.jpg"],
                    "locator": "第1题",
                    "stem": "电路串联识别",
                    "initial_answer": "串联",
                    "teacher_mark": "√",
                    "correction": None,
                    "answer_status": "original_visible",
                    "verdict": "correct",
                    "correct_answer": "串联",
                    "reasoning": "正确",
                    "knowledge_points": ["串并联电路"],
                    "error_types": [],
                    "confidence": "high",
                    "evidence_note": "清晰",
                    "review_required": False,
                }
            ],
            "observations": [],
            "followups": [],
        }
        res = archive.persist_record(self.root, archive.normalize_and_validate_record(self.root, record))
        self.assertEqual(res["record_path"], self.root / ".study" / "records" / "2027" / "sci-2027-09-05.json")
        self.assertTrue(res["record_path"].exists())

    def test_cold_archived_year_prevents_missing_alerts_and_keeps_history(self) -> None:
        record = minimal_record(self.root)
        archive.scan_archive(self.root)
        archive.persist_record(self.root, archive.normalize_and_validate_record(self.root, record))
        profile_path = self.root / ".study" / "profile.json"
        profile_path.write_text(json.dumps({"cold_archived_years": ["2026"]}, ensure_ascii=False), encoding="utf-8")
        (self.root / "数学" / "20260601" / "page.jpg").unlink()
        after = archive.scan_archive(self.root)
        self.assertEqual(after["missing_paths"], 0)
        self.assertEqual(after["cold_archived_paths"], 1)
        summary = archive.build_summary(self.root, subject="数学")
        self.assertEqual(summary["scope"]["filtered_batches"], 1)
        self.assertEqual(summary["queue_status"]["cold_archived_paths"], 1)

    def test_close_followup_resolves_without_new_batch(self) -> None:
        record = minimal_record(self.root)
        archive.scan_archive(self.root)
        record["images"][0]["processing_status"] = "needs_followup"
        archive.persist_record(self.root, archive.normalize_and_validate_record(self.root, record))
        self.assertEqual(next(iter(archive.indexed_images(self.root).values()))["state"], "needs_followup")
        archive.close_followup_image(self.root, "数学/20260601/page.jpg", "家长确认跳过此模糊页")
        self.assertEqual(next(iter(archive.indexed_images(self.root).values()))["state"], "reviewed")

    def test_ingest_no_report_and_visible_report_mirror(self) -> None:
        record = minimal_record(self.root)
        archive.persist_record(self.root, archive.normalize_and_validate_record(self.root, record), write_report=False)
        self.assertFalse((self.root / ".study" / "reports" / "learning-report.md").exists())
        self.assertFalse((self.root / archive.VISIBLE_OUTPUT_DIR / "learning-report.md").exists())
        written = archive.write_report_outputs(self.root, include_visible=True)
        self.assertTrue(written["internal"].exists())
        self.assertTrue(written["visible"].exists())
        visible_text = written["visible"].read_text(encoding="utf-8")
        self.assertIn("](<../数学/20260601/page.jpg>)", visible_text)

    def test_build_summary_aggregates_trends_errors_and_doubtful_items(self) -> None:
        # Batch 1: 1 blank error on KP-A, 1 correct on KP-B
        b1 = minimal_record(self.root, batch_id="math-2026-06-01")
        b1["questions"] = [
            {
                "question_id": "q1",
                "source_paths": ["数学/20260601/page.jpg"],
                "locator": "第1题",
                "stem": "空白应用题",
                "initial_answer": None,
                "teacher_mark": None,
                "correction": None,
                "answer_status": "not_answered",
                "verdict": "incorrect",
                "correct_answer": "30",
                "reasoning": "空白判错",
                "knowledge_points": ["单位1应用题"],
                "error_types": ["未作答/不会做"],
                "confidence": "high",
                "evidence_note": "空白",
                "review_required": False,
            },
            {
                "question_id": "q2",
                "source_paths": ["数学/20260601/page.jpg"],
                "locator": "第2题",
                "stem": "小数简算1",
                "initial_answer": "10",
                "teacher_mark": "√",
                "correction": None,
                "answer_status": "original_visible",
                "verdict": "correct",
                "correct_answer": "10",
                "reasoning": "正确",
                "knowledge_points": ["小数简算"],
                "error_types": [],
                "confidence": "high",
                "evidence_note": "清晰",
                "review_required": False,
            },
        ]
        archive.persist_record(self.root, archive.normalize_and_validate_record(self.root, b1), write_report=False)

        # Batch 2: 1 correct on KP-B (now mastered), 1 doubtful on KP-C
        img2 = self.root / "数学" / "20260608" / "page2.jpg"
        img2.parent.mkdir(parents=True, exist_ok=True)
        img2.write_bytes(b"page2-bytes")
        b2 = {
            "schema_version": 1,
            "batch_id": "math-2026-06-08",
            "analyzed_on": "2026-06-08",
            "subject": "数学",
            "archive_dates": ["2026-06-08"],
            "coverage_note": "第2周",
            "images": [{"rel_path": "数学/20260608/page2.jpg", "processing_status": "needs_followup", "note": "含模糊题"}],
            "questions": [
                {
                    "question_id": "q1",
                    "source_paths": ["数学/20260608/page2.jpg"],
                    "locator": "第1题",
                    "stem": "小数简算2",
                    "initial_answer": "20",
                    "teacher_mark": "√",
                    "correction": None,
                    "answer_status": "original_visible",
                    "verdict": "correct",
                    "correct_answer": "20",
                    "reasoning": "正确",
                    "knowledge_points": ["小数简算"],
                    "error_types": [],
                    "confidence": "high",
                    "evidence_note": "清晰",
                    "review_required": False,
                },
                {
                    "question_id": "q2",
                    "source_paths": ["数学/20260608/page2.jpg"],
                    "locator": "第2题",
                    "stem": "模糊圆周长",
                    "initial_answer": None,
                    "teacher_mark": "？",
                    "correction": None,
                    "answer_status": "ambiguous",
                    "verdict": "uncertain",
                    "correct_answer": "25.7",
                    "reasoning": "涂改模糊",
                    "knowledge_points": ["圆的周长"],
                    "error_types": [],
                    "confidence": "low",
                    "evidence_note": "涂改遮挡",
                    "review_required": True,
                },
            ],
            "observations": [],
            "followups": [],
        }
        archive.persist_record(self.root, archive.normalize_and_validate_record(self.root, b2), write_report=False)

        summary = archive.build_summary(self.root, subject="数学", weeks=8)
        self.assertEqual(summary["totals"]["correct"], 2)
        self.assertEqual(summary["totals"]["incorrect"], 1)
        self.assertEqual(summary["totals"]["blank_as_incorrect"], 1)
        self.assertEqual(summary["totals"]["doubtful_items"], 1)
        self.assertIn("小数简算", summary["mastered_kps_excluded_by_default"])
        self.assertEqual(summary["weekly_error_matrix"]["error_series"]["未作答/不会做"], [1])
        self.assertEqual(len(summary["active_mistakes_by_kp"]), 1)
        self.assertEqual(summary["active_mistakes_by_kp"][0]["knowledge_point"], "单位1应用题")

    def test_tiered_dynamic_mastery_recency_and_difficulty_ladder(self) -> None:
        # 1. Early errors at L1/L2, then 3 consecutive L2 passes => L2 mastered (flipped to 趋向掌握!)
        res_flipped = archive.classify_tiered_mastery(
            [
                {"val": 0, "difficulty_level": "L1"},
                {"val": 0, "difficulty_level": "L2"},
                {"val": 1, "difficulty_level": "L2"},
                {"val": 1, "difficulty_level": "L2"},
                {"val": 1, "difficulty_level": "L2"},
            ]
        )
        self.assertEqual(res_flipped["candidate_trend"], "趋向掌握")
        self.assertEqual(res_flipped["highest_mastered_tier"], "L2")
        self.assertIsNone(res_flipped["blocking_tier"])
        self.assertTrue(res_flipped["exclude_as_fully_mastered"])

        # 2. Only L1 mastered (no L2 attempts yet) => NOT excluded as fully mastered!
        res_l1_only = archive.classify_tiered_mastery(
            [
                {"val": 1, "difficulty_level": "L1"},
                {"val": 1, "difficulty_level": "L1"},
                {"val": 1, "difficulty_level": "L1"},
            ]
        )
        self.assertEqual(res_l1_only["highest_mastered_tier"], "L1")
        self.assertFalse(res_l1_only["exclude_as_fully_mastered"])
        self.assertIn("L2", res_l1_only["tier_mastery"])

        # 3. L1 mastered, but stuck on L2 => 仍在波动, blocking_tier = L2
        res_stuck_l2 = archive.classify_tiered_mastery(
            [
                {"val": 1, "difficulty_level": "L1"},
                {"val": 1, "difficulty_level": "L1"},
                {"val": 1, "difficulty_level": "L1"},
                {"val": 0, "difficulty_level": "L2"},
                {"val": 0, "difficulty_level": "L2"},
            ]
        )
        self.assertEqual(res_stuck_l2["candidate_trend"], "仍在波动")
        self.assertEqual(res_stuck_l2["highest_mastered_tier"], "L1")
        self.assertEqual(res_stuck_l2["blocking_tier"], "L2")
        self.assertFalse(res_stuck_l2["exclude_as_fully_mastered"])

        # 4. L2 mastered, then difficulty steps up to L3 and misses => NOT false relapse! L2 still mastered, L3 advancing
        res_l3_ceiling = archive.classify_tiered_mastery(
            [
                {"val": 1, "difficulty_level": "L2"},
                {"val": 1, "difficulty_level": "L2"},
                {"val": 1, "difficulty_level": "L2"},
                {"val": 0, "difficulty_level": "L3"},
            ]
        )
        self.assertEqual(res_l3_ceiling["candidate_trend"], "趋向掌握")
        self.assertEqual(res_l3_ceiling["highest_mastered_tier"], "L2")
        self.assertEqual(res_l3_ceiling["blocking_tier"], "L3")
        self.assertIsNone(res_l3_ceiling["relapsed_tier"])
        self.assertTrue(res_l3_ceiling["exclude_as_fully_mastered"])

        # 5. L2 mastered, then slips on L2 => TRUE relapse (新近反复) while L1 stays solid!
        res_l2_relapse = archive.classify_tiered_mastery(
            [
                {"val": 1, "difficulty_level": "L2"},
                {"val": 1, "difficulty_level": "L2"},
                {"val": 1, "difficulty_level": "L2"},
                {"val": 0, "difficulty_level": "L2"},
            ]
        )
        self.assertEqual(res_l2_relapse["candidate_trend"], "新近反复")
        self.assertEqual(res_l2_relapse["relapsed_tier"], "L2")
        self.assertEqual(res_l2_relapse["highest_mastered_tier"], "L1")
        self.assertFalse(res_l2_relapse["exclude_as_fully_mastered"])

    def test_invalid_difficulty_level_is_rejected(self) -> None:
        record = minimal_record(self.root)
        record["questions"][0]["difficulty_level"] = "L5"
        with self.assertRaises(archive.ArchiveError):
            archive.normalize_and_validate_record(self.root, record)

    def test_dynamic_mastery_difficulty_stratification_and_ceiling_caps(self) -> None:
        # 1. Passing ONLY L1 drills (even 100%) MUST cap at 75% because L2+ are unverified.
        l1_only = archive.compute_dynamic_mastery_score(
            [{"date": "2026-12-20", "val": 1, "difficulty_level": "L1"} for _ in range(10)],
            reference_date="2026-12-20",
        )
        self.assertEqual(l1_only["raw_tier_score"], 100)
        self.assertEqual(l1_only["dynamic_score"], 75)
        self.assertTrue(l1_only["capped_by_unverified_tier"])
        self.assertEqual(l1_only["highest_verified_tier"], "L1")

        # 2. Acing L1-L3 and missing an L4 bonus keeps dynamic score high (90%), not collapsed.
        l4_bonus_miss = archive.compute_dynamic_mastery_score(
            [
                {"date": "2026-12-20", "val": 1, "difficulty_level": "L1"},
                {"date": "2026-12-20", "val": 1, "difficulty_level": "L2"},
                {"date": "2026-12-20", "val": 1, "difficulty_level": "L3"},
                {"date": "2026-12-20", "val": 0, "difficulty_level": "L4"},
            ],
            reference_date="2026-12-20",
        )
        self.assertEqual(l4_bonus_miss["dynamic_score"], 90)
        self.assertFalse(l4_bonus_miss["capped_by_unverified_tier"])
        self.assertEqual(l4_bonus_miss["highest_verified_tier"], "L4")

    def test_dynamic_mastery_recency_decay_and_superseded_recovery(self) -> None:
        # Early mistakes 25-30 days ago followed by recent L2 passes dynamically recover much higher than flat 50%.
        recovering = archive.compute_dynamic_mastery_score(
            [
                {"date": "2026-11-20", "val": 0, "difficulty_level": "L2"},
                {"date": "2026-11-22", "val": 0, "difficulty_level": "L2"},
                {"date": "2026-11-25", "val": 0, "difficulty_level": "L2"},
                {"date": "2026-12-18", "val": 1, "difficulty_level": "L2"},
                {"date": "2026-12-19", "val": 1, "difficulty_level": "L2"},
                {"date": "2026-12-20", "val": 1, "difficulty_level": "L2"},
            ],
            reference_date="2026-12-20",
            superseded_max_rank=2,
            superseded_before_date="2026-12-20",
        )
        self.assertEqual(recovering["flat_accuracy"], 50)
        self.assertEqual(recovering["superseded_error_count"], 3)
        self.assertGreaterEqual(recovering["raw_tier_score"], 90)
        self.assertEqual(recovering["dynamic_score"], 88)  # capped at L2 max 88%

        # Conversely, recent mistakes after old passes pull dynamic mastery DOWN well below flat 50%.
        slipping = archive.compute_dynamic_mastery_score(
            [
                {"date": "2026-11-20", "val": 1, "difficulty_level": "L2"},
                {"date": "2026-11-22", "val": 1, "difficulty_level": "L2"},
                {"date": "2026-11-25", "val": 1, "difficulty_level": "L2"},
                {"date": "2026-12-18", "val": 0, "difficulty_level": "L2"},
                {"date": "2026-12-19", "val": 0, "difficulty_level": "L2"},
                {"date": "2026-12-20", "val": 0, "difficulty_level": "L2"},
            ],
            reference_date="2026-12-20",
        )
        self.assertEqual(slipping["flat_accuracy"], 50)
        self.assertLessEqual(slipping["dynamic_score"], 20)

    def test_classify_error_severity_five_levels(self) -> None:
        self.assertEqual(archive.classify_error_severity({"val": 1, "verdict": "correct"})[:2], (1.0, "ok"))
        self.assertEqual(
            archive.classify_error_severity({"val": 0, "verdict": "incorrect", "error_types": ["抄错数字"]})[:2],
            (0.75, "mild"),
        )
        self.assertEqual(
            archive.classify_error_severity({"val": 0, "verdict": "incorrect", "error_types": ["漏填表格"]})[:2],
            (0.50, "mod"),
        )
        self.assertEqual(
            archive.classify_error_severity(
                {"val": 0, "verdict": "incorrect", "error_types": ["圆面积公式与周长公式混淆"]}
            )[:2],
            (0.15, "heavy"),
        )
        self.assertEqual(
            archive.classify_error_severity(
                {"val": 0, "verdict": "incorrect", "answer_status": "not_answered", "is_blank": True, "error_types": ["未作答/不会做"]}
            )[:2],
            (0.0, "blank"),
        )

    def test_four_tier_ladder_untested_high_tiers_and_sample_accumulation(self) -> None:
        # 1. High-volume L1-only lights L1 near 1.0, while L2-L4 stay visibly untested (0).
        l1_only = archive.compute_four_tier_ladder(
            [{"date": "2026-12-20", "val": 1, "difficulty_level": "L1"} for _ in range(30)],
            reference_date="2026-12-20",
        )
        self.assertEqual(l1_only["level"], 1.0)
        self.assertTrue(l1_only["segs"][0]["tested"])
        self.assertGreaterEqual(l1_only["segs"][0]["v"], 95)
        for seg in l1_only["segs"][1:]:
            self.assertFalse(seg["tested"])
            self.assertEqual(seg["v"], 0)

        # 2. Small sample 4/4 (0 errors) stays blue-accumulating (pureOk=True, v < 80), not fake 100%.
        small_pure = archive.compute_four_tier_ladder(
            [{"date": "2026-12-20", "val": 1, "difficulty_level": "L2"} for _ in range(4)],
            reference_date="2026-12-20",
        )
        self.assertEqual(small_pure["inlineBadge"]["k"], "blue")
        self.assertTrue(small_pure["segs"][1]["pureOk"])
        self.assertLess(small_pure["segs"][1]["v"], 80)

    def test_four_tier_ladder_severity_distinction_and_per_tier_pure_ok(self) -> None:
        # 1. Minor copy typo causes far less ladder drop than blank/unsolved mistakes.
        base_ok = [{"date": "2026-12-20", "val": 1, "difficulty_level": "L2"} for _ in range(6)]
        mild_case = archive.compute_four_tier_ladder(
            base_ok + [
                {"date": "2026-12-20", "val": 0, "difficulty_level": "L2", "error_types": ["抄错数字"]},
                {"date": "2026-12-20", "val": 0, "difficulty_level": "L2", "error_types": ["约分未最简"]},
            ],
            reference_date="2026-12-20",
        )
        blank_case = archive.compute_four_tier_ladder(
            base_ok + [
                {"date": "2026-12-20", "val": 0, "difficulty_level": "L2", "is_blank": True, "error_types": ["未作答/不会做"]},
                {"date": "2026-12-20", "val": 0, "difficulty_level": "L2", "is_blank": True, "error_types": ["未作答/不会做"]},
            ],
            reference_date="2026-12-20",
        )
        self.assertGreater(mild_case["level"], blank_case["level"])
        self.assertEqual(mild_case["inlineBadge"]["t"], "0 概念错")
        self.assertEqual(blank_case["sev"]["blank"], 2)

        # 2. Per-tier pureOk: L2 typo + L3 1/1 keeps L3 pureOk=True (blue accumulating, never red!).
        mixed = archive.compute_four_tier_ladder(
            base_ok + [
                {"date": "2026-12-20", "val": 0, "difficulty_level": "L2", "error_types": ["抄错数字"]},
                {"date": "2026-12-20", "val": 1, "difficulty_level": "L3"},
            ],
            reference_date="2026-12-20",
        )
        l3_seg = mixed["segs"][2]
        self.assertTrue(l3_seg["tested"])
        self.assertTrue(l3_seg["pureOk"])
        self.assertEqual(l3_seg["directN"], 1)

    def test_exam_score_bridge_full_and_partial_coverage(self) -> None:
        # 1. Single block decomposition strictly conserves total points: proven + risk + unv == exam_pts
        ld = archive.compute_four_tier_ladder(
            [{"date": "2026-12-20", "val": 1, "difficulty_level": "L2"} for _ in range(8)]
            + [{"date": "2026-12-20", "val": 0, "difficulty_level": "L2", "error_types": ["概念公式混淆"]} for _ in range(2)],
            reference_date="2026-12-20",
        )
        pts = archive.compute_block_exam_points(20, ld)
        self.assertAlmostEqual(pts["provenPts"] + pts["riskPts"] + pts["unvPts"], 20.0, places=1)
        self.assertGreater(pts["riskPts"], 0.0)
        # Untested block puts 100% into unvPts with 0 risk
        empty_pts = archive.compute_block_exam_points(30, None)
        self.assertEqual(empty_pts, {"provenPts": 0.0, "riskPts": 0.0, "unvPts": 30.0})

        # 2. Full 100-pt coverage: estScore == 100 - risk
        full_bridge = archive.compute_exam_score_bridge(
            [
                {"name": "圆与扇形", "pts": 40, "cur": 2.0, "provenPts": 25.0, "riskPts": 10.0, "unvPts": 5.0},
                {"name": "分数运算", "pts": 60, "cur": 2.5, "provenPts": 45.0, "riskPts": 5.0, "unvPts": 10.0},
            ]
        )
        self.assertEqual(full_bridge["coveredPts"], 100.0)
        self.assertEqual(full_bridge["risk"], 15.0)
        self.assertEqual(full_bridge["estScore"], 85.0)

        # 3. Partial 70-pt coverage (e.g., English missing 30-pt Listening): scales strictly over 70 covered pts!
        partial_bridge = archive.compute_exam_score_bridge(
            [
                {"name": "笔试板块", "pts": 70, "cur": 1.6, "provenPts": 33.4, "riskPts": 6.8, "unvPts": 29.8},
                {"name": "小学英语听力", "pts": 30, "cur": None, "provenPts": 0.0, "riskPts": 0.0, "unvPts": 30.0},
            ]
        )
        self.assertEqual(partial_bridge["coveredPts"], 70.0)
        self.assertEqual(partial_bridge["estScore"], 90.3)
        self.assertEqual(partial_bridge["ceiling"], 93.2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
