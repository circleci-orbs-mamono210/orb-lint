"""Warn about unpinned orbss/orb-lint Registry references (ADR-011)."""

from collections.abc import Iterable, Iterator
import re

from orb_lint._ci import ORB_LINT_PREFIX, Route
from orb_lint.failure import Severity
from orb_lint.rules import Finding

RULE_ID = "ORB-002"
SEVERITY: Severity = "warning"
_PIN = re.compile(r"[0-9]+[.][0-9]+[.][0-9]+")


def check_orb002(routes: Iterable[Route]) -> Iterator[Finding]:
    seen: set[tuple[str, int]] = set()
    for route in routes:
        path = route.document.path
        for key, ref in route.registry_entries():
            if not ref.value.startswith(ORB_LINT_PREFIX):
                continue
            if _PIN.fullmatch(ref.value[len(ORB_LINT_PREFIX):]):
                continue

            # Deduplicate after per-route injection. Two keys in a flow
            # mapping can share a line, so use the key's character offset.
            location = (path, key.start_mark.index)
            if location in seen:
                continue
            seen.add(location)
            yield Finding(
                rule_id=RULE_ID,
                path=path,
                line=key.start_mark.line + 1,
                message=f"pin orbss/orb-lint ({key.value!r}) to a literal x.y.z version",
                severity=SEVERITY,
            )
