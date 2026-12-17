# ADR-008: Orb Tools checks and consumer policy

- Status: proposed for Redmine #5635
- Date: 2026-12-17
- Basis: project 415, `100_ロードマップ` v6, Phase 4
- Upstream: [circleci/orb-tools v12.5.0](https://github.com/CircleCI-Public/orb-tools-orb/tree/78fe512bb2b1355667ef0f53bb8e7518f519332c)

## Decision

Keep all three Orb Tools jobs in the [publisher workflow](../../.circleci/config.yml).
Each inspects a different aspect of the Orb under development.

| Job | Input and responsibility |
| --- | --- |
| [orb-tools/lint](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/lint.sh#L2-L13) | Runs yamllint on `source_dir` (default `src`). |
| [orb-tools/pack](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/jobs/pack.yml#L62-L90) | Packs the source, validates the packed Orb with the CircleCI CLI and optionally persists the workspace archive for continuation. |
| [orb-tools/review](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/jobs/review.yml#L53-L64) | Runs the enabled Bats review checks on the Orb source and records test results. |

The [orb-lint job](../../src/jobs/lint.yml) runs the policy CLI on the
consumer checkout. A repository publishing an Orb can itself consume
orb-lint. Its workflow can pass all three jobs above and still use a
floating Registry version or explicitly override the CLI ref.
[ADR-011](0011-self-checks-and-input-diagnostics.md) defines two independent
warnings for these cases. Excluding a review check (here `RC006`) has no
effect on policy findings or ignores.

## Review coverage at the pinned revision

| Check | Source inspected |
| --- | --- |
| [RC001](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L8-L16) | Presence of `display.source_url` in `@orb.yml`. |
| [RC002](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L18-L32) | Descriptions of jobs, commands, executors and examples. |
| [RC003](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L34-L45) | Presence of a usage example. |
| [RC004](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L47-L59) | Intended to reject example filenames containing `example`. The loop discards the file list in this revision. |
| [RC005](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L61-L73) | Orb description length (at least 64 characters). |
| [RC006](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L75-L87) | HTTP reachability of the source URL. |
| [RC007](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L89-L101) | HTTP reachability of the home URL when present. |
| [RC008](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L103-L147) | Named `run` steps in jobs and commands. |
| [RC009](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L149-L196) | String-form `run` steps and long commands without an include. |
| [RC010](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L198-L229) | Hyphens in job, command and executor filenames or parameter keys. |
| [RC011](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L231-L272) | Major version of the named Orb in usage examples. |
| [RC012](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/review.bats#L274-L326) | Use of parameters with environment-variable defaults in key properties. |

## Why RC011 cannot establish either policy

When enabled, RC011 needs `orb_name` and a tag matching `vX.Y.Z`.
It reads `usage.orbs[orb_name]` in the Orb's own `examples/*.yml` files
and compares the major component with the tag's major. A branch build
skips this check. With tag `v1.2.3`, an example referring to
`orbss/orb-lint@1` passes the major comparison. RC011 never inspects
consumer workflow arguments.

These are consumer CI cases, outside RC011's inputs. Assume a workflow calls
`check/lint` via alias `check`. Results show warnings before ignores.

| Source bound to `check` | `checker_ref` on the call | ORB-002 | ORB-004 |
| --- | --- | --- | --- |
| `orbss/orb-lint@1` | omitted | warn | clear |
| `orbss/orb-lint@1.2.3` | `v1.2.3` | clear | warn |
| `orbss/orb-lint@<< pipeline.parameters.orb_version >>` | explicit | warn | warn |
| Identified orb-lint pack injected over `orbss/orb-lint@1` | `<< pipeline.git.revision >>` | excluded key | warn |

Orb Tools [replaces the injection key](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/continue.sh#L46-L58).
Other Registry aliases in the same file remain eligible for the pin check.
