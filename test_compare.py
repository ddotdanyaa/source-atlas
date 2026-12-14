import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from atlas import analyze


COMPARE = Path(__file__).with_name("compare.py").resolve()
REV_A = "a" * 40
REV_B = "b" * 40


class TestCompare(unittest.TestCase):
    def run_compare(self, first, retry=None, stale_rows=None):
        with tempfile.TemporaryDirectory() as workdir:
            root = Path(workdir)
            (root / "corpus.txt").write_text(
                "".join(f"github.com {repo} {sha}\n" for repo, sha, _ in first),
                encoding="utf-8",
            )
            for name, revisions in (("first", first), ("retry", retry or [])):
                folder = root / name
                folder.mkdir()
                summaries = []
                file_rows = list((stale_rows or {}).get(name, ()))
                for repo, sha, files in revisions:
                    summaries.append({
                        "repo": repo,
                        "sha": sha,
                        "status": "ok" if files else "error",
                        "read": len(files),
                    })
                    for path, content in files:
                        file_rows.append([repo, sha, *analyze(path, content)])
                for output, rows in (("summary-0.jsonl", summaries), ("files.jsonl", file_rows)):
                    (folder / output).write_text(
                        "".join(json.dumps(row) + "\n" for row in rows),
                        encoding="utf-8",
                    )

            subprocess.run(
                [sys.executable, "-B", str(COMPARE)],
                cwd=root,
                check=True,
                capture_output=True,
            )
            return {
                path.name: path.read_text(encoding="utf-8")
                for path in (root / "analysis").iterdir()
            }

    def test_cross_repo_group_keeps_the_eleventh_occurrence(self):
        source = b"def publish(): pass\ndef retry(): publish()\n# approval"
        paths = [f"copy-{i:02}.py" for i in range(10)]
        outputs = self.run_compare([
            ("org/a", REV_A, [(path, source) for path in paths]),
            ("org/b", REV_B, [("last.py", source)]),
        ])
        self.assertEqual(json.loads(outputs["identical.json"]), [
            [["org/a", REV_A, path] for path in paths] + [["org/b", REV_B, "last.py"]],
        ])
        self.assertEqual(json.loads(outputs["stats.json"])["shared_files"], 1)

    def test_hash_grouping_includes_files_with_few_tags_or_no_calls(self):
        sources = {
            "zero.py": b"def task(): pass\ntask()",
            "one.py": b"# approval",
            "two.py": b"# approval\n# retry",
            "three.py": b"# approval\n# retry\n# publish",
        }
        outputs = self.run_compare(
            [("org/a", REV_A, list(sources.items())), ("org/b", REV_B, [])],
            [("org/b", REV_B, list(sources.items()))],
        )
        self.assertCountEqual(json.loads(outputs["identical.json"]), [
            [["org/a", REV_A, path], ["org/b", REV_B, path]]
            for path in sources
        ])

    def test_same_repo_group_has_all_consumers_and_an_explicit_scope(self):
        source = b"# approval"
        unique_source = b"# retry"
        outputs = self.run_compare([
            ("org/a", REV_A, [
                ("a.py", source), ("b.py", source), ("a.py", source), ("unique.py", unique_source),
            ]),
        ])
        self.assertIn("duplicates.json", outputs)
        report = json.loads(outputs["duplicates.json"])
        self.assertEqual(report["scope"], "available_file_rows_after_retry_selection")
        self.assertEqual(report["file_rows"], 4)
        self.assertEqual(len(report["groups"]), 1)
        self.assertEqual(report["groups"][0]["occurrences"], [
            ["org/a", REV_A, "a.py"], ["org/a", REV_A, "b.py"],
        ])
        self.assertEqual(report["groups"][0]["sha256"], analyze("a.py", source)[1])
        self.assertEqual(json.loads(outputs["identical.json"]), [])

    def test_duplicates_use_only_rows_from_the_selected_attempt(self):
        source = b"# approval"
        outputs = self.run_compare(
            [("org/a", REV_A, [("a.py", source)]), ("org/b", REV_B, [])],
            [("org/b", REV_B, [("b.py", b"# retry")])],
            stale_rows={
                "first": [["org/b", REV_B, *analyze("stale.py", source)]],
                "retry": [["org/a", REV_A, *analyze("stale.py", source)]],
            },
        )
        self.assertIn("duplicates.json", outputs)
        report = json.loads(outputs["duplicates.json"])
        self.assertEqual(report["file_rows"], 2)
        self.assertEqual(report["groups"], [])

    def test_leads_keep_the_existing_per_revision_rows_and_counts(self):
        source = b"# approval\n# retry"
        digest = analyze("a.py", source)[1]
        outputs = self.run_compare([
            ("org/a", REV_A, [("test_candidate.py", source), ("a.py", source)]),
            ("org/b", REV_B, [("b.py", source)]),
        ])
        self.assertEqual([json.loads(line) for line in outputs["leads.jsonl"].splitlines()], [
            ["approval", "recovery", "org/a", REV_A, "a.py", 1, 2, digest, 2],
            ["approval", "recovery", "org/b", REV_B, "b.py", 1, 2, digest, 1],
        ])


if __name__ == "__main__":
    unittest.main()
