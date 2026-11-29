"""Tests for the writing check and its installer, on throwaway git repositories."""

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from setup import check_writing, install_writing_check

WORDS = """# Shop

**ticket**: One small part of a plan.
_Avoid_: issue, work item

**gate**: The check that decides whether a change may merge.
_Avoid_: judge, ticket

**workflow**: The steps a ticket goes through.
_Avoid_: Action, item
"""

README = """# Shop

Shop sells books online.

## Why
## Start
## When to use it
"""


def sh(cwd, *args):
    subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True)


class Repo:
    """A repository whose main branch holds a word list and a good README."""

    def __init__(self, root: Path):
        self.root = root
        sh(root, "git", "init", "-q", "-b", "main")
        sh(root, "git", "config", "user.email", "owner@example.com")
        sh(root, "git", "config", "user.name", "Owner")
        self.write("CONTEXT.md", WORDS)
        self.write("README.md", README)
        self.commit("docs: start")
        sh(root, "git", "update-ref", "refs/heads/main", "HEAD")
        sh(root, "git", "checkout", "-q", "-b", "change")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, message):
        sh(self.root, "git", "add", "-A")
        sh(self.root, "git", "commit", "-q", "--allow-empty", "-m", message)

    def check(self, **kw):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_writing.main(str(self.root), **kw)
        return code, out.getvalue()


class DocsTest(unittest.TestCase):
    """A document must not point at a file or a name that its own change removes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Repo(Path(self.tmp.name))
        r = self.repo
        r.write("src/send.py", "def send():\n    pass\n\n\ndef retry():\n    pass\n")
        r.write(
            "docs/guide.md",
            "See [the sender](../src/send.py).\n"
            "The code is in `src/send.py`, and `src/send.py::retry` retries.\n"
            "An example ticket names `tests/test_example.py`.\n",
        )
        r.commit("docs(guide): add a guide")
        sh(r.root, "git", "update-ref", "refs/heads/main", "HEAD")

    def tearDown(self):
        self.tmp.cleanup()

    def test_removing_a_file_that_a_doc_names_fails(self):
        (self.repo.root / "src/send.py").unlink()
        self.repo.commit("refactor(send): remove the sender")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertIn(
            "docs/guide.md:1: links to src/send.py, which this change removes. Update the doc.", out
        )
        self.assertIn(
            "docs/guide.md:2: names src/send.py, which this change removes. Update the doc.", out
        )

    def test_moving_a_file_that_a_doc_names_fails(self):
        sh(self.repo.root, "git", "mv", "src/send.py", "src/sender.py")
        self.repo.commit("refactor(send): rename the module")
        self.assertIn(
            "docs/guide.md:2: names src/send.py, which this change removes.", self.repo.check()[1]
        )

    def test_removing_a_name_that_a_doc_cites_fails(self):
        self.repo.write("src/send.py", "def send():\n    pass\n")
        self.repo.commit("refactor(send): drop retry")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertIn(
            "docs/guide.md:2: names src/send.py::retry, which this change removes. Update the doc.",
            out,
        )

    def test_a_doc_updated_in_the_same_change_passes(self):
        (self.repo.root / "src/send.py").unlink()
        self.repo.write("docs/guide.md", "The sender is gone.\n")
        self.repo.commit("refactor(send): remove the sender")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_a_new_link_to_a_missing_file_fails(self):
        self.repo.write(
            "docs/more.md", "Read [the setup](setup.md) and [the web](https://x.org).\n"
        )
        self.repo.commit("docs(more): add a page")
        self.assertIn(
            "docs/more.md:1: links to docs/setup.md, which does not exist.", self.repo.check()[1]
        )

    def test_a_reference_broken_on_main_or_an_example_is_not_reported(self):
        # tests/test_example.py never existed: an example, not drift.
        self.repo.write("docs/old.md", "See [gone](gone.md).\n")
        self.repo.commit("docs(old): a page with an old broken link")
        sh(self.repo.root, "git", "update-ref", "refs/heads/main", "HEAD")
        self.repo.write("src/send.py", "def send():\n    return 1\n\n\ndef retry():\n    pass\n")
        self.repo.commit("fix(send): return a value")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_a_path_that_starts_with_a_dot_is_checked(self):
        self.repo.write(".tool/run.py", "x = 1\n")
        self.repo.write("docs/tool.md", "Run `.tool/run.py`.\n")
        self.repo.commit("docs(tool): add the tool")
        sh(self.repo.root, "git", "update-ref", "refs/heads/main", "HEAD")
        (self.repo.root / ".tool/run.py").unlink()
        self.repo.commit("refactor(tool): remove the tool")
        self.assertIn(
            "docs/tool.md:1: names .tool/run.py, which this change removes.", self.repo.check()[1]
        )

    def test_a_new_mermaid_block_fails(self):
        self.repo.write("docs/flow.md", "The flow:\n\n```mermaid\ngraph TD; a-->b\n```\n")
        self.repo.commit("docs(flow): add the flow")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertIn(
            "docs/flow.md:3: a Mermaid block. Draw the diagram with the diagram "
            "skill: a spec in a src folder, drawn as SVG.",
            out,
        )

    def test_a_mermaid_block_already_on_main_is_not_reported(self):
        self.repo.write("docs/old.md", "```mermaid\ngraph TD; a-->b\n```\n")
        self.repo.commit("docs(old): an old flow")
        sh(self.repo.root, "git", "update-ref", "refs/heads/main", "HEAD")
        self.repo.write("docs/old.md", "```mermaid\ngraph TD; a-->b\n```\nMore words.\n")
        self.repo.commit("docs(old): one more line")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_the_staged_change_is_checked_before_a_commit(self):
        sh(self.repo.root, "git", "rm", "-q", "src/send.py")
        code, out = self.repo.check(staged=True)
        self.assertEqual(code, 1)
        self.assertIn("docs/guide.md:1: links to src/send.py, which this change removes.", out)


class CheckWritingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Repo(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_clean_change_passes(self):
        self.repo.write("docs/guide.md", "The gate checks each ticket.\n")
        self.repo.commit("docs(guide): say what the gate checks")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_a_pip_requirements_file_is_not_prose(self):
        self.repo.write("requirements-dev.txt", "ruff==0.17.6\n    # via -r requirements-dev.in\n")
        self.repo.write("constraints.txt", "# leverage nothing\n")
        self.repo.commit("build(deps): pin the check tools")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_a_changelog_is_written_from_commit_subjects_and_not_checked(self):
        self.repo.write("CHANGELOG.md", "* skip pip requirements files\n")
        self.repo.write("docs/CHANGELOG.md", "* fix the judge\n")
        self.repo.commit("chore(main): release 0.1.1")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_the_tollgate_records_are_not_checked(self):
        # Roles write these files and lenses review them; no builder may edit them,
        # so a finding there could never be fixed.
        self.repo.write(".tollgate/analysis/t1.md", "- comments may not use leverage or delve\n")
        self.repo.write(".tollgate/tickets/t1/ticket.md", "Open an issue for each judge.\n")
        self.repo.write(".tollgate/checks/check_x.py", "# we leverage the gate\nX = 1\n")
        self.repo.commit("docs(t1): the plan")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_a_word_to_avoid_names_the_term_to_use(self):
        self.repo.write("docs/guide.md", "Open an issue for each judge.\n")
        self.repo.commit("docs(guide): add a guide")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertIn("docs/guide.md:1: 'issue'. The word list says: ticket.", out)
        self.assertIn("docs/guide.md:1: 'judge'. The word list says: gate.", out)

    def test_the_words_drawn_in_a_diagram_follow_the_word_list(self):
        self.repo.write(
            "docs/diagrams/src/shop.json",
            '{"type": "flow", "title": "The shop", "desc": "How a ticket moves.",\n'
            ' "nodes": [{"id": "judge", "text": "The judge reads it", "kind": "check"},\n'
            '           {"id": "t", "text": "One ticket", "kind": "ai"}],\n'
            ' "edges": [{"from": "judge", "to": "t", "label": "opens an issue"}]}\n',
        )
        self.repo.commit("docs(diagrams): draw the shop")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertEqual(
            out,
            "docs/diagrams/src/shop.json:2: 'judge'. The word list says: gate.\n"
            "docs/diagrams/src/shop.json:4: 'issue'. The word list says: ticket.\n",
        )

    def test_ids_and_settings_in_a_diagram_are_not_words(self):
        self.repo.write(
            "docs/diagrams/src/shop.json",
            '{"type": "flow", "title": "The shop", "desc": "How a ticket moves.",\n'
            ' "nodes": [{"id": "judge", "text": "The gate", "kind": "check",'
            ' "icon": "issue"}],\n'
            ' "edges": [{"from": "judge", "to": "judge", "loop": "right"}]}\n',
        )
        self.repo.commit("docs(diagrams): draw the shop")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_a_json_file_that_is_not_a_diagram_is_not_checked(self):
        self.repo.write("data/shop.json", '{"text": "The judge"}\n')
        self.repo.commit("feat(shop): add data")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_filler_names_the_plain_word_or_says_to_cut(self):
        self.repo.write("docs/guide.md", "We leverage the gate.\nIt's worth noting the ticket.\n")
        self.repo.commit("docs(guide): add a guide")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertIn("docs/guide.md:1: 'leverage' is filler. Say 'use'.", out)
        self.assertIn("docs/guide.md:2: 'it's worth noting' is filler. Cut the sentence.", out)

    def test_a_capitalized_word_is_a_name_and_a_term_is_never_avoided(self):
        self.repo.write(
            "docs/guide.md", "Lead with the action. The ticket is small.\nThe Action runs it.\n"
        )
        self.repo.commit("docs(guide): add a guide")
        out = self.repo.check()[1]
        self.assertEqual(out, "docs/guide.md:2: 'Action'. The word list says: workflow.\n")

    def test_a_word_to_avoid_inside_a_term_the_list_defines_is_not_a_finding(self):
        # vault is a word to avoid for a backend, and the list defines the term Vault
        # token in bold. A doc that names the term must pass; the bare word still fails.
        self.repo.write(
            "CONTEXT.md",
            WORDS
            + "\n**backend**\n: A store that one team owns.\n_Avoid_: engine, vault\n"
            + "\n**Vault token**\n: A token a team sends.\n",
        )
        self.repo.commit("docs(context): add the backend")
        sh(self.repo.root, "git", "update-ref", "refs/heads/main", "HEAD")
        self.repo.write(
            "docs/guide.md",
            "Its Vault token holds the team capability.\nThe vault holds the keys.\n"
            "Each vault token is checked.\n",
        )
        self.repo.commit("docs(guide): add a guide")
        self.assertEqual(
            self.repo.check()[1],
            "docs/guide.md:2: 'vault'. The word list says: backend.\n"
            "docs/guide.md:3: 'vault'. The word list says: backend.\n",
        )

    def test_a_longer_word_wins_over_a_word_inside_it(self):
        self.repo.write("docs/guide.md", "Each work item.\n")
        self.repo.commit("docs(guide): add a guide")
        self.assertEqual(
            self.repo.check()[1], "docs/guide.md:1: 'work item'. The word list says: ticket.\n"
        )

    def test_code_quotes_and_links_are_not_checked(self):
        self.repo.write(
            "docs/guide.md",
            'Run `issue` here. The word "judge" is old. '
            "[Read](https://example.com/issue).\n\n```\nissue\n```\n",
        )
        self.repo.commit("docs(guide): add a guide")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_only_added_lines_are_checked(self):
        self.repo.write("docs/old.md", "An issue from before.\n")
        self.repo.commit("docs: an old page")
        sh(self.repo.root, "git", "update-ref", "refs/heads/main", "HEAD")
        self.repo.write("docs/old.md", "An issue from before.\nA new line.\n")
        self.repo.commit("docs(old): add a line")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_a_long_dash_fails(self):
        self.repo.write("docs/guide.md", "The gate — a check.\n")
        self.repo.commit("docs(guide): add a guide")
        self.assertIn("a long dash", self.repo.check()[1])

    def test_a_readme_must_answer_its_four_questions(self):
        self.repo.write("README.md", "# Shop\n\n## Install\n")
        self.repo.commit("docs(readme): shorten")
        out = self.repo.check()[1]
        self.assertIn("no opening sentence", out)
        self.assertIn("does not answer why it exists", out)
        self.assertIn("does not answer when to use it", out)
        self.assertNotIn("how to start", out)

    def test_a_commit_subject_needs_the_form(self):
        self.repo.commit("Fixed stuff")
        out = self.repo.check()[1]
        self.assertIn("subject 'Fixed stuff' is not 'type(scope): subject'", out)

    def test_a_commit_that_credits_an_ai_fails(self):
        self.repo.commit("fix(shop): a fix\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
        self.assertIn("credits an AI", self.repo.check()[1])

    def test_with_no_main_to_compare_only_the_readme_is_checked(self):
        self.repo.commit("Fixed stuff")
        code, out = self.repo.check(base="no-such-branch")
        self.assertEqual(code, 0)
        self.assertIn("only the README is checked", out)

    def test_a_plain_comment_in_source_passes(self):
        self.repo.write("src/a.py", '"""Count the books."""\n\nleverage = 1  # the plain count\n')
        self.repo.write("src/b.ts", '// Count the books.\nconst s = "a — b";\n')
        self.repo.commit("feat(shop): count")
        self.assertEqual(self.repo.check(), (0, ""))

    def test_filler_or_a_long_dash_in_a_comment_fails_but_not_the_word_list(self):
        self.repo.write(
            "src/a.py", 'def f():\n    """We leverage the issue."""\n    return 1  # one — two\n'
        )
        self.repo.write("src/b.go", "package b\n/* we utilize\n   this */\nvar x = 1 // a — b\n")
        self.repo.commit("feat(shop): count")
        out = self.repo.check()[1]
        self.assertIn("src/a.py:2: 'leverage' is filler", out)
        self.assertIn("src/a.py:3: a long dash", out)
        self.assertIn("src/b.go:2: 'utilize' is filler", out)
        self.assertIn("src/b.go:4: a long dash", out)
        self.assertNotIn("'issue'", out)

    def test_staged_checks_the_staged_change(self):
        self.repo.write("docs/guide.md", "The gate checks each ticket.\n")
        sh(self.repo.root, "git", "add", "-A")
        self.assertEqual(self.repo.check(staged=True), (0, ""))
        self.repo.write("docs/guide.md", "We leverage the gate.\n")
        sh(self.repo.root, "git", "add", "-A")
        self.assertEqual(self.repo.check(staged=True)[0], 1)

    def test_the_driver_commit_subjects_pass(self):
        for subject in (
            "test(shop-1): the ticket and its locked tests",
            "feat(shop-1): attempt 2",
            "docs(order-totals): the plan",
        ):
            self.assertTrue(check_writing.SUBJECT.match(subject), subject)


class InstallTest(unittest.TestCase):
    def test_install_copies_the_check_and_adds_it_as_harness(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, ".tollgate").mkdir()
            Path(tmp, ".tollgate/settings.json").write_text(
                json.dumps(
                    {"checks": {"tests": {"run": "pytest"}}, "harness": ["tests/helpers.py"]}
                )
            )
            changed = install_writing_check.install(tmp)
            self.assertEqual(
                changed, [install_writing_check.TARGET, install_writing_check.SETTINGS]
            )
            settings = json.loads(Path(tmp, ".tollgate/settings.json").read_text())
            self.assertEqual(
                settings["checks"]["writing"],
                {"run": "uv run --no-project python .tollgate/checks/check_writing.py"},
            )
            self.assertIn("tests", settings["checks"])
            self.assertEqual(
                settings["harness"], ["tests/helpers.py", ".tollgate/checks/check_writing.py"]
            )
            self.assertEqual(
                Path(tmp, install_writing_check.TARGET).read_bytes(),
                install_writing_check.SOURCE.read_bytes(),
            )
            self.assertEqual(install_writing_check.install(tmp), [])

    def test_in_tollgates_own_project_the_check_runs_from_setup_and_no_copy_is_made(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "setup").mkdir()
            for name in ("precommit.py", "tollgate_checks.py"):
                Path(tmp, "setup", name).write_text("# source\n")
            Path(tmp, ".tollgate").mkdir()
            settings_path = Path(tmp, ".tollgate/settings.json")
            settings_path.write_text(
                json.dumps(
                    {
                        "checks": {
                            "writing": {"run": "uv run --no-project python setup/check_writing.py"}
                        },
                        "harness": ["setup/**"],
                    }
                )
            )
            self.assertEqual(install_writing_check.install(tmp), [])
            settings = json.loads(settings_path.read_text())
            self.assertEqual(settings["checks"]["writing"], install_writing_check.OWN_CHECK)
            self.assertEqual(settings["harness"], ["setup/**"])
            self.assertFalse(Path(tmp, install_writing_check.TARGET).exists())

    def test_an_old_python3_writing_check_moves_to_uv_and_the_rest_stays_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, ".tollgate").mkdir()
            old = (
                '{\n  "checks": {\n    "tests": { "run": "go test ./..." },\n'
                '    "writing": {\n      "run": "python3 .tollgate/checks/check_writing.py"\n'
                '    }\n  },\n  "spec": ["docs"],\n'
                '  "harness": [".tollgate/checks/check_writing.py"]\n}\n'
            )
            path = Path(tmp, ".tollgate/settings.json")
            path.write_text(old)
            changed = install_writing_check.install(tmp)
            self.assertIn(install_writing_check.SETTINGS, changed)
            want = old.replace(
                '"python3 .tollgate/checks/check_writing.py"',
                '"uv run --no-project python .tollgate/checks/check_writing.py"',
            )
            self.assertEqual(path.read_text(), want)
            self.assertEqual(install_writing_check.install(tmp), [])

    def test_help_installs_nothing_and_project_names_the_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                install_writing_check.main(["--help", "--project", tmp])
            self.assertFalse(Path(tmp, install_writing_check.TARGET).exists())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(install_writing_check.main(["--project", tmp]), 0)
            self.assertTrue(Path(tmp, install_writing_check.TARGET).exists())

    def test_the_copy_runs_alone_with_no_tollgate_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Repo(Path(tmp))
            install_writing_check.install(tmp)
            repo.commit("chore(writing): install the check")
            proc = subprocess.run(
                ["python3", "-I", ".tollgate/checks/check_writing.py"],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual((proc.returncode, proc.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
