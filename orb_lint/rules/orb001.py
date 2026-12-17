from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from orb_lint._inputs import inside_checkout, read_text, regular_file
from orb_lint.failure import Severity

RULE_ID = "ORB-001"
MESSAGE = "publishing context placeholder must be replaced before production use"
# ORB-001 keeps error severity so that its Phase 1 exit-1 behavior is unchanged.
SEVERITY: Severity = "error"

# Phase 1-1 deliberately limits ORB-001 to the concrete publishing-context
# placeholder observed in existing Orb repositories. It is not a generic
# placeholder detector.
_PUBLISHING_CONTEXT = re.compile(r"<publishing-context>")

_CANDIDATE_ROOT_FILES = (
    Path(".circleci/config.yml"),
    Path(".circleci/config.yaml"),
    Path(".circleci/test-deploy.yml"),
    Path(".circleci/test-deploy.yaml"),
    Path("src/@orb.yml"),
)


@dataclass(frozen=True)
class Finding:
    rule_id: str
    path: str
    line: int
    message: str
    # Defaulted so existing positional construction stays valid.
    severity: Severity = "error"


def _candidate_files(repository: Path) -> list[Path]:
    files = {repository / relative for relative in _CANDIDATE_ROOT_FILES}
    circleci_dir = repository / ".circleci"
    if inside_checkout(repository, circleci_dir) and circleci_dir.is_dir():
        for suffix in ("*.yml", "*.yaml"):
            files.update(circleci_dir.rglob(suffix))

    return [
        path for path in sorted(files)
        if inside_checkout(repository, path) and regular_file(repository, path)
    ]


def check_orb001(repository: Path) -> list[Finding]:
    findings: list[Finding] = []

    for path in _candidate_files(repository):
        relative = path.relative_to(repository).as_posix()
        text = read_text(repository, path)

        for number, line in enumerate(text.splitlines(), start=1):
            if _PUBLISHING_CONTEXT.search(line):
                findings.append(
                    Finding(
                        rule_id=RULE_ID,
                        path=relative,
                        line=number,
                        message=MESSAGE,
                        severity=SEVERITY,
                    )
                )

    return findings
