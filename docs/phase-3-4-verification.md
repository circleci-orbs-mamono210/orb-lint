## Phase 3-4 Verification / Release Gate

This document records the CLI integration tests and acceptance results for the
`orb-lint v0.2.0` release candidate.

Origin: Phase 3-4 / Redmine #5379, under Phase 3 / #5380.
Repository location: `docs/phase-3-4-verification.md`.

### What this Phase verifies

Phases 3-1 (#5376), 3-2 (#5377), 3-2-1 (#5384), and 3-3 (#5378) each verified
one contract on its own. Phase 3-4 verifies them in combination, through the
real CLI, along the whole path:

```text
repository input
    -> configuration
    -> rule evaluation
    -> ignore / expiry evaluation
    -> findings / diagnostics
    -> text or JSON output
    -> exit code
```

The suite is `tests/test_integration.py`. It runs under the existing
verification route, so no new CI job is introduced:

```text
python -m unittest discover -s tests -v
```

### Cross-format consistency

Every scenario is executed twice, once per output format, and the two runs are
compared before any scenario-specific assertion:

- the exit codes must be equal;
- the findings must be equal, including which of them are ignored.

The human-readable output is parsed back for that comparison. A divergence
between the CI log and the machine-readable output therefore fails the test.

### Scenario matrix

| scenario | exit | verified |
|---|---|---|
| clean repository | `0` | `orb-lint: OK`, empty `findings` and `diagnostics`, empty stderr |
| warning-severity finding only | `0` | finding reported in both formats, `severity: warning` |
| active error finding | `1` | no `OK` line, `ignored: false`, null ignore metadata |
| rule-level ignore | `0` | `OK (1 ignored finding)`, `ignored: true` with reason, measurement count unchanged |
| ignore applied vs. not | `1` -> `0` | identical finding apart from ignore state |
| path-scoped ignore | `1` | development file ignored, production file still enforced |
| ignore on its expiry date | `0` | inclusive of the named day |
| ignore after expiry | `1` | finding and severity restored, no grace period |
| invalid `.orb-lint.yml` | `1` | `INPUT-002` on stderr and in `diagnostics`, no rule finding invented |
| undecodable lint input | `1` | `INPUT-001`, rule left **not evaluated** rather than zero findings |
| controlled operational failure | `2` | empty stdout in both formats, no `ORB-` or `INPUT-` identity in stderr |
| repeated execution | — | byte-identical stdout in both formats |
| ORB-001 fixtures | `0` / `1` | Phase 1 detection behavior unchanged |
| measurement failure | `1` | verdict unaffected in both formats |
| two targets | — | counts not merged, targets distinct |

Notes on two scenarios:

- **Warning-severity finding.** `ORB-001` keeps `error` severity; promoting or
  demoting rules is Phase 5 work and no rule was added or changed here. The
  warning-severity finding is injected at the rule boundary, so everything
  after evaluation — ignore matching, both formats, the exit code — is
  exercised for real.
- **Operational failure.** Raised from the rule boundary, which is the same
  path an unclassified defect would take.

### Fleet acceptance

On 2026-12-06 the project owner selected the 11 repositories below for #5379.
The checker was built from `f26f527284b0a7bbf4735e26bff9b7229463fbd7`
(package and runtime version `0.2.0`, Python 3.12.16, PyYAML 6.0.3).
Each target was checked at the recorded commit. The self-check used the candidate itself.

| Repository | Tested commit | Exit | Active findings |
|---|---|---:|---|
| ansible-lint | `80259f24c43af7ad48ccd455068c875913d5e52f` | 0 | None |
| bandit | `ddd15883ab54d05b2b353fc9fc485305a1b21fae` | 0 | None |
| black | `8b7c51bf017dffb083bf5cb56f64e81fffa5e3d7` | 0 | None |
| flake8 | `92ba6fc6373f8c93c4807dee81d58a055540257c` | 0 | None |
| isort | `d4c25bc35341bfdbfbe2e776ecec22f9ed776902` | 0 | None |
| molecule-ec2 | `58281f93ed291737a9eff359debf47dd159a22db` | 1 | ORB-001 at `.circleci/test-deploy.yml:147` |
| orb-lint | `f26f527284b0a7bbf4735e26bff9b7229463fbd7` | 0 | None |
| pyright | `8125e14fbb4117091ec8ddd30892ceb30bda7060` | 0 | None |
| ruff | `7e463b2dbb15d79220135b4c97eb354c8bd457a2` | 0 | None |
| trailing-whitespace | `61d100b335a7aa339c0c134585953af8a1ea1b95` | 0 | None |
| yamllint | `3e146c72e234e8d38605b7dee9f6e88b9588928e` | 1 | ORB-001 at `.circleci/orb-lint-phase-1-4-fail.yml:1` |

All 11 runs met the acceptance criteria. Nine repositories returned exit `0`.
The two exit-`1` results were active `ORB-001` findings for the publishing-context
placeholder. No repository produced exit `2` or an `INPUT-xxx` diagnostic.

For each checkout, two invocations of `orb-lint <checkout> --format json` returned
byte-identical output. A third invocation with `--format text` returned the same
exit code and findings. The saved JSON uses schema version `1` and tool version
`0.2.0`. The following SHA-256 digests cover all three distinct JSON results.

| Target | JSON SHA-256 |
|---|---|
| All nine exit-`0` targets | `07ec591be49baacf7bce1c05df806a871d959df8bc8a66aba8eb1de793623933` |
| molecule-ec2 | `0991e8df1f518496e15c0bb71e51f1dfdbe62578bf0914c6f536f5970563f895` |
| yamllint | `f6383f866d226030f637de673519a9286d69827b6d75a4d6a1593f6c50f13ca1` |

The evidence archive for #5379 contains both JSON runs, text output, standard
error, exit codes and a summary with the commit and tree hashes for each target.

### Phase 4 readiness

The local regression suite passed all 162 tests. CircleCI reported success for
all nine checks on the same candidate, including [`python-tests`](https://app.circleci.com/workflow/ffcde56b-1c9c-462d-8ced-0cdbbd3c6a8c/job/e6ccf332-141c-4b16-b304-e163f8b088b6).
The CLI contracts and the 11 target runs support report-only deployment in Phase 4.
Record the corresponding `main` revision when closing #5379.
