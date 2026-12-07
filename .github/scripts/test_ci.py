import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from ci_changes import classify, changed_paths, event_base, ensure_base
from ci_status import failures, FULL_JOBS
from check_content import HTML, local_target, markdown_anchors, check_citation, check


class Routes(unittest.TestCase):
    def test_docs(self):
        for name in ["README.md", "CITATION.cff", "LICENSE", "docs/install.md",
                     "plugins/pi/README.md", "crates/incise-core/README.md",
                     ".github/release-notes/v0.10.0.md"]:
            with self.subTest(name=name):
                self.assertEqual(classify([name])["route"], "docs")

    def test_site_and_mixed_content(self):
        self.assertEqual(classify(["site/assets/home.js"])["route"], "site")
        self.assertEqual(classify(["README.md", "site/index.html"])["route"], "docs+site")

    def test_behavior_and_unknown_paths_require_full_ci(self):
        for name in ["AGENTS.md", "CLAUDE.md", "REQUIREMENTS.md", "docs/SKILL.md",
                     "site/AGENTS.md", "skills/incise-check/SKILL.md", "corpus/a.md",
                     "bench/synthetic/example.md", "bench/replay_turn_sample.py",
                     "bench/FINDINGS.md", ".github/workflows/ci.yml", ".github/scripts/ci_changes.py",
                     "crates/incise-core/src/lib.rs", "Cargo.lock", "unknown.txt", "../README.md"]:
            with self.subTest(name=name):
                self.assertTrue(classify(["README.md", name])["full"])

    def test_empty_or_forced_is_full(self):
        self.assertTrue(classify([])["full"])
        self.assertTrue(classify(["README.md"], force_full=True)["full"])

    def test_flags(self):
        self.assertTrue(classify(["README.md"])["markdown"])
        self.assertTrue(classify(["CITATION.cff"])["citation"])
        self.assertFalse(classify(["site/assets/home.js"])["markdown"])

    def test_event_selection_and_unknown_events(self):
        self.assertEqual(event_base("push", {"before": "a" * 40}), "a" * 40)
        self.assertEqual(event_base("merge_group", {"merge_group": {"base_sha": "b" * 40}}), "b" * 40)
        with self.assertRaises(ValueError):
            event_base("workflow_dispatch", {})
        with patch("ci_changes.git", return_value=("a " + "b" * 40 + " " + "c" * 40).encode()):
            self.assertEqual(event_base("pull_request", {"pull_request": {"head": {"sha": "c" * 40}}}), "b" * 40)
            with self.assertRaises(ValueError):
                event_base("pull_request", {"pull_request": {"head": {"sha": "d" * 40}}})

    def test_invalid_base_never_reaches_git_fetch(self):
        for value in ["", None, "0" * 40, "--upload-pack=bad", "$(command)"]:
            with self.assertRaises(ValueError):
                ensure_base(value)

    def test_complete_diff_and_rename_out_of_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            old = os.getcwd()
            try:
                os.chdir(directory)
                def git(*args):
                    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL).decode().strip()
                git("init", "-q")
                git("config", "user.email", "ci@example.invalid")
                git("config", "user.name", "CI test")
                Path("runtime.py").write_text("pass\n")
                git("add", "runtime.py")
                git("commit", "-qm", "base")
                base = git("rev-parse", "HEAD")
                Path("runtime.py").rename("README.md")
                git("add", "README.md", "runtime.py")
                git("commit", "-qm", "rename")
                self.assertEqual(set(changed_paths(base)), {"runtime.py", "README.md"})
                self.assertTrue(classify(changed_paths(base))["full"])
                # A second docs-only commit must not hide the earlier runtime change.
                Path("README.md").write_text("Updated\n")
                git("add", "README.md")
                git("commit", "-qm", "docs")
                self.assertTrue(classify(changed_paths(base))["full"])
            finally:
                os.chdir(old)


class Gate(unittest.TestCase):
    def needs(self, full):
        return {"changes": {"result": "success", "outputs": {"full": str(full).lower()}},
                "focused": {"result": "skipped" if full else "success"},
                **{job: {"result": "success" if full else "skipped"} for job in FULL_JOBS}}

    def test_both_paths(self):
        self.assertFalse(failures(self.needs(True)))
        self.assertFalse(failures(self.needs(False)))

    def test_full_path_cannot_pass_failed_cancelled_skipped_or_missing_jobs(self):
        for job in FULL_JOBS:
            for state in ["failure", "cancelled", "skipped", "missing"]:
                with self.subTest(job=job, state=state):
                    needs = self.needs(True)
                    if state == "missing":
                        del needs[job]
                    else:
                        needs[job]["result"] = state
                    self.assertTrue(failures(needs))

    def test_content_path_requires_actual_focused_success(self):
        for state in ["failure", "cancelled", "skipped", "missing"]:
            needs = self.needs(False)
            needs["focused"]["result"] = state
            self.assertTrue(failures(needs))

    def test_missing_or_failed_classifier(self):
        self.assertTrue(failures({}))
        needs = self.needs(False)
        needs["changes"]["result"] = "failure"
        self.assertTrue(failures(needs))
        needs = self.needs(False)
        needs["changes"]["outputs"] = {}
        self.assertTrue(failures(needs))


class Content(unittest.TestCase):
    def test_html_structure_and_duplicate_ids(self):
        self.assertEqual(HTML('<html><body><h1 id="title">Title</h1><img src="a.png"></body></html>').ids, {"title"})
        for text in ['<div><p></div>', '<div>', '<p id="x"></p><p id="x"></p>']:
            with self.assertRaises(AssertionError):
                HTML(text)

    def test_markdown_anchors_include_legacy_and_duplicates(self):
        self.assertEqual(markdown_anchors('# Name\n## Name\n<a id="legacy"></a>'), {"name", "name-1", "legacy"})

    def test_link_targets_deletions_fragments_and_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "README.md"
            source.touch()
            (root / "target.md").write_text('# Target\n')
            self.assertEqual(local_target(source, 'target.md#target', root), (root / 'target.md').resolve())
            for link in ['missing.md', 'target.md#missing', '../escape.md']:
                with self.assertRaises(AssertionError):
                    local_target(source, link, root)
            (root / "target.md").unlink()
            with self.assertRaises(AssertionError):
                local_target(source, 'target.md#target', root)

    def test_citation_matches_current_software_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'Cargo.toml').write_text('[workspace.package]\nversion="1.2.3"\nrepository="https://example.com/repo"\nlicense="MIT"\n')
            data = {"cff-version": "1.2.0", "message": "Cite this release", "title": "Tool", "authors": [{"family-names": "Author"}], "version": "1.2.3", "repository-code": "https://example.com/repo", "license": "MIT", "date-released": "2026-12-06"}
            path = root / 'CITATION.cff'
            with patch('check_content.ROOT', root):
                path.write_text(json.dumps(data))
                check_citation(path)
                for field, value in [('version', '0.0.1'), ('license', 'Unknown'), ('date-released', 'not-a-date'), ('authors', []), ('title', '')]:
                    with self.subTest(field=field):
                        path.write_text(json.dumps({**data, field: value}))
                        with self.assertRaises((AssertionError, ValueError)):
                            check_citation(path)

    def test_changed_non_readme_markdown_links_are_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'CONTRIBUTING.md').write_text('[Guide](missing.md)')
            receipt = subprocess.CompletedProcess([], 0, json.dumps({"hash": "test", "findings": []}), '')
            with patch('check_content.ROOT', root), patch('check_content.subprocess.run', return_value=receipt):
                with self.assertRaisesRegex(AssertionError, 'Missing link target'):
                    check(['CONTRIBUTING.md'], 'fake-matched-checker')

    def test_workflow_gate_and_event_wiring(self):
        import yaml
        workflow = yaml.load((Path(__file__).parents[1] / 'workflows/ci.yml').read_text(), Loader=yaml.BaseLoader)
        self.assertTrue({'pull_request', 'push', 'workflow_dispatch', 'merge_group'} <= set(workflow['on']))
        gate = workflow['jobs']['status']
        self.assertEqual(gate['if'], 'always()')
        self.assertEqual(set(gate['needs']), FULL_JOBS | {'changes', 'focused'})
        for job in FULL_JOBS:
            self.assertIn("needs.changes.outputs.full == 'true'", workflow['jobs'][job]['if'])
        self.assertIn("needs.changes.outputs.full == 'false'", workflow['jobs']['focused']['if'])


if __name__ == '__main__':
    unittest.main()
