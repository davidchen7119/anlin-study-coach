#!/usr/bin/env python3
"""Local, image-grounded learning archive for the the child study workflow.

This tool inventories and stores model-produced analysis. It does not perform
OCR, read images, grade homework, or infer mastery.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import tempfile
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable


SCHEMA_VERSION = 1
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
DATE_COMPACT = re.compile(r"^\d{8}$")
DATE_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
YEAR_DIR = re.compile(r"^\d{4}$")
BATCH_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,79}$")
VISIBLE_OUTPUT_DIR = "学习报告与组卷"
RESERVED_TOP_DIRS = {VISIBLE_OUTPUT_DIR}
QUESTION_STATUSES = {"original_visible", "corrected_only", "ambiguous", "not_answered"}
VERDICTS = {"correct", "incorrect", "uncertain", "not_answered", "excluded"}
DIFFICULTY_LEVELS = ("L1", "L2", "L3", "L4")
DIFFICULTY_RANK = {"L1": 1, "L2": 2, "L3": 3, "L4": 4}
DIFFICULTY_LABELS = {
    "L1": "L1 基础保底",
    "L2": "L2 校内主力",
    "L3": "L3 校内拉分",
    "L4": "L4 思维拓展",
}
DYNAMIC_HALF_LIFE_DAYS = 10.0
DYNAMIC_TIER_WEIGHTS = {"L1": 0.25, "L2": 0.45, "L3": 0.20, "L4": 0.10}
DYNAMIC_TIER_CAPS = {"L1": 75, "L2": 88, "L3": 95, "L4": 100}
SUPERSEDED_ERROR_FACTOR = 0.25
LADDER_HALF_LIFE_DAYS = 14.0
CORRECT_RECENCY_FLOOR = 0.40
ERROR_SEVERITY_CREDITS = {
    "ok": 1.0,
    "mild": 0.75,
    "mod": 0.50,
    "heavy": 0.15,
    "blank": 0.0,
}
ERROR_SEVERITY_LABELS = {
    "ok": "做对（计 1.00）",
    "mild": "轻度笔误（计 0.75）",
    "mod": "审题/规范（计 0.50）",
    "heavy": "概念/语法错（计 0.15）",
    "blank": "空白/不会（计 0.00）",
}
EXAM_TIER_WEIGHTS = {"L1": 0.35, "L2": 0.40, "L3": 0.15, "L4": 0.10}
CONFIDENCE = {"high", "medium", "low"}
PROCESSING = {"reviewed", "needs_followup"}
OBSERVATION_STRENGTH = {"single_observation", "repeated_in_batch", "cross_date"}


class ArchiveError(Exception):
    """A user-correctable archive or input error."""


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except (OSError, json.JSONDecodeError) as exc:
        raise ArchiveError(f"无法读取 JSON 文件 {path}: {exc}") from exc


def write_atomic(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as target:
            target.write(payload)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def ensure_root(root: Path) -> Path:
    root = root.expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise ArchiveError(f"学习照片目录不存在或不是文件夹: {root}")
    return root


def archive_date_from_folder(name: str) -> str | None:
    if DATE_COMPACT.fullmatch(name):
        try:
            return datetime.strptime(name, "%Y%m%d").date().isoformat()
        except ValueError:
            return None
    if DATE_ISO.fullmatch(name):
        try:
            return date.fromisoformat(name).isoformat()
        except ValueError:
            return None
    return None


def safe_relative_path(root: Path, raw_path: str) -> tuple[str, Path]:
    if not isinstance(raw_path, str) or not raw_path.strip() or "\x00" in raw_path:
        raise ArchiveError("图片 rel_path 必须是非空相对路径")
    if "\\" in raw_path:
        raise ArchiveError(f"请在 rel_path 使用正斜线: {raw_path}")
    rel = Path(raw_path)
    if rel.is_absolute() or any(part in {"", ".", ".."} for part in raw_path.split("/")):
        raise ArchiveError(f"不允许绝对路径或路径回跳: {raw_path}")
    candidate = (root / Path(*raw_path.split("/"))).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ArchiveError(f"图片路径超出作业目录: {raw_path}") from exc
    return rel.as_posix(), candidate


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
    except OSError as exc:
        raise ArchiveError(f"无法读取照片 {path}: {exc}") from exc
    return digest.hexdigest()


def file_metadata(path: Path) -> dict[str, Any]:
    stat = path.stat()
    return {"size_bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns}


def study_paths(root: Path) -> dict[str, Path]:
    base = root / ".study"
    return {
        "base": base,
        "manifest": base / "manifest.json",
        "records": base / "records",
        "database": base / "learning.db",
        "reports": base / "reports",
        "practice": base / "practice",
        "profile": base / "profile.json",
        "resolutions": base / "followup_resolutions.json",
        "visible_output": root / VISIBLE_OUTPUT_DIR,
    }


def read_profile(root: Path) -> dict[str, Any]:
    path = study_paths(root)["profile"]
    if not path.exists():
        return {}
    data = load_json(path)
    return data if isinstance(data, dict) else {}


def cold_archived_years(root: Path) -> set[str]:
    profile = read_profile(root)
    raw = profile.get("cold_archived_years", [])
    if not isinstance(raw, list):
        return set()
    years: set[str] = set()
    for item in raw:
        text = str(item).strip()
        if YEAR_DIR.fullmatch(text):
            years.add(text)
    return years


def read_followup_resolutions(root: Path) -> list[dict[str, Any]]:
    path = study_paths(root)["resolutions"]
    if not path.exists():
        return []
    data = load_json(path)
    if isinstance(data, dict) and isinstance(data.get("resolutions"), list):
        return [item for item in data["resolutions"] if isinstance(item, dict)]
    return []


def parse_image_rel_path(rel_path: str) -> tuple[str, str] | None:
    """Parse `<subject>/<YYYYMMDD>/<file>` or `<subject>/<YYYY>/<YYYYMMDD>/<file>`."""
    parts = rel_path.split("/")
    if len(parts) == 3:
        subject, date_part, _ = parts
        archive_date = archive_date_from_folder(date_part)
        if subject and not subject.startswith(".") and subject not in RESERVED_TOP_DIRS and archive_date:
            return subject, archive_date
        return None
    if len(parts) == 4:
        subject, year_part, date_part, _ = parts
        archive_date = archive_date_from_folder(date_part)
        if (
            subject
            and not subject.startswith(".")
            and subject not in RESERVED_TOP_DIRS
            and YEAR_DIR.fullmatch(year_part)
            and archive_date
            and archive_date.startswith(year_part + "-")
        ):
            return subject, archive_date
        return None
    return None


def read_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": SCHEMA_VERSION, "updated_at": None, "images": {}}
    manifest = load_json(path)
    if not isinstance(manifest, dict) or manifest.get("schema_version") != SCHEMA_VERSION:
        raise ArchiveError(f"Manifest 格式不支持，请保留原文件并检查: {path}")
    images = manifest.get("images")
    if not isinstance(images, dict):
        raise ArchiveError(f"Manifest 缺少 images 字典: {path}")
    return manifest


def iter_images(root: Path) -> Iterable[tuple[str, str, str, Path]]:
    """Yield subject, archive date, root-relative path, image path.

    Supports both `<subject>/<YYYYMMDD>/<image>` and `<subject>/<YYYY>/<YYYYMMDD>/<image>`.
    """
    for subject_dir in sorted(root.iterdir(), key=lambda item: item.name.casefold()):
        if not subject_dir.is_dir() or subject_dir.name.startswith(".") or subject_dir.name in RESERVED_TOP_DIRS:
            continue
        for child_dir in sorted(subject_dir.iterdir(), key=lambda item: item.name.casefold()):
            if not child_dir.is_dir() or child_dir.name.startswith("."):
                continue
            direct_date = archive_date_from_folder(child_dir.name)
            date_dirs: list[tuple[str, Path]] = []
            if direct_date:
                date_dirs.append((direct_date, child_dir))
            elif YEAR_DIR.fullmatch(child_dir.name):
                for nested_dir in sorted(child_dir.iterdir(), key=lambda item: item.name.casefold()):
                    if not nested_dir.is_dir() or nested_dir.name.startswith("."):
                        continue
                    nested_date = archive_date_from_folder(nested_dir.name)
                    if nested_date and nested_date.startswith(child_dir.name + "-"):
                        date_dirs.append((nested_date, nested_dir))
            for archive_date, date_dir in date_dirs:
                for image_path in sorted(date_dir.iterdir(), key=lambda item: item.name.casefold()):
                    if image_path.name.startswith(".") or not image_path.is_file():
                        continue
                    if image_path.suffix.lower() not in IMAGE_SUFFIXES:
                        continue
                    rel_path = image_path.relative_to(root).as_posix()
                    _, resolved_path = safe_relative_path(root, rel_path)
                    yield subject_dir.name, archive_date, rel_path, resolved_path


@contextmanager
def parse_db_connection(db_path: Path):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 15000")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_database(db_path: Path) -> None:
    with parse_db_connection(db_path) as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS batches (
                batch_id TEXT PRIMARY KEY,
                subject TEXT NOT NULL,
                analyzed_on TEXT NOT NULL,
                record_sha256 TEXT NOT NULL,
                record_path TEXT NOT NULL,
                ingested_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS batch_images (
                batch_id TEXT NOT NULL REFERENCES batches(batch_id) ON DELETE CASCADE,
                image_sha256 TEXT NOT NULL,
                rel_paths_json TEXT NOT NULL,
                processing_status TEXT NOT NULL,
                PRIMARY KEY (batch_id, image_sha256)
            );
            CREATE TABLE IF NOT EXISTS questions (
                batch_id TEXT NOT NULL REFERENCES batches(batch_id) ON DELETE CASCADE,
                question_id TEXT NOT NULL,
                source_paths_json TEXT NOT NULL,
                answer_status TEXT NOT NULL,
                verdict TEXT NOT NULL,
                review_required INTEGER NOT NULL,
                initial_answer TEXT,
                correct_answer TEXT,
                correction TEXT,
                confidence TEXT NOT NULL,
                knowledge_points_json TEXT NOT NULL,
                error_types_json TEXT NOT NULL,
                difficulty_level TEXT,
                evidence_note TEXT NOT NULL,
                manual_confirmed INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (batch_id, question_id)
            );
            CREATE TABLE IF NOT EXISTS observations (
                batch_id TEXT NOT NULL REFERENCES batches(batch_id) ON DELETE CASCADE,
                observation_index INTEGER NOT NULL,
                knowledge_point TEXT NOT NULL,
                finding TEXT NOT NULL,
                evidence_question_ids_json TEXT NOT NULL,
                strength TEXT NOT NULL,
                suggested_next_step TEXT NOT NULL,
                PRIMARY KEY (batch_id, observation_index)
            );
            CREATE TABLE IF NOT EXISTS review_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_id TEXT,
                question_id TEXT,
                event_date TEXT,
                result TEXT,
                notes TEXT,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_batches_subject_date ON batches(subject, analyzed_on);
            CREATE INDEX IF NOT EXISTS idx_questions_verdict ON questions(verdict);
            """
        )
        cols = {row["name"] for row in db.execute("PRAGMA table_info(questions)").fetchall()}
        if "difficulty_level" not in cols:
            db.execute("ALTER TABLE questions ADD COLUMN difficulty_level TEXT")


def scan_archive(root: Path, full_verify: bool = False) -> dict[str, Any]:
    root = ensure_root(root)
    paths = study_paths(root)
    manifest = read_manifest(paths["manifest"])
    previous = manifest["images"]
    cold_years = cold_archived_years(root)

    # Fast-path stat cache: reuse SHA-256 when (rel_path, size_bytes, mtime_ns) is unchanged.
    cached_by_rel: dict[str, tuple[str, int, int]] = {}
    if not full_verify:
        for digest, prior in previous.items():
            if not isinstance(prior, dict) or not isinstance(prior.get("paths"), dict):
                continue
            for rel, details in prior["paths"].items():
                if (
                    isinstance(details, dict)
                    and details.get("status") == "present"
                    and isinstance(details.get("size_bytes"), int)
                    and isinstance(details.get("mtime_ns"), int)
                ):
                    cached_by_rel[rel] = (digest, details["size_bytes"], details["mtime_ns"])

    discovered: dict[str, dict[str, Any]] = {}
    hash_reused_paths = 0
    hashed_paths = 0

    for subject, archive_date, rel_path, path in iter_images(root):
        meta = file_metadata(path)
        cached = cached_by_rel.get(rel_path)
        if cached and cached[1] == meta["size_bytes"] and cached[2] == meta["mtime_ns"]:
            digest = cached[0]
            hash_reused_paths += 1
        else:
            digest = file_sha256(path)
            hashed_paths += 1
        item = discovered.setdefault(
            digest,
            {"image_sha256": digest, "image_id": digest[:16], "paths": {}, "subjects": set(), "archive_dates": set()},
        )
        item["paths"][rel_path] = {"status": "present", **meta}
        item["subjects"].add(subject)
        item["archive_dates"].add(archive_date)

    updated: dict[str, Any] = {}
    for digest, prior in previous.items():
        if not isinstance(prior, dict) or not isinstance(prior.get("paths"), dict):
            raise ArchiveError(f"Manifest 中圖片記錄格式錯誤: {digest}")
        paths_state = {}
        for rel, details in prior["paths"].items():
            if not isinstance(details, dict):
                continue
            parsed = parse_image_rel_path(rel)
            rel_year = parsed[1][:4] if parsed else ""
            absent_status = "cold_archived" if rel_year and rel_year in cold_years else "missing"
            paths_state[rel] = {**details, "status": absent_status}
        updated[digest] = {
            "image_sha256": digest,
            "image_id": digest[:16],
            "paths": paths_state,
            "subjects": sorted(prior.get("subjects", [])),
            "archive_dates": sorted(prior.get("archive_dates", [])),
        }

    for digest, item in discovered.items():
        record = updated.setdefault(digest, {"image_sha256": digest, "image_id": digest[:16], "paths": {}, "subjects": [], "archive_dates": []})
        record["paths"].update(item["paths"])
        # Filter metadata describes current aliases. Missing historical aliases
        # remain in `paths`, rather than making an old date look present.
        record["subjects"] = sorted(item["subjects"])
        record["archive_dates"] = sorted(item["archive_dates"])

    manifest_out = {"schema_version": SCHEMA_VERSION, "updated_at": now_iso(), "images": updated}
    write_atomic(paths["manifest"], json_bytes(manifest_out))

    images_out = []
    for digest, item in discovered.items():
        images_out.append(
            {
                "image_id": digest[:16],
                "image_sha256": digest,
                "rel_paths": sorted(item["paths"]),
                "subject": next(iter(item["subjects"])) if len(item["subjects"]) == 1 else None,
                "archive_date": next(iter(item["archive_dates"])) if len(item["archive_dates"]) == 1 else None,
                "subjects": sorted(item["subjects"]),
                "archive_dates": sorted(item["archive_dates"]),
            }
        )
    return {
        "root": str(root),
        "discovered_paths": sum(len(item["paths"]) for item in discovered.values()),
        "unique_images": len(images_out),
        "duplicate_content_paths": sum(max(0, len(item["rel_paths"]) - 1) for item in images_out),
        "hash_reused_paths": hash_reused_paths,
        "hashed_paths": hashed_paths,
        "missing_paths": sum(
            1
            for item in updated.values()
            for path_item in item["paths"].values()
            if path_item.get("status") == "missing"
        ),
        "cold_archived_paths": sum(
            1
            for item in updated.values()
            for path_item in item["paths"].values()
            if path_item.get("status") == "cold_archived"
        ),
        "images": images_out,
    }


def list_record_files(root: Path) -> list[Path]:
    records_dir = study_paths(root)["records"]
    if not records_dir.exists():
        return []
    return sorted(
        (path for path in records_dir.rglob("*.json") if path.is_file() and not path.name.startswith(".")),
        key=lambda path: path.relative_to(records_dir).as_posix().casefold(),
    )


def find_existing_record_path(root: Path, batch_id: str) -> Path | None:
    target_name = f"{batch_id}.json"
    for path in list_record_files(root):
        if path.name == target_name:
            return path
    return None


def record_target_path(root: Path, record: dict[str, Any]) -> Path:
    existing = find_existing_record_path(root, record["batch_id"])
    if existing is not None:
        return existing
    year = (record.get("archive_dates") or [record["analyzed_on"]])[-1][:4]
    if not YEAR_DIR.fullmatch(year):
        year = record["analyzed_on"][:4]
    return study_paths(root)["records"] / year / f"{record['batch_id']}.json"


def load_records(root: Path) -> list[dict[str, Any]]:
    records = []
    for path in list_record_files(root):
        record = load_json(path)
        if not isinstance(record, dict) or not isinstance(record.get("batch_id"), str):
            raise ArchiveError(f"档案文件内容格式错误: {path}")
        records.append(record)
    return records


def indexed_images(root: Path) -> dict[str, dict[str, Any]]:
    manifest = read_manifest(study_paths(root)["manifest"])
    records = sorted(load_records(root), key=lambda item: (item["analyzed_on"], item.get("recorded_at", ""), item["batch_id"]))
    status_by_sha: dict[str, tuple[str, str]] = {}
    for record in records:
        grouped: dict[str, list[str]] = defaultdict(list)
        stamp = record.get("recorded_at") or f"{record['analyzed_on']}T00:00:00"
        for image in record.get("images", []):
            sha = image.get("image_sha256")
            status = image.get("processing_status")
            if sha and status in PROCESSING:
                grouped[sha].append(status)
        for sha, states in grouped.items():
            resolved_state = "needs_followup" if "needs_followup" in states else "reviewed"
            status_by_sha[sha] = (resolved_state, stamp)

    for res in read_followup_resolutions(root):
        sha = res.get("image_sha256")
        resolved_at = str(res.get("resolved_at") or "")
        if sha and sha in status_by_sha:
            prev_state, prev_stamp = status_by_sha[sha]
            if prev_state == "needs_followup" and (not prev_stamp or resolved_at >= prev_stamp):
                status_by_sha[sha] = ("reviewed", resolved_at)

    output: dict[str, dict[str, Any]] = {}
    for sha, data in manifest["images"].items():
        present = sorted(path for path, info in data["paths"].items() if info.get("status") == "present")
        missing = sorted(path for path, info in data["paths"].items() if info.get("status") == "missing")
        cold_archived = sorted(path for path, info in data["paths"].items() if info.get("status") == "cold_archived")
        state = status_by_sha[sha][0] if sha in status_by_sha else "new"
        output[sha] = {
            "image_id": sha[:16],
            "image_sha256": sha,
            "rel_paths": present,
            "missing_paths": missing,
            "cold_archived_paths": cold_archived,
            "subject": data.get("subjects", [None])[0] if len(data.get("subjects", [])) == 1 else None,
            "archive_date": data.get("archive_dates", [None])[0] if len(data.get("archive_dates", [])) == 1 else None,
            "subjects": data.get("subjects", []),
            "archive_dates": data.get("archive_dates", []),
            "state": state,
        }
    return output


def close_followup_image(root: Path, image_ref: str, note: str) -> dict[str, Any]:
    root = ensure_root(root)
    indexed = indexed_images(root)
    matched_sha: str | None = None
    for sha, info in indexed.items():
        if image_ref == sha or image_ref == info["image_id"] or image_ref in info["rel_paths"] or image_ref in info["missing_paths"]:
            matched_sha = sha
            break
    if not matched_sha:
        raise ArchiveError(f"未在档案中找到匹配的图片: {image_ref}")
    res_path = study_paths(root)["resolutions"]
    existing = read_followup_resolutions(root)
    entry = {
        "image_sha256": matched_sha,
        "image_id": matched_sha[:16],
        "resolved_at": now_iso(),
        "note": note.strip() or "家长确认关闭待核对状态",
    }
    existing.append(entry)
    write_atomic(res_path, json_bytes({"schema_version": SCHEMA_VERSION, "resolutions": existing}))
    return entry


def validate_iso_date(value: Any, field: str) -> str:
    if not isinstance(value, str) or not DATE_ISO.fullmatch(value):
        raise ArchiveError(f"{field} 必须使用 YYYY-MM-DD 格式")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ArchiveError(f"{field} 不是有效日期: {value}") from exc


def require_string(obj: dict[str, Any], key: str, where: str, nullable: bool = False) -> str | None:
    if key not in obj:
        raise ArchiveError(f"{where} 缺少字段 {key}")
    value = obj[key]
    if nullable and value is None:
        return None
    if not isinstance(value, str):
        raise ArchiveError(f"{where}.{key} 必须是文本" + ("或 null" if nullable else ""))
    return value


def require_string_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ArchiveError(f"{field} 必须是文本数组")
    return value


def normalize_and_validate_record(root: Path, raw: Any, verify_files: bool = True) -> dict[str, Any]:
    root = ensure_root(root)
    if not isinstance(raw, dict):
        raise ArchiveError("分析档案顶层必须是 JSON 对象")
    if raw.get("schema_version") != SCHEMA_VERSION:
        raise ArchiveError(f"schema_version 必须为 {SCHEMA_VERSION}")
    batch_id = raw.get("batch_id")
    if not isinstance(batch_id, str) or not BATCH_ID.fullmatch(batch_id):
        raise ArchiveError("batch_id 必须是 2–80 位字母、数字、点、下划线或连字符")
    analyzed_on = validate_iso_date(raw.get("analyzed_on"), "analyzed_on")
    assignment_date = raw.get("assignment_date")
    if assignment_date is not None:
        assignment_date = validate_iso_date(assignment_date, "assignment_date")
    subject = raw.get("subject")
    if not isinstance(subject, str) or not subject.strip() or subject.startswith("."):
        raise ArchiveError("subject 必须是非空科目名")
    require_string(raw, "coverage_note", "analysis")
    archive_dates = raw.get("archive_dates")
    if not isinstance(archive_dates, list) or not archive_dates:
        raise ArchiveError("archive_dates 必须是非空日期数组")
    archive_dates = sorted({validate_iso_date(value, "archive_dates") for value in archive_dates})

    images_raw = raw.get("images")
    if not isinstance(images_raw, list) or not images_raw:
        raise ArchiveError("images 必须是非空数组")
    images: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    computed_dates: set[str] = set()
    for index, image in enumerate(images_raw):
        where = f"images[{index}]"
        if not isinstance(image, dict):
            raise ArchiveError(f"{where} 必须是对象")
        rel_path = require_string(image, "rel_path", where)
        assert isinstance(rel_path, str)
        rel_path, file_path = safe_relative_path(root, rel_path)
        if rel_path in seen_paths:
            raise ArchiveError(f"图片路径重复: {rel_path}")
        seen_paths.add(rel_path)
        if file_path.suffix.lower() not in IMAGE_SUFFIXES:
            raise ArchiveError(f"图片格式不受支持: {rel_path}")
        if verify_files and not file_path.is_file():
            raise ArchiveError(f"图片不存在: {rel_path}")
        parsed_rel = parse_image_rel_path(rel_path)
        if not parsed_rel or parsed_rel[0] != subject:
            raise ArchiveError(
                f"图片路径必须与科目 {subject} 匹配并符合 科目/日期/文件 或 科目/年份/日期/文件 结构: {rel_path}"
            )
        path_date = parsed_rel[1]
        computed_dates.add(path_date)
        provided_digest = image.get("image_sha256")
        if verify_files:
            digest = file_sha256(file_path)
            if provided_digest is not None and provided_digest != digest:
                raise ArchiveError(f"图片哈希与档案不一致: {rel_path}")
        else:
            if not isinstance(provided_digest, str) or not re.fullmatch(r"[a-f0-9]{64}", provided_digest):
                raise ArchiveError(f"历史档案缺少有效 image_sha256: {rel_path}")
            digest = provided_digest
        status = image.get("processing_status")
        if status not in PROCESSING:
            raise ArchiveError(f"{where}.processing_status 必须是 reviewed 或 needs_followup")
        note = require_string(image, "note", where)
        images.append(
            {
                "rel_path": rel_path,
                "image_sha256": digest,
                "processing_status": status,
                "note": note,
            }
        )
    if computed_dates != set(archive_dates):
        raise ArchiveError(
            "archive_dates 必须与图片所在日期目录一致；它是归档日期，不是确认过的实际作业日期。"
        )

    questions_raw = raw.get("questions")
    if not isinstance(questions_raw, list):
        raise ArchiveError("questions 必须是数组")
    questions: list[dict[str, Any]] = []
    question_ids: set[str] = set()
    batch_paths = {image["rel_path"] for image in images}
    for index, question in enumerate(questions_raw):
        where = f"questions[{index}]"
        if not isinstance(question, dict):
            raise ArchiveError(f"{where} 必须是对象")
        question_id = require_string(question, "question_id", where)
        assert isinstance(question_id, str)
        if not question_id or question_id in question_ids:
            raise ArchiveError(f"question_id 必须非空且在本批次唯一: {question_id}")
        question_ids.add(question_id)
        source_paths = require_string_list(question.get("source_paths"), f"{where}.source_paths")
        if not source_paths:
            raise ArchiveError(f"{where}.source_paths 不能为空")
        normalized_sources = []
        for raw_source in source_paths:
            source_rel, _ = safe_relative_path(root, raw_source)
            if source_rel not in batch_paths:
                raise ArchiveError(f"{where}.source_paths 引用了不属于本批次的图片: {source_rel}")
            normalized_sources.append(source_rel)
        locator = require_string(question, "locator", where)
        stem = require_string(question, "stem", where)
        initial_answer = require_string(question, "initial_answer", where, nullable=True)
        teacher_mark = require_string(question, "teacher_mark", where, nullable=True)
        correction = require_string(question, "correction", where, nullable=True)
        answer_status = question.get("answer_status")
        if answer_status not in QUESTION_STATUSES:
            raise ArchiveError(f"{where}.answer_status 无效")
        if answer_status == "original_visible" and (initial_answer is None or not initial_answer.strip()):
            raise ArchiveError(f"{where}: answer_status=original_visible 时 initial_answer 必须是非空文本")
        if answer_status == "corrected_only" and (correction is None or not correction.strip()):
            raise ArchiveError(f"{where}: answer_status=corrected_only 时 correction 必须是非空文本")
        if answer_status == "not_answered" and initial_answer not in {None, ""}:
            raise ArchiveError(f"{where}: answer_status=not_answered 时 initial_answer 应为 null 或空文本")
        verdict = question.get("verdict")
        if verdict not in VERDICTS:
            raise ArchiveError(f"{where}.verdict 无效")
        if answer_status == "not_answered" and verdict == "correct":
            raise ArchiveError(f"{where}: 空白未作答题目不能判定为 correct，应判定为 incorrect（未作答/不会做）")
        correct_answer = require_string(question, "correct_answer", where, nullable=True)
        reasoning = require_string(question, "reasoning", where)
        knowledge_points = require_string_list(question.get("knowledge_points"), f"{where}.knowledge_points")
        error_types = require_string_list(question.get("error_types"), f"{where}.error_types")
        difficulty_level = question.get("difficulty_level")
        if difficulty_level is not None:
            if not isinstance(difficulty_level, str) or difficulty_level not in DIFFICULTY_RANK:
                raise ArchiveError(f"{where}.difficulty_level 必须是 L1、L2、L3、L4 或 null")
        confidence = question.get("confidence")
        if confidence not in CONFIDENCE:
            raise ArchiveError(f"{where}.confidence 无效")
        evidence_note = require_string(question, "evidence_note", where)
        review_required = question.get("review_required")
        if not isinstance(review_required, bool):
            raise ArchiveError(f"{where}.review_required 必须为布尔值")
        normalized_question = {
            "question_id": question_id,
            "source_paths": sorted(set(normalized_sources)),
            "locator": locator,
            "stem": stem,
            "initial_answer": initial_answer,
            "teacher_mark": teacher_mark,
            "correction": correction,
            "answer_status": answer_status,
            "verdict": verdict,
            "correct_answer": correct_answer,
            "reasoning": reasoning,
            "knowledge_points": knowledge_points,
            "error_types": error_types,
            "confidence": confidence,
            "evidence_note": evidence_note,
            "review_required": review_required,
        }
        # Preserve backwards-compatible digests for historical records without `difficulty_level`.
        if "difficulty_level" in question:
            normalized_question["difficulty_level"] = difficulty_level
        questions.append(normalized_question)

    observations_raw = raw.get("observations")
    if not isinstance(observations_raw, list):
        raise ArchiveError("observations 必须是数组")
    observations = []
    for index, observation in enumerate(observations_raw):
        where = f"observations[{index}]"
        if not isinstance(observation, dict):
            raise ArchiveError(f"{where} 必须是对象")
        knowledge_point = require_string(observation, "knowledge_point", where)
        finding = require_string(observation, "finding", where)
        evidence_ids = require_string_list(observation.get("evidence_question_ids"), f"{where}.evidence_question_ids")
        unknown_ids = sorted(set(evidence_ids) - question_ids)
        if unknown_ids:
            raise ArchiveError(f"{where} 引用了不存在的题目: {', '.join(unknown_ids)}")
        strength = observation.get("strength")
        if strength not in OBSERVATION_STRENGTH:
            raise ArchiveError(f"{where}.strength 无效")
        if strength == "cross_date" and len(archive_dates) < 2:
            raise ArchiveError(f"{where}: cross_date 至少需要两个归档日期；这仍不等于已验证为独立作答")
        suggested_next_step = require_string(observation, "suggested_next_step", where)
        observations.append(
            {
                "knowledge_point": knowledge_point,
                "finding": finding,
                "evidence_question_ids": sorted(set(evidence_ids)),
                "strength": strength,
                "suggested_next_step": suggested_next_step,
            }
        )
    followups = require_string_list(raw.get("followups"), "followups")

    normalized = {
        "schema_version": SCHEMA_VERSION,
        "batch_id": batch_id,
        "analyzed_on": analyzed_on,
        "subject": subject,
        "archive_dates": archive_dates,
        "coverage_note": raw["coverage_note"],
        "images": sorted(images, key=lambda item: item["rel_path"].casefold()),
        "questions": questions,
        "observations": observations,
        "followups": followups,
        "recorded_at": now_iso(),
        "review_mode": "model_only",
    }
    # Keep backwards-compatible digests for earlier schema-v1 records that did
    # not include the optional assignment date.
    if "assignment_date" in raw:
        normalized["assignment_date"] = assignment_date
    return normalized


def record_digest(record: dict[str, Any]) -> str:
    # `recorded_at` is excluded so validating the same input is deterministic.
    comparable = {key: value for key, value in record.items() if key != "recorded_at"}
    return hashlib.sha256(json_bytes(comparable)).hexdigest()


def write_report_outputs(root: Path, include_visible: bool = True) -> dict[str, Path]:
    paths = study_paths(root)
    internal_path = paths["reports"] / "learning-report.md"
    internal_md = render_report(root, link_prefix="../../")
    write_atomic(internal_path, internal_md.encode("utf-8"))
    written: dict[str, Path] = {"internal": internal_path}
    if include_visible:
        visible_path = paths["visible_output"] / "learning-report.md"
        visible_md = render_report(root, link_prefix="../")
        write_atomic(visible_path, visible_md.encode("utf-8"))
        written["visible"] = visible_path
    return written


def persist_record(root: Path, record: dict[str, Any], write_report: bool = True) -> dict[str, Any]:
    paths = study_paths(root)
    record_path = record_target_path(root, record)
    rel_record_path = record_path.relative_to(root).as_posix()
    digest = record_digest(record)
    if record_path.exists():
        existing = load_json(record_path)
        existing_digest = record_digest(existing)
        if existing_digest != digest:
            raise ArchiveError(
                f"batch_id {record['batch_id']} 已有不同内容的不可变记录；请为新分析使用新的 batch_id。"
            )
        database_rebuild(root, write_report=write_report)
        return {"record_path": record_path, "record_sha256": existing_digest, "already_ingested": True}

    init_database(paths["database"])
    # A complete validated JSON snapshot is durable before its derived DB projection.
    write_atomic(record_path, json_bytes(record))
    try:
        with parse_db_connection(paths["database"]) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO batches(batch_id, subject, analyzed_on, record_sha256, record_path, ingested_at) VALUES (?, ?, ?, ?, ?, ?)",
                (record["batch_id"], record["subject"], record["analyzed_on"], digest, rel_record_path, now_iso()),
            )
            unique_images: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for image in record["images"]:
                unique_images[image["image_sha256"]].append(image)
            for image_sha, entries in unique_images.items():
                db.execute(
                    "INSERT INTO batch_images(batch_id, image_sha256, rel_paths_json, processing_status) VALUES (?, ?, ?, ?)",
                    (
                        record["batch_id"],
                        image_sha,
                        json.dumps(sorted(item["rel_path"] for item in entries), ensure_ascii=False),
                        "needs_followup" if any(item["processing_status"] == "needs_followup" for item in entries) else "reviewed",
                    ),
                )
            for question in record["questions"]:
                db.execute(
                    """INSERT INTO questions(
                        batch_id, question_id, source_paths_json, answer_status, verdict,
                        review_required, initial_answer, correct_answer, correction,
                        confidence, knowledge_points_json, error_types_json, difficulty_level, evidence_note,
                        manual_confirmed
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                    (
                        record["batch_id"],
                        question["question_id"],
                        json.dumps(question["source_paths"], ensure_ascii=False),
                        question["answer_status"],
                        question["verdict"],
                        int(question["review_required"]),
                        question["initial_answer"],
                        question["correct_answer"],
                        question["correction"],
                        question["confidence"],
                        json.dumps(question["knowledge_points"], ensure_ascii=False),
                        json.dumps(question["error_types"], ensure_ascii=False),
                        question.get("difficulty_level"),
                        question["evidence_note"],
                    ),
                )
            for index, observation in enumerate(record["observations"]):
                db.execute(
                    "INSERT INTO observations(batch_id, observation_index, knowledge_point, finding, evidence_question_ids_json, strength, suggested_next_step) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        record["batch_id"],
                        index,
                        observation["knowledge_point"],
                        observation["finding"],
                        json.dumps(observation["evidence_question_ids"], ensure_ascii=False),
                        observation["strength"],
                        observation["suggested_next_step"],
                    ),
                )
        if write_report:
            write_report_outputs(root, include_visible=True)
    except Exception:
        # The immutable record is retained as the source of truth and can rebuild SQLite.
        raise
    return {"record_path": record_path, "record_sha256": digest, "already_ingested": False}


def fmt_md(value: Any) -> str:
    if value is None or value == "":
        return "—"
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", "<br>")


def eligible_first_attempt(question: dict[str, Any]) -> bool:
    if question.get("review_required", False):
        return False
    if (
        question.get("answer_status") == "original_visible"
        and isinstance(question.get("initial_answer"), str)
        and bool(question["initial_answer"].strip())
        and question.get("verdict") in {"correct", "incorrect"}
    ):
        return True
    if (
        question.get("answer_status") == "not_answered"
        and question.get("verdict") in {"incorrect", "not_answered"}
    ):
        return True
    return False


def latest_question_entries(records: list[dict[str, Any]]) -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], int]:
    """Collapse reanalysis of the same pictured question, never new attempts."""
    latest: dict[tuple[tuple[str, ...], str], tuple[dict[str, Any], dict[str, Any]]] = {}
    total = 0
    for record in records:
        hashes = {image["rel_path"]: image["image_sha256"] for image in record["images"]}
        for question in record["questions"]:
            total += 1
            source_hashes = tuple(sorted({hashes[path] for path in question["source_paths"]}))
            locator = question["locator"].strip() or " ".join(question["stem"].split())
            latest[(source_hashes, locator)] = (record, question)
    return list(latest.values()), total - len(latest)


def render_report(root: Path, link_prefix: str = "../../") -> str:
    root = ensure_root(root)
    records = load_records(root)
    lines = [
        "# 孩子学习档案摘要",
        "",
        f"生成时间：{now_iso()}",
        "",
        "> 结论只基于已存档的模型分析。人工确认状态均为“未确认”；这里不计算掌握度百分比。题目记录可能包含整组正确题的覆盖条目，不等同于独立小题数；被排除的题组不参与初答统计。",
        "",
    ]
    if not records:
        lines.extend(["当前还没有导入分析记录。", ""])
        return "\n".join(lines)

    records.sort(key=lambda item: (item["analyzed_on"], item.get("recorded_at", ""), item["batch_id"]))
    all_image_hashes: set[str] = set()
    subjects = Counter()

    lines.extend(
        [
            "## 分析批次",
            "",
            "| 日期 | 科目 | 图片 | 记录条目(含题组) | 初答可见 | AI初判正确 | AI初判错误 | 不确定/需复核 | 已排除 | 空白未作答(计错) | 人工确认 | 处理范围 |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for record in records:
        questions = record["questions"]
        visible = sum(q["answer_status"] == "original_visible" and q["initial_answer"] is not None for q in questions)
        ai_correct = sum(eligible_first_attempt(q) and q["verdict"] == "correct" for q in questions)
        ai_incorrect = sum(eligible_first_attempt(q) and q["verdict"] in {"incorrect", "not_answered"} for q in questions)
        uncertain = sum(
            q["verdict"] == "uncertain"
            or q["answer_status"] in {"ambiguous", "corrected_only"}
            or q["review_required"]
            for q in questions
        )
        manual = sum(bool(q.get("manual_confirmed", False)) for q in questions)
        excluded = sum(q["verdict"] == "excluded" for q in questions)
        unanswered = sum(
            (q["verdict"] == "not_answered" or q["answer_status"] == "not_answered")
            and q["verdict"] != "excluded"
            for q in questions
        )
        lines.append(
            f"| {fmt_md(record['analyzed_on'])} | {fmt_md(record['subject'])} | {len(set(x['image_sha256'] for x in record['images']))} | {len(questions)} | {visible} | {ai_correct} | {ai_incorrect} | {uncertain} | {excluded} | {unanswered} | {manual}/{len(questions)} | {fmt_md(record['coverage_note'])} |"
        )
        all_image_hashes.update(x["image_sha256"] for x in record["images"])
        subjects[record["subject"]] += 1

    latest_entries, reanalysis_count = latest_question_entries(records)
    latest_questions = [question for _, question in latest_entries]
    total_questions = len(latest_questions)
    total_initial_visible = sum(q["answer_status"] == "original_visible" and q["initial_answer"] is not None for q in latest_questions)
    total_ai_correct = sum(eligible_first_attempt(q) and q["verdict"] == "correct" for q in latest_questions)
    total_ai_incorrect = sum(eligible_first_attempt(q) and q["verdict"] in {"incorrect", "not_answered"} for q in latest_questions)
    total_uncertain = sum(q["verdict"] == "uncertain" or q["answer_status"] in {"ambiguous", "corrected_only"} or q["review_required"] for q in latest_questions)
    total_manual = 0
    total_excluded = sum(q["verdict"] == "excluded" for q in latest_questions)
    total_unanswered = sum(
        (q["verdict"] == "not_answered" or q["answer_status"] == "not_answered")
        and q["verdict"] != "excluded"
        for q in latest_questions
    )
    lines.extend(
        [
            "",
            "## 汇总",
            "",
            f"- 已处理批次：{len(records)}；科目：{', '.join(sorted(subjects))}",
            f"- 图片内容数（按 SHA-256 合并）：{len(all_image_hashes)}；题目记录条目（含题组，按图片内容与题目位置合并）：{total_questions}",
            f"- 已合并重复分析：{reanalysis_count} 条；同一照片题目被重新分析不会被当作新的独立作答。上方批次表保留历史处理量。",
            f"- 初答可见：{total_initial_visible}；符合条件的 AI 初判：正确 {total_ai_correct} 题、错误 {total_ai_incorrect} 题。AI 初判未经人工确认，不等同于正式成绩。",
            f"- 不确定或需要复核：{total_uncertain}；人工确认：{total_manual}/{total_questions}。",
            f"- 已排除的记录/题组：{total_excluded}；空白未作答（已计入错题/不会做）：{total_unanswered}。上述计数可能与“AI初判错误”或“需复核”重叠，不相加作为总题量。",
            "",
            "初答统计计入 `answer_status=original_visible`（AI verdict 为 correct/incorrect）及空白未作答 `answer_status=not_answered`（统一按不会做计入错题）且 `review_required=false` 的题目。订正后才看得出答案、答案状态有歧义、判定不确定或被排除的题目不会计入。",
            "",
            "## 观察与建议",
            "",
        ]
    )
    lines.extend(
        [
            "- 自动合并重复分析的依据是“图片内容 SHA-256 集合 + 题目 locator”。重拍/裁切后的相同题、或题目位置写法不同，可能未被识别；反过来，相同图片里同 locator 的题也可能被合并。报告中的合并只供整理参考，纵向判断仍需核对题干和独立作答日期。",
            "",
        ]
    )
    any_observations = False
    for record in records:
        for observation in record["observations"]:
            any_observations = True
            evidence = ", ".join(observation["evidence_question_ids"]) or "未关联题目"
            lines.append(
                f"- **{fmt_md(observation['knowledge_point'])}**（{observation['strength']}）：{fmt_md(observation['finding'])} 证据：{fmt_md(evidence)}。建议：{fmt_md(observation['suggested_next_step'])}"
            )
    if not any_observations:
        lines.append("当前没有足够的已存档观察结论。")
    lines.extend(
        [
            "",
            "`cross_date` 仅表示材料归档日期跨日，不证明题目是新编、独立完成或可直接比较；任何长期掌握判断都要人工核对题目内容和作答情境。",
        ]
    )
    lines.append("")

    lines.extend(["## 题目记录", "", "| 批次 | 科目 | 题目 | 难度 | 题干 | 初次作答 | 批注 | 订正 | AI初判 | 状态/置信度 | 知识点 | 错因 | 证据 | 人工确认 |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"])
    for record, question in latest_entries:
            answer_label = question["answer_status"]
            if question["answer_status"] == "original_visible":
                answer_label = "初答可见"
            elif question["answer_status"] == "corrected_only":
                answer_label = "仅订正可见"
            elif question["answer_status"] == "ambiguous":
                answer_label = "原答有歧义"
            elif question["answer_status"] == "not_answered":
                answer_label = "未作答(已排除)" if question["verdict"] == "excluded" else "空白未作答(计错)"
            source = ", ".join(
                f"[{fmt_md(source_path)}](<{link_prefix}{source_path}>)"
                for source_path in question["source_paths"]
            )
            lines.append(
                "| {batch} | {subject} | {locator} | {difficulty} | {stem} | {initial} | {teacher} | {correction} | {verdict} | {answer_status} / {confidence} | {knowledge} | {errors} | {evidence} ({source}) | 否 |".format(
                    batch=fmt_md(record["batch_id"]),
                    subject=fmt_md(record["subject"]),
                    locator=fmt_md(question["locator"]),
                    difficulty=fmt_md(question.get("difficulty_level")),
                    stem=fmt_md(question["stem"]),
                    initial=fmt_md(question["initial_answer"]),
                    teacher=fmt_md(question["teacher_mark"]),
                    correction=fmt_md(question["correction"]),
                    verdict=fmt_md(question["verdict"]),
                    answer_status=fmt_md(answer_label),
                    confidence=fmt_md(question["confidence"]),
                    knowledge=fmt_md(", ".join(question["knowledge_points"])),
                    errors=fmt_md(", ".join(question["error_types"])),
                    evidence=fmt_md(question["evidence_note"]),
                    source=source,
                )
            )
    lines.append("")

    lines.extend(["## 答案与解析明细", ""])
    for record, question in latest_entries:
        lines.extend(
            [
                f"### {fmt_md(record['subject'])} · {fmt_md(question['locator'])}（{fmt_md(record['batch_id'])}/{fmt_md(question['question_id'])}）",
                "",
                f"- 难度档位：{fmt_md(DIFFICULTY_LABELS.get(question.get('difficulty_level') or '', question.get('difficulty_level')))}",
                f"- 题干：{fmt_md(question['stem'])}",
                f"- 学生初答：{fmt_md(question['initial_answer'])}",
                f"- 教师批注：{fmt_md(question['teacher_mark'])}",
                f"- 可见订正：{fmt_md(question['correction'])}",
                f"- 独立核对答案：{fmt_md(question['correct_answer'])}",
                f"- AI 判定与解析：{fmt_md(question['verdict'])}；{fmt_md(question['reasoning'])}",
                f"- 证据/不确定处：{fmt_md(question['evidence_note'])}",
                "- 原图：" + "；".join(
                    f"[{fmt_md(source_path)}](<{link_prefix}{source_path}>)"
                    for source_path in question["source_paths"]
                ),
                "",
            ]
        )

    followups = [(record["batch_id"], followup) for record in records for followup in record["followups"]]
    lines.extend(["## 待核对与后续", ""])
    if followups:
        lines.extend(f"- [{batch}] {fmt_md(text)}" for batch, text in followups)
    else:
        lines.append("当前没有另列待核对事项。")
    lines.extend(["", "## 评估口径说明", "", "本档案统计与「时间倒序 × 难度梯级（L1–L4）」动态评估仅基于已归档的真实作业/考卷照片，组卷指导与输出文件夹不纳入掌握度统计。", ""])
    return "\n".join(lines)


def database_rebuild(root: Path, write_report: bool = True) -> dict[str, int]:
    root = ensure_root(root)
    paths = study_paths(root)
    record_pairs = [
        (path, normalize_and_validate_record(root, load_json(path), verify_files=False))
        for path in list_record_files(root)
    ]
    init_database(paths["database"])
    with parse_db_connection(paths["database"]) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM batches")
        for record_path, record in record_pairs:
            rel_record_path = record_path.relative_to(root).as_posix()
            digest = record_digest(record)
            db.execute(
                "INSERT INTO batches(batch_id, subject, analyzed_on, record_sha256, record_path, ingested_at) VALUES (?, ?, ?, ?, ?, ?)",
                (record["batch_id"], record["subject"], record["analyzed_on"], digest, rel_record_path, now_iso()),
            )
            by_sha: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for image in record["images"]:
                by_sha[image["image_sha256"]].append(image)
            for sha, rows in by_sha.items():
                db.execute(
                    "INSERT INTO batch_images(batch_id, image_sha256, rel_paths_json, processing_status) VALUES (?, ?, ?, ?)",
                    (record["batch_id"], sha, json.dumps([row["rel_path"] for row in rows], ensure_ascii=False), "needs_followup" if any(row["processing_status"] == "needs_followup" for row in rows) else "reviewed"),
                )
            for question in record["questions"]:
                db.execute(
                    """INSERT INTO questions(batch_id, question_id, source_paths_json, answer_status, verdict,
                    review_required, initial_answer, correct_answer, correction, confidence, knowledge_points_json,
                    error_types_json, difficulty_level, evidence_note, manual_confirmed) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                    (record["batch_id"], question["question_id"], json.dumps(question["source_paths"], ensure_ascii=False), question["answer_status"], question["verdict"], int(question["review_required"]), question["initial_answer"], question["correct_answer"], question["correction"], question["confidence"], json.dumps(question["knowledge_points"], ensure_ascii=False), json.dumps(question["error_types"], ensure_ascii=False), question.get("difficulty_level"), question["evidence_note"]),
                )
            for index, observation in enumerate(record["observations"]):
                db.execute(
                    "INSERT INTO observations(batch_id, observation_index, knowledge_point, finding, evidence_question_ids_json, strength, suggested_next_step) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (record["batch_id"], index, observation["knowledge_point"], observation["finding"], json.dumps(observation["evidence_question_ids"], ensure_ascii=False), observation["strength"], observation["suggested_next_step"]),
                )
    if write_report:
        write_report_outputs(root, include_visible=True)
    return {"batches": len(record_pairs), "questions": sum(len(record["questions"]) for _, record in record_pairs)}


def classify_candidate_trend(valid_seq: list[int]) -> str:
    """Compute a recency-first candidate trend tag from chronological 0/1 attempts."""
    n = len(valid_seq)
    if n < 2:
        return "证据不足"
    if n >= 3 and valid_seq[-3:] == [1, 1, 1]:
        return "趋向掌握"
    if n == 2 and valid_seq == [1, 1]:
        return "趋向掌握"
    if valid_seq[-1] == 0:
        prior_run = 0
        for val in reversed(valid_seq[:-1]):
            if val == 1:
                prior_run += 1
            else:
                break
        if prior_run >= 2:
            return "新近反复"
    return "仍在波动"


def classify_tiered_mastery(valid_attempts: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate recency-first dynamic mastery across difficulty tiers L1 -> L4.

    Rules for target tier T (rank r):
    - Passing tier T or harder (val == 1 and rank >= r) contributes `1` to tier T's stream.
    - Failing tier T or easier (val == 0 and rank <= r) contributes `0` to tier T's stream.
    - Failing a strictly harder tier (val == 0 and rank > r) does NOT erase mastery of tier T.
    - Passing an easier tier (val == 1 and rank < r) does NOT prove mastery of tier T.
    - Untested higher tiers remain "未测试" (never marked blocking without actual attempts at that tier).
    """
    valid_seq = [int(a["val"]) for a in valid_attempts]
    tagged = [a for a in valid_attempts if a.get("difficulty_level") in DIFFICULTY_RANK]
    if not tagged:
        fallback_trend = classify_candidate_trend(valid_seq)
        return {
            "candidate_trend": fallback_trend,
            "highest_mastered_tier": None,
            "relapsed_tier": None,
            "blocking_tier": None,
            "tier_mastery": "未标难度档位（按纯时间倒序评估）",
            "tier_breakdown": {},
            "exclude_as_fully_mastered": fallback_trend == "趋向掌握",
        }

    tier_breakdown: dict[str, dict[str, Any]] = {}
    stream_by_tier: dict[str, list[int]] = {}
    exact_by_tier: dict[str, list[int]] = {}

    for tier in DIFFICULTY_LEVELS:
        rank = DIFFICULTY_RANK[tier]
        exact = [int(a["val"]) for a in tagged if a["difficulty_level"] == tier]
        stream: list[int] = []
        for a in tagged:
            ar = DIFFICULTY_RANK[a["difficulty_level"]]
            val = int(a["val"])
            if val == 1 and ar >= rank:
                stream.append(1)
            elif val == 0 and ar <= rank:
                stream.append(0)
        exact_by_tier[tier] = exact
        stream_by_tier[tier] = stream

        stream_trend = classify_candidate_trend(stream)
        if stream_trend == "趋向掌握":
            state = "已稳"
        elif not exact:
            state = "未测试"
        elif stream_trend == "新近反复":
            state = "新近反复"
        elif len(exact) == 1 and len(stream) < 2:
            state = "单次正确(待续验)" if exact[0] == 1 else "单次出错(待续验)"
        else:
            state = "仍在波动"

        tier_breakdown[tier] = {
            "state": state,
            "exact_attempts": len(exact),
            "exact_correct": sum(1 for v in exact if v == 1),
            "exact_incorrect": sum(1 for v in exact if v == 0),
            "effective_stream_n": len(stream),
        }

    highest_mastered: str | None = None
    for tier in reversed(DIFFICULTY_LEVELS):
        if tier_breakdown[tier]["state"] == "已稳":
            highest_mastered = tier
            break

    # Identify real relapse: a tier whose stream transitioned from >=2 passes to a recent failure
    # AND actually has a recent failure at or below that tier.
    relapsed_tier: str | None = None
    for tier in DIFFICULTY_LEVELS:
        if tier_breakdown[tier]["state"] == "新近反复":
            relapsed_tier = tier
            break

    # Lowest attempted tier above highest_mastered (or at any tier if none mastered) with unresolved failure.
    mastered_rank = DIFFICULTY_RANK[highest_mastered] if highest_mastered else 0
    blocking_tier: str | None = None
    for tier in DIFFICULTY_LEVELS:
        if DIFFICULTY_RANK[tier] <= mastered_rank:
            continue
        exact = exact_by_tier[tier]
        if exact and (exact[-1] == 0 or tier_breakdown[tier]["state"] in {"新近反复", "仍在波动", "单次出错(待续验)"}):
            blocking_tier = tier
            break

    total_n = len(valid_attempts)
    if total_n < 2:
        last_tier = tagged[-1]["difficulty_level"]
        last_val = int(tagged[-1]["val"])
        trend = "证据不足"
        if last_val == 0:
            blocking_tier = last_tier
            tier_mastery = f"证据不足（{DIFFICULTY_LABELS[last_tier]} 单次出错，待续验）"
        else:
            tier_mastery = f"证据不足（{DIFFICULTY_LABELS[last_tier]} 单次正确，待续验）"
        exclude_full = False
    elif relapsed_tier is not None:
        trend = "新近反复"
        if highest_mastered:
            tier_mastery = f"{DIFFICULTY_LABELS[relapsed_tier]} 新近反复（{DIFFICULTY_LABELS[highest_mastered]} 仍稳）"
        else:
            tier_mastery = f"{DIFFICULTY_LABELS[relapsed_tier]} 新近反复"
        blocking_tier = relapsed_tier
        exclude_full = False
    elif highest_mastered in {"L2", "L3", "L4"}:
        trend = "趋向掌握"
        if blocking_tier:
            tier_mastery = f"{DIFFICULTY_LABELS[highest_mastered]} 已稳 · {DIFFICULTY_LABELS[blocking_tier]} 进阶遇阻"
        else:
            tier_mastery = f"{DIFFICULTY_LABELS[highest_mastered]} 已稳"
        exclude_full = True
    elif highest_mastered == "L1":
        if blocking_tier:
            trend = "仍在波动"
            tier_mastery = f"L1 基础已稳 · 卡在 {DIFFICULTY_LABELS[blocking_tier]}"
        else:
            trend = "趋向掌握"
            tier_mastery = "仅 L1 基础已稳（L2 校内主力待验证）"
        exclude_full = False
    else:
        trend = "仍在波动"
        if blocking_tier:
            tier_mastery = f"{DIFFICULTY_LABELS[blocking_tier]} 仍在波动"
        else:
            tier_mastery = "基础档位仍在波动"
        exclude_full = False

    return {
        "candidate_trend": trend,
        "highest_mastered_tier": highest_mastered,
        "relapsed_tier": relapsed_tier,
        "blocking_tier": blocking_tier,
        "tier_mastery": tier_mastery,
        "tier_breakdown": tier_breakdown,
        "exclude_as_fully_mastered": exclude_full,
    }


def compute_dynamic_mastery_score(
    valid_attempts: list[dict[str, Any]],
    reference_date: str | None = None,
    superseded_max_rank: int | None = None,
    superseded_before_date: str | None = None,
    half_life_days: float = DYNAMIC_HALF_LIFE_DAYS,
) -> dict[str, Any]:
    """Compute recency-decayed × L1–L4 difficulty-stratified dynamic mastery score.

    Does NOT separate homework vs. exam papers: every daily dated photo contributes
    through two explicit factors:
      1. Recency decay (exponential half-life, default 10 days) + superseded-error
         dampening (×0.25) once a knowledge point dynamically flips to mastered at >= tier.
      2. Difficulty stratification across L1 (25%), L2 (45%), L3 (20%), L4 (10%),
         where higher-tier passes validate missing lower tiers, and unverified higher
         tiers enforce a ceiling cap (L1-only ≤ 75%, up to L2 ≤ 88%, up to L3 ≤ 95%, L4 ≤ 100%)
         so easy L1 drills never masquerade as full mastery and L4 bonus misses never
         collapse an otherwise solid L1–L3 foundation.
    """
    if not valid_attempts:
        return {
            "n": 0,
            "dynamic_score": None,
            "raw_tier_score": None,
            "flat_accuracy": None,
            "highest_verified_tier": None,
            "capped_by_unverified_tier": False,
            "ceiling_cap": None,
            "superseded_error_count": 0,
            "tier_dynamic_rates": {},
            "early_vs_recent": None,
        }

    ref_dt = date.fromisoformat(reference_date) if reference_date else max(
        date.fromisoformat(a["date"]) for a in valid_attempts
    )

    tiers: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    superseded_count = 0
    for a in valid_attempts:
        att_dt = date.fromisoformat(a["date"])
        days_ago = max(0, (ref_dt - att_dt).days)
        weight = 0.5 ** (days_ago / half_life_days)
        val = 1.0 if int(a["val"]) == 1 else 0.0
        raw_tier = a.get("difficulty_level")
        tier_key = raw_tier if raw_tier in DIFFICULTY_RANK else "UNTAGGED"
        q_rank = DIFFICULTY_RANK.get(tier_key, 2)
        if (
            val == 0.0
            and superseded_max_rank is not None
            and superseded_before_date is not None
            and a["date"] < superseded_before_date
            and q_rank <= superseded_max_rank
        ):
            weight *= SUPERSEDED_ERROR_FACTOR
            superseded_count += 1
        elif val == 0.0 and a.get("_superseded"):
            weight *= SUPERSEDED_ERROR_FACTOR
            superseded_count += 1
        tiers[tier_key].append((weight, val, a["date"]))

    tagged_present = [t for t in DIFFICULTY_LEVELS if t in tiers]
    eff: dict[str, float] = {}
    tier_dynamic_rates: dict[str, dict[str, Any]] = {}

    for t in DIFFICULTY_LEVELS:
        if t in tiers:
            arr = tiers[t]
            sw = sum(x[0] for x in arr)
            rate = sum(x[0] * x[1] for x in arr) / sw if sw > 0 else 0.0
            eff[t] = rate
            tier_dynamic_rates[t] = {
                "correct": int(sum(x[1] for x in arr)),
                "n": len(arr),
                "dynamic_pct": round(rate * 100),
            }

    if "UNTAGGED" in tiers:
        target_t = "L1" if tagged_present == ["L1"] else "L2"
        combined = tiers.get(target_t, []) + tiers["UNTAGGED"]
        sw = sum(x[0] for x in combined)
        eff[target_t] = sum(x[0] * x[1] for x in combined) / sw if sw > 0 else 0.0
        u_arr = tiers["UNTAGGED"]
        u_sw = sum(x[0] for x in u_arr)
        tier_dynamic_rates["UNTAGGED"] = {
            "correct": int(sum(x[1] for x in u_arr)),
            "n": len(u_arr),
            "dynamic_pct": round((sum(x[0] * x[1] for x in u_arr) / u_sw * 100) if u_sw > 0 else 0.0),
        }

    # Higher-tier verified mastery validates missing lower tiers
    if "L1" not in eff:
        for ht in ("L2", "L3", "L4"):
            if ht in eff:
                eff["L1"] = eff[ht]
                break
    if "L2" not in eff and ("L3" in eff or "L4" in eff):
        eff["L2"] = eff.get("L3", eff.get("L4", 0.0))

    used_w = sum(DYNAMIC_TIER_WEIGHTS[t] for t in eff)
    raw_score = (sum(DYNAMIC_TIER_WEIGHTS[t] * eff[t] for t in eff) / used_w * 100.0) if used_w > 0 else 0.0

    highest_verified = max(tagged_present, key=lambda x: DIFFICULTY_RANK[x]) if tagged_present else "L2"
    cap = DYNAMIC_TIER_CAPS[highest_verified]
    raw_int = round(raw_score)
    dynamic_score = min(raw_int, cap)
    was_capped = raw_int > cap

    # Early vs recent 7-day trajectory
    cutoff_ord = ref_dt.toordinal() - 7
    rec_items = [a for a in valid_attempts if date.fromisoformat(a["date"]).toordinal() >= cutoff_ord]
    old_items = [a for a in valid_attempts if date.fromisoformat(a["date"]).toordinal() < cutoff_ord]
    early_vs_recent = None
    if rec_items and old_items:
        early_pct = round(sum(1 for a in old_items if int(a["val"]) == 1) / len(old_items) * 100)
        recent_pct = round(sum(1 for a in rec_items if int(a["val"]) == 1) / len(rec_items) * 100)
        diff_p = recent_pct - early_pct
        if diff_p >= 12:
            label = f"近期回升（前期 {early_pct}% → 近7天 {recent_pct}%）"
        elif diff_p <= -12:
            label = f"近期回落（前期 {early_pct}% → 近7天 {recent_pct}%）"
        else:
            label = f"近7天 {recent_pct}%（前期 {early_pct}%）"
        early_vs_recent = {
            "early_pct": early_pct,
            "recent_7d_pct": recent_pct,
            "delta_pt": diff_p,
            "label": label,
        }

    flat_ok = sum(1 for a in valid_attempts if int(a["val"]) == 1)
    return {
        "n": len(valid_attempts),
        "dynamic_score": dynamic_score,
        "raw_tier_score": raw_int,
        "flat_accuracy": round(flat_ok / len(valid_attempts) * 100),
        "highest_verified_tier": highest_verified,
        "capped_by_unverified_tier": was_capped,
        "ceiling_cap": cap,
        "superseded_error_count": superseded_count,
        "tier_dynamic_rates": tier_dynamic_rates,
        "early_vs_recent": early_vs_recent,
    }


def classify_error_severity(attempt: dict[str, Any]) -> tuple[float, str, str]:
    """Classify an eligible first attempt into 5 error-severity credit levels for mastery ladder estimation.

    Note: Blank questions and minor typos ALWAYS remain strict mistakes in error lists, drill-downs,
    and practice composition pools. Partial credit is used ONLY inside the 4-tier mastery ladder so
    minor copy/spelling slips do not masquerade as missing foundational concepts.
    """
    val = attempt.get("val")
    verdict = attempt.get("verdict")
    if (val is not None and int(val) == 1) or verdict == "correct":
        return ERROR_SEVERITY_CREDITS["ok"], "ok", ERROR_SEVERITY_LABELS["ok"]

    err_list = attempt.get("error_types") or []
    err_str = " ".join(str(e) for e in err_list)
    answer_status = str(attempt.get("answer_status") or "")
    status_conf = str(attempt.get("status_conf") or "")

    if (
        attempt.get("is_blank")
        or answer_status == "not_answered"
        or verdict == "not_answered"
        or "空白" in status_conf
        or "未作答" in err_str
        or any(k in err_str for k in ("未用容斥差不变", "未用r²整体代换"))
    ):
        return ERROR_SEVERITY_CREDITS["blank"], "blank", ERROR_SEVERITY_LABELS["blank"]

    mild_keywords = (
        "抄错数字",
        "抄写/作答分子分母",
        "等号与约等号",
        "可除尽小数",
        "小数点移位",
        "加法进位",
        "约分",
        "多位数大小比较",
        "减法计算",
        "词组连写",
        "复合词分写",
        "字母顺序",
        "词内字母增漏",
        "笔误",
        "抄写失误",
    )
    concept_blockers = (
        "折扣公式与利润计算基准混淆",
        "圆面积公式与周长公式混淆",
    )
    if any(k in err_str for k in mild_keywords) and not any(b in err_str for b in concept_blockers):
        return ERROR_SEVERITY_CREDITS["mild"], "mild", ERROR_SEVERITY_LABELS["mild"]

    mod_keywords = (
        "审题",
        "漏答",
        "说理过程缺少",
        "漏填表格",
        "多条件分类",
        "统计表汇总",
        "漏写关键动作",
        "遗漏关键证据",
        "未按本周词表",
        "词表目标词",
        "未按仿写要求",
        "漏写单位",
        "格式规范",
    )
    if any(k in err_str for k in mod_keywords):
        return ERROR_SEVERITY_CREDITS["mod"], "mod", ERROR_SEVERITY_LABELS["mod"]

    return ERROR_SEVERITY_CREDITS["heavy"], "heavy", ERROR_SEVERITY_LABELS["heavy"]


def compute_four_tier_ladder(
    valid_attempts: list[dict[str, Any]],
    reference_date: str | None = None,
    superseded_max_rank: int | None = None,
    superseded_before_date: str | None = None,
    half_life_days: float = LADDER_HALF_LIFE_DAYS,
) -> dict[str, Any]:
    """Compute the 4-tier difficulty ladder (L1 -> L4, 0.0-4.0 scale) with error-severity weighting.

    Combines four factors in a single parent-readable 0.0-4.0 stage ladder:
      1. Progressive tiers L1-L4: untested higher tiers stay visibly empty (never guessed).
      2. Error-severity partial credit (ok 1.00 / mild 0.75 / mod 0.50 / heavy 0.15 / blank 0.00).
      3. Evidence-strength saturation Ne/(Ne + k_ev): naturally separates small-sample 0-error
         accumulation (sky blue) from high-volume proven mastery (green) without arbitrary cutoffs.
      4. Recency decay (14d half-life + 0.40 floor on passes + x0.25 dampening on superseded errors).
    """
    if not valid_attempts:
        return {
            "level": None,
            "segs": [],
            "sev": {"blank": 0, "heavy": 0, "mod": 0, "mild": 0},
            "sampleN": 0,
            "correctN": 0,
            "superseded_error_count": 0,
            "inlineBadge": None,
            "tierChips": [],
            "trendDir": None,
            "trendLabel": None,
        }

    ref_dt = (
        date.fromisoformat(reference_date)
        if reference_date
        else max(date.fromisoformat(a["date"]) for a in valid_attempts)
    )
    tagged = {a.get("difficulty_level") for a in valid_attempts if a.get("difficulty_level") in DIFFICULTY_RANK}
    untagged_target = "L1" if tagged == {"L1"} else "L2"

    n_w: dict[str, float] = defaultdict(float)
    s_w: dict[str, float] = defaultdict(float)
    tier_stats: dict[str, list[Any]] = defaultdict(lambda: [0.0, 0.0, 0, 0])  # [sw, scred, ok, n]
    sev_counts: Counter[str] = Counter()
    superseded_count = 0

    for a in valid_attempts:
        att_dt = date.fromisoformat(a["date"])
        days_ago = max(0, (ref_dt - att_dt).days)
        w = 0.5 ** (days_ago / half_life_days)
        cred, sev_key, _ = classify_error_severity(a)
        sev_counts[sev_key] += 1
        raw_t = a.get("difficulty_level") if a.get("difficulty_level") in DIFFICULTY_RANK else "UNTAGGED"
        eff_t = raw_t if raw_t in DIFFICULTY_RANK else untagged_target
        q_rank = DIFFICULTY_RANK.get(eff_t, 2)

        is_ok = (a.get("val") is not None and int(a["val"]) == 1) or a.get("verdict") == "correct"
        if is_ok:
            w = max(CORRECT_RECENCY_FLOOR, w)
        else:
            is_sup = bool(a.get("_superseded")) or (
                superseded_max_rank is not None
                and superseded_before_date is not None
                and a["date"] < superseded_before_date
                and q_rank <= superseded_max_rank
            )
            if is_sup:
                w *= SUPERSEDED_ERROR_FACTOR
                superseded_count += 1

        n_w[eff_t] += w
        s_w[eff_t] += w * cred
        st = tier_stats[raw_t]
        st[0] += w
        st[1] += w * cred
        st[2] += 1 if is_ok else 0
        st[3] += 1

    # Higher-tier evidence validates lower tiers downward
    ne = {
        "L1": n_w["L1"] + 0.8 * n_w["L2"] + 0.6 * n_w["L3"] + 0.4 * n_w["L4"],
        "L2": n_w["L2"] + 0.8 * n_w["L3"] + 0.6 * n_w["L4"],
        "L3": n_w["L3"] + 0.8 * n_w["L4"],
        "L4": n_w["L4"],
    }
    se = {
        "L1": s_w["L1"] + 0.8 * s_w["L2"] + 0.6 * s_w["L3"] + 0.4 * s_w["L4"],
        "L2": s_w["L2"] + 0.8 * s_w["L3"] + 0.6 * s_w["L4"],
        "L3": s_w["L3"] + 0.8 * s_w["L4"],
        "L4": s_w["L4"],
    }

    def calc_seg(t: str, k_ev: float, floor_q: float = 0.10) -> float:
        if ne[t] <= 0:
            return 0.0
        q = se[t] / ne[t]
        ev = ne[t] / (ne[t] + k_ev)
        return max(0.0, min(1.0, ((q - floor_q) / (1.0 - floor_q)) * ev))

    s1 = calc_seg("L1", 0.8, 0.0)
    q1 = (se["L1"] / ne["L1"]) if ne["L1"] > 0 else 0.0
    s2 = calc_seg("L2", 2.0, 0.10) * min(1.0, q1 / 0.70)
    q2 = (se["L2"] / ne["L2"]) if ne["L2"] > 0 else 0.0
    s3 = calc_seg("L3", 2.0, 0.10) * min(1.0, q2 / 0.65)
    q3 = (se["L3"] / ne["L3"]) if ne["L3"] > 0 else 0.0
    s4 = calc_seg("L4", 1.8, 0.10) * min(1.0, q3 / 0.60)
    q4 = (se["L4"] / ne["L4"]) if ne["L4"] > 0 else 0.0
    total = round(s1 + s2 + s3 + s4, 1)

    correct_n = sum(
        1 for a in valid_attempts if (a.get("val") is not None and int(a["val"]) == 1) or a.get("verdict") == "correct"
    )
    has_err = correct_n < len(valid_attempts)

    def make_seg(t: str, s_val: float, q_val: float) -> dict[str, Any]:
        direct = tier_stats.get(t)
        direct_n = direct[3] if direct else 0
        direct_ok = direct[2] if direct else 0
        tier_pure_ok = (direct_ok == direct_n) if direct_n > 0 else (not has_err)
        return {
            "t": t,
            "v": round(s_val * 100),
            "acc": round(q_val * 100),
            "tested": ne[t] > 0,
            "directN": direct_n,
            "pureOk": tier_pure_ok and ne[t] > 0,
        }

    segs = [
        make_seg("L1", s1, q1),
        make_seg("L2", s2, q2),
        make_seg("L3", s3, q3),
        make_seg("L4", s4, q4),
    ]

    cutoff_ord = ref_dt.toordinal() - 7
    rec_items = [a for a in valid_attempts if date.fromisoformat(a["date"]).toordinal() >= cutoff_ord]
    old_items = [a for a in valid_attempts if date.fromisoformat(a["date"]).toordinal() < cutoff_ord]
    trend_dir = None
    trend_label = None
    if rec_items and old_items:
        ep = round(sum(1 for a in old_items if int(a.get("val", 0)) == 1) / len(old_items) * 100)
        rp = round(sum(1 for a in rec_items if int(a.get("val", 0)) == 1) / len(rec_items) * 100)
        if rp - ep >= 10:
            trend_dir, trend_label = "up", f"📈 近期回升 {ep}%→{rp}%"
        elif rp - ep <= -10:
            trend_dir, trend_label = "down", f"📉 近期回落 {ep}%→{rp}%"

    heavy_blank = sev_counts["heavy"] + sev_counts["blank"]
    if not has_err:
        inline_badge = {"k": "blue", "t": "0 错 · 全对"}
    elif heavy_blank == 0:
        inline_badge = {"k": "ok", "t": "0 概念错"}
    elif trend_dir == "up":
        inline_badge = {"k": "up", "t": "📈 近期回升"}
    elif trend_dir == "down":
        inline_badge = {"k": "down", "t": "📉 近期回落"}
    else:
        inline_badge = None

    chips: list[dict[str, Any]] = []
    for t in DIFFICULTY_LEVELS:
        if t in tier_stats:
            sw, scred, ok, n = tier_stats[t]
            chips.append({"t": t, "lbl": t, "pct": round(scred / sw * 100) if sw > 0 else 0, "ok": ok, "n": n, "err": n - ok})
        else:
            chips.append({"t": t, "lbl": t, "pct": None, "ok": 0, "n": 0, "err": 0})
    if "UNTAGGED" in tier_stats:
        sw, scred, ok, n = tier_stats["UNTAGGED"]
        chips.append({"t": "UNTAGGED", "lbl": "早期", "pct": round(scred / sw * 100) if sw > 0 else 0, "ok": ok, "n": n, "err": n - ok})

    return {
        "level": total,
        "segs": segs,
        "sev": {
            "blank": sev_counts["blank"],
            "heavy": sev_counts["heavy"],
            "mod": sev_counts["mod"],
            "mild": sev_counts["mild"],
        },
        "sampleN": len(valid_attempts),
        "correctN": correct_n,
        "superseded_error_count": superseded_count,
        "inlineBadge": inline_badge,
        "tierChips": chips,
        "trendDir": trend_dir,
        "trendLabel": trend_label,
    }


def compute_block_exam_points(
    exam_pts: float,
    ladder: dict[str, Any] | None,
    tier_weights: dict[str, float] | None = None,
) -> dict[str, float]:
    """Decompose a block's exam weight into provenPts + riskPts + unvPts == exam_pts.

    Uses standard exam difficulty distribution (default L1 35% / L2 40% / L3 15% / L4 10%):
      - Untested tiers go entirely to `unvPts` (never guessed as pass or fail).
      - Tested tiers split into `provenPts` (wt * min(s, q)), `riskPts` (wt * (1 - q)),
        and `unvPts` (remaining sample-accumulation gap).
    """
    weights = tier_weights or EXAM_TIER_WEIGHTS
    if not ladder or not ladder.get("segs"):
        return {"provenPts": 0.0, "riskPts": 0.0, "unvPts": round(float(exam_pts), 1)}
    prov = risk = unv = 0.0
    for sg in ladder["segs"]:
        wt = float(exam_pts) * weights[sg["t"]]
        if not sg.get("tested"):
            unv += wt
        else:
            s = sg["v"] / 100.0
            q = sg["acc"] / 100.0
            p_t = wt * min(s, q)
            e_t = wt * (1.0 - q)
            u_t = max(0.0, wt - p_t - e_t)
            prov += p_t
            risk += e_t
            unv += u_t
    prov_r = round(prov, 1)
    risk_r = round(risk, 1)
    unv_r = round(max(0.0, float(exam_pts) - prov_r - risk_r), 1)
    return {"provenPts": prov_r, "riskPts": risk_r, "unvPts": unv_r}


def compute_exam_score_bridge(
    block_entries: list[dict[str, Any]],
    full_score: float = 100.0,
) -> dict[str, Any]:
    """Aggregate block-level exam point breakdowns into a unified subject-level ruler & gap bridge.

    Each entry in `block_entries` should contain:
      `name` (or `n`), `pts`, `cur` (0.0-4.0 or None), `provenPts`, `riskPts`, `unvPts`.
    For partially covered subjects (e.g., English missing 30-pt Listening), `estScore` scales
    strictly over `coveredPts` (`(coveredPts - risk) / coveredPts * full_score`) rather than
    silently granting full marks to untested exam sections.
    """
    tot_pts = round(sum(float(b["pts"]) for b in block_entries), 1)
    covered_pts = round(sum(float(b["pts"]) for b in block_entries if b.get("cur") is not None), 1)
    proven = round(sum(float(b["provenPts"]) for b in block_entries), 1)
    risk = round(sum(float(b["riskPts"]) for b in block_entries), 1)
    unv = round(max(0.0, tot_pts - proven - risk), 1)
    ceiling = round(tot_pts - risk, 1)
    est_score = round((covered_pts - risk) / covered_pts * full_score, 1) if covered_pts > 0 else None
    avg_lvl = (
        round(
            sum(float(b["pts"]) * float(b["cur"]) for b in block_entries if b.get("cur") is not None) / covered_pts,
            1,
        )
        if covered_pts > 0
        else None
    )
    ranked = sorted([b for b in block_entries if float(b.get("riskPts", 0)) > 0], key=lambda x: -float(x["riskPts"]))
    top2 = ranked[:2]
    top2_sum = round(sum(float(b["riskPts"]) for b in top2), 1)
    return {
        "totalPts": tot_pts,
        "coveredPts": covered_pts,
        "proven": proven,
        "risk": risk,
        "unv": unv,
        "ceiling": ceiling,
        "estScore": est_score,
        "avgLvl": avg_lvl,
        "topRiskNames": [b.get("name", b.get("n", "")) for b in top2],
        "topRiskSum": top2_sum,
        "topRiskShare": round(top2_sum / risk * 100) if risk > 0 else 0,
    }


def build_summary(
    root: Path,
    subject: str | None = None,
    since: str | None = None,
    weeks: int = 8,
) -> dict[str, Any]:
    """Build a compact, multi-year-scalable summary so LLMs never need to re-read hundreds of raw JSON files."""
    root = ensure_root(root)
    since_date = validate_iso_date(since, "--since") if since else None
    all_records = sorted(load_records(root), key=lambda item: (item["analyzed_on"], item.get("recorded_at", ""), item["batch_id"]))
    filtered_records = []
    for rec in all_records:
        if subject and rec["subject"] != subject:
            continue
        rec_date = (rec.get("archive_dates") or [rec["analyzed_on"]])[-1]
        if since_date and rec_date < since_date:
            continue
        filtered_records.append(rec)

    latest_entries, reanalysis_count = latest_question_entries(filtered_records)
    latest_entries.sort(
        key=lambda pair: (
            (pair[0].get("archive_dates") or [pair[0]["analyzed_on"]])[-1],
            pair[0]["analyzed_on"],
            pair[0]["batch_id"],
            pair[1]["question_id"],
        )
    )

    kp_buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    doubtful_items: list[dict[str, Any]] = []
    weekly_errors: dict[str, Counter[str]] = defaultdict(Counter)

    total_eligible_correct = 0
    total_eligible_incorrect = 0
    total_blank_incorrect = 0

    for record, q in latest_entries:
        rec_subject = record["subject"]
        rec_date = (record.get("archive_dates") or [record["analyzed_on"]])[-1]
        is_eligible = eligible_first_attempt(q)
        is_blank = (q["answer_status"] == "not_answered" or q["verdict"] == "not_answered") and q["verdict"] != "excluded"
        val: int | None = None
        if is_eligible:
            if q["verdict"] == "correct":
                val = 1
                total_eligible_correct += 1
            else:
                val = 0
                total_eligible_incorrect += 1
                if is_blank:
                    total_blank_incorrect += 1

        if (
            q.get("review_required", False)
            or q["verdict"] == "uncertain"
            or q["answer_status"] in {"ambiguous", "corrected_only"}
        ):
            doubtful_items.append(
                {
                    "subject": rec_subject,
                    "batch_id": record["batch_id"],
                    "question_id": q["question_id"],
                    "date": rec_date,
                    "locator": q["locator"],
                    "difficulty_level": q.get("difficulty_level"),
                    "stem": q["stem"],
                    "answer_status": q["answer_status"],
                    "verdict": q["verdict"],
                    "confidence": q["confidence"],
                    "knowledge_points": q["knowledge_points"],
                    "evidence_note": q["evidence_note"],
                    "source_paths": q["source_paths"],
                }
            )

        if val == 0:
            iso_year, iso_week, _ = date.fromisoformat(rec_date).isocalendar()
            week_key = f"{iso_year}-W{iso_week:02d}"
            err_labels = list(q.get("error_types") or [])
            if not err_labels and is_blank:
                err_labels = ["未作答/不会做"]
            for err in err_labels:
                weekly_errors[week_key][err] += 1

        kps = q.get("knowledge_points") or ["未归类知识点"]
        for kp in kps:
            kp_buckets[(rec_subject, kp)].append(
                {
                    "date": rec_date,
                    "batch_id": record["batch_id"],
                    "question_id": q["question_id"],
                    "locator": q["locator"],
                    "val": val,
                    "difficulty_level": q.get("difficulty_level"),
                    "verdict": q["verdict"],
                    "answer_status": q["answer_status"],
                    "is_blank": is_blank,
                    "error_types": list(q.get("error_types") or []),
                    "source_paths": q["source_paths"],
                }
            )

    kp_summaries: list[dict[str, Any]] = []
    active_mistakes_by_kp: list[dict[str, Any]] = []
    mastered_kps: list[str] = []
    pending_tier_upgrade_kps: list[dict[str, Any]] = []
    advancement_kps: list[dict[str, Any]] = []

    latest_date_by_subject: dict[str, str] = {}
    for (kp_subject, _), attempts in kp_buckets.items():
        for a in attempts:
            if a["val"] in {0, 1}:
                prev = latest_date_by_subject.get(kp_subject)
                if prev is None or a["date"] > prev:
                    latest_date_by_subject[kp_subject] = a["date"]

    for (kp_subject, kp_name), attempts in sorted(kp_buckets.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        valid_attempts = [a for a in attempts if a["val"] in {0, 1}]
        valid_seq = [int(a["val"]) for a in valid_attempts]
        valid_dates = [a["date"] for a in valid_attempts]
        valid_tiers = [a["difficulty_level"] for a in valid_attempts]
        recent_slice = attempts[-8:]
        tiered = classify_tiered_mastery(valid_attempts)
        candidate_trend = tiered["candidate_trend"]
        sup_rank = None
        sup_before = None
        if candidate_trend == "趋向掌握" and valid_attempts:
            sup_rank = DIFFICULTY_RANK.get(tiered["highest_mastered_tier"], 2)
            sup_before = valid_attempts[-1]["date"]
        dynamic_mastery = compute_dynamic_mastery_score(
            valid_attempts,
            reference_date=latest_date_by_subject.get(kp_subject),
            superseded_max_rank=sup_rank,
            superseded_before_date=sup_before,
        )
        ladder_mastery = compute_four_tier_ladder(
            valid_attempts,
            reference_date=latest_date_by_subject.get(kp_subject),
            superseded_max_rank=sup_rank,
            superseded_before_date=sup_before,
        )
        mistakes = [a for a in valid_attempts if a["val"] == 0]
        blank_mistakes = [a for a in mistakes if a["is_blank"]]
        err_counter = Counter(err for m in mistakes for err in (m["error_types"] or (["未作答/不会做"] if m["is_blank"] else [])))

        kp_entry = {
            "subject": kp_subject,
            "name": kp_name,
            "n": len(valid_seq),
            "candidate_trend": candidate_trend,
            "highest_mastered_tier": tiered["highest_mastered_tier"],
            "relapsed_tier": tiered["relapsed_tier"],
            "blocking_tier": tiered["blocking_tier"],
            "tier_mastery": tiered["tier_mastery"],
            "tier_breakdown": tiered["tier_breakdown"],
            "dynamic_mastery": dynamic_mastery,
            "ladder_mastery": ladder_mastery,
            "recent_seq": [a["val"] for a in recent_slice],
            "recent_tiers": [a["difficulty_level"] for a in recent_slice],
            "recent_dates": [a["date"] for a in recent_slice],
            "long_term_seq": valid_seq,
            "long_term_tiers": valid_tiers,
            "long_term_dates": valid_dates,
            "total_error_count": len(mistakes),
            "blank_error_count": len(blank_mistakes),
            "top_error_types": dict(err_counter.most_common(5)),
            "earliest_evidence": {
                "batch_id": attempts[0]["batch_id"],
                "question_id": attempts[0]["question_id"],
                "date": attempts[0]["date"],
                "difficulty_level": attempts[0]["difficulty_level"],
                "source_paths": attempts[0]["source_paths"],
            },
            "latest_evidence": {
                "batch_id": attempts[-1]["batch_id"],
                "question_id": attempts[-1]["question_id"],
                "date": attempts[-1]["date"],
                "difficulty_level": attempts[-1]["difficulty_level"],
                "source_paths": attempts[-1]["source_paths"],
                "verdict": attempts[-1]["verdict"],
                "answer_status": attempts[-1]["answer_status"],
            },
        }
        kp_summaries.append(kp_entry)
        if tiered["exclude_as_fully_mastered"]:
            mastered_kps.append(kp_name)
            if tiered["blocking_tier"] in {"L3", "L4"}:
                advancement_kps.append(
                    {
                        "subject": kp_subject,
                        "knowledge_point": kp_name,
                        "highest_mastered_tier": tiered["highest_mastered_tier"],
                        "blocking_tier": tiered["blocking_tier"],
                        "tier_mastery": tiered["tier_mastery"],
                    }
                )
        else:
            if tiered["highest_mastered_tier"] == "L1" and tiered["blocking_tier"] is None:
                pending_tier_upgrade_kps.append(
                    {
                        "subject": kp_subject,
                        "knowledge_point": kp_name,
                        "tier_mastery": tiered["tier_mastery"],
                        "next_verify_tier": "L2",
                    }
                )
            if mistakes:
                active_mistakes_by_kp.append(
                    {
                        "subject": kp_subject,
                        "knowledge_point": kp_name,
                        "candidate_trend": candidate_trend,
                        "highest_mastered_tier": tiered["highest_mastered_tier"],
                        "blocking_tier": tiered["blocking_tier"],
                        "tier_mastery": tiered["tier_mastery"],
                        "mistake_count": len(mistakes),
                        "blank_count": len(blank_mistakes),
                        "error_types": dict(err_counter.most_common()),
                        "recent_mistake_refs": [
                            {
                                "batch_id": m["batch_id"],
                                "question_id": m["question_id"],
                                "date": m["date"],
                                "locator": m["locator"],
                                "difficulty_level": m["difficulty_level"],
                                "is_blank": m["is_blank"],
                                "error_types": m["error_types"],
                                "source_paths": m["source_paths"],
                            }
                            for m in mistakes[-5:]
                        ],
                    }
                )

    sorted_week_keys = sorted(weekly_errors.keys())[-max(1, weeks):]
    all_err_totals: Counter[str] = Counter()
    for wk in sorted_week_keys:
        all_err_totals.update(weekly_errors[wk])
    error_series = {
        err: [weekly_errors[wk].get(err, 0) for wk in sorted_week_keys]
        for err, _ in all_err_totals.most_common()
    }

    indexed = indexed_images(root)
    pending_by_subject: Counter[str] = Counter()
    for info in indexed.values():
        if info["rel_paths"] and info["state"] in {"new", "needs_followup"}:
            for subj in info["subjects"] or ["未分类"]:
                pending_by_subject[subj] += 1

    return {
        "root": str(root),
        "visible_output_dir": str(study_paths(root)["visible_output"]),
        "scope": {
            "subject": subject or "all",
            "since": since_date,
            "weeks_window": weeks,
            "total_archived_batches": len(all_records),
            "filtered_batches": len(filtered_records),
            "deduplicated_questions": len(latest_entries),
            "merged_reanalysis": reanalysis_count,
        },
        "profile": read_profile(root),
        "dynamic_scoring_model": {
            "mixed_daily_upload_unified": True,
            "half_life_days": DYNAMIC_HALF_LIFE_DAYS,
            "superseded_error_factor": SUPERSEDED_ERROR_FACTOR,
            "tier_weights": DYNAMIC_TIER_WEIGHTS,
            "tier_caps": DYNAMIC_TIER_CAPS,
        },
        "totals": {
            "eligible_independent_attempts": total_eligible_correct + total_eligible_incorrect,
            "correct": total_eligible_correct,
            "incorrect": total_eligible_incorrect,
            "blank_as_incorrect": total_blank_incorrect,
            "doubtful_items": len(doubtful_items),
        },
        "queue_status": {
            "pending_by_subject": dict(sorted(pending_by_subject.items())),
            "missing_paths": sum(len(info["missing_paths"]) for info in indexed.values()),
            "cold_archived_paths": sum(len(info["cold_archived_paths"]) for info in indexed.values()),
        },
        "knowledge_points": kp_summaries,
        "weekly_error_matrix": {
            "weeks": sorted_week_keys,
            "error_series": error_series,
        },
        "doubtful_items": doubtful_items,
        "active_mistakes_by_kp": active_mistakes_by_kp,
        "pending_tier_upgrade_kps": pending_tier_upgrade_kps,
        "advancement_kps": advancement_kps,
        "mastered_kps_excluded_by_default": mastered_kps,
    }


def output_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def cmd_scan(args: argparse.Namespace) -> int:
    root = ensure_root(Path(args.root))
    result = scan_archive(root, full_verify=args.full_verify)
    if args.subject:
        result["images"] = [item for item in result["images"] if args.subject in item["subjects"]]
    if args.date:
        chosen_date = validate_iso_date(args.date, "--date")
        result["images"] = [item for item in result["images"] if chosen_date in item["archive_dates"]]
    if args.json:
        output_json(result)
    else:
        print(
            f"已扫描 {result['discovered_paths']} 张照片路径，识别出 {result['unique_images']} 份不同图片内容"
            f"（缓存复用 {result['hash_reused_paths']}，新算哈希 {result['hashed_paths']}）。"
        )
        print(
            f"已记录 {result['missing_paths']} 条失联路径、{result['cold_archived_paths']} 条冷归档年份路径。原图未移动、复制或修改。"
        )
        for item in result["images"]:
            print(f"{item['image_id']}  {'、'.join(item['subjects'])}  {'、'.join(item['archive_dates'])}  {'; '.join(item['rel_paths'])}")
    return 0


def filtered_items(items: Iterable[dict[str, Any]], subject: str | None, selected_date: str | None) -> list[dict[str, Any]]:
    output = []
    for item in items:
        if subject and subject not in item.get("subjects", [item.get("subject")]):
            continue
        if selected_date and selected_date not in item.get("archive_dates", []):
            continue
        output.append(item)
    return output


def cmd_status(args: argparse.Namespace) -> int:
    root = ensure_root(Path(args.root))
    paths = study_paths(root)
    manifest = read_manifest(paths["manifest"])
    indexed = indexed_images(root)
    present = [item for item in indexed.values() if item["rel_paths"]]
    new = [item for item in present if item["state"] == "new"]
    followup = [item for item in present if item["state"] == "needs_followup"]
    records = load_records(root)
    value = {
        "root": str(root),
        "unique_images": len(present),
        "new_images": len(new),
        "needs_followup_images": len(followup),
        "analyzed_batches": len(records),
        "missing_paths": sum(len(item["missing_paths"]) for item in indexed.values()),
        "cold_archived_paths": sum(len(item["cold_archived_paths"]) for item in indexed.values()),
        "manifest_updated_at": manifest.get("updated_at"),
        "database": str(paths["database"]),
        "record_dir": str(paths["records"]),
        "report": str(paths["reports"] / "learning-report.md"),
        "visible_output_dir": str(paths["visible_output"]),
    }
    if args.json:
        output_json(value)
    else:
        print(f"照片内容：{value['unique_images']} 份；新照片待处理：{value['new_images']} 份；待核对：{value['needs_followup_images']} 份")
        print(f"已存分析批次：{value['analyzed_batches']}；失联路径：{value['missing_paths']}；冷归档年份路径：{value['cold_archived_paths']}")
        print(f"内部档案目录：{paths['base']}；可见输出目录：{paths['visible_output']}")
    return 0


def cmd_pending(args: argparse.Namespace) -> int:
    root = ensure_root(Path(args.root))
    indexed = indexed_images(root)
    items = [item for item in indexed.values() if item["rel_paths"] and item["state"] in {"new", "needs_followup"}]
    if args.subject:
        items = [item for item in items if args.subject in item["subjects"]]
    if args.date:
        selected_date = validate_iso_date(args.date, "--date")
        items = [item for item in items if selected_date in item["archive_dates"]]
    items.sort(key=lambda item: (item["archive_dates"], item["subjects"], item["rel_paths"]))
    if args.json:
        output_json({"pending_images": len(items), "images": items})
    else:
        if not items:
            print("没有新增或待核对照片。")
        for item in items:
            print(f"{item['state']}  {item['image_id']}  {'; '.join(item['rel_paths'])}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    root = ensure_root(Path(args.root))
    raw = load_json(Path(args.file).expanduser().resolve())
    record = normalize_and_validate_record(root, raw)
    print(f"档案有效：{record['batch_id']}；{len(record['images'])} 个图片路径；{len(record['questions'])} 道题。")
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    root = ensure_root(Path(args.root))
    raw = load_json(Path(args.file).expanduser().resolve())
    record = normalize_and_validate_record(root, raw)
    write_rep = not args.no_report
    result = persist_record(root, record, write_report=write_rep)
    print(("已存在相同批次，未重复写入" if result["already_ingested"] else "已保存模型分析记录") + f"：{result['record_path']}")
    if write_rep:
        print(f"报告已更新：{study_paths(root)['reports'] / 'learning-report.md'}")
        print(f"可见副本已同步：{study_paths(root)['visible_output'] / 'learning-report.md'}")
    else:
        print("已按 --no-report 仅完成入库留存，待用户确认后再输出报告与看板。")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    root = ensure_root(Path(args.root))
    if args.output:
        output_path = Path(args.output).expanduser()
        if not output_path.is_absolute():
            output_path = root / output_path
        text = render_report(root, link_prefix="../" if output_path.parent == study_paths(root)["visible_output"] else "../../")
        write_atomic(output_path, text.encode("utf-8"))
        print(f"学习报告已生成：{output_path.resolve()}")
        return 0
    written = write_report_outputs(root, include_visible=not args.no_visible_mirror)
    print(f"学习报告已生成：{written['internal'].resolve()}")
    if "visible" in written:
        print(f"可见输出已同步：{written['visible'].resolve()}")
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    root = ensure_root(Path(args.root))
    summary = build_summary(root, subject=args.subject, since=args.since, weeks=args.weeks)
    if args.json:
        output_json(summary)
    else:
        sc = summary["scope"]
        tot = summary["totals"]
        print(f"范围：{sc['subject']}（批次 {sc['filtered_batches']}/{sc['total_archived_batches']}，去重题条 {sc['deduplicated_questions']}）")
        print(
            f"有效独立样本：{tot['eligible_independent_attempts']}（正确 {tot['correct']}，错误 {tot['incorrect']}，其中空白计错 {tot['blank_as_incorrect']}）；疑问待核对：{tot['doubtful_items']}"
        )
        for kp in summary["knowledge_points"]:
            print(
                f"- [{kp['candidate_trend']}] {kp['subject']} · {kp['name']} "
                f"({kp['tier_mastery']} | n={kp['n']}, 错={kp['total_error_count']}, 空白={kp['blank_error_count']})"
            )
    return 0


def cmd_close_followup(args: argparse.Namespace) -> int:
    root = ensure_root(Path(args.root))
    entry = close_followup_image(root, args.image, args.note)
    print(f"已关闭待核对状态：{entry['image_id']}（{entry['note']}）")
    return 0


def cmd_rebuild(args: argparse.Namespace) -> int:
    root = ensure_root(Path(args.root))
    result = database_rebuild(root, write_report=not args.no_report)
    print(f"已从不可变分析记录重建索引：{result['batches']} 个批次，{result['questions']} 道题。")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="孩子本地学习档案：扫描照片、验证和保存大模型分析、聚合长期摘要；此工具不自动识图或批改。"
    )
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[3]), help="照片根目录")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan = subparsers.add_parser("scan", help="只读增量扫描科目/日期目录并更新 manifest（未变更文件复用缓存哈希）")
    scan.add_argument("--subject")
    scan.add_argument("--date", help="YYYY-MM-DD")
    scan.add_argument("--full-verify", action="store_true", help="忽略 stat 缓存，强制全量重算 SHA-256")
    scan.add_argument("--json", action="store_true")
    scan.set_defaults(func=cmd_scan)

    status = subparsers.add_parser("status", help="显示档案队列状态")
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=cmd_status)

    pending = subparsers.add_parser("pending", help="列出新增与待核对照片路径")
    pending.add_argument("--subject")
    pending.add_argument("--date", help="YYYY-MM-DD")
    pending.add_argument("--json", action="store_true")
    pending.set_defaults(func=cmd_pending)

    validate = subparsers.add_parser("validate", help="校验一份大模型分析 JSON")
    validate.add_argument("file")
    validate.set_defaults(func=cmd_validate)

    ingest = subparsers.add_parser("ingest", help="验证并不可变地按年份保存分析 JSON")
    ingest.add_argument("file")
    ingest.add_argument("--no-report", action="store_true", help="仅入库留存，不立即刷新 Markdown 报告")
    ingest.set_defaults(func=cmd_ingest)

    report = subparsers.add_parser("report", help="从已存档模型分析生成 Markdown 摘要（默认同步写入可见目录）")
    report.add_argument("--output")
    report.add_argument("--no-visible-mirror", action="store_true", help="仅写入 .study/reports/，不写入可见目录")
    report.set_defaults(func=cmd_report)

    summary = subparsers.add_parser("summary", help="本地聚合紧凑学情摘要 JSON（防多年历史撑爆大模型上下文）")
    summary.add_argument("--subject")
    summary.add_argument("--since", help="YYYY-MM-DD，只统计该归档日期及之后的批次")
    summary.add_argument("--weeks", type=int, default=8, help="错因周矩阵保留最近多少个活跃周（默认 8）")
    summary.add_argument("--json", action="store_true")
    summary.set_defaults(func=cmd_summary)

    close_fu = subparsers.add_parser("close-followup", help="将已解决或家长决定跳过的 needs_followup 照片关闭为 reviewed")
    close_fu.add_argument("--image", required=True, help="image_id、完整 SHA-256 或相对路径")
    close_fu.add_argument("--note", default="家长确认关闭待核对状态", help="关闭说明")
    close_fu.set_defaults(func=cmd_close_followup)

    rebuild = subparsers.add_parser("rebuild", help="从 manifest 和不可变记录重建 SQLite 投影")
    rebuild.add_argument("--no-report", action="store_true", help="仅重建索引，不立即重写报告")
    rebuild.set_defaults(func=cmd_rebuild)

    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ArchiveError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    except (OSError, sqlite3.Error) as exc:
        print(f"存储错误：{exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
