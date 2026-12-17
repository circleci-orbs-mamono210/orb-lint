# ADR-011: Self-checks and input diagnostics

- Status: ID allocation recorded in Redmine #5634, evaluation contract proposed for #5635
- Date: 2026-12-17
- Basis: project 415, `100_ロードマップ` v6, Phase 4
- Related decisions: [ADR-002](0002-rule-id-lifecycle.md) and
  [ADR-003](0003-severity-exit-and-diagnostic-contract.md)

## ID allocation

Use the three IDs selected on 2026-12-14 for the following purposes.
The review found no conflicting assignment, retirement, reservation or
existing ignore. The [evaluation contract](#evaluation-contract) below defines
the scope of each check and the applicable input diagnostics.

| ID | Phase 4 meaning | Prior use |
| --- | --- | --- |
| `ORB-002` | Warn when a production reference to `orbss/orb-lint` in the Registry lacks a literal `x.y.z` pin. | A synthetic second rule in a serialization test. No policy was assigned. |
| `ORB-004` | Warn when a workflow explicitly supplies `checker_ref` to an identified orb-lint `lint` job, even if its value is a production tag. | No prior use found. |
| `INPUT-003` | Report a YAML syntax error in a target of these checks after successful reading and decoding. | No prior use found. This is a new diagnostic, outside the rule and ignore namespace. |

Retain `ORB-001` for the publishing-context placeholder, `INPUT-001` for
unreadable or undecodable lint input, and `INPUT-002` for invalid or
unreadable `.orb-lint.yml`. A syntax error in that configuration file
still belongs to `INPUT-002`. No retired ID was found or reused.

### Why the examples differ

- **Example-only IDs.** Never assign `ORB-003` or `ORB-017` to a rule.
  The [v0.2.0 configuration example](https://github.com/circleci-orbs-mamono210/orb-lint/blob/69b8cca99089b2312d1e307d08692d4a4e7ee607/docs/configuration-contract.md#L44-L55)
  and [parser tests](../../tests/test_configuration.py) use a rule-wide
  entry and a path-scoped entry. ADR-002 also illustrates the cost of
  reusing `ORB-017`. The checker accepts unimplemented rule IDs and matches
  by exact identity. A copied ignore could therefore hide a newly assigned
  rule. Neither example authorizes an exception for `sqs-notify` or any
  other repository.
- **Synthetic finding.** [The v0.2.0 serialization test](https://github.com/circleci-orbs-mamono210/orb-lint/blob/69b8cca99089b2312d1e307d08692d4a4e7ee607/tests/test_serialization.py#L129-L140)
  supplied `ORB-002` directly to a finding and checked output ordering. It
  defined no detection logic or ignore. Its presence in the v0.2.0 source
  does not bind the number to another policy.
- **Other uses.** `ORB-000` illustrates a rejected way of reporting
  configuration failures in ADR-003. `ORB-999` tests an unknown ID in the
  parser and an unrelated rule in [ignore matching](../../tests/test_ignore.py).
  Neither is an assignment or a new reservation.

### Evidence reviewed on 2026-12-17 (JST)

Redmine #5633, journal 11808, inventory `5633-20261217-a5181401bf79`,
defines the 12 rollout repositories. The owner confirmed 20 public and
no private or internal repositories. Six lacked the Orb marker. The two
legacy CI repositories remain in the discovery record and outside rollout.

All 26 branch heads across the 12 repositories were checked (24 distinct
repository/commit pairs). No root `.orb-lint.yml` existed, so no ignore
referenced any of these IDs. There were no unresolved reads. The branch
listings each fit on one page. Each Contents API absence was checked against
a complete Git tree at the same commit. The GitHub connector resolved four
rate-limited configuration reads. The `ansible-lint` default branch had
advanced since #5633, so the new tip was checked. The #5634 evidence file
`branch-configs.csv` lists the branch names and full commits (SHA-256
`6e309328b07befd4d007ebafcb22188aacd349fa62c8e58591b901361d69c882`).

The publisher had two branches and four tags (one page each). The table
identifies the source **before** this decision. All tracked files and commit
messages across the 21 reachable commits were examined, including earlier
versions of the examples, tests and decisions.

| orb-lint ref | Commit | Evidence |
| --- | --- | --- |
| `v-phase-1-3-probe` | `f51b65414b82c928984531e1085bf1667f91b89d` | Only `ORB-001` |
| `v0.0.1` | `44bea39baf3976288df024d543773b5231cc3737` | Only `ORB-001` |
| `v0.1.0` | `2c2084f84f9401f7178da277dddff84449c73f56` | Only `ORB-001` |
| `v0.2.0` | `69b8cca99089b2312d1e307d08692d4a4e7ee607` | Existing rule, two input diagnostics and examples above |
| `main`, `5632` | `f30b2577ae58bb5d72f1de494bd97a40b5fb5870` | Same ID uses as v0.2.0 |

The first implementations were `6c9175b8` (rule) and `80bfe463`
(diagnostics). The configuration examples and tests appeared in
`276e6881`, the ADR illustrations in `551b321f` and the synthetic second
finding in `f3fdd1e4`.

The project 415 review covered Roadmap v5 and v6 and the descriptions and
58 journal entries of 17 earlier tickets: #5344–#5352, #5376–#5380, #5384,
#5385 and #5608. Roadmap v5 used `ORB-003` in ignore and JSON examples
and `ORB-017` in path and expiry examples. Both #5377 (journal 10662) and
#5380 (journal 11593) show the ignore examples. The latter also shows
expiry and JSON. Journal 10669 of #5378 changed the example JSON rule
from `ORB-003` to `ORB-001`. None of these examples assigned an ID.
Roadmap v6 explicitly protects the two example IDs.

Before implementation, compare new or changed refs with this snapshot.
If a conflict appears, hold the affected ID until the roadmap owner selects
a verified unused replacement. A failed read is unresolved, never proof of
absence.

### Recheck for #5635

On 2026-12-17 at 16:27–16:28 JST, all 25 branch heads and four publisher
tags matched the final check in #5634, journal 11812. Since the initial
table, branch `5632` had disappeared and `main` had advanced to
`2e86c6796252ffd36096114c4b2040721a8eda2f`. The only changes were ADR-002
and this allocation record. The new tree again contained no
`.orb-lint.yml`. There were no unresolved references or new conflicts.

## Evaluation contract

This is the v0.3.0 design. The v0.2.0 CLI implements only `ORB-001`.
[ADR-008](0008-orb-tools-and-consumer-checks.md) explains why the Orb Tools
checks leave these two consumer policies to the CLI.

### Files and locations

Start with the checkout's `.circleci/config.yml` or `.circleci/config.yaml`
when present. Follow statically identified Orb Tools v12 `continue` calls to
their local `config_path` (default `.circleci/test-deploy.yml`). A custom
path may be outside `.circleci` but must resolve inside the checkout.
Inspect the target's ordinary Registry references even when injection is
disabled. Only the job argument check needs the matching pack source below.

Use the configured checkout-relative POSIX path and the original YAML
key's **one-based line**, before substitution or injection. Resolve an Orb
alias within the file declaring it. Evaluate each route independently,
then report each offending source declaration or call once per rule.
Do not scan comments, shell strings or every YAML file for these checks.
The line-based `ORB-001` retains its own file selection.

### Registry references and job arguments

1. **`ORB-002`** inspects each top-level `orbs` entry whose Registry value
   starts with the literal prefix `orbss/orb-lint@`. The full version must match
   `[0-9]+[.][0-9]+[.][0-9]+`. Report a warning at the alias key for each
   other version, even without a job call. `@0.3.0` and `@1.2.3` pass.
   `@1`, `@1.2`, `@volatile`, `@dev:candidate` and versions supplied by a
   parameter each warn. A numeric default or a runtime value cannot make
   a dynamic reference a literal pin. Never query the Registry.
2. **`ORB-004`** inspects `workflows.<workflow>.jobs`. Resolve the invocation
   key `<alias>/lint` to orb-lint using the Registry entry or the injected
   source. Warn at the explicit `checker_ref` key in the job arguments.
   Its presence is sufficient, including a matching release tag, a commit
   SHA or `<< pipeline.git.revision >>`. Omission passes. The workflow name
   and the call's display `name` do not establish identity. Other jobs,
   unrelated Orbs and parameter declarations produce no such finding.

For example, this consumer configuration at `.circleci/config.yml` has
two independent warnings. Line 3 identifies `ORB-002` and line 8 identifies
`ORB-004`.

```yaml
version: 2.1
orbs:
  policy: orbss/orb-lint@1
workflows:
  verify:
    jobs:
      - policy/lint:
          checker_ref: v1.2.3
```

Changing only the version to `1.2.3` clears line 3. Omitting only the
argument clears line 8. Renaming the alias consistently changes neither
result. A reference such as `orbss/orb-lint@<< pipeline.parameters.orb_version >>`
still identifies the Orb for both checks. A dynamic Orb name does not.

### Orb Tools v12 injection

Determine the destination separately from the identity of the packed Orb.

1. Resolve the Orb Tools alias from `circleci/orb-tools@12.5.0` or another
   identifiable v12 reference. For an enabled `<tools>/continue`
   (`inject_orb` defaults to true), identify the destination by the pair
   `config_path` and `orb_name`. The [injection step](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/continue.sh#L46-L56)
   replaces exactly that `orbs` key or creates it if absent. Exclude the
   replaced key from `ORB-002` whether it held a Registry reference or
   `{}`. Discard its former binding for `ORB-004` too. Preserve all other
   aliases. With `inject_orb: false`, keep the original bindings and
   treat an empty placeholder as unbound. If two calls share a destination
   but only one injects, a floating reference at that key still warns
   once through the non-injecting call.
2. To identify an injected job, trace `requires` upstream in the same
   workflow, using invocation names for dependencies. Find a unique
   [pack](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/jobs/pack.yml#L78-L90)
   that persists its output and a
   [continue](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/jobs/continue.yml#L72-L95)
   that actually attaches and extracts that workspace. In the standard
   jobs `persist_to_workspace` and `attach_workspace` default to true.
   Match the same archive member `orb_file_name` (default `orb.yml`).
   The [archive](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/workspace-prep.sh#L6-L22)
   is relative to the producer's `orb_dir` and extracted in the consumer's
   own `orb_dir`. These directories may differ. A matching filename alone,
   a parallel pack, a non-persisted file or a later post-step attachment
   cannot prove delivery.
3. At that pack's `source_dir` (default `src`), require **both** the
   [`@orb.yml`](../../src/@orb.yml) declaration
   `display.source_url: https://github.com/circleci-orbs-mamono210/orb-lint`
   and a [`jobs/lint.yml`](../../src/jobs/lint.yml) declaration of
   `parameters.checker_ref`. Resolve the injected alias to this job only
   when both identify it. A fork name, directory name or `orb_name` alone
   cannot identify the source. Report the argument in the destination
   workflow, never the declaration in the pack source.

Skip an external path (including a symlink escaping the checkout) before
reading it. A route that requires runtime expansion, lacks identifying
declarations or has ambiguous producers supplies no injected finding.
Skip only the unresolved part. For example, a known replaced key stays
excluded from the pin check even if the producer is ambiguous. An unknown
destination cannot exclude an otherwise identifiable Registry entry.
Keep evaluating independent routes. This requires no remote or expanded
configuration and no execution of a pack or workflow.

### Controls and the development exception

At [the reviewed setup](https://github.com/circleci-orbs-mamono210/orb-lint/blob/2e86c6796252ffd36096114c4b2040721a8eda2f/.circleci/config.yml#L38-L54)
the ordinary pack feeds `continue`. In the [destination](https://github.com/circleci-orbs-mamono210/orb-lint/blob/2e86c6796252ffd36096114c4b2040721a8eda2f/.circleci/test-deploy.yml#L3-L41)
the empty key on line 4 is replaced. Expect zero `ORB-002` findings for
that key and three `ORB-004` warnings at lines 11, 30 and 41 before ignores.
These are expected results for implementation tests.

| Fixed control | Why it contributes zero injected orb-lint calls |
| --- | --- |
| [ansible-lint](https://github.com/circleci-orbs-mamono210/ansible-lint/blob/c5d8a165e0b54b3d8f0ea1f36f1c7e97b6061ebe/.circleci/config.yml#L24-L104) | The external pack does not persist. The upstream ordinary pack identifies ansible-lint. |
| [yamllint](https://github.com/circleci-orbs-mamono210/yamllint/blob/3e146c72e234e8d38605b7dee9f6e88b9588928e/.circleci/config.yml#L44-L62) | Injection is disabled. The configuration under `/tmp` is outside the checkout. |
| [ruff](https://github.com/circleci-orbs-mamono210/ruff/blob/7e463b2dbb15d79220135b4c97eb354c8bd457a2/.circleci/config.yml#L23-L44) | The default handoff delivers ruff, even though injection is enabled. |

First observe active development findings. At the same revision, apply
the [ordinary ignore contract](../configuration-contract.md) with rule
`ORB-004`, a reason and the exact path `.circleci/test-deploy.yml`. Only
that rule at that path becomes ignored. Its lines and raw count remain.
An explicit production call in `.circleci/config.yml` stays active, as
does any `ORB-002` in the development file. Production should pin the
version and omit the argument. There is no implicit development exemption.

### Input failures

Select inputs before parsing them. A missing optional file or an
unidentifiable route alone yields no diagnostic. Once an existing file is
selected, classify failures by its role and the stage reached.

| Input | Cannot read or decode | Decoded YAML has a syntax error | Rules affected by the syntax error |
| --- | --- | --- | --- |
| CI entry or selected continuation configuration | `INPUT-001` | `INPUT-003` | Both self-checks if they need the file |
| Matched pack's `@orb.yml` or `jobs/lint.yml` | `INPUT-001` | `INPUT-003` | `ORB-004`. The pin check can still complete. |
| Checker configuration `.orb-lint.yml` | `INPUT-002` | `INPUT-002` | All rules, also for a validation failure |

A valid YAML document with insufficient information to resolve a route
does not trigger `INPUT-003`. A shared syntax error gives one diagnostic
for the file. Keep independent rules running. Each completed rule retains
all findings and its pre-ignore count, including an explicit zero. Mark
a rule unable to complete as **not evaluated**, without a count. If any
rule is in that state, the internal outcome is `incomplete`. Invalid
checker configuration prevents evaluation from starting.

For example, take this as the entire `.circleci/config.yml` in an otherwise
clean checkout with valid checker configuration.

```yaml
context: <publishing-context>
workflows: [
```

The text is readable. `ORB-001` completes with one error on line 1. The
two self-checks cannot finish and have no counts. The run is `incomplete`.
JSON v1 keeps the error in `findings` and `INPUT-003` in
`diagnostics[].diagnostic` for the same path. No measurement fields are
added. Even ignoring that finding cannot suppress the diagnostic.

The [failure model](../failure-model.md) and [ADR-003](0003-severity-exit-and-diagnostic-contract.md#exit-codes)
define exit `1` for any active error or any of the three input diagnostics.
Completed clean or warning-only checks exit `0`. Both exits produce one
deterministic document in JSON mode. Operational failure takes precedence
with exit `2`, empty stdout and no JSON.
