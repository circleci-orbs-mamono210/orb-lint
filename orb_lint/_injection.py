"""Trace the Orb Tools v12 workspace handoff within one workflow (ADR-011)."""

from pathlib import Path, PurePosixPath

from yaml.nodes import MappingNode, Node, SequenceNode

from orb_lint._ci import (
    Continuation,
    enabled,
    fields,
    literal,
    read_yaml,
    tool_jobs,
    workflow_jobs,
)


_SOURCE_URL = "https://github.com/circleci-orbs-mamono210/orb-lint"
_Options = dict[str, Node | None]


def _option(options: _Options, name: str, default: str) -> str | None:
    return literal(options[name]) if name in options else default


def _member(options: _Options) -> PurePosixPath | None:
    # Both jobs trim a leading slash. The archive is relative to orb_dir,
    # so producer and consumer directories need not be the same.
    value = _option(options, "orb_file_name", "orb.yml")
    if value is None or _option(options, "orb_dir", "dist") is None:
        return None
    member = PurePosixPath(value.lstrip("/"))
    if not member.parts or ".." in member.parts:
        return None
    return member


def _requires(options: _Options) -> list[str]:
    requires = options.get("requires")
    if not isinstance(requires, SequenceNode):
        return []
    names = []
    for entry in requires.value:
        # Only a dependency that requires success establishes delivery.
        if isinstance(entry, MappingNode) and len(entry.value) == 1:
            entry, status = entry.value[0]
            statuses = status.value if isinstance(status, SequenceNode) else [status]
            if {literal(item) for item in statuses} != {"success"}:
                continue
        name = literal(entry)
        if name:
            names.append(name)
    return names


def pack_source(continuation: Continuation) -> str | None:
    """Return the source directory of a unique upstream archive producer."""
    consumer = fields(continuation.arguments)
    member = _member(consumer)
    if member is None or not enabled(consumer, "attach_workspace"):
        return None

    # 'name' controls dependency edges, never the identity of the job.
    jobs: dict[str, tuple[str, _Options] | None] = {}
    for key, args in workflow_jobs(continuation.workflow):
        options = fields(args)
        name = _option(options, "name", key)
        if name is not None:
            jobs[name] = None if name in jobs else (key, options)

    pack_jobs = tool_jobs(continuation.setup, "pack")
    pending = _requires(consumer)
    visited: set[str] = set()
    producer = None
    while pending:
        name = pending.pop()
        if name in visited or name not in jobs:
            continue
        visited.add(name)
        job = jobs[name]
        if job is None:
            return None  # A dependency name resolves to multiple invocations.
        key, options = job
        pending.extend(_requires(options))
        if key not in pack_jobs:
            continue
        persist = enabled(options, "persist_to_workspace")
        candidate = _member(options)
        if persist is False or (candidate is not None and candidate != member):
            continue
        # A dynamic pack could supply this same file. Resolve ambiguity
        # before opening any source files, even when one pack is known.
        if persist is None or candidate is None or producer is not None:
            return None
        producer = options

    return None if producer is None else _option(producer, "source_dir", "src")


def is_orb_lint(repository: Path, source_dir: str) -> bool:
    """Check both identifying declarations, using checkout-bounded reads."""
    source = repository / source_dir
    metadata = read_yaml(repository, source / "@orb.yml")
    if metadata is None:
        return False
    display = fields(metadata.root).get("display")
    if literal(fields(display).get("source_url")) != _SOURCE_URL:
        return False

    job = read_yaml(repository, source / "jobs/lint.yml")
    if job is None:
        return False
    parameters = fields(job.root).get("parameters")
    return isinstance(fields(parameters).get("checker_ref"), MappingNode)
