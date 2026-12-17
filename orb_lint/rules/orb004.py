"""Warn on explicit CLI overrides in identified orb-lint calls (ADR-011)."""

from collections.abc import Iterable, Iterator
from pathlib import Path

from orb_lint._ci import (
    ORB_LINT_PREFIX,
    Route,
    entries,
    literal,
    workflow_jobs,
    workflows,
)
from orb_lint._injection import is_orb_lint, pack_source
from orb_lint.failure import Severity
from orb_lint.rules import Finding


RULE_ID = "ORB-004"
SEVERITY: Severity = "warning"
MESSAGE = "omit checker_ref to use the CLI version supplied by the orb-lint Orb"


def check_orb004(repository: Path, routes: Iterable[Route]) -> Iterator[Finding]:
    sources: dict[str, bool] = {}
    seen: set[tuple[str, int]] = set()
    for route in routes:
        calls = {
            f"{key.value}/lint"
            for key, ref in route.registry_entries()
            if literal(key) and ref.value.startswith(ORB_LINT_PREFIX)
        }
        if route.injected_key and route.continuation:
            source = pack_source(route.continuation)
            if source is not None:
                if source not in sources:
                    sources[source] = is_orb_lint(repository, source)
                if sources[source]:
                    calls.add(f"{route.injected_key}/lint")

        if not calls:
            continue
        path = route.document.path
        jobs = (job for flow in workflows(route.document) for job in workflow_jobs(flow))
        for index, (name, args) in enumerate(jobs):
            if name not in calls or args is None:
                continue
            entry = entries(args).get("checker_ref")
            if entry is None or entry[1] is None:
                continue
            # Two calls can inherit the same argument key. Deduplicate only
            # the same invocation reached through another continuation.
            location = (path, index)
            if location in seen:
                continue
            seen.add(location)
            yield Finding(
                rule_id=RULE_ID,
                path=path,
                line=entry[0].start_mark.line + 1,
                message=MESSAGE,
                severity=SEVERITY,
            )
