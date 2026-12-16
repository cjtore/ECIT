#!/usr/bin/env python3
"""
Verify Markdown -> Lean 4 theorem hyperlinks across the ECIT repository.

Checks every Markdown link pointing to `formalization/ECIT/*.lean` (optionally with
`#L<line>` anchors):
  1. Target .lean file exists relative to the Markdown file.
  2. If `#L<line>` is present, the line number is within file bounds.
  3. If the link text mentions a backticked identifier (e.g. `relational_accel_formula`
     or `ECIT.relational_accel_formula`), that symbol exists in the target .lean file
     (and checks whether the line anchor matches its declaration).

Outputs a machine-readable JSON report when `--json-out` is passed.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+\.lean(?:#L\d+(?:-L\d+)?)?)\)")
BACKTICK_ID_RE = re.compile(r"`(?:ECIT\.)?([A-Za-z_][A-Za-z0-9_']*)`")
DECL_RE = re.compile(r"^\s*(?:theorem|lemma|def|structure|inductive|abbrev|axiom|#print\s+axioms)\s+(?:ECIT\.)?([A-Za-z_][A-Za-z0-9_']*)")


def index_lean_declarations(lean_path: Path) -> Tuple[int, Dict[str, int]]:
    lines = lean_path.read_text(encoding="utf-8").splitlines()
    decls: Dict[str, int] = {}
    for idx, line in enumerate(lines, 1):
        m = DECL_RE.match(line)
        if m:
            sym = m.group(1)
            if sym not in decls:
                decls[sym] = idx
    return len(lines), decls


def verify_repo(repo_root: Path) -> Dict[str, Any]:
    md_files = sorted(
        p for p in repo_root.rglob("*.md")
        if ".git" not in p.parts and ".lake" not in p.parts and "outlet" not in p.parts
    )

    lean_cache: Dict[Path, Tuple[int, Dict[str, int]]] = {}
    checked_links: List[Dict[str, Any]] = []
    broken_links: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    for md_path in md_files:
        rel_md = md_path.relative_to(repo_root).as_posix()
        text = md_path.read_text(encoding="utf-8")
        in_fence = False
        for line_no, line in enumerate(text.splitlines(), 1):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for match in LINK_RE.finditer(line):
                link_text = match.group(1)
                raw_target = match.group(2)

                if raw_target.startswith("http://") or raw_target.startswith("https://"):
                    continue

                if "#L" in raw_target:
                    path_part, anchor = raw_target.split("#", 1)
                    m_line = re.match(r"L(\d+)", anchor)
                    anchor_line: Optional[int] = int(m_line.group(1)) if m_line else None
                else:
                    path_part = raw_target
                    anchor_line = None

                target_path = (md_path.parent / path_part).resolve()
                entry: Dict[str, Any] = {
                    "source_md": rel_md,
                    "source_line": line_no,
                    "link_text": link_text,
                    "target": raw_target,
                }

                if not target_path.exists():
                    entry["error"] = f"Target Lean file not found: {path_part}"
                    broken_links.append(entry)
                    continue

                if target_path not in lean_cache:
                    lean_cache[target_path] = index_lean_declarations(target_path)
                total_lines, decls = lean_cache[target_path]

                if anchor_line is not None and (anchor_line < 1 or anchor_line > total_lines):
                    entry["error"] = f"Anchor #L{anchor_line} out of range (1..{total_lines})"
                    broken_links.append(entry)
                    continue

                # Check any backticked symbol inside link text
                syms = BACKTICK_ID_RE.findall(link_text)
                sym_issue = False
                for sym in syms:
                    if sym.endswith(".lean"):
                        continue
                    if sym not in decls:
                        entry["error"] = f"Symbol `{sym}` not found in {target_path.name}"
                        broken_links.append(entry)
                        sym_issue = True
                        break
                    if anchor_line is not None and decls[sym] != anchor_line:
                        warnings.append({
                            **entry,
                            "warning": f"Symbol `{sym}` is declared at L{decls[sym]}, not L{anchor_line}",
                            "expected_line": decls[sym],
                        })

                if not sym_issue:
                    checked_links.append(entry)

    return {
        "ok": len(broken_links) == 0,
        "total_md_scanned": len(md_files),
        "total_lean_links_valid": len(checked_links),
        "broken_links_count": len(broken_links),
        "warnings_count": len(warnings),
        "broken_links": broken_links,
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Markdown -> Lean 4 theorem links.")
    parser.add_argument("--repo-root", default=".", help="Path to ECIT repository root")
    parser.add_argument("--json-out", default="", help="Optional path to write JSON report")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any broken links exist")
    args = parser.parse_args()

    result = verify_repo(Path(args.repo_root).resolve())
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    status = "OK" if result["ok"] else "FAILED"
    print(
        f"[verify_theorem_links] {status} | scanned={result['total_md_scanned']} md | "
        f"valid_links={result['total_lean_links_valid']} | broken={result['broken_links_count']} | "
        f"warnings={result['warnings_count']}"
    )
    for b in result["broken_links"]:
        print(f"  ERROR {b['source_md']}:{b['source_line']} -> {b['target']} ({b['error']})")
    for w in result["warnings"]:
        print(f"  WARN  {w['source_md']}:{w['source_line']} -> {w['target']} ({w['warning']})")

    if args.strict and not result["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
