"""Private execution boundary shared by the CLI and measurement verification."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from orb_lint._ci import Route, discover_ci
from orb_lint._measurement import (
    _Evaluation,
    _MeasurementResult,
    _RuleEvaluation,
    _measure,
)
from orb_lint._configuration import (
    Configuration,
    IgnoreRule,
    _today,
    load_configuration,
)
from orb_lint.failure import Diagnostic, RepositoryInputError, Severity
from orb_lint.rules import Finding
from orb_lint.rules.orb001 import RULE_ID as ORB001_ID, check_orb001
from orb_lint.rules.orb002 import RULE_ID as ORB002_ID, check_orb002
from orb_lint.rules.orb004 import RULE_ID as ORB004_ID, check_orb004


@dataclass(frozen=True)
class _EvaluatedFinding:
    """A finding paired with the ignore entry that suppressed it, if any."""

    finding: Finding
    ignore: IgnoreRule | None = None

    @property
    def ignored(self) -> bool:
        return self.ignore is not None


@dataclass(frozen=True)
class _ExecutionResult:
    evaluation: _Evaluation
    measurement: _MeasurementResult
    # INPUT-xxx problems with the repository's own input or configuration.
    # Kept separate from findings so that policy violations stay distinguishable
    # from unusable input at the identity level.
    diagnostics: tuple[Diagnostic, ...] = ()
    # Every finding, ignored or not. Ignoring suppresses enforcement; it never
    # erases the record that the finding occurred.
    results: tuple[_EvaluatedFinding, ...] = ()
    configuration: Configuration = Configuration()

    @property
    def active_findings(self) -> tuple[Finding, ...]:
        return tuple(
            result.finding for result in self.results if not result.ignored
        )

    @property
    def ignored_findings(self) -> tuple[_EvaluatedFinding, ...]:
        return tuple(result for result in self.results if result.ignored)

    @property
    def severities(self) -> tuple[Severity, ...]:
        # Only findings that survive ignore evaluation reach enforcement.
        return tuple(finding.severity for finding in self.active_findings)


def _apply_ignores(
    findings: tuple[Finding, ...],
    configuration: Configuration,
    today: date,
) -> tuple[_EvaluatedFinding, ...]:
    return tuple(
        _EvaluatedFinding(
            finding,
            configuration.matching_ignore(
                rule_id=finding.rule_id, path=finding.path, today=today
            ),
        )
        for finding in findings
    )


@dataclass(frozen=True)
class _Rule:
    rule_id: str
    check: Callable[[Path, tuple[Route, ...]], Iterable[Finding]]
    needs_ci: bool = True


def _execute(target: Path, rules: tuple[_Rule, ...]) -> _ExecutionResult:
    # A bad ignore configuration prevents *every* rule from starting.
    try:
        configuration = load_configuration(target)
    except RepositoryInputError as error:
        skipped = tuple(_RuleEvaluation(rule.rule_id, None) for rule in rules)
        evaluation = _Evaluation(target, skipped)
        return _ExecutionResult(
            evaluation, _measure(evaluation), (error.diagnostic,)
        )

    ci = discover_ci(target)
    diagnostics = list(ci.diagnostics)
    evaluated = []
    for rule in rules:
        findings = None
        if not (rule.needs_ci and ci.diagnostics):
            try:
                findings = tuple(rule.check(target, ci.routes))
            except RepositoryInputError as error:
                # A failed rule has no count. Keep evaluating independent rules.
                diagnostics.append(error.diagnostic)
        evaluated.append(_RuleEvaluation(rule.rule_id, findings))

    evaluation = _Evaluation(
        target, tuple(evaluated), inputs_complete=not ci.diagnostics
    )
    # A shared unreadable file can also have been selected by the text check.
    # Preserve the first occurrence and the original diagnostic order.
    return _ExecutionResult(
        evaluation,
        _measure(evaluation),
        tuple(dict.fromkeys(diagnostics)),
        _apply_ignores(evaluation.findings, configuration, _today()),
        configuration,
    )


def _run_repository(repository: Path) -> _ExecutionResult:
    # ORB-001 reads text independently of the selected YAML documents.
    rules = (
        _Rule(ORB001_ID, lambda root, _: check_orb001(root), needs_ci=False),
        _Rule(ORB002_ID, lambda _, routes: check_orb002(routes)),
        _Rule(ORB004_ID, check_orb004),
    )
    return _execute(repository.resolve(), rules)
