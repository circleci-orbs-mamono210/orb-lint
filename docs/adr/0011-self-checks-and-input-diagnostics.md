# ADR-011: Self-checks and input diagnostics

- Status: proposed for Redmine #5634 (ID allocation)
- Date: 2026-12-17
- Basis: project 415, `100_ロードマップ` v6, Phase 4
- Related decisions: [ADR-002](0002-rule-id-lifecycle.md) and
  [ADR-003](0003-severity-exit-and-diagnostic-contract.md)

## ID allocation

Use the three IDs selected on 2026-12-14 for the following purposes.
The review found no conflicting assignment, retirement, reservation or
existing ignore. This decision identifies the checks. Their evaluation
boundaries and failure handling are the subject of Redmine #5635.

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
  The [configuration example](../configuration-contract.md#file-format)
  and [parser tests](../../tests/test_configuration.py) use a rule-wide
  entry and a path-scoped entry. ADR-002 also illustrates the cost of
  reusing `ORB-017`. The checker accepts unimplemented rule IDs and matches
  by exact identity. A copied ignore could therefore hide a newly assigned
  rule. Neither example authorizes an exception for `sqs-notify` or any
  other repository.
- **Synthetic finding.** [The serialization test](../../tests/test_serialization.py)
  supplies `ORB-002` directly to a finding and checks output ordering. It
  defines no detection logic or ignore. Its presence in the v0.2.0 source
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
