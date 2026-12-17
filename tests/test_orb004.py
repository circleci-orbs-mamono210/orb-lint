"""Explicit CLI overrides in Registry-bound workflow calls (ADR-011)."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from orb_lint._execution import _run_repository
from orb_lint.failure import exit_code


ENTRY = ".circleci/config.yaml"


class Orb004Tests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / ".circleci").mkdir()

    def check(self, yaml: str, *expected: tuple[str, int]) -> None:
        (self.root / ENTRY).write_text(yaml, encoding="utf-8")
        result = _run_repository(self.root)
        self.assertEqual(result.diagnostics, ())
        self.assertEqual(exit_code(severities=result.severities, diagnostics=()), 0)
        self.assertCountEqual(
            [(f.rule_id, f.line) for f in result.active_findings], expected
        )
        for finding in result.active_findings:
            self.assertEqual((finding.path, finding.severity), (ENTRY, "warning"))
        counts = {r.rule_id: r.finding_count for r in result.measurement.value.rules}
        self.assertEqual(counts["ORB-004"], sum(k == "ORB-004" for k, _ in expected))

    def test_presence_of_argument_regardless_of_value_alias_or_display_name(self) -> None:
        for alias, value in (
            ("policy", "v1.2.3"),
            ("custom", "f4992c42879d46146beca02327695ea6003eb353"),
            ("checks", "<< pipeline.git.revision >>"),
            ("local", "''"),
        ):
            with self.subTest(alias=alias, value=value):
                config = (
                    f"orbs:\n  {alias}: orbss/orb-lint@1.2.3\n"
                    "workflows:\n  verify:\n    jobs:\n"
                    f"      - {alias}/lint:\n          name: ci-{alias}\n"
                )
                self.check(config)
                self.check(
                    config + f"          checker_ref:\n            {value}\n",
                    ("ORB-004", 8),
                )

    def test_version_and_job_argument_checks_are_independent(self) -> None:
        self.check("""\
orbs:
  policy: orbss/orb-lint@<< pipeline.parameters.version >>
workflows:
  build:
    jobs:
      - policy/lint:
          checker_ref: v1.2.3
""", ("ORB-002", 2), ("ORB-004", 7))

    def test_only_identified_lint_invocations_are_checked(self) -> None:
        self.check("""\
orbs:
  policy: orbss/orb-lint@1.2.3
  orb-lint: other/orb-lint@1
  unknown: << pipeline.parameters.orb_name >>@1
jobs:
  lint:
    parameters:
      checker_ref: {type: string}
    steps:
      - run: echo checker_ref
workflows:
  policy/lint:
    jobs:
      - policy/lint
      - policy/other: {checker_ref: bad}
      - orb-lint/lint: {name: policy/lint, checker_ref: bad}
      - unknown/lint: {checker_ref: bad}
      - lint: {checker_ref: bad}
      - policy/lint:
          pre-steps:
            - run: {checker_ref: bad}
""")

    def test_distinct_calls_can_share_one_argument_line(self) -> None:
        self.check("""\
options: &options
  checker_ref: v1.2.3
orbs:
  policy: orbss/orb-lint@1.2.3
workflows:
  one:
    jobs:
      - policy/lint: {<<: *options, name: first}
  two:
    jobs:
      - policy/lint: {<<: *options, name: second}
""", ("ORB-004", 2), ("ORB-004", 2))
