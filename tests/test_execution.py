from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from orb_lint._ci import read_yaml
from orb_lint._execution import _Rule, _execute, _run_repository
from orb_lint.rules.orb001 import RULE_ID, Finding, check_orb001


FIXTURES = Path(__file__).parent / "fixtures" / "orb001"


def _counts(result):
    return {r.rule_id: r.finding_count for r in result.measurement.value.rules}


class ExecutionTests(unittest.TestCase):
    def _semantic_baseline(self, result, *, target_id: str) -> dict[str, object]:
        self.assertEqual(result.measurement.outcome, "succeeded")
        measurement = result.measurement.value
        self.assertIsNotNone(measurement)
        return {
            "target": target_id,
            "rules": tuple(
                (rule.rule_id, rule.evaluated, rule.finding_count)
                for rule in measurement.rules if rule.rule_id == RULE_ID
            ),
            "lint_outcome": measurement.lint_outcome,
            "measurement_outcome": result.measurement.outcome,
        }

    def test_existing_zero_and_single_finding_inputs_are_measured(self) -> None:
        for fixture, count, outcome in (("pass", 0, "passed"), ("fail", 1, "violations")):
            with self.subTest(fixture=fixture):
                target = FIXTURES / fixture
                result = _run_repository(target)
                self.assertEqual(result.evaluation.target, target.resolve())
                self.assertEqual(result.evaluation.lint_outcome, outcome)
                self.assertEqual(result.measurement.outcome, "succeeded")
                self.assertEqual(result.measurement.value.target, target.resolve())
                self.assertEqual(result.measurement.value.lint_outcome, outcome)
                [rule] = [
                    r for r in result.measurement.value.rules if r.rule_id == RULE_ID
                ]
                self.assertTrue(rule.evaluated)
                self.assertEqual(rule.finding_count, count)
                self.assertEqual(result.evaluation.findings, tuple(check_orb001(target)))

    def test_representative_measurement_baseline(self) -> None:
        expected = {
            "pass": {
                "target": "pass",
                "rules": (("ORB-001", True, 0),),
                "lint_outcome": "passed",
                "measurement_outcome": "succeeded",
            },
            "fail": {
                "target": "fail",
                "rules": (("ORB-001", True, 1),),
                "lint_outcome": "violations",
                "measurement_outcome": "succeeded",
            },
            "multiple": {
                "target": "multiple",
                # Two matching lines produce two findings, despite three placeholders.
                "rules": (("ORB-001", True, 2),),
                "lint_outcome": "violations",
                "measurement_outcome": "succeeded",
            },
        }

        actual = {
            fixture: self._semantic_baseline(
                _run_repository(FIXTURES / fixture), target_id=fixture
            )
            for fixture in ("pass", "fail")
        }

        with TemporaryDirectory() as directory:
            target = Path(directory)
            (target / ".circleci").mkdir()
            (target / ".circleci" / "config.yml").write_text(
                "first: <publishing-context> <publishing-context>\n"
                "second: <publishing-context>\n",
                encoding="utf-8",
            )
            actual["multiple"] = self._semantic_baseline(
                _run_repository(target), target_id="multiple"
            )

        self.assertEqual(actual, expected)

    def test_representative_measurement_baseline_is_repeatable(self) -> None:
        for fixture in ("pass", "fail"):
            with self.subTest(fixture=fixture):
                target = FIXTURES / fixture
                first = self._semantic_baseline(
                    _run_repository(target), target_id=fixture
                )
                second = self._semantic_baseline(
                    _run_repository(target), target_id=fixture
                )
                self.assertEqual(first, second)

        with TemporaryDirectory() as directory:
            target = Path(directory)
            (target / ".circleci").mkdir()
            (target / ".circleci" / "config.yml").write_text(
                "first: <publishing-context> <publishing-context>\n"
                "second: <publishing-context>\n",
                encoding="utf-8",
            )
            first = self._semantic_baseline(
                _run_repository(target), target_id="multiple"
            )
            second = self._semantic_baseline(
                _run_repository(target), target_id="multiple"
            )

        self.assertEqual(first, second)

    def test_multiple_files_count_findings_not_placeholder_occurrences(self) -> None:
        with TemporaryDirectory() as directory:
            target = Path(directory)
            (target / ".circleci").mkdir()
            (target / ".circleci" / "config.yml").write_text(
                "first: <publishing-context> <publishing-context>\n"
                "second: <publishing-context>\n", encoding="utf-8",
            )
            (target / ".circleci" / "other.yaml").write_text(
                "third: <publishing-context>\n", encoding="utf-8",
            )
            result = _run_repository(target)

        self.assertEqual(result.measurement.outcome, "succeeded")
        self.assertEqual(_counts(result)[RULE_ID], 3)
        self.assertEqual(len(result.evaluation.findings), 3)
        self.assertEqual(result.evaluation.lint_outcome, "violations")

    def test_targets_keep_independent_counts_even_with_same_directory_name(self) -> None:
        with TemporaryDirectory() as directory:
            parent = Path(directory)
            first = parent / "a" / "repository"
            second = parent / "b" / "repository"
            (first / ".circleci").mkdir(parents=True)
            second.mkdir(parents=True)
            (first / ".circleci" / "config.yml").write_text(
                "context: <publishing-context>\n", encoding="utf-8",
            )
            result_a = _run_repository(first)
            result_b = _run_repository(second)

        self.assertNotEqual(result_a.measurement.value.target, result_b.measurement.value.target)
        self.assertEqual(result_a.measurement.value.target, first.resolve())
        self.assertEqual(result_b.measurement.value.target, second.resolve())
        self.assertEqual(_counts(result_a)[RULE_ID], 1)
        self.assertEqual(_counts(result_b)[RULE_ID], 0)

    def test_execution_calls_rule_once_and_retains_original_diagnostics(self) -> None:
        target = FIXTURES / "fail"
        with patch("orb_lint._execution.check_orb001", wraps=check_orb001) as checker:
            result = _run_repository(target)
        checker.assert_called_once_with(target.resolve())
        self.assertEqual(result.evaluation.findings, tuple(check_orb001(target)))

    def test_measurement_failure_keeps_the_original_evaluation(self) -> None:
        failure = RuntimeError("measurement failed")
        target = FIXTURES / "fail"
        with patch("orb_lint._measurement._build_measurement", side_effect=failure):
            result = _run_repository(target)

        self.assertEqual(result.measurement.outcome, "failed")
        self.assertIsNone(result.measurement.value)
        self.assertIs(result.measurement.error, failure)
        self.assertEqual(result.evaluation.target, target.resolve())
        self.assertEqual(result.evaluation.lint_outcome, "violations")
        self.assertEqual(result.evaluation.findings, tuple(check_orb001(target)))

    def test_evaluation_error_propagates_before_measurement(self) -> None:
        failure = OSError("cannot read lint input")
        with patch("orb_lint._execution.check_orb001", side_effect=failure):
            with patch("orb_lint._execution._measure") as measure:
                with self.assertRaises(OSError) as caught:
                    _run_repository(FIXTURES / "pass")
        self.assertIs(caught.exception, failure)
        measure.assert_not_called()


class IndependentRuleTests(unittest.TestCase):
    """Synthetic callbacks exercise the same boundary as the production rules."""

    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        (self.root / ".circleci").mkdir()
        self.entry = self.root / ".circleci/config.yml"
        self.entry.write_text("context: <publishing-context>\n", encoding="utf-8")
        self.text = _Rule(RULE_ID, lambda root, _: check_orb001(root), needs_ci=False)

    def test_only_the_failed_rule_loses_its_count_before_and_after_ignore(self) -> None:
        # Emulate a rule selecting an extra file. This does not identify a pack.
        source = self.root / "src/jobs/lint.yml"
        source.parent.mkdir(parents=True)
        source.write_text("parameters: [\n", encoding="utf-8")

        def check_source(root, routes):
            read_yaml(root, source)
            return ()

        many = tuple(Finding("TEST-MANY", "x.yml", i, "test") for i in (1, 2))
        rules = (
            _Rule("TEST-SOURCE", check_source),
            _Rule("TEST-ZERO", lambda root, routes: ()),
            self.text,
            _Rule("TEST-MANY", lambda root, routes: many),
        )
        before = _execute(self.root, rules)
        (self.root / ".orb-lint.yml").write_text(
            "ignore:\n  - rule: ORB-001\n    reason: test\n", encoding="utf-8"
        )
        after = _execute(self.root, rules)
        for result in (before, after):
            self.assertEqual(
                _counts(result),
                {"TEST-SOURCE": None, "TEST-ZERO": 0, RULE_ID: 1, "TEST-MANY": 2},
            )
            self.assertEqual(result.evaluation.lint_outcome, "incomplete")
            self.assertEqual(result.measurement.value.lint_outcome, "incomplete")
            [diagnostic] = result.diagnostics
            self.assertEqual(diagnostic.diagnostic_id, "INPUT-003")
            self.assertEqual(diagnostic.path, "src/jobs/lint.yml")
        self.assertEqual(before.evaluation, after.evaluation)
        self.assertEqual(before.measurement, after.measurement)
        self.assertEqual(before.active_findings, tuple(check_orb001(self.root)) + many)
        self.assertEqual(after.active_findings, many)
        self.assertEqual(len(after.ignored_findings), 1)

    def test_shared_syntax_error_blocks_only_dependent_checks(self) -> None:
        self.entry.write_text("context: <publishing-context>\nx: [", encoding="utf-8")
        dependent = Mock()
        rules = (
            _Rule("TEST-A", dependent),
            self.text,
            _Rule("TEST-B", dependent),
        )
        result = _execute(self.root, rules)
        dependent.assert_not_called()
        self.assertEqual(_counts(result), {"TEST-A": None, RULE_ID: 1, "TEST-B": None})
        self.assertEqual(result.measurement.value.lint_outcome, "incomplete")
        [diagnostic] = result.diagnostics
        self.assertEqual(diagnostic.diagnostic_id, "INPUT-003")
        self.assertEqual(result.active_findings, tuple(check_orb001(self.root)))

    def test_text_only_input_failure_preserves_the_ci_result(self) -> None:
        (self.root / ".circleci/other.yml").write_bytes(b"\xff")
        seen = Mock(return_value=())
        result = _execute(self.root, (self.text, _Rule("TEST-CI", seen)))
        seen.assert_called_once()
        [route] = seen.call_args.args[1]
        self.assertEqual(route.document.path, ".circleci/config.yml")
        self.assertEqual(_counts(result), {RULE_ID: None, "TEST-CI": 0})
        [diagnostic] = result.diagnostics
        self.assertEqual(diagnostic.diagnostic_id, "INPUT-001")
        self.assertEqual(diagnostic.path, ".circleci/other.yml")
        self.assertEqual(result.measurement.value.lint_outcome, "incomplete")

    def test_invalid_checker_configuration_prevents_all_input_discovery(self) -> None:
        (self.root / ".orb-lint.yml").write_text("ignore: [", encoding="utf-8")
        with patch("orb_lint._execution.discover_ci") as discover:
            with patch("orb_lint._execution.check_orb001") as checker:
                result = _execute(self.root, (self.text, _Rule("TEST-A", Mock())))
        discover.assert_not_called()
        checker.assert_not_called()
        self.assertEqual(_counts(result), {RULE_ID: None, "TEST-A": None})
        self.assertEqual(result.evaluation.lint_outcome, "incomplete")
        self.assertEqual(result.results, ())
        [diagnostic] = result.diagnostics
        self.assertEqual(diagnostic.diagnostic_id, "INPUT-002")


if __name__ == "__main__":
    unittest.main()
