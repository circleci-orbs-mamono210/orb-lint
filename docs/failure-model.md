## Failure Model / Exit Code Contract

This document defines the public failure semantics of the `orb-lint` CLI: which
exit code a run produces, and which identity namespace classifies a failure that
is not a rule finding.

Origin: Phase 3-1 / Redmine #5376, under Phase 3 / #5380.
The [ADR-003 amendment](adr/0003-severity-exit-and-diagnostic-contract.md#exit-codes)
of 2026-12-17 specifies the v0.3.0 contract before implementation.
The v0.2.0 CLI has the first three exit-1 conditions and two diagnostics.
Related work: configuration and ignore semantics are Phase 3-2 / #5377;
serialization is Phase 3-3 / #5378 (`docs/adr/0014-json-schema-v1.md`);
integration verification is Phase 3-4 / #5379
(`docs/phase-3-4-verification.md`).
Repository location: `docs/failure-model.md`.

### Exit codes

| exit | meaning |
|---|---|
| `0` | completed with no active errors and no input diagnostics, including warnings alone |
| `1` | the repository under inspection is at fault |
| `2` | orb-lint itself or its environment could not complete the run |

Exit `1` covers four repository-side conditions. Any one is sufficient.

1. An active error-severity rule finding.
2. An existing targeted lint input cannot be read or decoded (`INPUT-001`).
3. The checker configuration `.orb-lint.yml` cannot be read, decoded,
   parsed or validated (`INPUT-002`).
4. A targeted YAML file was read and decoded but has a syntax error
   (`INPUT-003`, added for v0.3.0).

Exit `2` takes precedence on operational failure. This includes unclassified
exceptions reaching the CLI and failures to serialize the result.

### Identity namespaces

Two namespaces are kept disjoint:

- `ORB-xxx` identifies a policy evaluation result produced by a rule.
- `INPUT-xxx` identifies a repository input or configuration problem.

A `Diagnostic` rejects any identity outside the `INPUT-` namespace at
construction, so the separation is enforced by the type rather than by
convention. Message text is never the identity.

### Input diagnostics

| identity | condition |
|---|---|
| `INPUT-001` | a targeted lint input cannot be read or decoded |
| `INPUT-002` | `.orb-lint.yml` cannot be read, decoded, parsed or validated |
| `INPUT-003` | YAML syntax error after successful read and decoding of a target specified below |

[ADR-011](adr/0011-self-checks-and-input-diagnostics.md#input-failures)
limits `INPUT-003` to the CI configurations selected by the self-checks,
including continuation targets, and to `@orb.yml` and `jobs/lint.yml`
under a matched pack's `source_dir`. A syntax error in `.orb-lint.yml`
always uses `INPUT-002`. Syntax errors outside the selected files do not
produce `INPUT-003`. Other rules retain their own read checks. An
unresolved route alone produces no diagnostic. No input diagnostic can
be ignored.

An operational failure is converted into neither namespace. It is not evidence
about the repository, so it produces no finding and no diagnostic.

### Severity

`ORB-001` remains an error. `ORB-002` and `ORB-004` are independent
warnings in the v0.3.0 contract. An active warning is visible and alone
leaves exit `0`. Only active findings affect enforcement. An input
diagnostic forces exit `1` even if all findings are ignored.

### Output streams

Exit codes are identical in both formats. With `--format json`, exits
`0` and `1` write exactly one deterministic [schema v1](adr/0014-json-schema-v1.md)
document to stdout. Rule findings stay in `findings`. The new
`diagnostics[].diagnostic` value adds no fields. Diagnostics also go to
stderr. Exit `2` leaves stdout empty and emits no JSON.

In the default `--format text` mode the following rules apply.

- Findings are printed to stdout, in the existing
  `path:line: RULE-ID: message` format. An ignored finding is printed too,
  followed by indented `ignored:` / `expires:` lines; see
  `docs/configuration-contract.md`.
- Diagnostics are printed to stderr, as `path: INPUT-ID: message`.
- Operational failures are printed to stderr and identify the failing exception
  class.
- `orb-lint: OK` is printed only when there is neither an active finding nor
  a diagnostic, so the clean-repository output is byte-identical to Phase 2.
  When the only findings are ignored ones, the line gains a count:
  `orb-lint: OK (N ignored finding[s])`.

### Boundary with Phase 2

The measurement outcome is deliberately not consulted when computing the exit
code. A measurement failure does not change the repository-facing result, which
preserves the Phase 2 separation between lint evaluation, measurement, and
enforcement.

A rule that cannot complete is **not evaluated** and has no count. Any
such rule makes the lint outcome `incomplete`. Preserve the findings and
pre-ignore counts of all completed rules, including zero. For example,
`ORB-001` can still find a placeholder in decoded text with a YAML syntax
error. Keep that finding alongside `INPUT-003`. Invalid checker configuration
prevents all rules from starting. Internal measurement stays out of JSON.

### Phase 3 change to a Phase 2 behavior

Before Phase 3, an unclassified exception escaping evaluation propagated out
of `main()` as an unhandled traceback. It is now caught and reported as exit
`2`. The original guarantee is preserved — such an error is still never reported
as a clean repository — and `tests/test_cli.py` records the change explicitly.

### Outside the failure model

- JSON serialization and its schema, defined in ADR-014
- GitHub or CircleCI API access, required checks, and audit state
- promoting rules to error severity for enforcement (Phase 5)
- auto-fix.

`orb_lint/_configuration.py` (private) owns the authoritative interpretation
of `.orb-lint.yml`, including its schema and semantic validation. Every
rejection it makes surfaces as `INPUT-002`. See `docs/configuration-contract.md`.
