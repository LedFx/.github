"""Runs hk with hk/base.pkl in throwaway repositories: `mise run test`."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "hk" / "base.pkl"
TOOLS = ("arbitre", "git", "hk", "shellcheck", "taplo", "uv", "yq")
STEPS = {
    "trailing-whitespace",
    "newlines",
    "merge-conflict",
    "yaml",
    "toml",
    "json",
    "ruff-check",
    "ruff-format",
    "arbitre",
}

WORKFLOW = """\
name: Test
on: push
permissions: {}
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - run: echo hello
"""
ACTION = """\
name: Test
description: Test
runs:
  using: composite
  steps:
    - run: echo hello
      shell: bash
"""
DEPENDABOT = """\
version: 2
updates:
  - package-ecosystem: pip
    directory: /
    insecure-external-code-execution: allow
    schedule:
      interval: daily
"""
# A package that can't be built, because the checks need only ruff.
PYPROJECT = """\
[project]
name = "example"
version = "1.0.0"
requires-python = ">=3.11"

[dependency-groups]
dev = ["ruff==0.17.6"]

[build-system]
requires = []
build-backend = "missing"

[tool.ruff]
extend-exclude = ["skipped.py"]
"""
SKIPPED = "import os\na  =  1\n"

# What every step has to let through.
CLEAN = {
    ".github/actions/test/action.yml": ACTION,
    ".github/workflows/test.yml": WORKFLOW,
    ".github/arbitre.yaml": "rules: {}\n",
    "a file.py": 'print("hello")\n',
    "stub.pyi": "x: int\n",
    "skipped.py": SKIPPED,
    "comment.jsonc": '{"a": 1} // one\n',
    "folder/comment.json5": "{a: 1} // one\n",
    "data.json": '{"a": [{"b": 1}, {"b": 2}]}\n',
    # Only the syntax counts, not what a schema says.
    "schema.json": '{"type": "array"}\n',
    "taplo.toml": '[schema]\npath = "./schema.json"\n',
    "data.toml": "day = 2026-01-01\n\n[[a]]\nb = 1\n\n[[a]]\nb = 2\n",
    "data.yaml": "x: &x\n  a: 1\ny:\n  <<: *x\n  b: !secret c\nz: !a {b: 1, c: 2}\n",
    # Seven signs, as in a conflict.
    "heading.rst": "Heading\n=======\n",
    "windows.rst": "Heading\r\n=======\r\n",
    "empty row.md": "|||||||\n",
    "longer.txt": "<<<<<<<< a\n>>>>>>>> b\n",
    "indented.md": "    <<<<<<< HEAD\n    a\n    =======\n    b\n    >>>>>>> other\n",
    "adds a conflict.patch": "+<<<<<<< HEAD\n+a\n+=======\n+b\n+>>>>>>> other\n",
    "binary": "\0\n<<<<<<< HEAD\n",
}

# One bad file each, and the only step that may refuse it.
BAD = [
    ("trailing-whitespace", "a.txt", "a  \n"),
    # The start of a table's row, and no conflict.
    ("trailing-whitespace", "a.md", "||||||| \n"),
    ("newlines", "a.txt", "a"),
    ("newlines", "a.txt", "a\n\n"),
    ("merge-conflict", "a.txt", "<<<<<<< HEAD\n"),
    ("merge-conflict", "a.txt", "<<<<<<<\n"),
    ("merge-conflict", "a.txt", "a\n>>>>>>> other\n"),
    ("merge-conflict", "a.txt", "a\n>>>>>>>\n"),
    ("merge-conflict", "a.txt", "a\r\n>>>>>>>\r\n"),
    ("merge-conflict", "a.txt", "a\n||||||| 1234567\n"),
    ("merge-conflict", "a.patch", "<<<<<<< HEAD\n"),
    ("yaml", "bad.yml", "a: [1\n"),
    ("yaml", "bad.yml", "a:\n  b: 1\n  b: 2\n"),
    ("yaml", "bad.yml", "a: !b {c: 1, c: 2}\n"),
    ("yaml", "bad.yml", "a: 1\n---\nb: 2\n"),
    ("toml", "bad.toml", "a = [1\n"),
    ("toml", "bad.toml", "a = 1\na = 2\n"),
    ("toml", "bad.toml", "[a]\nb = 1\n[a]\nc = 1\n"),
    ("json", "bad.json", '{"a": 1,}\n'),
    ("json", "bad.json", '{"a": {"b": 1, "b": 2}}\n'),
    ("json", "bad.json", '{"a": 1}\n{"b": 2}\n'),
    ("ruff-check", "bad.py", "import os\n"),
    ("ruff-check", "bad.pyi", "import os\n"),
    ("ruff-format", "bad.py", "a  =  1\n"),
    ("ruff-format", "bad.pyi", "a :  int\n"),
    (
        "arbitre",
        ".github/workflows/bad.yml",
        WORKFLOW.replace("on: push", "on:\n  push:\n    branch: main"),
    ),
    (
        "arbitre",
        ".github/workflows/bad.yaml",
        WORKFLOW.replace("on: push", "on:\n  push:\n    branch: main"),
    ),
    # Only shellcheck sees this, through arbitre.
    (
        "arbitre",
        ".github/workflows/bad.yml",
        WORKFLOW.replace("echo hello", "echo $HOME"),
    ),
    (
        "arbitre",
        ".github/workflows/bad.yml",
        WORKFLOW.replace("on: push", "on: pull_request_target"),
    ),
    (
        "arbitre",
        ".github/workflows/bad.yaml",
        WORKFLOW.replace("on: push", "on: pull_request_target"),
    ),
    (
        "arbitre",
        "folder/action.yml",
        ACTION.replace("hello", "${{ github.event.issue.title }}"),
    ),
    (
        "arbitre",
        "action.yaml",
        ACTION.replace("hello", "${{ github.event.issue.title }}"),
    ),
    ("arbitre", ".github/dependabot.yml", DEPENDABOT),
    (
        "arbitre",
        ".github/workflows/bad.yml",
        WORKFLOW.replace("permissions: {}\n", ""),
    ),
    (
        "arbitre",
        ".github/workflows/bad.yml",
        WORKFLOW.replace("run: echo hello", "uses: ./.github/actions/test"),
    ),
    # Not an action at all, so nothing can say that it is safe.
    ("arbitre", "action.yml", ACTION.replace("steps:", "stepz:")),
]


class HkBase(unittest.TestCase):
    def setUp(self) -> None:
        missing = [tool for tool in TOOLS if shutil.which(tool) is None]
        if missing:
            self.fail(f"not on PATH: {', '.join(missing)}. Use `mise run test`")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.repo = self.folder / "repo"
        git_config = self.folder / "gitconfig"
        git_config.write_text(
            "[user]\n\tname = Test\n\temail = test@example.com\n"
            "[init]\n\tdefaultBranch = main\n"
        )
        # Nothing of the person's own hk, git and GitHub settings.
        own = ("GH_", "GITHUB_", "GIT_", "HK_", "UV_PROJECT", "VIRTUAL_ENV", "ARBITRE_")
        self.env = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith(own)
        } | {
            "GIT_CONFIG_GLOBAL": str(git_config),
            "GIT_CONFIG_NOSYSTEM": "1",
            "HK_CACHE_DIR": str(self.folder / "cache"),
            "HK_CONFIG_DIR": str(self.folder / "config"),
        }
        self.repo.mkdir()
        self.git("init", "--quiet")
        self.write({"hk.pkl": f'amends "{BASE.as_uri()}"\n'})

    def run_in(self, folder: Path, *command: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            command, cwd=folder, env=self.env, capture_output=True, text=True
        )

    def git(self, *arguments: str, folder: Path | None = None) -> str:
        done = self.run_in(folder or self.repo, "git", *arguments)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.strip()

    def write(self, files: dict[str, str]) -> None:
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, newline="")

    def read(self, name: str) -> str:
        return (self.repo / name).read_text()

    def lock_ruff(self) -> None:
        self.write({"pyproject.toml": PYPROJECT, ".gitignore": ".venv/\n"})
        done = self.run_in(self.repo, "uv", "lock", "--quiet")
        self.assertEqual(done.returncode, 0, done.stderr)

    def hk(self, *arguments: str) -> dict[str, str]:
        """Each step's status. hk has to fail when a step does, and only then."""
        done = self.run_in(self.repo, "hk", *arguments, "--format", "json")
        self.assertTrue(done.stdout, done.stderr)
        steps = {
            step["name"]: step["status"] for step in json.loads(done.stdout)["steps"]
        }
        failed = "failed" in steps.values()
        self.assertEqual(done.returncode != 0, failed, done.stderr)
        return steps

    def failed(self, *arguments: str) -> set[str]:
        return {
            name for name, status in self.hk(*arguments).items() if status == "failed"
        }

    def test_clean_files_pass_every_step(self) -> None:
        self.lock_ruff()
        self.write(CLEAN)
        steps = self.hk("check", "--all")
        self.assertEqual(steps, dict.fromkeys(STEPS, "passed"))

    def test_each_bad_file_is_refused_by_its_own_step(self) -> None:
        self.lock_ruff()
        self.write(CLEAN)
        for step, name, text in BAD:
            with self.subTest(step=step, text=text):
                self.write({name: text})
                failed = self.failed("check", "--all")
                (self.repo / name).unlink()
                self.assertEqual(failed, {step})

    def test_yaml_and_json_errors_name_the_file(self) -> None:
        self.write({"a.yml": "a: 1\n", "b.yml": "b: 1\nb: 2\n"})
        done = self.run_in(self.repo, "hk", "check", "--all")
        self.assertIn("b.yml: duplicate key", done.stderr)

    def test_conflict_markers_are_shown_with_file_and_line(self) -> None:
        self.write(
            {
                "a file.txt": "a\n<<<<<<< HEAD\nb\n=======\nc\n>>>>>>> other\n",
                "it's [ü].txt": "a\r\nb\r\n>>>>>>> other\r\n",
                # A no-break space, and a "ü" of two characters, as macOS writes it.
                " \\ \"\u00a0\" & u\u0308.txt": "<<<<<<< HEAD\n",
            }
        )
        done = self.run_in(self.repo, "hk", "check", "--all")
        for line in (
            "a file.txt:2: <<<<<<< HEAD",
            "a file.txt:6: >>>>>>> other",
            "it's [ü].txt:3: >>>>>>> other",
            " \\ \"\u00a0\" & u\u0308.txt:1: <<<<<<< HEAD",
        ):
            self.assertIn(f"\n{line}\n", done.stderr)

    @unittest.skipIf(
        os.name == "nt" or os.geteuid() == 0, "chmod keeps nobody from reading here"
    )
    def test_a_file_that_cannot_be_read_fails_the_conflict_step(self) -> None:
        self.write({"a.txt": "a\n"})
        (self.repo / "a.txt").chmod(0)
        failed = self.failed("check", "--all", "--step", "merge-conflict")
        self.assertEqual(failed, {"merge-conflict"})

    @unittest.skipIf(os.name == "nt", "Windows has no such names")
    def test_a_name_with_a_line_break_is_not_taken_for_another(self) -> None:
        self.write({"z": "a\n", "z\n": "<<<<<<< HEAD\n"})
        failed = self.failed("check", "--all", "--step", "merge-conflict")
        self.assertEqual(failed, {"merge-conflict"})

    def test_a_conflict_is_refused_during_a_merge_and_after_it(self) -> None:
        self.write({"a.txt": "a\n"})
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message=one")
        self.git("switch", "--quiet", "--create=other")
        self.write({"a.txt": "b\n"})
        self.git("commit", "--quiet", "--all", "--message=two")
        self.git("switch", "--quiet", "main")
        self.write({"a.txt": "c\n"})
        self.git("commit", "--quiet", "--all", "--message=three")
        merge = self.run_in(self.repo, "git", "merge", "other")
        self.assertIn("CONFLICT", merge.stdout)
        self.git("add", "--all")
        self.assertEqual(self.failed("check", "--all"), {"merge-conflict"})
        self.git("commit", "--quiet", "--message=four")
        self.assertEqual(self.failed("check", "--all"), {"merge-conflict"})

    def test_fix_repairs_what_it_can_and_goes_on_after_a_failure(self) -> None:
        self.lock_ruff()
        conflict = "<<<<<<< HEAD\na\n=======\nb\n>>>>>>> other\n"
        self.write(
            {
                "conflict.txt": conflict,
                "a.txt": "a  \nb",
                "a.py": "import os\na  =  1\n",
                "b.py": "b  =  missing\n",
                "skipped.py": SKIPPED,
                "bad.yml": "a: 1\na: 2\n",
            }
        )
        self.assertEqual(
            self.failed("fix", "--all"), {"merge-conflict", "ruff-check", "yaml"}
        )
        self.assertEqual(self.read("conflict.txt"), conflict)
        self.assertEqual(self.read("a.txt"), "a\nb\n")
        self.assertEqual(self.read("a.py"), "a = 1\n")
        self.assertEqual(self.read("b.py"), "b = missing\n")
        self.assertEqual(self.read("skipped.py"), SKIPPED)

    def test_ruff_formats_after_its_own_fixes(self) -> None:
        self.write({"a.py": "a = 1\n"})
        plan = self.run_in(self.repo, "hk", "fix", "--all", "--plan", "--json")
        steps = {step["name"]: step for step in json.loads(plan.stdout)["steps"]}
        self.assertEqual(steps["ruff-format"]["dependsOn"], ["ruff-check"])

    def test_ruff_leaves_an_old_lock_file_alone(self) -> None:
        self.lock_ruff()
        self.write(
            {"a.py": "a = 1\n", "pyproject.toml": PYPROJECT.replace("1.0.0", "2.0.0")}
        )
        lock = self.read("uv.lock")
        self.assertEqual(self.failed("check", "--all"), set())
        self.assertEqual(self.failed("fix", "--all"), set())
        self.assertEqual(self.read("uv.lock"), lock)

    def test_arbitre_fails_without_shellcheck(self) -> None:
        tools = self.folder / "tools"
        tools.mkdir()
        for tool in {*TOOLS, "sh"} - {"shellcheck"}:
            (tools / tool).symlink_to(str(shutil.which(tool)))
        self.env["PATH"] = str(tools)
        self.write({".github/workflows/test.yml": WORKFLOW, ".github/arbitre.yaml": "rules: {}\n"})
        self.assertEqual(self.failed("check", "--all"), {"arbitre"})

    def test_arbitre_needs_its_configuration(self) -> None:
        self.write({".github/workflows/test.yml": WORKFLOW})
        self.assertEqual(self.failed("check", "--all"), {"arbitre"})

    @unittest.skipIf(os.name == "nt", "Windows makes no links for everybody")
    def test_arbitre_reads_a_file_behind_a_link(self) -> None:
        bad = ACTION.replace("hello", "${{ github.event.issue.title }}")
        self.write({"shared.txt": bad, ".github/arbitre.yaml": "rules: {}\n"})
        (self.repo / "action.yml").symlink_to("shared.txt")
        self.assertEqual(self.failed("check", "--all"), {"arbitre"})

    def test_arbitre_asks_github_when_told_to(self) -> None:
        checkout = f"uses: actions/checkout@{'0' * 40} # v7.0.1"
        safe = "\n        with:\n          persist-credentials: false"
        self.write(
            {
                ".github/workflows/test.yml": WORKFLOW.replace(
                    "run: echo hello", checkout + safe
                ),
                ".github/arbitre.yaml": "rules: {}\n",
            }
        )
        self.assertEqual(self.failed("check", "--all"), set())
        # Nobody answers there, and a check that gets no answer has to fail.
        self.env |= {
            "ARBITRE_ONLINE": "strict",
            "GITHUB_TOKEN": "none",
            "GITHUB_API_URL": "https://github.invalid",
        }
        self.assertEqual(self.failed("check", "--all"), {"arbitre"})

    def test_a_commit_is_checked_as_staged_and_changes_nothing(self) -> None:
        good, bad = "a: 1\n", "a: 1  \na: 2\n"
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message=one")
        for staged, unstaged, refused in (
            (good, bad, set()),
            (bad, good, {"trailing-whitespace", "yaml"}),
        ):
            with self.subTest(staged=staged):
                self.write({"a.yml": staged})
                self.git("add", "a.yml")
                self.write({"a.yml": unstaged})
                self.assertEqual(self.failed("run", "pre-commit"), refused)
                self.assertEqual(self.read("a.yml"), unstaged)
                self.assertEqual(self.git("show", ":a.yml"), staged.strip())

    def test_a_repository_drops_and_changes_steps_by_name(self) -> None:
        self.lock_ruff()
        self.write(
            {
                "hk.pkl": f"""\
amends "{BASE.as_uri()}"

skip_steps = List("newlines")

steps {{
  ["ruff-format"] {{
    types = List("python", "markdown")
  }}
}}
""",
                "a.txt": "no final newline",
                "a.md": "```python\na  =  1\n```\n",
                "a.py": "import os\n",
            }
        )
        self.assertEqual(self.failed("check", "--all"), {"ruff-format", "ruff-check"})

    def test_a_config_fetched_once_works_offline(self) -> None:
        shared = self.folder / "shared"
        (shared / "hk").mkdir(parents=True)
        shutil.copy(BASE, shared / "hk")
        self.git("init", "--quiet", folder=shared)
        self.git("add", "--all", folder=shared)
        self.git("commit", "--quiet", "--message=one", folder=shared)
        commit = self.git("rev-parse", "HEAD", folder=shared)
        address = "https://github.com/LedFx/.github"
        self.git("config", "--global", f"url.{shared.as_uri()}.insteadOf", address)
        self.write(
            {
                "hk.pkl": 'amends "hk:/git/github.com/LedFx/.github'
                f'@{commit}/hk/base.pkl"\n',
                "a.txt": "a  \n",
            }
        )
        self.env["HK_PKL_OFFLINE"] = "1"
        never_fetched = self.run_in(self.repo, "hk", "check", "--all")
        self.assertIn("is not in hk's cache", never_fetched.stderr)
        del self.env["HK_PKL_OFFLINE"]
        self.assertEqual(self.failed("check", "--all"), {"trailing-whitespace"})
        shutil.rmtree(shared)
        self.env["HK_PKL_OFFLINE"] = "1"
        # Changed, so that hk has to read the shared file again.
        with (self.repo / "hk.pkl").open("a") as config:
            config.write('skip_steps = List("newlines")\n')
        self.assertEqual(self.failed("check", "--all"), {"trailing-whitespace"})


if __name__ == "__main__":
    unittest.main()
