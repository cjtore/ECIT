#!/usr/bin/env python3
"""
GitHub Flavored Markdown + MathJax Linter & Auto-Fixer for ECIT.

Zero third-party dependencies (Python 3 standard library only).
Designed for instant local checks in Antigravity IDE and automated CI gates.

Usage:
  python3 scripts/lint_github_math.py                  # Check theory/, paper/, docs/, examples/
  python3 scripts/lint_github_math.py theory/teea/     # Check specific file or directory
  python3 scripts/lint_github_math.py --fix            # Auto-fix safe GitHub MathJax issues
  python3 scripts/lint_github_math.py --strict         # Exit 1 on errors (for GitHub Actions CI)
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence, Tuple


DEFAULT_TARGETS = ("theory", "paper", "docs", "examples")

# Matches inline $...$ (not $$, not already $`...`$)
INLINE_DOLLAR_RE = re.compile(r"(?<!\$)\$(?!\$|`)(.+?)(?<!\$|`)\$(?!\$)")
# Matches GitHub backtick-protected inline math $`...`$
INLINE_BACKTICK_MATH_RE = re.compile(r"\$`[^`]+`\$")
# Matches raw LaTeX commands that should never appear outside math/code spans
RAW_LATEX_RE = re.compile(
    r"\\(?:mathcal|mathbb|mathfrak|nabla|frac|sum|int|prod|bigoplus|bigotimes|xrightarrow|underbrace|substack)\b"
)


@dataclass
class Issue:
    path: Path
    line: int
    severity: str  # "ERROR" or "WARN"
    code: str
    message: str


def strip_code_and_math_for_raw_scan(line: str) -> str:
    """Remove $`...`$, inline `...`, and balanced $...$ spans to detect raw LaTeX leaks."""
    s = INLINE_BACKTICK_MATH_RE.sub(" ", line)
    # Remove inline code spans `...`
    s = re.sub(r"`[^`]+`", " ", s)
    # Remove balanced $...$ spans
    s = INLINE_DOLLAR_RE.sub(" ", s)
    return s


def count_unprotected_dollars(line: str) -> int:
    """Count standalone $ delimiters outside $`...`$ and `...` code spans."""
    s = INLINE_BACKTICK_MATH_RE.sub(" ", line)
    s = re.sub(r"`[^`]+`", " ", s)
    # Exclude escaped \$ and $$
    s = s.replace(r"\$", "  ").replace("$$", "  ")
    return s.count("$")


def lint_file(path: Path) -> List[Issue]:
    issues: List[Issue] = []
    lines = path.read_text(encoding="utf-8").splitlines()

    in_code = False
    in_dd = False
    dd_start_line = 0

    for idx, line in enumerate(lines, 1):
        stripped = line.strip()

        # Toggle fenced code blocks
        if stripped.startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue

        # Display math delimiters $$ or > $$
        if stripped in ("$$", "> $$"):
            if not in_dd:
                in_dd = True
                dd_start_line = idx
                if stripped == "> $$":
                    issues.append(Issue(
                        path, idx, "WARN", "BLOCKQUOTE_DD",
                        "Display math '$$ ' inside '>' blockquote is fragile on GitHub; prefer plain paragraph + bold header.",
                    ))
                if idx > 1 and lines[idx - 2].strip() not in ("", ">"):
                    issues.append(Issue(
                        path, idx, "ERROR", "DD_SPACING",
                        "Missing blank line before opening '$$'.",
                    ))
            else:
                in_dd = False
                if idx < len(lines) and lines[idx].strip() not in ("", ">"):
                    issues.append(Issue(
                        path, idx, "ERROR", "DD_SPACING",
                        "Missing blank line after closing '$$'.",
                    ))
            continue

        if in_dd:
            if r"\tag{" in line:
                issues.append(Issue(
                    path, idx, "ERROR", "TAG_IN_DISPLAY",
                    r"'\tag{...}' collapses width in GitHub MathJax (mlabeledtr bug); use '\qquad \text{(N)}'.",
                ))
            if re.search(r"\\text\{[^}]*\*[^}]*\}", line):
                issues.append(Issue(
                    path, idx, "ERROR", "ITALIC_IN_TEXT",
                    r"Markdown '*...*' inside '\text{...}' injects <em> before MathJax; use '\textit{...}'.",
                ))
            continue

        # Outside display math & code blocks: strip inline code spans before scanning
        no_code = re.sub(r"`[^`]+`", " ", INLINE_BACKTICK_MATH_RE.sub(" ", line))

        if r"\(" in no_code or r"\)" in no_code or r"\[" in no_code or r"\]" in no_code:
            issues.append(Issue(
                path, idx, "ERROR", "LATEX_DELIM",
                r"Unsupported GitHub delimiter '\(...\)' or '\[...\]'; use '$...$' or '$$...$$'.",
            ))

        # Check odd number of standalone $ on line
        n_dollars = count_unprotected_dollars(line)
        if n_dollars % 2 == 1:
            issues.append(Issue(
                path, idx, "ERROR", "UNBALANCED_INLINE_DOLLAR",
                f"Unbalanced inline '$' count ({n_dollars}) on line; breaks MathJax on remainder of paragraph.",
            ))

        # Check >= 2 underscores across unprotected inline $...$ on the same line
        parts = re.split(r"(`[^`]+`)", INLINE_BACKTICK_MATH_RE.sub(" ", line))
        math_underscores = 0
        for i in range(0, len(parts), 2):
            for m in INLINE_DOLLAR_RE.finditer(parts[i]):
                math_underscores += m.group(1).count("_")
        if math_underscores >= 2:
            issues.append(Issue(
                path, idx, "ERROR", "UNPROTECTED_SUBSCRIPT",
                "Multiple '_' inside unprotected '$...$' on same line can trigger GFM italics; wrap with $`...`$.",
            ))

        # Check raw LaTeX commands leaked outside math/code
        raw_scan = strip_code_and_math_for_raw_scan(line)
        raw_match = RAW_LATEX_RE.search(raw_scan)
        if raw_match:
            issues.append(Issue(
                path, idx, "ERROR", "RAW_LATEX_OUTSIDE_MATH",
                f"Raw LaTeX command '{raw_match.group(0)}' detected outside math delimiters.",
            ))

    if in_dd:
        issues.append(Issue(
            path, dd_start_line, "ERROR", "UNBALANCED_DD",
            "Unclosed display math block '$$'.",
        ))
    return issues


def auto_fix_file(path: Path) -> Tuple[bool, int]:
    """Apply safe mechanical GitHub MathJax fixes in place."""
    orig = path.read_text(encoding="utf-8")
    text = orig
    changes = 0

    # 1. \( ... \) -> $...$
    def _repl_paren(m: re.Match[str]) -> str:
        nonlocal changes
        changes += 1
        return f"${m.group(1).strip()}$"

    text = re.sub(r"\\\((.+?)\\\)", _repl_paren, text)

    # 2. *italic* inside \text{...} -> \textit{...}
    def _repl_ital(m: re.Match[str]) -> str:
        nonlocal changes
        changes += 1
        return r"\text{" + m.group(1) + r"}\textit{" + m.group(2) + r"}\text{" + m.group(3) + "}"

    text = re.sub(r"\\text\{([^}]*)\*([^*]+)\*([^}]*)\}", _repl_ital, text)

    # 3. Line-by-line display spacing, \tag{}, \{ \}, and inline $...$ -> $`...`$ protection
    lines = text.splitlines()
    out: List[str] = []
    in_code = False
    in_dd = False

    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code = not in_code
            out.append(line)
            continue
        if in_code:
            out.append(line)
            continue

        if stripped in ("$$", "> $$"):
            if not in_dd:
                if out and out[-1].strip() not in ("", ">"):
                    out.append(">" if stripped == "> $$" else "")
                    changes += 1
                out.append(line)
                in_dd = True
            else:
                out.append(line)
                in_dd = False
                if i + 1 < len(lines) and lines[i + 1].strip() not in ("", ">"):
                    out.append(">" if stripped == "> $$" else "")
                    changes += 1
            continue

        if in_dd:
            new_l, n_tag = re.subn(r"\s*\\tag\{([^}]+)\}", r" \\qquad \\text{(\1)}", line)
            if n_tag:
                changes += n_tag
                line = new_l
            if r"\{" in line or r"\}" in line:
                line = line.replace(r"\{", r"\lbrace ").replace(r"\}", r"\rbrace ")
                changes += 1
            out.append(line)
            continue

        # Protect inline $...$ containing _ or * outside existing code spans
        parts = re.split(r"(`[^`]+`)", line)
        for idx_p in range(0, len(parts), 2):
            def _repl_sub(m: re.Match[str]) -> str:
                nonlocal changes
                inner = m.group(1)
                if "_" in inner or "*" in inner:
                    changes += 1
                    return f"$`{inner}`$"
                return m.group(0)
            parts[idx_p] = INLINE_DOLLAR_RE.sub(_repl_sub, parts[idx_p])
        out.append("".join(parts))

    fixed = "\n".join(out) + ("\n" if orig.endswith("\n") else "")
    if fixed != orig:
        path.write_text(fixed, encoding="utf-8")
        return True, changes
    return False, 0


def collect_markdown_files(targets: Sequence[str]) -> List[Path]:
    paths: List[Path] = []
    for raw in targets:
        p = Path(raw)
        if not p.exists():
            continue
        if p.is_file() and p.suffix.lower() == ".md":
            paths.append(p)
        elif p.is_dir():
            paths.extend(sorted(p.rglob("*.md")))
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description="Lint and auto-fix GitHub Flavored Markdown + MathJax files.")
    parser.add_argument("targets", nargs="*", default=list(DEFAULT_TARGETS), help="Files or directories to scan.")
    parser.add_argument("--fix", action="store_true", help="Apply safe auto-fixes in place before linting.")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any ERROR is found.")
    args = parser.parse_args()

    md_files = collect_markdown_files(args.targets)
    if not md_files:
        print("[lint_github_math] No Markdown files found for given targets.")
        sys.exit(0)

    if args.fix:
        for f in md_files:
            modified, n = auto_fix_file(f)
            if modified:
                print(f"[fixed] {f} ({n} safe updates)")

    all_issues: List[Issue] = []
    for f in md_files:
        all_issues.extend(lint_file(f))

    errors = [i for i in all_issues if i.severity == "ERROR"]
    warns = [i for i in all_issues if i.severity == "WARN"]

    for iss in all_issues:
        print(f"{iss.path}:{iss.line} [{iss.severity}:{iss.code}] {iss.message}")

    status = "PASS" if not errors else "FAIL"
    print(
        f"[lint_github_math] status={status} files={len(md_files)} "
        f"errors={len(errors)} warnings={len(warns)}"
    )
    if args.strict and errors:
        sys.exit(1)


if __name__ == "__main__":
    main()