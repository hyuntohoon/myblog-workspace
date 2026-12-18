#!/usr/bin/env python3
"""Export docs/plan.md and the RFCs, as committed at a git ref, as one JSON snapshot.

Step 1 of ``docs/rfcs/OPS-status-dashboard.md``. The input is always the committed
tree at ``--ref`` (default ``origin/main``), read with ``git show <sha>:<path>``; the
working tree is never read. The ref is resolved to a commit SHA once, and every read
uses that SHA, so a concurrent fetch cannot mix two commits into one snapshot.

Output (stdout, UTF-8 JSON)::

    {
      "source":   {"sha": "<40 hex>", "generated_at": "YYYY-MM-DDTHH:MM:SSZ"},
      "items":    [{"id", "section", "line", "headline",
                    "rfc_path", "rfc_status", "marker_status"}, ...],
      "warnings": [{"check": "V1"|"V2", "id", "line", "message"}, ...]
    }

The parser is ``check_workspace_invariants.py``'s, not a second one. This script
computes the gate's V1 (shape) and V2 (agreement) checks, because both depend only on
the committed text. V3 (provenance) and V4 (no self-promotion) need the board's own
state and belong to the sync procedure (RFC Step 3). Warnings never change an item:
the item keeps what ``plan.md`` and the RFC say.

Exit status: 0 with a snapshot on stdout (warnings included); 2 with nothing on
stdout when the ref cannot be read or ``plan.md`` yields no rows.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_workspace_invariants import (  # noqa: E402
    RFC_NONE_MARKER_RE,
    RFC_STATUS_RE,
    TOP_LEVEL_ROW_RE,
    PlanRow,
    _normalise_status,
    extract_rfc_markers,
    extract_section_rows,
    parse_rfc_status,
    validate_plan,
)


PLAN_PATH = "docs/plan.md"
RFC_DIR = "docs/rfcs"
ACTIVE_SECTION = "Active"
HEADLINE_MAX_CHARS = 200
BOLD_RE = re.compile(r"\*\*(?P<text>.+?)\*\*")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->")
LEADING_STATE_RE = re.compile(r"[a-z][a-z-]*")
LEADING_PUNCTUATION_RE = re.compile(r"^[\s\u2014\u2013-]+")
VALIDATE_PLAN_ERROR_RE = re.compile(
    r"^docs/plan\.md:(?P<line>\d+) \((?P<id>.*?)\): (?P<message>.*)$", re.DOTALL
)


class SnapshotError(Exception):
    """The snapshot could not be built; nothing may be written."""


@dataclass(frozen=True)
class SnapshotWarning:
    check: str
    id: str | None
    line: int | None
    message: str

    def as_dict(self) -> dict[str, object]:
        return {"check": self.check, "id": self.id, "line": self.line, "message": self.message}


class CommittedTree:
    """Read-only view of ``docs/`` at one commit, through ``git``."""

    def __init__(self, repo: Path, ref: str) -> None:
        if not ref or ref.startswith("-"):
            raise SnapshotError(f"invalid ref: {ref!r}")
        self.repo = repo
        self.sha = self._git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").strip()
        listing = self._git("ls-tree", "-r", "-z", "--name-only", self.sha, "--", "docs")
        self.paths = frozenset(path for path in listing.split("\0") if path)
        self._cache: dict[str, str] = {}

    def _git(self, *args: str) -> str:
        try:
            completed = subprocess.run(
                ["git", "-C", str(self.repo), *args],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
        except (OSError, subprocess.CalledProcessError) as exc:
            detail = (getattr(exc, "stderr", "") or "").strip() or str(exc)
            raise SnapshotError(f"git {' '.join(args)} failed: {detail}") from exc
        return completed.stdout

    def exists(self, path: str) -> bool:
        return path in self.paths

    def read(self, path: str) -> str:
        if path not in self._cache:
            self._cache[path] = self._git("show", f"{self.sha}:{path}")
        return self._cache[path]


def headline_for(row: PlanRow) -> str | None:
    """First bold phrase after the row's ID; else the rest of its first line.

    Capped at ``HEADLINE_MAX_CHARS`` characters, ellipsis included.
    """
    first_line, _, rest = row.text.partition("\n")
    after_id = HTML_COMMENT_RE.sub(" ", TOP_LEVEL_ROW_RE.sub("", first_line, count=1))
    body = " ".join(f"{after_id}\n{HTML_COMMENT_RE.sub(' ', rest)}".split())
    bold = BOLD_RE.search(body)
    if bold:
        headline = bold.group("text").strip()
    else:
        headline = LEADING_PUNCTUATION_RE.sub("", " ".join(after_id.split()))
    if not headline:
        return None
    if len(headline) > HEADLINE_MAX_CHARS:
        headline = headline[: HEADLINE_MAX_CHARS - 1].rstrip() + "\u2026"
    return headline


def classify_rfc(tree: CommittedTree, rfc_path: str) -> tuple[str | None, str | None]:
    """Return ``(leading state, V1 problem)`` for an RFC at the snapshot commit.

    A known state comes from ``parse_rfc_status``. An unknown one (``frozen``) is
    reported as the RFC's own leading word, with a problem message.
    """
    if not tree.exists(rfc_path):
        return None, f"RFC file does not exist at the snapshot commit: {rfc_path}"
    text = tree.read(rfc_path)
    try:
        return parse_rfc_status(text), None
    except ValueError:
        match = RFC_STATUS_RE.search(text)
        if not match:
            return None, f"{rfc_path}: missing RFC '- **Status**:' line"
        leading = LEADING_STATE_RE.match(_normalise_status(match.group("status")))
        state = leading.group(0) if leading else None
        return state, (
            f"{rfc_path}: RFC Status {match.group('status')!r} does not start with a known "
            "lifecycle state (draft, accepted, in-progress, done, retired, reverted)"
        )


def _resolve_rfc(tree: CommittedTree, row: PlanRow) -> tuple[str | None, str | None, int]:
    """Return ``(rfc_path, marker_status, marker_count)`` for one row.

    Order: an explicit marker; ``<!-- rfc: none -->`` (no RFC); the same-identity
    file ``docs/rfcs/<ID>.md`` if it exists at the commit; otherwise no RFC.
    """
    markers = extract_rfc_markers(row)
    if markers:
        path, status = markers[0]
        return path, status, len({marker_path for marker_path, _ in markers})
    if RFC_NONE_MARKER_RE.search(row.text):
        return None, None, 0
    identity = f"{RFC_DIR}/{row.name}.md"
    return (identity if tree.exists(identity) else None), None, 0


def _validate_active(tree: CommittedTree, plan_text: str) -> list[SnapshotWarning]:
    """Run the CI checker's ``validate_plan`` against the snapshot commit.

    ``validate_plan`` reads a directory, so the commit's ``docs/`` Markdown is laid
    out in a temporary one: ``plan.md`` and the top-level RFCs with their committed
    text, every other ``docs/**/*.md`` as an empty file, because the checker only
    asks whether those exist.
    """
    warnings: list[SnapshotWarning] = []
    with tempfile.TemporaryDirectory(prefix="status-snapshot-") as temp_dir:
        root = Path(temp_dir)
        for path in sorted(tree.paths):
            if not path.endswith(".md"):
                continue
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            if path == PLAN_PATH:
                content = plan_text
            elif path.startswith(f"{RFC_DIR}/") and path.count("/") == 2:
                content = tree.read(path)
            else:
                content = ""
            target.write_text(content, encoding="utf-8")
        prefix = f"{root}{os.sep}"
        for error in validate_plan(root):
            message = error.replace(prefix, "")
            parsed = VALIDATE_PLAN_ERROR_RE.match(message)
            if parsed:
                warnings.append(
                    SnapshotWarning("V2", parsed.group("id"), int(parsed.group("line")), message)
                )
            else:
                warnings.append(SnapshotWarning("V2", None, None, message))
    return warnings


def build_snapshot(repo: Path, ref: str, now: datetime | None = None) -> dict[str, object]:
    tree = CommittedTree(repo, ref)
    if not tree.exists(PLAN_PATH):
        raise SnapshotError(f"{PLAN_PATH} does not exist at {tree.sha}")
    plan_text = tree.read(PLAN_PATH)
    section_rows = extract_section_rows(plan_text)
    if not section_rows:
        # An empty snapshot would read as "every item left plan.md". Refuse it.
        raise SnapshotError(f"{PLAN_PATH} at {tree.sha} has no rows under any '##' section")

    items: list[dict[str, object]] = []
    warnings: list[SnapshotWarning] = []
    lines_by_id: dict[str, list[int]] = {}
    for section, row in section_rows:
        lines_by_id.setdefault(row.name, []).append(row.line_number)
        rfc_path, marker_status, marker_count = _resolve_rfc(tree, row)
        rfc_status: str | None = None
        if rfc_path:
            rfc_status, problem = classify_rfc(tree, rfc_path)
            if problem:
                warnings.append(SnapshotWarning("V1", row.name, row.line_number, problem))
        if section != ACTIVE_SECTION:
            # Active rows are held to validate_plan below; elsewhere, report only.
            if marker_count > 1:
                warnings.append(
                    SnapshotWarning(
                        "V1",
                        row.name,
                        row.line_number,
                        f"row has {marker_count} RFC markers; the snapshot uses the first",
                    )
                )
            if marker_status and rfc_status and marker_status != rfc_status:
                warnings.append(
                    SnapshotWarning(
                        "V2",
                        row.name,
                        row.line_number,
                        f"metadata status {marker_status!r} does not match RFC Status "
                        f"{rfc_status!r} in {rfc_path} (outside Active: report only)",
                    )
                )
        items.append(
            {
                "id": row.name,
                "section": section,
                "line": row.line_number,
                "headline": headline_for(row),
                "rfc_path": rfc_path,
                "rfc_status": rfc_status,
                "marker_status": marker_status,
            }
        )

    for row_id, line_numbers in lines_by_id.items():
        if len(line_numbers) > 1:
            warnings.append(
                SnapshotWarning(
                    "V1",
                    row_id,
                    line_numbers[0],
                    f"ID appears {len(line_numbers)} times in {PLAN_PATH} "
                    f"(lines {', '.join(map(str, line_numbers))})",
                )
            )

    warnings.extend(_validate_active(tree, plan_text))
    warnings.sort(
        key=lambda w: (w.check, w.line if w.line is not None else -1, w.id or "", w.message)
    )

    generated_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return {
        "source": {"sha": tree.sha, "generated_at": generated_at.strftime("%Y-%m-%dT%H:%M:%SZ")},
        "items": items,
        "warnings": [warning.as_dict() for warning in warnings],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument(
        "--ref", default="origin/main", help="git ref to read (default: origin/main)"
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="workspace repository (default: this script's repository)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        snapshot = build_snapshot(args.repo, args.ref)
    except (SnapshotError, ValueError) as exc:
        print(f"status snapshot failed: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n"
    sys.stdout.buffer.write(payload.encode("utf-8"))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
