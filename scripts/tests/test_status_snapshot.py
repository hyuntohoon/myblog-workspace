from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "status_snapshot.py"
sys.path.insert(0, str(ROOT / "scripts"))

from check_workspace_invariants import (  # noqa: E402
    PlanRow,
    extract_active_rows,
    extract_section_rows,
)
from status_snapshot import (  # noqa: E402
    HEADLINE_MAX_CHARS,
    SnapshotError,
    build_snapshot,
    headline_for,
)


# Fixture repositories ignore the developer's global and system git config, so the
# tests do not depend on (or change) signing, hooks or default-branch settings.
HERMETIC_GIT_ENV = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "fixture",
    "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
    "GIT_COMMITTER_NAME": "fixture",
    "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
}


def _plan(*sections: str) -> str:
    return "# Plan\n\nIntro prose, not a row.\n\n" + "\n\n".join(sections) + "\n"


def _rfc(status: str) -> str:
    return f"# RFC\n\n- **Status**: {status}\n- **Owner**: test\n"


class SectionRowParserTests(unittest.TestCase):
    PLAN = _plan(
        "## Active\n\n- **ONE** — first\n  <!-- rfc: none -->\n\n> note\n\n- **TWO** — second",
        "## Audit\n\n### P2 — sub\n\n- **THREE** — under a ### heading",
        "## Frozen\n\n- **FOUR** — idea",
    )

    def test_every_section_is_returned_with_its_heading(self) -> None:
        pairs = extract_section_rows(self.PLAN)
        self.assertEqual(
            [(section, row.name) for section, row in pairs],
            [("Active", "ONE"), ("Active", "TWO"), ("Audit", "THREE"), ("Frozen", "FOUR")],
        )

    def test_active_wrapper_returns_the_same_rows_as_the_active_section(self) -> None:
        active = [row for section, row in extract_section_rows(self.PLAN) if section == "Active"]
        self.assertEqual(extract_active_rows(self.PLAN), active)

    def test_wrapper_agrees_with_general_extractor_on_the_real_plan(self) -> None:
        plan = (ROOT / "docs" / "plan.md").read_text(encoding="utf-8")
        active = [row for section, row in extract_section_rows(plan) if section == "Active"]
        self.assertEqual(extract_active_rows(plan), active)
        self.assertGreater(len({section for section, _ in extract_section_rows(plan)}), 1)


class HeadlineTests(unittest.TestCase):
    def test_first_bold_phrase_after_the_id(self) -> None:
        row = PlanRow("ONE", 1, "- **ONE** (**frozen; gated**) — **second bold**")
        self.assertEqual(headline_for(row), "frozen; gated")

    def test_bold_phrase_may_continue_onto_an_indented_line(self) -> None:
        row = PlanRow("ONE", 1, "- **ONE** — **accepted 2026-10-17;\n  Steps 1–2 deployed** rest")
        self.assertEqual(headline_for(row), "accepted 2026-10-17; Steps 1–2 deployed")

    def test_without_bold_falls_back_to_the_rest_of_the_first_line(self) -> None:
        row = PlanRow(
            "ONE", 1, "- **ONE** — main governance, keyless\n  <!-- rfc: none -->"
        )
        self.assertEqual(headline_for(row), "main governance, keyless")

    def test_headline_is_capped(self) -> None:
        row = PlanRow("ONE", 1, "- **ONE** — **" + "x" * 500 + "**")
        headline = headline_for(row)
        assert headline is not None
        self.assertEqual(len(headline), HEADLINE_MAX_CHARS)
        self.assertTrue(headline.endswith("\u2026"))


class SnapshotFixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("git is not installed")
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp_dir.name)
        self._git("init", "--quiet", "--initial-branch=main")

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            check=True,
            capture_output=True,
            text=True,
            env={**os.environ, **HERMETIC_GIT_ENV},
        ).stdout

    def _commit(self, files: dict[str, str], message: str = "fixture") -> str:
        for relative, content in files.items():
            path = self.repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            self._git("add", "--", relative)
        self._git("commit", "--quiet", "-m", message)
        return self._git("rev-parse", "HEAD").strip()

    def _snapshot(self, ref: str = "main") -> dict:
        return build_snapshot(
            self.repo, ref, now=datetime(2026, 12, 18, 1, 2, 3, tzinfo=timezone.utc)
        )

    def _warnings(self, snapshot: dict, check: str) -> list[dict]:
        return [w for w in snapshot["warnings"] if w["check"] == check]

    def test_items_cover_every_section_with_the_target_fields(self) -> None:
        sha = self._commit(
            {
                "docs/plan.md": _plan(
                    "## Active\n\n- **ONE** — **in-progress (Step 1)** summary\n"
                    "  <!-- rfc: docs/rfcs/ONE.md | status: in-progress -->",
                    "## Owner-only\n\n- **Click the thing** — owner action.",
                    "## Backlog\n\n- **TWO** (**deferred**) — idea with an RFC, no marker.",
                ),
                "docs/rfcs/ONE.md": _rfc("**in-progress** (Step 1) — note"),
                "docs/rfcs/TWO.md": _rfc("draft"),
            }
        )
        snapshot = self._snapshot()
        self.assertEqual(
            snapshot["source"], {"sha": sha, "generated_at": "2026-12-18T01:02:03Z"}
        )
        self.assertEqual(
            snapshot["items"],
            [
                {
                    "id": "ONE",
                    "section": "Active",
                    "line": 7,
                    "headline": "in-progress (Step 1)",
                    "rfc_path": "docs/rfcs/ONE.md",
                    "rfc_status": "in-progress",
                    "marker_status": "in-progress",
                },
                {
                    "id": "Click the thing",
                    "section": "Owner-only",
                    "line": 12,
                    "headline": "owner action.",
                    "rfc_path": None,
                    "rfc_status": None,
                    "marker_status": None,
                },
                {
                    "id": "TWO",
                    "section": "Backlog",
                    "line": 16,
                    "headline": "deferred",
                    "rfc_path": "docs/rfcs/TWO.md",
                    "rfc_status": "draft",
                    "marker_status": None,
                },
            ],
        )
        self.assertEqual(snapshot["warnings"], [])

    def test_reads_the_committed_ref_not_the_working_tree(self) -> None:
        committed = _plan("## Active\n\n- **ONE** — committed\n  <!-- rfc: none -->")
        sha = self._commit({"docs/plan.md": committed})
        (self.repo / "docs" / "plan.md").write_text(
            _plan("## Active\n\n- **DIRTY** — uncommitted\n  <!-- rfc: none -->"),
            encoding="utf-8",
        )
        self._git("checkout", "--quiet", "-b", "other")
        self._git("add", "--", "docs/plan.md")
        self._git("commit", "--quiet", "-m", "other branch")

        snapshot = self._snapshot("main")
        self.assertEqual(snapshot["source"]["sha"], sha)
        self.assertEqual([item["id"] for item in snapshot["items"]], ["ONE"])
        self.assertEqual(
            [item["id"] for item in self._snapshot("other")["items"]], ["DIRTY"]
        )

    def test_frozen_rfc_status_is_kept_raw_with_a_v1_warning(self) -> None:
        self._commit(
            {
                "docs/plan.md": _plan(
                    "## Active\n\n- **A** — x\n  <!-- rfc: none -->",
                    "## Backlog\n\n- **GENRE** (**Frozen; gated**) — idea",
                ),
                "docs/rfcs/GENRE.md": _rfc("frozen (deferred — gated on **review volume**)"),
            }
        )
        snapshot = self._snapshot()
        genre = snapshot["items"][1]
        self.assertEqual(genre["rfc_status"], "frozen")
        self.assertEqual(genre["rfc_path"], "docs/rfcs/GENRE.md")
        v1 = self._warnings(snapshot, "V1")
        self.assertEqual(len(v1), 1)
        self.assertEqual((v1[0]["id"], v1[0]["line"]), ("GENRE", 12))
        self.assertIn("does not start with a known lifecycle state", v1[0]["message"])

    def test_active_disagreement_comes_from_validate_plan(self) -> None:
        self._commit(
            {
                "docs/plan.md": _plan(
                    "## Active\n\n- **ONE** — x\n  <!-- rfc: docs/rfcs/ONE.md | status: draft -->"
                ),
                "docs/rfcs/ONE.md": _rfc("accepted"),
            }
        )
        snapshot = self._snapshot()
        self.assertEqual(snapshot["items"][0]["rfc_status"], "accepted")
        self.assertEqual(snapshot["items"][0]["marker_status"], "draft")
        v2 = self._warnings(snapshot, "V2")
        self.assertEqual(len(v2), 1)
        self.assertEqual((v2[0]["id"], v2[0]["line"]), ("ONE", 7))
        self.assertTrue(v2[0]["message"].startswith("docs/plan.md:7 (ONE): metadata status"))
        self.assertNotIn("status-snapshot-", v2[0]["message"])

    def test_validate_plan_sees_committed_docs_files_only(self) -> None:
        self._commit(
            {
                "docs/plan.md": _plan(
                    "## Active\n\n- **ONE** — see `docs/reviews/r.md` and `docs/missing.md`\n"
                    "  <!-- rfc: none -->"
                ),
                "docs/reviews/r.md": "review",
            }
        )
        (self.repo / "docs" / "missing.md").write_text("untracked", encoding="utf-8")
        v2 = self._warnings(self._snapshot(), "V2")
        self.assertEqual(len(v2), 1)
        self.assertIn("referenced Markdown file does not exist: docs/missing.md", v2[0]["message"])

    def test_missing_active_section_is_a_v2_warning_not_a_crash(self) -> None:
        self._commit({"docs/plan.md": _plan("## Backlog\n\n- **ONE** — idea")})
        v2 = self._warnings(self._snapshot(), "V2")
        self.assertEqual(len(v2), 1)
        self.assertIsNone(v2[0]["id"])
        self.assertIn("missing '## Active' section", v2[0]["message"])

    def test_outside_active_marker_mismatch_is_report_only(self) -> None:
        self._commit(
            {
                "docs/plan.md": _plan(
                    "## Active\n\n- **A** — x\n  <!-- rfc: none -->",
                    "## Later\n\n- **ONE** — y\n  <!-- rfc: docs/rfcs/ONE.md | status: draft -->",
                ),
                "docs/rfcs/ONE.md": _rfc("accepted"),
            }
        )
        snapshot = self._snapshot()
        self.assertEqual(snapshot["items"][1]["rfc_status"], "accepted")
        v2 = self._warnings(snapshot, "V2")
        self.assertEqual(len(v2), 1)
        self.assertIn("outside Active: report only", v2[0]["message"])

    def test_missing_rfc_file_and_missing_status_line_are_v1(self) -> None:
        self._commit(
            {
                "docs/plan.md": _plan(
                    "## Active\n\n- **A** — x\n  <!-- rfc: none -->",
                    "## Later\n\n- **GONE** — <!-- rfc: docs/rfcs/GONE.md | status: draft -->\n"
                    "- **BARE** — no marker",
                ),
                "docs/rfcs/BARE.md": "# no status line\n",
            }
        )
        snapshot = self._snapshot()
        self.assertEqual(
            [(i["id"], i["rfc_path"], i["rfc_status"]) for i in snapshot["items"][1:]],
            [("GONE", "docs/rfcs/GONE.md", None), ("BARE", "docs/rfcs/BARE.md", None)],
        )
        self.assertIsNone(snapshot["items"][1]["headline"])
        messages = [w["message"] for w in self._warnings(snapshot, "V1")]
        self.assertEqual(len(messages), 2)
        self.assertTrue(any("does not exist at the snapshot commit" in m for m in messages))
        self.assertTrue(any("missing RFC '- **Status**:' line" in m for m in messages))

    def test_rfc_none_marker_never_links_a_same_identity_file(self) -> None:
        self._commit(
            {
                "docs/plan.md": _plan(
                    "## Active\n\n- **A** — x\n  <!-- rfc: none -->",
                    "## Later\n\n- **ONE** — y\n  <!-- rfc: none -->",
                ),
                "docs/rfcs/ONE.md": _rfc("draft"),
            }
        )
        self.assertIsNone(self._snapshot()["items"][1]["rfc_path"])

    def test_duplicate_ids_are_v1(self) -> None:
        self._commit(
            {
                "docs/plan.md": _plan(
                    "## Active\n\n- **ONE** — x\n  <!-- rfc: none -->",
                    "## Later\n\n- **ONE** — again",
                )
            }
        )
        v1 = self._warnings(self._snapshot(), "V1")
        self.assertEqual(len(v1), 1)
        self.assertIn("ID appears 2 times", v1[0]["message"])

    def test_plan_without_rows_is_refused(self) -> None:
        self._commit({"docs/plan.md": "# Plan\n\nNo sections.\n"})
        with self.assertRaisesRegex(SnapshotError, "no rows"):
            self._snapshot()

    def test_cli_prints_valid_json_and_fails_closed_on_a_bad_ref(self) -> None:
        self._commit(
            {"docs/plan.md": _plan("## Active\n\n- **ONE** — 한국어 x\n  <!-- rfc: none -->")}
        )
        ok = subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", str(self.repo), "--ref", "main"],
            capture_output=True,
        )
        self.assertEqual(ok.returncode, 0, ok.stderr.decode("utf-8", "replace"))
        parsed = json.loads(ok.stdout.decode("utf-8"))
        self.assertEqual(set(parsed), {"source", "items", "warnings"})
        self.assertEqual(parsed["items"][0]["headline"], "한국어 x")

        bad = subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", str(self.repo), "--ref", "no-such-ref"],
            capture_output=True,
        )
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(bad.stdout, b"")
        self.assertIn(b"status snapshot failed", bad.stderr)


@unittest.skipUnless(shutil.which("git"), "git is not installed")
class RealRepositoryTests(unittest.TestCase):
    def test_snapshot_of_this_repository_head(self) -> None:
        probe = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--verify", "--quiet", "HEAD^{commit}"],
            capture_output=True,
        )
        if probe.returncode != 0:
            self.skipTest("not a git checkout")
        snapshot = build_snapshot(ROOT, "HEAD")
        # Structural only. Naming a real row here would turn CI red on the PR that
        # finishes that row and deletes it from plan.md.
        active = [item for item in snapshot["items"] if item["section"] == "Active"]
        self.assertGreater(len(active), 0)
        self.assertGreater(len({item["section"] for item in snapshot["items"]}), 1)
        self.assertEqual(
            [w for w in snapshot["warnings"] if w["check"] == "V2" and w["id"] is None], []
        )
        for item in snapshot["items"]:
            if item["headline"] is not None:
                self.assertLessEqual(len(item["headline"]), HEADLINE_MAX_CHARS)


if __name__ == "__main__":
    unittest.main()
