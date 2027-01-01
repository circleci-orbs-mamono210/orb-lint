from __future__ import annotations

from importlib import metadata
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest

import yaml

from orb_lint import __version__

ROOT = Path(__file__).resolve().parents[1]
INSTALL_SCRIPT = ROOT / "src" / "scripts" / "install.sh"
RUN_SCRIPT = ROOT / "src" / "scripts" / "run.sh"


class BootstrapContractTests(unittest.TestCase):
    def test_production_job_defaults_to_matching_release_tag(self) -> None:
        job = (ROOT / "src" / "jobs" / "lint.yml").read_text(encoding="utf-8")

        checker_ref = yaml.safe_load(job)["parameters"]["checker_ref"]["default"]
        self.assertEqual(checker_ref, f"v{__version__}")
        self.assertIn(
            "ORB_LINT_CHECKER_REF: << parameters.checker_ref >>",
            job,
        )
        self.assertIn("command: <<include(scripts/run.sh)>>", job)

    def test_package_metadata_matches_runtime_version(self) -> None:
        try:
            package_version = metadata.version("orb-lint")
        except metadata.PackageNotFoundError:
            self.skipTest("Package metadata is available after installing orb-lint")

        self.assertEqual(package_version, __version__)

    def test_production_example_uses_matching_orb_and_default_cli(self) -> None:
        example = ROOT / "src" / "examples" / "lint_repository.yml"
        usage = yaml.safe_load(example.read_text(encoding="utf-8"))["usage"]

        self.assertEqual(usage["orbs"]["orb-lint"], f"orbss/orb-lint@{__version__}")
        self.assertIn("orb-lint/lint", usage["workflows"]["lint-orb"]["jobs"])

    def test_setup_injects_the_pack_after_all_four_checks(self) -> None:
        setup = yaml.safe_load(
            (ROOT / ".circleci/config.yml").read_text(encoding="utf-8")
        )
        self.assertIs(setup["setup"], True)
        self.assertEqual(setup["orbs"]["orb-tools"], "circleci/orb-tools@12.5.0")
        self.assertEqual(setup["orbs"]["orb-lint"], "orbss/orb-lint@0.3.0")
        calls = setup["workflows"]["phase-1-2"]["jobs"]
        checks = [
            "python-tests",
            "orb-tools/lint",
            "orb-tools/review",
            "orb-tools/pack",
        ]
        expected = checks + ["orb-tools/continue", "orb-lint/lint"]
        self.assertEqual(len(calls), len(expected))
        jobs = {name: args for job in calls for name, args in job.items()}
        self.assertCountEqual(jobs, expected)
        self.assertEqual(
            jobs["orb-lint/lint"],
            {"name": "orb-lint", "filters": {"tags": {"ignore": "/.*/"}}},
        )
        for args in jobs.values():
            self.assertNotIn("context", args)
            self.assertNotIn("orb-lint", args.get("requires", []))
        self.assertEqual(jobs["orb-tools/review"]["exclude"], "RC006")
        pack, continuation = jobs["orb-tools/pack"], jobs["orb-tools/continue"]
        self.assertCountEqual(continuation["requires"], checks)
        self.assertEqual(
            pack["executor"], {"name": "orb-tools/default", "tag": "0.1.38646"}
        )
        self.assertEqual(pack["executor"], continuation["executor"])
        self.assertEqual(pack.get("source_dir", "src"), "src")
        self.assertIs(pack.get("persist_to_workspace", True), True)
        self.assertIs(continuation.get("attach_workspace", True), True)
        self.assertIs(continuation.get("inject_orb", True), True)
        self.assertEqual(continuation["orb_name"], "orb-lint")
        self.assertEqual(continuation["config_path"], ".circleci/test-deploy.yml")
        self.assertEqual(continuation["pipeline_number"], "<< pipeline.number >>")
        self.assertEqual(continuation["vcs_type"], "<< pipeline.project.type >>")
        for job in (pack, continuation):
            self.assertEqual(job.get("orb_file_name", "orb.yml"), "orb.yml")
        self.assertEqual(continuation.get("orb_dir", "dist"), "dist")
        reference, record, retain = continuation["post-steps"]
        archive = reference["attach_workspace"]["at"] + "/orb_source.tar.gz"
        self.assertEqual(
            record["run"]["command"], f"bash .circleci/record-candidate.sh {archive}"
        )
        self.assertEqual(
            record["run"]["environment"]["CANDIDATE_SHA"], "<< pipeline.git.revision >>"
        )
        self.assertEqual(retain["store_artifacts"]["path"], "candidate")
        self.assertTrue((ROOT / ".circleci/record-candidate.sh").is_file())

    def test_injected_jobs_use_the_expected_cli_refs(self) -> None:
        path = ROOT / ".circleci/test-deploy.yml"
        config = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(config["orbs"], {"orb-lint": {}})
        calls = config["workflows"]["test-deploy"]["jobs"]
        self.assertEqual(len(calls), 3)
        jobs = {}
        for call in calls:
            self.assertEqual(list(call), ["orb-lint/lint"])
            args = call["orb-lint/lint"]
            jobs[args["name"]] = args

        normal = jobs["bootstrap-current-cli"]
        violation = jobs["e2e-orb001-expected-failure"]
        invalid = jobs["e2e-invalid-checker-ref"]
        for job in (normal, violation):
            self.assertEqual(job["checker_ref"], "<< pipeline.git.revision >>")
            self.assertIn("direct_url.json", job["post-steps"][0]["run"]["command"])
        self.assertNotIn("pre-steps", normal)
        command = violation["pre-steps"][0]["run"]["command"]
        self.assertIn('ORB_LINT_TARGET_PATH="tests/fixtures/orb001/fail"', command)
        self.assertIn('ORB_LINT_EXPECTED_EXIT_CODE="1"', command)
        self.assertNotIn("ORB_LINT_EXPECT_INSTALL_FAILURE", command)
        self.assertEqual(invalid["checker_ref"], "0" * 40)
        self.assertIn(
            'ORB_LINT_EXPECT_INSTALL_FAILURE="1"',
            invalid["pre-steps"][0]["run"]["command"],
        )

    def test_install_script_uses_exact_requested_ref(self) -> None:
        result, captured = self._run_install(
            checker_ref="0123456789abcdef0123456789abcdef01234567",
            python_returncode=0,
        )

        self.assertEqual(result.returncode, 0)
        self.assertIn(
            "@0123456789abcdef0123456789abcdef01234567",
            captured,
        )

    def test_install_failure_does_not_fallback_to_release_tag(self) -> None:
        result, captured = self._run_install(
            checker_ref="does-not-exist",
            python_returncode=23,
        )

        self.assertEqual(result.returncode, 23)
        self.assertIn("@does-not-exist", captured)
        self.assertEqual(captured.splitlines().count("install"), 1)

    def test_expected_install_failure_is_asserted_as_success(self) -> None:
        result, captured = self._run_install(
            checker_ref="0000000000000000000000000000000000000000",
            python_returncode=23,
            expect_install_failure=True,
        )

        self.assertEqual(result.returncode, 0)
        self.assertIn(
            "@0000000000000000000000000000000000000000",
            captured,
        )
        self.assertIn(
            "observed expected CLI install failure",
            result.stdout,
        )

    def test_expected_install_failure_fails_if_install_succeeds(self) -> None:
        result, _ = self._run_install(
            checker_ref="unexpectedly-valid",
            python_returncode=0,
            expect_install_failure=True,
        )

        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "expected CLI install to fail, but it succeeded",
            result.stderr,
        )

    def test_missing_checker_ref_fails_before_install(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            capture = tmp_path / "capture.txt"
            fake_python = tmp_path / "python"
            fake_python.write_text(
                "#!/usr/bin/env bash\n"
                'printf "%s\\n" "$@" > "${ORB_LINT_TEST_CAPTURE}"\n'
                "exit 0\n",
                encoding="utf-8",
            )
            fake_python.chmod(0o755)

            env = os.environ.copy()
            env.pop("ORB_LINT_CHECKER_REF", None)
            env["ORB_LINT_TEST_CAPTURE"] = str(capture)
            env["PATH"] = f"{tmp_path}:{env['PATH']}"

            result = subprocess.run(
                ["bash", str(INSTALL_SCRIPT)],
                cwd=ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 2)
            self.assertFalse(capture.exists())

    def test_production_run_preserves_orb_lint_exit_code(self) -> None:
        result, captured = self._run_linter(
            orb_lint_returncode=2,
        )

        self.assertEqual(result.returncode, 2)
        self.assertEqual(captured.strip(), ".")

    def test_orb001_expected_failure_is_asserted_as_success(self) -> None:
        result, captured = self._run_linter(
            orb_lint_returncode=1,
            target_path="tests/fixtures/orb001/fail",
            expected_exit_code=1,
        )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            captured.strip(),
            "tests/fixtures/orb001/fail",
        )
        self.assertIn("observed expected exit 1", result.stdout)

    def test_expected_orb_failure_fails_if_linter_passes(self) -> None:
        result, _ = self._run_linter(
            orb_lint_returncode=0,
            target_path="tests/fixtures/orb001/fail",
            expected_exit_code=1,
        )

        self.assertEqual(result.returncode, 1)
        self.assertIn("expected exit 1, got 0", result.stderr)

    def test_cli_is_skipped_after_expected_install_failure(self) -> None:
        result, captured = self._run_linter(
            orb_lint_returncode=99,
            expect_install_failure=True,
        )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(captured, "")
        self.assertIn("skipping CLI execution", result.stdout)

    def _run_install(
        self,
        *,
        checker_ref: str,
        python_returncode: int,
        expect_install_failure: bool = False,
    ) -> tuple[subprocess.CompletedProcess[str], str]:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            capture = tmp_path / "capture.txt"
            fake_python = tmp_path / "python"
            fake_python.write_text(
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    printf "%s\\n" "$@" >> "${ORB_LINT_TEST_CAPTURE}"
                    exit "${ORB_LINT_TEST_PYTHON_RC}"
                    """
                ),
                encoding="utf-8",
            )
            fake_python.chmod(0o755)

            env = os.environ.copy()
            env["ORB_LINT_CHECKER_REF"] = checker_ref
            env["ORB_LINT_TEST_CAPTURE"] = str(capture)
            env["ORB_LINT_TEST_PYTHON_RC"] = str(python_returncode)
            env["PATH"] = f"{tmp_path}:{env['PATH']}"
            if expect_install_failure:
                env["ORB_LINT_EXPECT_INSTALL_FAILURE"] = "1"
            else:
                env.pop("ORB_LINT_EXPECT_INSTALL_FAILURE", None)

            result = subprocess.run(
                ["bash", str(INSTALL_SCRIPT)],
                cwd=ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            captured = (
                capture.read_text(encoding="utf-8")
                if capture.exists()
                else ""
            )
            return result, captured

    def _run_linter(
        self,
        *,
        orb_lint_returncode: int,
        target_path: str = ".",
        expected_exit_code: int | None = None,
        expect_install_failure: bool = False,
    ) -> tuple[subprocess.CompletedProcess[str], str]:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            capture = tmp_path / "capture.txt"
            fake_orb_lint = tmp_path / "orb-lint"
            fake_orb_lint.write_text(
                textwrap.dedent(
                    """\
                    #!/usr/bin/env bash
                    printf "%s\\n" "$@" > "${ORB_LINT_TEST_CAPTURE}"
                    exit "${ORB_LINT_TEST_CLI_RC}"
                    """
                ),
                encoding="utf-8",
            )
            fake_orb_lint.chmod(0o755)

            env = os.environ.copy()
            env["ORB_LINT_TEST_CAPTURE"] = str(capture)
            env["ORB_LINT_TEST_CLI_RC"] = str(orb_lint_returncode)
            env["PATH"] = f"{tmp_path}:{env['PATH']}"
            env["ORB_LINT_TARGET_PATH"] = target_path

            if expected_exit_code is None:
                env.pop("ORB_LINT_EXPECTED_EXIT_CODE", None)
            else:
                env["ORB_LINT_EXPECTED_EXIT_CODE"] = str(expected_exit_code)

            if expect_install_failure:
                env["ORB_LINT_EXPECT_INSTALL_FAILURE"] = "1"
            else:
                env.pop("ORB_LINT_EXPECT_INSTALL_FAILURE", None)

            result = subprocess.run(
                ["bash", str(RUN_SCRIPT)],
                cwd=ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            captured = (
                capture.read_text(encoding="utf-8")
                if capture.exists()
                else ""
            )
            return result, captured


if __name__ == "__main__":
    unittest.main()
