"""Selection and per-invocation Orb Tools v12 replacement semantics (ADR-011)."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from orb_lint._ci import Route, discover_ci, read_yaml
from orb_lint._execution import _run_repository
from orb_lint.failure import RepositoryInputError


ENTRY = ".circleci/config.yml"
DEFAULT = ".circleci/test-deploy.yml"
OTHER = "ci/other.yml"
SETUP = """\
orbs:
  tools: circleci/orb-tools@12.5.0
workflows:
  verify:
    jobs:
"""
REFS = """\
orbs:
  other: orbss/orb-lint@1
  policy: orbss/orb-lint@2
"""


class ConfigDiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "checkout"
        self.root.mkdir()

    def write(self, name: str, text: str) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def setup_jobs(self, *calls: str, name: str = ENTRY) -> None:
        jobs = "".join(f"      - tools/continue: {c}\n" for c in calls)
        self.write(name, SETUP + jobs)

    def routes(self) -> tuple[Route, ...]:
        inputs = discover_ci(self.root)
        self.assertEqual(inputs.diagnostics, ())
        return inputs.routes

    def test_replacement_is_one_key_regardless_of_its_previous_value(self) -> None:
        self.setup_jobs("{orb_name: policy}")
        for suffix in ("  policy: orbss/orb-lint@2\n", "  policy: {}\n", ""):
            with self.subTest(suffix=suffix):
                self.write(DEFAULT, "orbs:\n  other: orbss/orb-lint@1\n" + suffix)
                entry, route = self.routes()
                self.assertIsNone(entry.injected_key)
                self.assertEqual(route.document.path, DEFAULT)
                self.assertEqual(route.injected_key, "policy")
                self.assertIs(route.continuation.setup, entry.document)
                self.assertEqual(
                    [
                        (k.value, v.value, k.start_mark.line + 1)
                        for k, v in route.registry_entries()
                    ],
                    [("other", "orbss/orb-lint@1", 2)],
                )

    def test_custom_path_and_shared_destination_keep_independent_bindings(self) -> None:
        self.setup_jobs(
            "{orb_name: policy, config_path: ci/other.yml, inject_orb: true}",
            "{orb_name: policy, config_path: ./ci/other.yml, inject_orb: false}",
            name=".circleci/config.yaml",
        )
        self.write(OTHER, REFS)
        self.write(DEFAULT, "unselected: [")
        with patch("orb_lint._ci.read_yaml", wraps=read_yaml) as read:
            _, enabled, disabled = self.routes()
        self.assertEqual(enabled.document.path, OTHER)
        self.assertIs(enabled.document, disabled.document)
        self.assertEqual([k.value for k, _ in enabled.registry_entries()], ["other"])
        self.assertEqual(
            [k.value for k, _ in disabled.registry_entries()], ["other", "policy"]
        )
        self.assertIsNone(disabled.injected_key)
        paths = [call.args[1] for call in read.call_args_list]
        self.assertEqual(paths.count(self.root / OTHER), 1)
        self.assertNotIn(self.root / DEFAULT, paths)

    def test_disabled_and_unresolved_keys_do_not_hide_registry_entries(self) -> None:
        self.write(DEFAULT, REFS)
        for args in (
            "inject_orb: false, orb_name: policy",
            "inject_orb: << pipeline.parameters.enabled >>, orb_name: policy",
            "orb_name: << pipeline.parameters.alias >>",
            "orb_name: policy, orb_name: other",
            "orb_name: policy, inject_orb: false, inject_orb: true",
            "orb_name: ''",
            "name: policy",
        ):
            with self.subTest(args=args):
                self.setup_jobs("{" + args + "}")
                _, route = self.routes()
                self.assertIsNone(route.injected_key)
                self.assertEqual(len(list(route.registry_entries())), 2)

    def test_only_workflow_calls_bound_to_orb_tools_v12_select_targets(self) -> None:
        self.write(DEFAULT, "unselected: [")
        for ref in (
            "other/orb-tools@12",
            "circleci/orb-tools@120",
            "circleci/orb-tools@<< pipeline.parameters.version >>",
        ):
            with self.subTest(ref=ref):
                self.write(
                    ENTRY,
                    SETUP.replace("circleci/orb-tools@12.5.0", ref)
                    + "      - tools/continue: {orb_name: policy}\n",
                )
                self.assertEqual(len(self.routes()), 1)
        self.write(
            ENTRY,
            SETUP + "      - tools/pack: {name: tools/continue}\n"
            "jobs:\n  other:\n    steps:\n      - tools/continue: {orb_name: x}\n",
        )
        self.assertEqual(len(self.routes()), 1)

    def test_inherited_path_and_flag_respect_local_override(self) -> None:
        self.write(DEFAULT, "unselected: [")
        self.write(OTHER, REFS)
        self.write(
            ENTRY,
            "defaults: &d {config_path: ci/other.yml, inject_orb: false}\n"
            + SETUP.replace("@12.5.0", "@12")
            + "      - tools/continue: {<<: *d, orb_name: policy}\n"
            "      - tools/continue: {<<: *d, orb_name: policy, inject_orb: true}\n",
        )
        _, disabled, enabled = self.routes()
        self.assertEqual(disabled.document.path, OTHER)
        self.assertIsNone(disabled.injected_key)
        self.assertEqual(enabled.injected_key, "policy")

    def test_external_and_unknown_paths_do_not_block_a_local_route(self) -> None:
        outside = self.root.parent / "outside.yml"
        outside.write_text("x: <publishing-context>\ninvalid: [", encoding="utf-8")
        self.write(DEFAULT, REFS)
        (self.root / ".circleci/link.yml").symlink_to(outside)
        self.setup_jobs(
            "{orb_name: x, config_path: ../outside.yml}",
            f"{{orb_name: x, config_path: {outside}}}",
            "{orb_name: x, config_path: .circleci/link.yml}",
            "{orb_name: x, config_path: << pipeline.parameters.path >>}",
            "{orb_name: x, config_path: unknown.yml}",
            "{orb_name: x, config_path: " + "a" * 256 + "}",
            "{orb_name: x, config_path: a, config_path: b}",
            "{orb_name: policy}",
        )
        _, route = self.routes()
        self.assertEqual(route.injected_key, "policy")
        result = _run_repository(self.root)
        self.assertEqual(result.diagnostics, ())
        # Only the local, non-injected "other" alias is unpinned.
        [finding] = result.evaluation.findings
        self.assertEqual(
            (finding.rule_id, finding.path, finding.line), ("ORB-002", DEFAULT, 2)
        )

    def test_only_selected_yaml_is_parsed_and_one_bad_input_is_reported_once(self) -> None:
        self.setup_jobs(
            "{orb_name: policy}",
            "{orb_name: alt, config_path: .circleci/../.circleci/test-deploy.yml}",
            "{orb_name: local, config_path: ci/other.yml}",
        )
        pack_files = ("src/@orb.yml", "src/jobs/lint.yml")
        for name in (DEFAULT, ".circleci/unselected.yml", *pack_files):
            self.write(name, "broken: [")
        self.write(OTHER, REFS)
        inputs = discover_ci(self.root)
        [diagnostic] = inputs.diagnostics
        self.assertEqual(
            (diagnostic.path, diagnostic.diagnostic_id), (DEFAULT, "INPUT-003")
        )
        self.assertEqual([r.document.path for r in inputs.routes], [ENTRY, OTHER])
        for name in pack_files:
            with self.subTest(name=name):
                # Only a rule that has matched the producer selects these files.
                with self.assertRaises(RepositoryInputError) as caught:
                    read_yaml(self.root, self.root / name)
                self.assertEqual(caught.exception.diagnostic.diagnostic_id, "INPUT-003")
                self.assertEqual(caught.exception.diagnostic.path, name)

    def test_unresolved_path_never_falls_back_to_default(self) -> None:
        self.write(DEFAULT, "invalid: [")
        self.setup_jobs(
            "{orb_name: x, config_path: << pipeline.parameters.path >>}",
            "{orb_name: x, config_path: ''}",
            "{orb_name: x, config_path: first, config_path: second}",
        )
        self.assertEqual(len(self.routes()), 1)
        self.write(
            ENTRY,
            SETUP.replace("tools:", "'<< pipeline.parameters.name >>':")
            + "      - '<< pipeline.parameters.name >>/continue': {orb_name: x}\n",
        )
        self.assertEqual(len(self.routes()), 1)

    def test_checker_file_is_never_treated_as_a_ci_document(self) -> None:
        self.write(".orb-lint.yml", "ignore: [")
        self.setup_jobs("{orb_name: x, config_path: .orb-lint.yml}")
        self.assertEqual(len(self.routes()), 1)
        [diagnostic] = _run_repository(self.root).diagnostics
        self.assertEqual(diagnostic.diagnostic_id, "INPUT-002")

    def test_disabled_empty_placeholder_is_not_a_registry_binding(self) -> None:
        self.setup_jobs("{orb_name: policy, inject_orb: false}")
        self.write(DEFAULT, "orbs: {policy: {}, other: example/orb@2}\n")
        _, route = self.routes()
        self.assertIsNone(route.injected_key)
        self.assertEqual([k.value for k, _ in route.registry_entries()], ["other"])

    def test_valid_but_unidentifiable_input_has_no_diagnostic(self) -> None:
        for text in ("", "- irrelevant\n", "workflows: {}\n", "x: !unknown value\n"):
            with self.subTest(text=text):
                self.write(ENTRY, text)
                self.assertEqual(_run_repository(self.root).diagnostics, ())
