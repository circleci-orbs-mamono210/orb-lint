"""Phase 3-4 / Redmine #5379: Policy Engine integration regression.

Phase 3-1 (#5376), 3-2 (#5377), 3-2-1 (#5384), and 3-3 (#5378) each verified
their own contract in isolation. This suite exercises them together through
the real CLI, end to end:

    repository input -> configuration -> rule evaluation -> ignore/expiry
    -> findings/diagnostics -> text or JSON output -> exit code

Every scenario is run in both output formats and the two are compared, so
that a divergence between what a person reads and what a machine parses is a
test failure rather than something discovered in Phase 4.
"""

from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from orb_lint._configuration import CONFIGURATION_FILENAME
from orb_lint._execution import _ExecutionResult, _run_repository
from orb_lint._measurement import _RuleMeasurement
from orb_lint.cli import main
from orb_lint.failure import (
    EXIT_OK,
    EXIT_OPERATIONAL,
    EXIT_REPOSITORY,
    INPUT_CONFIGURATION,
    INPUT_UNREADABLE,
    INPUT_YAML_SYNTAX,
)
from orb_lint.rules.orb001 import MESSAGE, RULE_ID, Finding


PLACEHOLDER = "context: <publishing-context>\n"
DEV = ".circleci/test-deploy.yml"
PROD = ".circleci/config.yml"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
SELF_CHECK_INPUTS = (PROD, DEV, "src/@orb.yml", "src/jobs/lint.yml")

FIXTURES = Path(__file__).parent / "fixtures" / "orb001"


def _measurement(result: _ExecutionResult, rule_id: str) -> _RuleMeasurement:
    [rule] = [r for r in result.measurement.value.rules if r.rule_id == rule_id]
    return rule


class Run:
    """One CLI invocation in one format."""

    def __init__(self, code: int, out: str, err: str) -> None:
        self.code = code
        self.out = out
        self.err = err


def _text_findings(out: str) -> list[tuple[str, int, str, bool]]:
    """Parse `(path, line, rule, ignored)` out of human-readable output.

    Parsing the text back is deliberate: it is the only way to assert that
    both formats report the same findings rather than merely the same exit
    code.
    """

    findings: list[tuple[str, int, str, bool]] = []
    for line in out.splitlines():
        if line.startswith("  ignored:"):
            path, number, rule, _ = findings[-1]
            findings[-1] = (path, number, rule, True)
            continue
        if line.startswith("  expires:") or line.startswith("orb-lint:"):
            continue
        location, rule, _ = line.split(": ", 2)
        path, number = location.rsplit(":", 1)
        findings.append((path, int(number), rule, False))
    return findings


def _json_findings(document: dict) -> list[tuple[str, int, str, bool]]:
    return [
        (f["path"], f["line"], f["rule"], f["ignored"])
        for f in document["findings"]
    ]


class IntegrationTestCase(unittest.TestCase):
    def self_check_copy(self, directory: str) -> Path:
        """Copy this checkout's injection inputs without its ignore policy."""
        target = Path(directory).resolve()
        for relative in SELF_CHECK_INPUTS:
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            copyfile(PROJECT_ROOT / relative, path)
        return target

    def repository(self, directory: str, *, files=(), configuration=None) -> Path:
        target = Path(directory)
        for relative in files:
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(PLACEHOLDER, encoding="utf-8")
        if configuration is not None:
            (target / CONFIGURATION_FILENAME).write_text(
                configuration, encoding="utf-8"
            )
        return target

    def _invoke(self, target: Path, *extra: str) -> Run:
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([str(target), *extra])
        return Run(code, out.getvalue(), err.getvalue())

    def both(self, target: Path) -> tuple[Run, Run]:
        """Run the same repository in both formats and cross-check them.

        The two formats must agree on the exit code and on the findings,
        including which of them are ignored. Only the presentation differs.
        """

        text = self._invoke(target)
        js = self._invoke(target, "--format", "json")

        self.assertEqual(
            text.code, js.code, "exit code differs between text and JSON"
        )
        if js.code == EXIT_OPERATIONAL:
            self.assertEqual(js.out, "")
        else:
            repeated = self._invoke(target, "--format", "json")
            self.assertEqual((repeated.code, repeated.out), (js.code, js.out))
            document = self.document(js)
            self.assertEqual(document["schema_version"], 1)
            self.assertEqual(
                set(document),
                {"schema_version", "tool_version", "findings", "diagnostics"},
            )
            self.assertEqual(
                sorted(_text_findings(text.out)),
                sorted(_json_findings(document)),
                "findings differ between text and JSON",
            )
        return text, js

    def document(self, run: Run) -> dict:
        return json.loads(run.out)


class CleanRepositoryTests(IntegrationTestCase):
    def test_clean_repository(self) -> None:
        with TemporaryDirectory() as directory:
            text, js = self.both(self.repository(directory))

        self.assertEqual(text.code, EXIT_OK)
        self.assertEqual(text.out, "orb-lint: OK\n")
        self.assertEqual(text.err, "")
        self.assertEqual(self.document(js)["findings"], [])
        self.assertEqual(self.document(js)["diagnostics"], [])
        self.assertEqual(js.err, "")


class SeverityTests(IntegrationTestCase):
    def test_warning_only_exits_zero_and_is_reported(self) -> None:
        # ORB-001 keeps error severity; promoting or demoting rules is Phase 5
        # work. A warning-severity finding is injected at the rule boundary so
        # that the rest of the path -- ignore evaluation, both formats, exit
        # code -- is exercised for real.
        warning = Finding(RULE_ID, PROD, 3, MESSAGE, "warning")
        with TemporaryDirectory() as directory:
            target = self.repository(directory)
            with patch(
                "orb_lint._execution.check_orb001", return_value=[warning]
            ):
                text, js = self.both(target)

        self.assertEqual(text.code, EXIT_OK)
        self.assertIn(f"{PROD}:3: {RULE_ID}", text.out)
        [finding] = self.document(js)["findings"]
        self.assertEqual(finding["severity"], "warning")
        self.assertFalse(finding["ignored"])

    def test_active_error_finding_exits_one(self) -> None:
        with TemporaryDirectory() as directory:
            text, js = self.both(self.repository(directory, files=(PROD,)))

        self.assertEqual(text.code, EXIT_REPOSITORY)
        self.assertNotIn("orb-lint: OK", text.out)
        [finding] = self.document(js)["findings"]
        self.assertEqual(finding["severity"], "error")
        self.assertFalse(finding["ignored"])
        self.assertIsNone(finding["ignore_reason"])


class IgnoreIntegrationTests(IntegrationTestCase):
    def test_rule_level_ignore_suppresses_enforcement_only(self) -> None:
        with TemporaryDirectory() as directory:
            target = self.repository(
                directory,
                files=(PROD,),
                configuration=(
                    f"ignore:\n  - rule: {RULE_ID}\n    reason: permanent\n"
                ),
            )
            text, js = self.both(target)
            result = _run_repository(target)

        self.assertEqual(text.code, EXIT_OK)
        self.assertTrue(text.out.endswith("orb-lint: OK (1 ignored finding)\n"))
        [finding] = self.document(js)["findings"]
        self.assertTrue(finding["ignored"])
        self.assertEqual(finding["ignore_reason"], "permanent")
        self.assertIsNone(finding["ignore_expires"])
        # Phase 2 boundary: measurement observes evaluation, not enforcement.
        self.assertEqual(_measurement(result, RULE_ID).finding_count, 1)

    def test_orb002_path_ignore_preserves_raw_warning_count(self) -> None:
        configuration = (
            f"ignore:\n  - rule: ORB-002\n    path: {DEV}\n    reason: test only\n"
        )
        for ignored in (False, True):
            with self.subTest(ignored=ignored), TemporaryDirectory() as directory:
                target = self.repository(
                    directory,
                    files=(PROD, DEV),
                    configuration=configuration if ignored else None,
                )
                (target / PROD).write_text(
                    "orbs:\n  tools: circleci/orb-tools@12.5.0\n"
                    "  policy:\n    orbss/orb-lint@1\n"
                    "workflows:\n  build:\n    jobs:\n"
                    "      - tools/continue: {inject_orb: false}\n",
                    encoding="utf-8",
                )
                (target / DEV).write_text(
                    "orbs:\n  policy:\n    orbss/orb-lint@1\n", encoding="utf-8"
                )

                text, js = self.both(target)
                self.assertEqual(text.code, EXIT_OK)
                self.assertNotIn("orb-lint: OK", text.out)
                self.assertEqual((text.err, js.err), ("", ""))
                document = self.document(js)
                self.assertEqual(document["diagnostics"], [])
                self.assertCountEqual(
                    _json_findings(document),
                    [(PROD, 3, "ORB-002", False), (DEV, 2, "ORB-002", ignored)],
                )
                for finding in document["findings"]:
                    self.assertEqual(finding["severity"], "warning")
                    reason = "test only" if finding["ignored"] else None
                    self.assertEqual(finding["ignore_reason"], reason)

                result = _run_repository(target)
                self.assertEqual(_measurement(result, RULE_ID).finding_count, 0)
                self.assertEqual(_measurement(result, "ORB-002").finding_count, 2)

    def test_orb004_ignore_matches_only_the_exact_path_of_identical_calls(self) -> None:
        config = """\
orbs:
  tools: circleci/orb-tools@12.5.0
  policy: orbss/orb-lint@1.2.3
workflows:
  verify:
    jobs:
      - tools/continue: {inject_orb: false}
      - policy/lint:
          checker_ref: v1.2.3
"""
        for path in (None, DEV, ".circleci/test-deploy.yaml"):
            with self.subTest(path=path), TemporaryDirectory() as directory:
                target = self.repository(directory, files=(PROD, DEV))
                for name in (PROD, DEV):
                    (target / name).write_text(config, encoding="utf-8")
                if path is not None:
                    (target / CONFIGURATION_FILENAME).write_text(
                        "ignore:\n  - rule: ORB-004\n"
                        f"    path: {path}\n    reason: test only\n",
                        encoding="utf-8",
                    )

                text, js = self.both(target)
                self.assertEqual(text.code, EXIT_OK)
                self.assertEqual((text.err, js.err), ("", ""))
                document = self.document(js)
                self.assertEqual(document["diagnostics"], [])
                self.assertCountEqual(
                    _json_findings(document),
                    [(PROD, 9, "ORB-004", False), (DEV, 9, "ORB-004", path == DEV)],
                )
                for finding in document["findings"]:
                    self.assertEqual(finding["severity"], "warning")

                result = _run_repository(target)
                self.assertEqual(_measurement(result, "ORB-004").finding_count, 2)
                self.assertCountEqual(
                    [f.path for f in result.active_findings],
                    [PROD] if path == DEV else [PROD, DEV],
                )
                self.assertEqual(
                    [r.finding.path for r in result.ignored_findings],
                    [DEV] if path == DEV else [],
                )

    def test_ignoring_changes_exit_code_but_not_the_finding(self) -> None:
        # The same repository, with and without the ignore. The finding itself
        # is identical; only enforcement differs.
        configuration = (
            f"ignore:\n  - rule: {RULE_ID}\n    reason: permanent\n"
        )
        with TemporaryDirectory() as directory:
            _, before = self.both(self.repository(directory, files=(PROD,)))
        with TemporaryDirectory() as directory:
            _, after = self.both(
                self.repository(
                    directory, files=(PROD,), configuration=configuration
                )
            )

        self.assertEqual(before.code, EXIT_REPOSITORY)
        self.assertEqual(after.code, EXIT_OK)

        def without_ignore_state(document: dict) -> list[dict]:
            return [
                {k: v for k, v in f.items() if not k.startswith("ignore")}
                for f in document["findings"]
            ]

        self.assertEqual(
            without_ignore_state(self.document(before)),
            without_ignore_state(self.document(after)),
        )

    def test_path_scoped_ignore_stays_limited_in_the_integration_path(
        self,
    ) -> None:
        with TemporaryDirectory() as directory:
            target = self.repository(
                directory,
                files=(DEV, PROD),
                configuration=(
                    f"ignore:\n"
                    f"  - rule: {RULE_ID}\n"
                    f"    path: {DEV}\n"
                    f"    reason: development bootstrap only\n"
                ),
            )
            text, js = self.both(target)

        # One file exempt, the other still enforced: exit 1 overall.
        self.assertEqual(text.code, EXIT_REPOSITORY)
        states = {
            f["path"]: (f["ignored"], f["ignore_reason"])
            for f in self.document(js)["findings"]
        }
        self.assertEqual(states[DEV], (True, "development bootstrap only"))
        self.assertEqual(states[PROD], (False, None))

    def test_expired_ignore_restores_the_finding(self) -> None:
        expires = date(2026, 12, 31)
        configuration = (
            f"ignore:\n"
            f"  - rule: {RULE_ID}\n"
            f"    reason: temporary\n"
            f"    expires: {expires.isoformat()}\n"
        )
        with TemporaryDirectory() as directory:
            target = self.repository(
                directory, files=(PROD,), configuration=configuration
            )
            with patch("orb_lint._execution._today", return_value=expires):
                _, on_the_day = self.both(target)
            with patch(
                "orb_lint._execution._today", return_value=date(2027, 1, 1)
            ):
                text_after, after = self.both(target)

        # Inclusive of the named day, then gone with no grace period.
        self.assertEqual(on_the_day.code, EXIT_OK)
        self.assertTrue(self.document(on_the_day)["findings"][0]["ignored"])

        self.assertEqual(text_after.code, EXIT_REPOSITORY)
        [restored] = self.document(after)["findings"]
        self.assertFalse(restored["ignored"])
        self.assertIsNone(restored["ignore_reason"])
        self.assertIsNone(restored["ignore_expires"])
        self.assertEqual(restored["severity"], "error")


class PublisherSelfCheckTests(IntegrationTestCase):
    """Exercise the actual Orb Tools handoff before applying the exception."""

    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.target = self.self_check_copy(temp.name)
        self.config = self.target / CONFIGURATION_FILENAME
        self.exception = (PROJECT_ROOT / CONFIGURATION_FILENAME).read_bytes()

    def calls(self, path: str) -> list[tuple[str, int, str]]:
        lines = (self.target / path).read_text(encoding="utf-8").splitlines()
        calls = [
            (path, number, "ORB-004")
            for number, line in enumerate(lines, 1)
            if line.lstrip().startswith("checker_ref:")
        ]
        self.assertTrue(calls)
        return calls

    def assert_warnings(self, active=(), ignored=()) -> None:
        text, js = self.both(self.target)
        self.assertEqual((text.code, text.err, js.err), (EXIT_OK, "", ""))
        document = self.document(js)
        self.assertEqual(document["diagnostics"], [])
        self.assertCountEqual(
            _json_findings(document),
            [(*key, False) for key in active] + [(*key, True) for key in ignored],
        )
        for finding in document["findings"]:
            self.assertEqual(finding["severity"], "warning")

        result = _run_repository(self.target)
        for rule in ("ORB-002", "ORB-004"):
            count = sum(key[2] == rule for key in (*active, *ignored))
            self.assertEqual(_measurement(result, rule).finding_count, count)
        self.assertCountEqual(
            [(f.path, f.line, f.rule_id) for f in result.active_findings], active
        )
        self.assertCountEqual(
            [
                (r.finding.path, r.finding.line, r.finding.rule_id)
                for r in result.ignored_findings
            ],
            ignored,
        )

    def test_only_the_development_calls_are_ignored(self) -> None:
        calls = self.calls(DEV)
        self.assert_warnings(active=calls)
        self.config.write_bytes(self.exception)
        self.assert_warnings(ignored=calls)
        [entry] = _run_repository(self.target).configuration.ignores
        self.assertEqual((entry.rule_id, entry.path), ("ORB-004", DEV))
        self.assertTrue(entry.reason.strip())

        setup = self.target / PROD
        content = setup.read_text(encoding="utf-8").replace(
            "orbs:\n", "orbs:\n  stable: orbss/orb-lint@0.3.0\n", 1
        )
        setup.write_text(
            content + "\n  production-probe:\n    jobs:\n      - stable/lint:\n"
            "          checker_ref: << pipeline.git.revision >>\n",
            encoding="utf-8",
        )
        self.assert_warnings(active=self.calls(PROD), ignored=calls)

    def test_rules_keep_independent_counts_in_the_injection_target(self) -> None:
        dev = self.target / DEV
        original = dev.read_text(encoding="utf-8")
        # A floating value at the replaced key must not produce a third pin warning.
        content = original.replace(
            "  orb-lint: {}",
            "  orb-lint: orbss/orb-lint@1\n"
            "  floating: orbss/orb-lint@1\n"
            "  dynamic: orbss/orb-lint@<< pipeline.parameters.orb_version >>",
        )
        content += (
            "\nparameters:\n  orb_version:\n    type: string\n    default: 0.3.0\n"
        )
        dev.write_text(content, encoding="utf-8")
        pins = [
            (DEV, number, "ORB-002")
            for number, line in enumerate(content.splitlines(), 1)
            if line.startswith(("  floating:", "  dynamic:"))
        ]
        self.assertEqual(len(pins), 2)
        calls = self.calls(DEV)
        self.assert_warnings(active=pins + calls)
        self.config.write_bytes(self.exception)
        self.assert_warnings(active=pins, ignored=calls)
        self.config.write_text(
            f"ignore:\n  - rule: ORB-002\n    path: {DEV}\n    reason: test only\n",
            encoding="utf-8",
        )
        self.assert_warnings(active=calls, ignored=pins)

    def test_both_workspace_steps_are_needed_for_the_injected_calls(self) -> None:
        setup = self.target / PROD
        original = setup.read_text(encoding="utf-8")
        self.assert_warnings(active=self.calls(DEV))
        for job, option in (
            ("pack", "persist_to_workspace"),
            ("continue", "attach_workspace"),
        ):
            with self.subTest(disabled=option):
                key = f"      - orb-tools/{job}:\n"
                setup.write_text(
                    original.replace(key, key + f"          {option}: false\n", 1),
                    encoding="utf-8",
                )
                self.assert_warnings()


class RepositoryFailureTests(IntegrationTestCase):
    def check_failure(self, target: Path, path: str, identity: str) -> dict:
        text, js = self.both(target)
        self.assertEqual(js.code, EXIT_REPOSITORY)
        self.assertNotIn("orb-lint: OK", text.out)
        self.assertIn(f"{path}: {identity}:", text.err)
        self.assertEqual(js.err, text.err)
        document = self.document(js)
        [diagnostic] = document["diagnostics"]
        self.assertEqual(set(diagnostic), {"diagnostic", "path", "message"})
        self.assertEqual(diagnostic["diagnostic"], identity)
        self.assertEqual(diagnostic["path"], path)
        return document

    def check_incomplete_input(
        self, target: Path, name: str, diagnostic: str, counts: tuple[int | None, ...]
    ) -> None:
        expected = INPUT_CONFIGURATION if name == CONFIGURATION_FILENAME else diagnostic
        document = self.check_failure(target, name, expected)
        self.assertEqual(document["findings"], [])
        result = _run_repository(target)
        self.assertEqual(result.measurement.value.lint_outcome, "incomplete")
        for rule, count in zip(("ORB-001", "ORB-002", "ORB-004"), counts, strict=True):
            measured = _measurement(result, rule)
            self.assertEqual(measured.evaluated, count is not None)
            self.assertEqual(measured.finding_count, count)

    def test_self_check_input_failures_preserve_independent_counts(self) -> None:
        # ORB-001 reads both CI files and @orb.yml as text, ORB-002 needs
        # only the CI documents, and ORB-004 needs the matched source too.
        for name, unreadable, syntax in (
            (PROD, (None, None, None), (0, None, None)),
            (DEV, (None, None, None), (0, None, None)),
            ("src/@orb.yml", (None, 0, None), (0, 0, None)),
            ("src/jobs/lint.yml", (0, 0, None), (0, 0, None)),
            (CONFIGURATION_FILENAME, (None, None, None), (None, None, None)),
        ):
            with self.subTest(path=name), TemporaryDirectory() as directory:
                target = self.self_check_copy(directory)
                path = target / name
                if name == CONFIGURATION_FILENAME:
                    path.touch()

                # Deny only the selected path, even for privileged test runners.
                read_text = Path.read_text

                def read_other_files(file, *args, **kwargs):
                    if file == path:
                        raise PermissionError
                    return read_text(file, *args, **kwargs)

                with patch.object(Path, "read_text", read_other_files):
                    self.check_incomplete_input(target, name, INPUT_UNREADABLE, unreadable)
                path.write_bytes(b"\xff")
                self.check_incomplete_input(target, name, INPUT_UNREADABLE, unreadable)
                path.write_text("broken: [\n", encoding="utf-8")
                self.check_incomplete_input(target, name, INPUT_YAML_SYNTAX, syntax)

    def test_invalid_configuration_is_a_repository_failure(self) -> None:
        with TemporaryDirectory() as directory:
            target = self.repository(
                directory, files=(PROD,), configuration="ignore: [\n"
            )
            document = self.check_failure(
                target, CONFIGURATION_FILENAME, INPUT_CONFIGURATION
            )
            result = _run_repository(target)

        self.assertEqual(document["findings"], [])
        self.assertIsNone(_measurement(result, RULE_ID).finding_count)
        for rule in result.measurement.value.rules:
            self.assertFalse(rule.evaluated)

    def test_unreadable_lint_input_is_a_repository_failure(self) -> None:
        with TemporaryDirectory() as directory:
            target = self.repository(directory, files=(PROD,))
            # This must fail even under a privileged test runner.
            with patch.object(Path, "open", side_effect=PermissionError):
                document = self.check_failure(target, PROD, INPUT_UNREADABLE)
        self.assertEqual(document["findings"], [])

    def test_undecodable_lint_input_is_a_repository_failure(self) -> None:
        with TemporaryDirectory() as directory:
            target = Path(directory)
            (target / ".circleci").mkdir()
            (target / PROD).write_bytes(b"\xff\xfe\x00bad")
            document = self.check_failure(target, PROD, INPUT_UNREADABLE)

        self.assertEqual(document["findings"], [])

    def test_a_rule_is_not_evaluated_when_input_fails(self) -> None:
        # Phase 2 distinction preserved end to end: an input failure leaves the
        # rule not evaluated, never evaluated-with-zero-findings.
        with TemporaryDirectory() as directory:
            target = Path(directory)
            (target / ".circleci").mkdir()
            (target / PROD).write_bytes(b"\xff\xfe\x00bad")
            result = _run_repository(target)

        rule = _measurement(result, RULE_ID)
        self.assertFalse(rule.evaluated)
        self.assertIsNone(rule.finding_count)

    def test_yaml_syntax_error_preserves_orb001_even_if_ignored(self) -> None:
        configuration = f"ignore:\n  - rule: {RULE_ID}\n    reason: test\n"
        for ignored in (False, True):
            with self.subTest(ignored=ignored), TemporaryDirectory() as directory:
                target = self.repository(
                    directory,
                    files=(PROD,),
                    configuration=configuration if ignored else None,
                )
                (target / PROD).write_text(
                    PLACEHOLDER + "workflows: [\n", encoding="utf-8"
                )
                document = self.check_failure(target, PROD, "INPUT-003")
                [finding] = document["findings"]
                self.assertEqual((finding["rule"], finding["line"]), (RULE_ID, 1))
                self.assertEqual(finding["path"], PROD)
                self.assertEqual(finding["ignored"], ignored)
                result = _run_repository(target)
                self.assertEqual(_measurement(result, RULE_ID).finding_count, 1)
                self.assertIsNone(_measurement(result, "ORB-002").finding_count)
                self.assertIsNone(_measurement(result, "ORB-004").finding_count)
                self.assertEqual(result.evaluation.lint_outcome, "incomplete")
                self.assertEqual(
                    result.measurement.value.lint_outcome, "incomplete"
                )

                # Even a completed mixed result must not leak partial JSON
                # if its serialization fails.
                with patch("orb_lint.cli._serialize", side_effect=RuntimeError):
                    failed = self._invoke(target, "--format", "json")
                self.assertEqual((failed.code, failed.out), (EXIT_OPERATIONAL, ""))

    def test_selected_continuation_syntax_error_alone_fails(self) -> None:
        with TemporaryDirectory() as directory:
            target = self.repository(directory, files=(PROD,))
            (target / PROD).write_text(
                "orbs:\n  tools: circleci/orb-tools@12.5.0\n"
                "workflows:\n  build:\n    jobs:\n"
                "      - tools/continue:\n"
                "          inject_orb: false\n"
                "          config_path: next.yml\n",
                encoding="utf-8",
            )
            # A disabled injection still selects the configured CI file.
            for path in ("next.yml", DEV):
                (target / path).write_text("workflows: [\n", encoding="utf-8")
            document = self.check_failure(target, "next.yml", "INPUT-003")
            self.assertEqual(document["findings"], [])
            result = _run_repository(target)
            self.assertEqual(_measurement(result, RULE_ID).finding_count, 0)
            self.assertEqual(result.evaluation.lint_outcome, "incomplete")


class OperationalFailureTests(IntegrationTestCase):
    def test_controlled_operational_failure_is_exit_two_in_both_formats(
        self,
    ) -> None:
        failure = RuntimeError("checker defect")
        with TemporaryDirectory() as directory:
            target = self.repository(directory, files=(PROD,))
            with patch(
                "orb_lint._execution.check_orb001", side_effect=failure
            ):
                text, js = self.both(target)

        for run in (text, js):
            self.assertEqual(run.code, EXIT_OPERATIONAL)
            self.assertEqual(run.out, "")
            self.assertIn("operational failure", run.err)
            # Never disguised as a statement about the repository.
            self.assertNotIn("ORB-", run.err)
            self.assertNotIn("INPUT-", run.err)


class DeterminismTests(IntegrationTestCase):
    def test_repeated_execution_is_byte_identical(self) -> None:
        with TemporaryDirectory() as directory:
            target = self.repository(
                directory,
                files=(DEV, PROD),
                configuration=(
                    f"ignore:\n"
                    f"  - rule: {RULE_ID}\n"
                    f"    path: {DEV}\n"
                    f"    reason: development bootstrap only\n"
                    f"    expires: 2026-12-31\n"
                ),
            )
            first = self._invoke(target, "--format", "json")
            second = self._invoke(target, "--format", "json")
            third = self._invoke(target)
            fourth = self._invoke(target)

        self.assertEqual((first.code, first.out), (second.code, second.out))
        self.assertEqual((third.code, third.out), (fourth.code, fourth.out))


class Phase2RegressionTests(IntegrationTestCase):
    def test_orb001_detection_is_unchanged(self) -> None:
        pass_run = self._invoke(FIXTURES / "pass")
        fail_run = self._invoke(FIXTURES / "fail")

        self.assertEqual(pass_run.code, EXIT_OK)
        self.assertEqual(pass_run.out, "orb-lint: OK\n")
        self.assertEqual(fail_run.code, EXIT_REPOSITORY)
        self.assertIn(RULE_ID, fail_run.out)

    def test_measurement_failure_does_not_change_the_verdict(self) -> None:
        # Measurement is observation. A measurement defect must not turn a
        # violation into a pass, in either format.
        with TemporaryDirectory() as directory:
            target = self.repository(directory, files=(PROD,))
            with patch(
                "orb_lint._measurement._build_measurement",
                side_effect=RuntimeError("measurement failed"),
            ):
                text, js = self.both(target)

        self.assertEqual(text.code, EXIT_REPOSITORY)
        self.assertEqual(len(self.document(js)["findings"]), 1)

    def test_target_separation(self) -> None:
        with TemporaryDirectory() as one, TemporaryDirectory() as two:
            first = _run_repository(self.repository(one, files=(PROD,)))
            second = _run_repository(self.repository(two))

        self.assertEqual(_measurement(first, RULE_ID).finding_count, 1)
        self.assertEqual(_measurement(second, RULE_ID).finding_count, 0)
        self.assertNotEqual(
            first.measurement.value.target, second.measurement.value.target
        )


if __name__ == "__main__":
    unittest.main()
