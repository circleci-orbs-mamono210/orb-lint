"""Policy rules implemented by orb-lint."""

from dataclasses import dataclass

from orb_lint.failure import Severity


@dataclass(frozen=True)
class Finding:
    rule_id: str
    path: str
    line: int
    message: str
    # Defaulted so existing positional construction stays valid.
    severity: Severity = "error"
