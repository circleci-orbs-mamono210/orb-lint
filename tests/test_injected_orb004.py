"""Identify orb-lint from the archive delivered to Orb Tools v12 (ADR-011)."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from orb_lint._execution import _run_repository


ENTRY = ".circleci/config.yml"
DEFAULT = ".circleci/test-deploy.yml"
SOURCE = "display:\n  source_url: https://github.com/circleci-orbs-mamono210/orb-lint\n"
JOB = "parameters:\n  checker_ref: {type: string}\n"
CONTINUE = "tools/continue: {orb_name: candidate, requires: [tools/pack]}"
SETUP = """\
orbs:
  tools: circleci/orb-tools@12.5.0
workflows:
  develop:
    jobs:
"""
TARGET = """\
orbs:
  stable: orbss/orb-lint@1.2.3
{original}
workflows:
  test:
    jobs:
      - candidate/lint:
          checker_ref: << pipeline.git.revision >>
      - stable/lint:
          checker_ref: v1.2.3
"""


class InjectedOrb004Tests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "renamed-fork"
        self.write("src/@orb.yml", SOURCE)
        self.write("src/jobs/lint.yml", JOB)
        self.write(DEFAULT, TARGET.format(original="  candidate: {}"))
        self.jobs("tools/pack", CONTINUE)

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def jobs(self, *jobs: str) -> None:
        self.write(ENTRY, SETUP + "".join(f"      - {job}\n" for job in jobs))

    def assert_calls(self, *lines: int, path: str = DEFAULT) -> None:
        result = _run_repository(self.root)
        self.assertEqual(result.diagnostics, ())
        self.assertCountEqual(
            [(f.rule_id, f.severity, f.path, f.line) for f in result.active_findings],
            [("ORB-004", "warning", path, line) for line in lines],
        )

    def test_default_handoff_replaces_or_creates_only_the_named_alias(self) -> None:
        for original in ("  candidate: other/tool@1", "  candidate: {}", ""):
            with self.subTest(original=original):
                self.write(DEFAULT, TARGET.format(original=original))
                self.assert_calls(8, 10)

    def test_only_the_named_upstream_pack_delivers_the_requested_member(self) -> None:
        self.write("src/@orb.yml", "unselected: [")
        self.write("pkg/@orb.yml", SOURCE)
        self.write("pkg/jobs/lint.yml", JOB)
        self.write("ci/custom.yml", TARGET.format(original="  candidate: {}"))
        self.jobs(
            "tools/pack: {name: parallel, orb_file_name: custom.yml}",
            "tools/pack: {name: wrong-member}",
            "tools/pack: {name: build, source_dir: pkg, orb_dir: producer,"
            " orb_file_name: custom.yml, persist_to_workspace: true}",
            "gate: {name: check, requires: [build, wrong-member]}",
            "tools/continue: {orb_name: candidate, config_path: ci/custom.yml,"
            " orb_dir: consumer, orb_file_name: custom.yml, attach_workspace: true,"
            " requires: [check]}",
        )
        self.assert_calls(8, 10, path="ci/custom.yml")

    def test_unproven_handoffs_do_not_select_the_pack_source(self) -> None:
        # Any accidental read would emit INPUT-003 and lose the stable call.
        self.write("src/@orb.yml", "unselected: [")
        for jobs in (
            ("tools/pack", "tools/continue: {orb_name: candidate}"),
            ("tools/pack: {name: renamed}", CONTINUE),
            ("other: {name: tools/pack}", CONTINUE),
            ("tools/pack: {persist_to_workspace: false}", CONTINUE),
            ("tools/pack: {orb_file_name: different.yml}", CONTINUE),
            ("tools/pack: {source_dir: << pipeline.parameters.source >>}", CONTINUE),
            ("tools/pack: {persist_to_workspace: << pipeline.parameters.save >>}", CONTINUE),
            (
                "tools/pack",
                "tools/continue: {orb_name: candidate, requires: [tools/pack],"
                " inject_orb: false}",
            ),
            (
                "tools/pack",
                "tools/continue: {orb_name: candidate, requires: [tools/pack],"
                " attach_workspace: false, post-steps: [{attach_workspace: {at: tmp}}]}",
            ),
            (
                "tools/pack: {name: one}",
                "tools/pack: {name: two}",
                "tools/continue: {orb_name: candidate, requires: [one, two]}",
            ),
        ):
            with self.subTest(jobs=jobs):
                self.jobs(*jobs)
                self.assert_calls(10)

    def test_second_pack_that_may_deliver_the_same_member_prevents_resolution(self) -> None:
        for option in (
            "orb_file_name: << pipeline.parameters.member >>",
            "persist_to_workspace: << pipeline.parameters.save >>",
        ):
            with self.subTest(option=option):
                self.jobs(
                    "tools/pack: {name: known}",
                    f"tools/pack: {{name: possible, {option}}}",
                    "tools/continue: {orb_name: candidate, requires: [known, possible]}",
                )
                self.assert_calls(10)

    def test_pack_in_another_workflow_cannot_supply_the_archive(self) -> None:
        self.write(
            ENTRY,
            SETUP + "      - tools/pack\n  other:\n    jobs:\n" + f"      - {CONTINUE}\n",
        )
        self.assert_calls(10)

    def test_only_successful_dependency_edges_establish_delivery(self) -> None:
        for status in ("success", "[success]", "failed", "canceled", "terminal"):
            with self.subTest(status=status):
                call = CONTINUE.replace("[tools/pack]", "[{tools/pack: %s}]" % status)
                self.jobs("tools/pack", call)
                if status in ("success", "[success]"):
                    self.assert_calls(8, 10)
                else:
                    self.assert_calls(10)

    def test_both_source_declarations_are_required_after_replacement(self) -> None:
        self.write(DEFAULT, TARGET.format(original="  candidate: orbss/orb-lint@1"))
        for metadata, job in (
            (SOURCE.replace("orb-lint", "other"), JOB),
            ("display: {}\n", JOB),
            (SOURCE, "parameters: {other: {type: string}}\n"),
        ):
            with self.subTest(metadata=metadata, job=job):
                self.write("src/@orb.yml", metadata)
                self.write("src/jobs/lint.yml", job)
                self.assert_calls(10)

    def test_external_source_is_not_read(self) -> None:
        self.write("../outside/@orb.yml", "unselected: [")
        self.write("../outside/jobs/lint.yml", JOB)
        (self.root / "link").symlink_to(self.root.parent / "outside")
        for directory in ("../outside", "link"):
            with self.subTest(directory=directory):
                self.jobs(f"tools/pack: {{source_dir: {directory}}}", CONTINUE)
                self.assert_calls(10)

    def test_injected_and_registry_routes_report_each_call_once(self) -> None:
        self.write(DEFAULT, TARGET.format(original="  candidate: orbss/orb-lint@1.2.3"))
        self.jobs(
            "tools/pack",
            CONTINUE,
            "tools/continue: {name: keep, orb_name: candidate, inject_orb: false}",
        )
        self.assert_calls(8, 10)
        # Without the packed job, the non-injecting route still binds both aliases.
        (self.root / "src/jobs/lint.yml").unlink()
        self.assert_calls(8, 10)

    def test_bad_matched_source_leaves_the_pin_rule_evaluated(self) -> None:
        self.write(DEFAULT, TARGET.format(original="").replace("@1.2.3", "@1"))
        for path, data, expected in (
            ("src/@orb.yml", b"broken: [", "INPUT-003"),
            ("src/jobs/lint.yml", b"broken: [", "INPUT-003"),
            ("src/jobs/lint.yml", b"\xff", "INPUT-001"),
        ):
            with self.subTest(path=path, expected=expected):
                self.write("src/@orb.yml", SOURCE)
                (self.root / path).write_bytes(data)
                result = _run_repository(self.root)
                [diagnostic] = result.diagnostics
                self.assertEqual((diagnostic.diagnostic_id, diagnostic.path), (expected, path))
                counts = {r.rule_id: r.finding_count for r in result.measurement.value.rules}
                self.assertEqual(counts["ORB-002"], 1)
                self.assertIsNone(counts["ORB-004"])
                self.assertEqual(result.evaluation.lint_outcome, "incomplete")
