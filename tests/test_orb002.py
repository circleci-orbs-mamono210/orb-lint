"""Registry version pins on the original YAML keys (ADR-011)."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from orb_lint._execution import _run_repository


ENTRY = ".circleci/config.yml"
DEFAULT = ".circleci/test-deploy.yml"
SETUP = """\
orbs:
  tools: circleci/orb-tools@12.5.0
workflows:
  build:
    jobs:
"""


class Orb002Tests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def assert_warnings(self, *expected: tuple[str, int]) -> None:
        result = _run_repository(self.root)
        self.assertEqual(result.diagnostics, ())
        self.assertCountEqual(
            [(f.rule_id, f.severity, f.path, f.line) for f in result.active_findings],
            [("ORB-002", "warning", path, line) for path, line in expected],
        )
        counts = {r.rule_id: r.finding_count for r in result.measurement.value.rules}
        self.assertEqual(counts["ORB-002"], len(expected))

    def test_only_literal_three_part_ascii_versions_pass_without_a_job(self) -> None:
        for version in ("0.3.0", "1.2.3", "12.10.304", "01.02.03"):
            with self.subTest(version=version):
                self.write(ENTRY, f"orbs:\n  custom: orbss/orb-lint@{version}\n")
                self.assert_warnings()

        for version in (
            "1", "1.2", "volatile", "dev:候補", "", "v1.2.3", "1.2.3-rc.1",
            "1.2.3.4", "1x2x3", "１.２.３", "1.2.3 ",
        ):
            with self.subTest(version=version):
                self.write(ENTRY, f"orbs:\n  custom: 'orbss/orb-lint@{version}'\n")
                self.assert_warnings((ENTRY, 2))

    def test_numeric_default_does_not_resolve_a_dynamic_version_or_name(self) -> None:
        parameters = (
            "parameters:\n"
            "  orb_version: {type: string, default: 1.2.3}\n"
            "  orb_name: {type: string, default: orbss/orb-lint}\n"
            "orbs:\n  arbitrary:\n"
        )
        self.write(
            ENTRY, parameters + "    orbss/orb-lint@<< pipeline.parameters.orb_version >>\n"
        )
        self.assert_warnings((ENTRY, 5))
        self.write(ENTRY, parameters + "    << pipeline.parameters.orb_name >>@1\n")
        self.assert_warnings()

    def test_only_the_literal_prefix_in_top_level_orbs_is_in_scope(self) -> None:
        self.write(ENTRY, """\
# orbss/orb-lint@1
orbs:
  orb-lint: other/orb-lint@1
  another: orbss/orb-lint-extra@1
  missing: orbss/orb-lint
  substring: other-orbss/orb-lint@volatile
  local:
    orbs: {nested: orbss/orb-lint@1}
    command: echo orbss/orb-lint@1
""")
        self.write(DEFAULT, "orbs: {unselected: orbss/orb-lint@1}\n")
        self.assert_warnings()

    def test_injection_excludes_only_the_replaced_key(self) -> None:
        self.write(ENTRY, SETUP + "      - tools/continue: {orb_name: policy}\n")
        other = "orbs:\n  other: orbss/orb-lint@1\n"
        for original in ("  policy: orbss/orb-lint@1\n", "  policy: {}\n", ""):
            with self.subTest(original=original):
                self.write(DEFAULT, other + original)
                self.assert_warnings((DEFAULT, 2))

    def test_shared_destination_keeps_each_unreplaced_declaration_once(self) -> None:
        target = "ci/next.yml"
        self.write(target, "orbs:\n  policy: orbss/orb-lint@1\n  other: orbss/orb-lint@1\n")
        inject = "      - tools/continue: {orb_name: policy, config_path: ci/next.yml}\n"
        retain = (
            "      - tools/continue: {orb_name: policy, config_path: ./ci/next.yml,"
            " inject_orb: false}\n"
        )
        for jobs in (retain, inject + retain, retain + inject):
            with self.subTest(jobs=jobs):
                self.write(ENTRY, SETUP + jobs)
                self.assert_warnings((target, 2), (target, 3))

    def test_two_aliases_on_one_line_are_separate_declarations(self) -> None:
        self.write(ENTRY, "orbs: {one: orbss/orb-lint@1, two: orbss/orb-lint@1}\n")
        self.assert_warnings((ENTRY, 1), (ENTRY, 1))

    def test_scalar_alias_as_a_key_reports_the_use_site_not_the_anchor(self) -> None:
        self.write(ENTRY, """\
parameters:
  name: {type: string, default: &name policy}
orbs:
  *name : orbss/orb-lint@1
""")
        self.assert_warnings((ENTRY, 4))

    def test_merged_reference_uses_its_own_key_line(self) -> None:
        self.write(ENTRY, """\
defaults: &aliases
  original: orbss/orb-lint@1
  overridden: orbss/orb-lint@1
orbs:
  <<: *aliases
  overridden: orbss/orb-lint@1.2.3
""")
        self.assert_warnings((ENTRY, 2))
