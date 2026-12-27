#!/usr/bin/env python3
"""
ECIT Atomic Research Queue Validator (Zero Third-Party Dependencies).

Validates per-idea JSON files in `knowledge/queue/IDEA-XXX.json` so parallel
agent branches never collide on a single monolithic queue file.

Checks:
  1. Queue directory exists and contains at least one IDEA-*.json file.
  2. Legacy monolithic `knowledge/research_queue.json` is absent (in --strict mode).
  3. Every non-template *.json file matches `^IDEA-(\\d{3})\\.json$`.
  4. Each file is valid UTF-8 JSON object with `data["id"] == path.stem`.
  5. No duplicate `id`, `exp_id`, or target script paths across entries.
  6. Required fields are present and valid for the entry's status/kind.
  7. Dynamically computes `next_idea_id` and `next_exp_id` from `knowledge/queue/`.

Usage:
  python3 scripts/validate_research_queue.py --strict
  python3 scripts/validate_research_queue.py --strict --next-ids
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_QUEUE_DIR = Path("knowledge/queue")
DEFAULT_LEGACY_FILE = Path("knowledge/research_queue.json")

FILE_PATTERN = re.compile(r"^IDEA-(\d{3})\.json$")
ID_PATTERN = re.compile(r"^IDEA-(\d{3})$")
EXP_PATTERN = re.compile(r"(?<![A-Za-z0-9])(exp(\d+))(?![A-Za-z0-9])")

VALID_STATUSES = {
    "candidate",
    "queued",
    "in_progress",
    "in_review",
    "pass_candidate",
    "verified_pass",
    "completed",
    "merged",
    "refuted",
    "parked",
    "rejected",
}
VALID_VERDICTS = {"PASS", "REFINED", "REFUTED", "FAIL"}

FULL_REQUIRED_STR_FIELDS = (
    "title",
    "track",
    "assigned_playbook",
    "target_script",
    "target_chain",
    "hypothesis",
    "mandatory_ablation",
)


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _extract_exp(data: Dict[str, Any]) -> Tuple[Optional[str], Optional[int], Optional[str]]:
    explicit = data.get("exp_id")
    script = data.get("target_script") or data.get("experiment")
    script_str = script.strip() if isinstance(script, str) and script.strip() else None

    if _is_nonempty_str(explicit):
        exp_str = explicit.strip()
        m = EXP_PATTERN.search(exp_str)
        if m:
            return m.group(1), int(m.group(2)), script_str
        return exp_str, None, script_str

    if script_str:
        m = EXP_PATTERN.search(script_str)
        if m:
            return m.group(1), int(m.group(2)), script_str

    return None, None, script_str


def validate_queue(
    queue_dir: Path,
    legacy_file: Path,
    strict: bool = False,
) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []
    seen_ids: Dict[str, Path] = {}
    seen_exps: Dict[str, Path] = {}
    seen_scripts: Dict[str, Path] = {}
    idea_nums: List[int] = []
    exp_nums: List[int] = []
    entries_count = 0

    if legacy_file.exists():
        msg = (
            f"Legacy monolithic queue file still exists: {legacy_file} "
            "(migrate entries to knowledge/queue/IDEA-XXX.json and delete it)."
        )
        if strict:
            errors.append(msg)
        else:
            warnings.append(msg)

    if not queue_dir.exists() or not queue_dir.is_dir():
        errors.append(f"Queue directory not found: {queue_dir}")
        return {
            "status": "FAIL",
            "files_count": 0,
            "errors": errors,
            "warnings": warnings,
            "max_idea_num": 0,
            "max_exp_num": 0,
            "next_idea_id": "IDEA-001",
            "next_exp_id": "exp01",
        }

    json_files = sorted(p for p in queue_dir.glob("*.json") if not p.name.startswith("_"))
    if not json_files:
        errors.append(f"No IDEA-*.json files found in {queue_dir}")

    for path in json_files:
        fname_match = FILE_PATTERN.match(path.name)
        if not fname_match:
            errors.append(f"{path}: filename must match ^IDEA-(\\d{{3}})\\.json$")
            continue

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            errors.append(f"{path}: invalid UTF-8 JSON ({exc})")
            continue

        if not isinstance(data, dict):
            errors.append(f"{path}: root JSON value must be an object")
            continue

        entries_count += 1
        idea_id = data.get("id")
        if not _is_nonempty_str(idea_id):
            errors.append(f"{path}: missing or non-string 'id'")
            continue
        idea_id = idea_id.strip()
        id_match = ID_PATTERN.match(idea_id)
        if not id_match:
            errors.append(f"{path}: invalid 'id' format '{idea_id}' (expected IDEA-XXX)")
            continue
        if idea_id != path.stem:
            errors.append(f"{path}: 'id' ('{idea_id}') does not match filename stem ('{path.stem}')")

        if idea_id in seen_ids:
            errors.append(f"{path}: duplicate id '{idea_id}' (already in {seen_ids[idea_id]})")
        else:
            seen_ids[idea_id] = path
            idea_nums.append(int(id_match.group(1)))

        status = data.get("status")
        if not _is_nonempty_str(status) or status.strip() not in VALID_STATUSES:
            errors.append(
                f"{path}: invalid or missing 'status' ({status!r}); "
                f"expected one of {sorted(VALID_STATUSES)}"
            )
            status_norm = ""
        else:
            status_norm = status.strip()

        if "verdict" in data and data["verdict"] is not None:
            verdict = data["verdict"]
            if not _is_nonempty_str(verdict) or verdict.strip() not in VALID_VERDICTS:
                errors.append(
                    f"{path}: invalid 'verdict' ({verdict!r}); "
                    f"expected one of {sorted(VALID_VERDICTS)}"
                )

        # Duplicate exp_id / script path checks
        exp_id, exp_num, script_str = _extract_exp(data)
        if exp_id is not None:
            if exp_id in seen_exps:
                errors.append(f"{path}: duplicate exp_id '{exp_id}' (already in {seen_exps[exp_id]})")
            else:
                seen_exps[exp_id] = path
        if exp_num is not None:
            exp_nums.append(exp_num)
        if script_str is not None:
            if script_str in seen_scripts:
                errors.append(f"{path}: duplicate script path '{script_str}' (already in {seen_scripts[script_str]})")
            else:
                seen_scripts[script_str] = path

        # Required fields by entry kind
        is_compact_merged = (
            status_norm == "merged"
            and "title" not in data
            and "hypothesis" not in data
        )
        if is_compact_merged:
            chain_val = data.get("chain_id") or data.get("target_chain")
            exp_val = data.get("experiment") or data.get("target_script")
            if not _is_nonempty_str(chain_val):
                errors.append(f"{path}: compact merged entry missing 'chain_id' (or 'target_chain')")
            if not _is_nonempty_str(exp_val):
                errors.append(f"{path}: compact merged entry missing 'experiment' (or 'target_script')")
        elif status_norm == "candidate":
            for key in ("title", "hypothesis"):
                if not _is_nonempty_str(data.get(key)):
                    errors.append(f"{path}: candidate entry missing non-empty '{key}'")
        elif status_norm:
            for key in FULL_REQUIRED_STR_FIELDS:
                if not _is_nonempty_str(data.get(key)):
                    errors.append(f"{path}: missing non-empty required field '{key}'")
            priority = data.get("priority")
            if isinstance(priority, bool) or not isinstance(priority, int) or priority < 1:
                errors.append(f"{path}: 'priority' must be an integer >= 1 (got {priority!r})")
            criteria = data.get("acceptance_criteria")
            if (
                not isinstance(criteria, list)
                or not criteria
                or not all(_is_nonempty_str(c) for c in criteria)
            ):
                errors.append(f"{path}: 'acceptance_criteria' must be a non-empty list of non-empty strings")

    max_idea_num = max(idea_nums, default=0)
    max_exp_num = max(exp_nums, default=0)

    return {
        "status": "PASS" if not errors else "FAIL",
        "files_count": entries_count,
        "errors": errors,
        "warnings": warnings,
        "max_idea_num": max_idea_num,
        "max_exp_num": max_exp_num,
        "max_idea_id": f"IDEA-{max_idea_num:03d}" if max_idea_num else "none",
        "max_exp_id": f"exp{max_exp_num:02d}" if max_exp_num else "none",
        "next_idea_id": f"IDEA-{max_idea_num + 1:03d}",
        "next_exp_id": f"exp{max_exp_num + 1:02d}",
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate atomic ECIT research queue files in knowledge/queue/IDEA-*.json."
    )
    parser.add_argument("--queue-dir", type=Path, default=DEFAULT_QUEUE_DIR)
    parser.add_argument("--legacy-file", type=Path, default=DEFAULT_LEGACY_FILE)
    parser.add_argument("--strict", action="store_true", help="Exit 1 on any validation error (including legacy file present).")
    parser.add_argument("--next-ids", action="store_true", help="Print dynamically computed next IDEA and exp IDs.")
    args = parser.parse_args()

    result = validate_queue(args.queue_dir, args.legacy_file, strict=args.strict)

    for warn in result["warnings"]:
        print(f"[validate_research_queue] WARN: {warn}", file=sys.stderr)
    for err in result["errors"]:
        print(f"[validate_research_queue] ERROR: {err}", file=sys.stderr)

    print(
        f"[validate_research_queue] status={result['status']} "
        f"files={result['files_count']} "
        f"errors={len(result['errors'])} "
        f"warnings={len(result['warnings'])}"
    )

    if args.next_ids:
        print(f"max_idea_id={result['max_idea_id']}")
        print(f"max_exp_id={result['max_exp_id']}")
        print(f"next_idea_id={result['next_idea_id']}")
        print(f"next_exp_id={result['next_exp_id']}")

    if args.strict and result["status"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
