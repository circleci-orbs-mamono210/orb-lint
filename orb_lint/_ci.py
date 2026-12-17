"""Checkout-local CI inputs shared by the two self-checks (ADR-011)."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re
from typing import Iterator

import yaml
from yaml.events import AliasEvent
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

from orb_lint._configuration import CONFIGURATION_FILENAME
from orb_lint._inputs import inside_checkout, read_text, regular_file
from orb_lint.failure import Diagnostic, INPUT_YAML_SYNTAX, RepositoryInputError


_ENTRY_PATHS = (".circleci/config.yml", ".circleci/config.yaml")
_DEFAULT_CONTINUATION = ".circleci/test-deploy.yml"
_ORB_TOOLS_V12 = re.compile(r"circleci/orb-tools@12(?:\.[0-9]+){0,2}")
ORB_LINT_PREFIX = "orbss/orb-lint@"


class _SourceLoader(yaml.SafeLoader):
    """Preserve the use site of scalar aliases used as mapping keys."""

    def compose_node(self, parent, index) -> Node:
        is_key = isinstance(parent, MappingNode) and index is None
        event = self.peek_event() if is_key else None
        node = super().compose_node(parent, index)
        if isinstance(event, AliasEvent) and isinstance(node, ScalarNode):
            # PyYAML normally reuses the anchor node, including its position.
            # Keep shared mappings intact so merges retain their original keys.
            return ScalarNode(
                node.tag, node.value, event.start_mark, event.end_mark, node.style
            )
        return node


@dataclass(frozen=True)
class Document:
    path: str
    root: MappingNode


@dataclass(frozen=True)
class Continuation:
    # Retain the actual invocation for tracing its upstream pack separately.
    setup: Document
    workflow: MappingNode
    arguments: MappingNode


@dataclass(frozen=True)
class Route:
    document: Document
    injected_key: str | None = None
    continuation: Continuation | None = None

    def registry_entries(self) -> Iterator[tuple[ScalarNode, ScalarNode]]:
        """Yield original keys and refs, except the key replaced on this route."""
        orbs = fields(self.document.root).get("orbs")
        for key, ref in entries(orbs).values():
            if key.value != self.injected_key and isinstance(ref, ScalarNode):
                yield key, ref


@dataclass(frozen=True)
class CIInputs:
    routes: tuple[Route, ...]
    diagnostics: tuple[Diagnostic, ...]


def _local_path(repository: Path, path: Path) -> Path | None:
    # Normalize relative spellings for the cache and the exact ignore path.
    # Never collapse ".." across a symlink into a different file.
    clean = Path(os.path.normpath(path))
    if not clean.is_relative_to(repository) or not inside_checkout(repository, path):
        return None
    if path != clean:
        if not inside_checkout(repository, clean) or path.resolve() != clean.resolve():
            return None
    return clean


def read_yaml(repository: Path, path: Path) -> Document | None:
    """Read a selected CI or pack file, keeping marks without constructing tags."""
    local = _local_path(repository, path)
    if local is None or not regular_file(repository, local):
        return None
    config = repository / CONFIGURATION_FILENAME
    if local == config or local.resolve() == config:
        return None

    relative = local.relative_to(repository).as_posix()
    text = read_text(repository, local)
    try:
        documents = list(yaml.compose_all(text, Loader=_SourceLoader))
    except yaml.YAMLError as error:
        raise RepositoryInputError(
            Diagnostic(INPUT_YAML_SYNTAX, relative, "invalid YAML syntax")
        ) from error

    # A valid stream with no unique config mapping supplies no static binding.
    if len(documents) != 1 or not isinstance(documents[0], MappingNode):
        return None
    return Document(relative, documents[0])


def entries(
    node: Node | None, seen: set[Node] | None = None
) -> dict[str, tuple[ScalarNode, Node | None]]:
    """Resolve YAML merges without losing key lines or defaulting duplicate keys."""
    if seen is None:
        seen = set()
    if not isinstance(node, MappingNode) or node in seen:
        return {}
    seen.add(node)

    pairs = {}
    merges = []
    for key, value in node.value:
        if key.tag == "tag:yaml.org,2002:merge":
            merges.extend(value.value if isinstance(value, SequenceNode) else [value])
        elif isinstance(key, ScalarNode):
            pairs[key.value] = (key, None if key.value in pairs else value)

    # Explicit fields win. Earlier merge sources precede later ones.
    for source in merges:
        for name, pair in entries(source, seen).items():
            pairs.setdefault(name, pair)
    return pairs


def fields(node: Node | None) -> dict[str, Node | None]:
    return {name: value for name, (_, value) in entries(node).items()}


def literal(node: Node | None) -> str | None:
    if not isinstance(node, ScalarNode) or node.tag != "tag:yaml.org,2002:str":
        return None
    value = node.value
    if not value.strip() or any(token in value for token in ("<<", "$", "\0")):
        return None
    return value


def tool_jobs(setup: Document, job: str) -> set[str]:
    return {
        f"{alias.value}/{job}"
        for alias, ref in entries(fields(setup.root).get("orbs")).values()
        if literal(alias) and _ORB_TOOLS_V12.fullmatch(literal(ref) or "")
    }


def enabled(options: dict[str, Node | None], name: str) -> bool | None:
    """Read a default-on Orb Tools flag, preserving an unknown value."""
    if name not in options:
        return True
    flag = options.get(name)
    if isinstance(flag, ScalarNode) and flag.tag == "tag:yaml.org,2002:bool":
        return {"true": True, "false": False}.get(flag.value.lower())
    return None


def workflows(document: Document) -> Iterator[MappingNode]:
    section = fields(document.root).get("workflows")
    for workflow in fields(section).values():
        if isinstance(workflow, MappingNode):
            yield workflow


def workflow_jobs(workflow: MappingNode) -> Iterator[tuple[str, MappingNode | None]]:
    """Yield invocation keys and arguments, including jobs with no arguments."""
    jobs = fields(workflow).get("jobs")
    if not isinstance(jobs, SequenceNode):
        return
    for job in jobs.value:
        if isinstance(job, ScalarNode):
            yield job.value, None
            continue
        call = fields(job)
        if len(call) != 1:
            continue
        name, args = next(iter(call.items()))
        if isinstance(args, MappingNode):
            yield name, args
        elif isinstance(args, ScalarNode) and args.tag == "tag:yaml.org,2002:null":
            yield name, None


def _continuations(setup: Document) -> Iterator[tuple[str, str | None, Continuation]]:
    calls = tool_jobs(setup, "continue")
    for workflow in workflows(setup):
        for name, args in workflow_jobs(workflow):
            if name not in calls or not isinstance(args, MappingNode):
                continue
            options = fields(args)
            path = _DEFAULT_CONTINUATION
            if "config_path" in options:
                path = literal(options["config_path"])
                if path is None:
                    continue

            key = None
            if enabled(options, "inject_orb"):
                key = literal(options.get("orb_name"))
            yield path, key, Continuation(setup, workflow, args)


def discover_ci(repository: Path) -> CIInputs:
    """Parse each selected path once. Keep distinct routes to the same file."""
    documents: dict[Path, Document | None] = {}
    diagnostics: list[Diagnostic] = []
    routes: list[Route] = []

    def select(name: str) -> Document | None:
        path = _local_path(repository, repository / name)
        if path is None:
            return None
        if path not in documents:
            try:
                documents[path] = read_yaml(repository, path)
            except RepositoryInputError as error:
                diagnostics.append(error.diagnostic)
                documents[path] = None
        return documents[path]

    for name in _ENTRY_PATHS:
        setup = select(name)
        if setup is None:
            continue
        routes.append(Route(setup))
        for path, key, source in _continuations(setup):
            target = select(path)
            if target is not None:
                routes.append(Route(target, key, source))

    return CIInputs(tuple(routes), tuple(diagnostics))
