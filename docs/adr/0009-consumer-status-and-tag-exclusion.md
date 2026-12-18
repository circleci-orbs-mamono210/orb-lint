# ADR-009 — Consumer job status and tag exclusion

**Revision 1 · 2026-12-18 JST · Phase 4 · Redmine #5643**

Project 415, roadmap v6. Evidence comes from #5641 (journal 11827) and
#5642 (journal 11891). The comparison point is #5348 (journal 10553).

## Decision

**Proceed with the remaining ten consumers once this revision lands on
the publisher's main branch.** Both pilots reported the same job on success
and failure. Both adopted commits passed. A real yamllint tag pipeline
excluded the job and a retry left continuation untouched.

Use one independent `orb-lint/lint` invocation named `orb-lint` from
`orbss/orb-lint@0.3.0` with `checker_ref` omitted. In a dynamic configuration
place it in the PR setup workflow. In a static configuration choose one
workflow that runs for the PR. Give the job no prerequisite or publishing
context. Keep it out of the dependencies of other jobs, including continuation
and publication. Preserve the CLI's exit code and the existing release path.

Expect **one job-level commit status stream per execution** with context
`ci/circleci: orb-lint` and `creator.login` equal to `mamono210`.
A failure reached GitHub in both pilots. Neither target required this status
at adoption. Keep the reporting decision separate from branch enforcement.

The inventory in #5633 (journal 11808) has 12 targets. Each remaining
ticket (#5645–#5654) depends on #5643. For #5654, count the publisher
once and record its production job separately from the injected
development tests in [ADR-010](0010-injected-orb-and-release-identity.md).
The first production release check in #5644 runs independently of those
ten tickets. It remains a prerequisite for Phase 4 acceptance in #5655.
New required checks belong to Phase 5.

## What changed since Phase 1

On 2026-09-05, yamllint ran `orbss/orb-lint@0.0.1` in the continuation
workflow. Journal 10553 recorded [success on `d4d88f789c9537183c3c95b8949b911ec713e957`](https://github.com/circleci-orbs-mamono210/yamllint/commit/d4d88f789c9537183c3c95b8949b911ec713e957)
and [failure on `5b839d838f1fc4ea25ec2013ee27271f09b3d4a5`](https://github.com/circleci-orbs-mamono210/yamllint/commit/5b839d838f1fc4ea25ec2013ee27271f09b3d4a5).
The job context and issuer matched the decision above. The ruleset then
required that context, so a failure disabled merging and success restored
readiness. The historical results rely on the journal. Both commits still
resolve, but the December recheck returned no status or check-run rows for
those two old SHAs. The [original procedure](../phase-1-4-required-status-identity.md)
describes that experiment.

## Pilot observations

The CircleCI project API identifies the [black project](https://circleci.com/api/v2/project/gh/circleci-orbs-mamono210/black)
and the [yamllint project](https://circleci.com/api/v2/project/gh/circleci-orbs-mamono210/yamllint)
as GitHub repositories in `gh/circleci-orbs-mamono210`, a
[GitHub OAuth organization](https://circleci.com/docs/guides/orchestrate/github-trigger-event-options/).
All 17 pipeline records showed `vcs.provider_name=GitHub` and
`trigger.type=webhook`. For example, see [black 23](https://circleci.com/api/v2/project/gh/circleci-orbs-mamono210/black/pipeline/23)
and [yamllint 218](https://circleci.com/api/v2/project/gh/circleci-orbs-mamono210/yamllint/pipeline/218).
Identify the PR by its head SHA and branch. The organization slug alone
cannot identify every trigger configured on a project.

Every row below uses that integration, the `lint-pack` setup workflow and
the exact job-level context and issuer above. The last column links each
run to [the observed branch policy](#branch-policy-at-adoption) by key.
The first pipeline in each table ran before the PR opened. The final two
rows in each table distinguish the PR execution from the push to main.

- `ORB-002` used an extra resolvable alias `pin-probe: orbss/orb-lint@0.3`.
  The executing Orb stayed pinned. `ORB-004` explicitly set
  `checker_ref: v0.3.0` on that job. Both warnings point into
  `.circleci/config.yml` at the indicated one-based line.
- `ORB-001` used a publishing placeholder in `.circleci/5641-probe.yml`
  or `.circleci/5642-probe.yml`. `INPUT-002` omitted the required
  `reason` on `ignore[0]` in `.orb-lint.yml`. Each case reached the CLI
  and failed only the independent job. Each PR used four distinct probe
  commits. Both PRs merged with clean configurations at their tips.
  The probe commits remain in the history.

### B · [black PR 1](https://github.com/circleci-orbs-mamono210/black/pull/1)

Branch `5641` into `main`, merged 2026-12-17 23:06:23 JST.
[The setup job](https://github.com/circleci-orbs-mamono210/black/blob/956f6d7bdb5b6de3272aee130cebf24dd4c76051/.circleci/config.yml#L40-L41)
left the development publish → continue path and all five prerequisites
of production publication intact. Pipelines 23 and 24 each passed 12 jobs.

| Case | Consumer commit | Pipeline / job | Exit | Commit status | Policy · PR state |
| --- | --- | --- | ---: | --- | --- |
| Before PR | [`42f6037c3fabbd5b8f27ac0514abc4c43753e76e`](https://github.com/circleci-orbs-mamono210/black/commit/42f6037c3fabbd5b8f27ac0514abc4c43753e76e) | [17 / 154](https://app.circleci.com/workflow/e1ec7bf4-90db-4fcb-92b2-163d19dd13b7/job/62e49ca0-311b-42c6-941b-8c2b67907335) | 0 | pending → success | B · before PR |
| `ORB-002` L7 | [`546c2d015b834cdc664217af53416e63b3dc50d9`](https://github.com/circleci-orbs-mamono210/black/commit/546c2d015b834cdc664217af53416e63b3dc50d9) | [18 / 165](https://app.circleci.com/workflow/74d43020-ab0a-47d1-8e3e-ae4f1790fb48/job/c4ea3fba-f186-4268-99cb-4c79a7f0ba8a) | 0 | pending → success | B · clean |
| `ORB-004` L42 | [`29c888efb39cb350ea01c57266b83a98c3ba35d8`](https://github.com/circleci-orbs-mamono210/black/commit/29c888efb39cb350ea01c57266b83a98c3ba35d8) | [19 / 183](https://app.circleci.com/workflow/1134b49a-a3ae-4cdf-84b9-cd2fe93c2f23/job/74536009-ab98-4056-833d-b64dc80f2df6) | 0 | pending → success | B · clean |
| `ORB-001` L1 | [`4deb953d5ca18591433d294c502766123c79f161`](https://github.com/circleci-orbs-mamono210/black/commit/4deb953d5ca18591433d294c502766123c79f161) | [20 / 190](https://app.circleci.com/workflow/0a88a070-09b7-4fd6-9b76-63a0aa7ab8f5/job/825b8c79-4e2f-415d-8a6e-bf73f59c1eb3) | 1 | pending → failure | B · unstable |
| `INPUT-002` | [`4a6961db8ee52d47bc3900611f025d1a214b8557`](https://github.com/circleci-orbs-mamono210/black/commit/4a6961db8ee52d47bc3900611f025d1a214b8557) | [21 / 207](https://app.circleci.com/workflow/f828fb4c-9316-4c72-8495-c639e81b5297/job/ef7f6f10-b214-4d42-b918-6cc8838b9743) | 1 | pending → failure | B · unstable |
| Measure CLI | [`999719be4b35f98f221dd401c395edf2b918ce40`](https://github.com/circleci-orbs-mamono210/black/commit/999719be4b35f98f221dd401c395edf2b918ce40) | [22 / 213](https://app.circleci.com/workflow/ef01a58b-e765-4dee-b28a-11da8925afb7/job/1768d9f7-dd8d-45ba-8e83-9f25299c72bd) | 0 | pending → success | B · clean |
| Adopt on PR | [`956f6d7bdb5b6de3272aee130cebf24dd4c76051`](https://github.com/circleci-orbs-mamono210/black/commit/956f6d7bdb5b6de3272aee130cebf24dd4c76051) | [23 / 231](https://app.circleci.com/workflow/2c9b3b5b-7de1-413f-9f21-d35a519b9dee/job/f4d0763c-1d7a-4c56-a1f8-a7f857e062eb) | 0 | pending → success | B · clean |
| Verify main | [`956f6d7bdb5b6de3272aee130cebf24dd4c76051`](https://github.com/circleci-orbs-mamono210/black/commit/956f6d7bdb5b6de3272aee130cebf24dd4c76051) | [24 / 238](https://app.circleci.com/workflow/768060a3-92a2-4bea-a5b2-ba2632c2b245/job/81b3e2f2-7776-4a71-b247-22d80e53edea) | 0 | pending → success | B · merged |

### Y · [yamllint PR 3](https://github.com/circleci-orbs-mamono210/yamllint/pull/3)

Branch `5642` into `main`, merged 2026-12-18 00:54:27 JST.
[The setup job](https://github.com/circleci-orbs-mamono210/yamllint/blob/9e9e565977abb109d542a6b789d747ebcc182cb6/.circleci/config.yml#L73-L77)
left `continue` waiting only for lint, pack, review and shellcheck/check.
Pipelines 218 and 220 each passed 6 setup and 26 continuation jobs.
The 124 contract tests passed in CI and on local replay. All nine compared
artifacts matched byte for byte across the two pipelines.

| Case | Consumer commit | Pipeline / job | Exit | Commit status | Policy · PR state |
| --- | --- | --- | ---: | --- | --- |
| Before PR | [`4e30bb0a30c953b9752bfd4256fbe677cede7868`](https://github.com/circleci-orbs-mamono210/yamllint/commit/4e30bb0a30c953b9752bfd4256fbe677cede7868) | [212 / 3462](https://app.circleci.com/workflow/cdd4a535-1348-436c-b6f3-1a6d3ac43b79/job/4f9a17cf-dff0-44e6-a556-41de03f788a7) | 0 | pending → success | Y · before PR |
| `ORB-002` L8 | [`b3a2fbf6f3aeb4dcffba1ed69cb984ef5b0334fa`](https://github.com/circleci-orbs-mamono210/yamllint/commit/b3a2fbf6f3aeb4dcffba1ed69cb984ef5b0334fa) | [213 / 3496](https://app.circleci.com/workflow/1c5c2849-6045-4840-a69b-4d10448f476b/job/7617ba62-041b-49f0-9c50-70fac074d387) | 0 | pending → success | Y · clean |
| `ORB-004` L78 | [`ce94c922066a27de93748cd319c182f7152aabe8`](https://github.com/circleci-orbs-mamono210/yamllint/commit/ce94c922066a27de93748cd319c182f7152aabe8) | [214 / 3528](https://app.circleci.com/workflow/6916b4c9-3201-402a-b808-a11d4747301d/job/0a2d0e5e-1788-4205-b33b-0c7c7e24e43e) | 0 | pending → success | Y · clean |
| `ORB-001` L1 | [`00a1180b5b72d86f37f844033ab8b8f976c09579`](https://github.com/circleci-orbs-mamono210/yamllint/commit/00a1180b5b72d86f37f844033ab8b8f976c09579) | [215 / 3560](https://app.circleci.com/workflow/4a2b1db5-db1c-49fa-bf1b-5b6e0ae911f9/job/3c91a407-512e-43ef-8fbf-2028494360ad) | 1 | pending → failure | Y · unstable |
| Retry `ORB-001` L1 | [`00a1180b5b72d86f37f844033ab8b8f976c09579`](https://github.com/circleci-orbs-mamono210/yamllint/commit/00a1180b5b72d86f37f844033ab8b8f976c09579) | [215 / 3589](https://app.circleci.com/workflow/39f9a931-4528-4903-8c51-4951a76f1062/job/5dca65ba-87d8-4d01-825f-e3d9ce503c15) | 1 | pending → failure | Y · unstable |
| `INPUT-002` | [`70716262812900e59f81dd661e149167289e3112`](https://github.com/circleci-orbs-mamono210/yamllint/commit/70716262812900e59f81dd661e149167289e3112) | [216 / 3591](https://app.circleci.com/workflow/e679d43c-1eb2-4ccc-a077-104168ec5489/job/c2c53baa-cc49-4fcb-a1bd-0ff4b0e70c51) | 1 | pending → failure | Y · unstable |
| Measure CLI | [`b67de56d31d1c3932e53fdd3f6aa6be7fd97149f`](https://github.com/circleci-orbs-mamono210/yamllint/commit/b67de56d31d1c3932e53fdd3f6aa6be7fd97149f) | [217 / 3622](https://app.circleci.com/workflow/1c1c5a5a-b76a-4108-a35b-b0f4649b8b9b/job/09dd0b24-b1e9-4c10-b0d7-346b53b2f660) | 0 | pending → success | Y · clean |
| Adopt on PR | [`9e9e565977abb109d542a6b789d747ebcc182cb6`](https://github.com/circleci-orbs-mamono210/yamllint/commit/9e9e565977abb109d542a6b789d747ebcc182cb6) | [218 / 3659](https://app.circleci.com/workflow/114c59e0-564f-436a-8894-342c306b5d5f/job/9372f33b-392d-48a4-8690-59641185c45e) | 0 | pending → success | Y · clean |
| Verify main | [`9e9e565977abb109d542a6b789d747ebcc182cb6`](https://github.com/circleci-orbs-mamono210/yamllint/commit/9e9e565977abb109d542a6b789d747ebcc182cb6) | [220 / 3721](https://app.circleci.com/workflow/f236467a-9e7d-4a4c-a1d5-63bb3682496e/job/327777ce-6f30-4251-88d2-70b321093484) | 0 | pending → success | Y · merged |

### Report reconciliation

On 2026-12-18 JST we joined the saved CircleCI job lists to a new read of
both GitHub APIs by repository, full revision, workflow and job URL.
All 769 status IDs matched the original observations. We reopened all
17 independent job logs and matched the saved install and run records.

| PR history, including main and the tag | SHAs | Status rows | Check runs | Job executions | Independent jobs |
| --- | ---: | ---: | ---: | ---: | ---: |
| B | 7 | 192 | 0 | 96 | 8 |
| Y | 7 | 577 | 0 | 288 | 9 |

The black adoption SHA had 48 statuses across 24 jobs. The yamllint
adoption SHA had 191 across 95 jobs. Pipeline 218 contributed 65
(job 3654 reported pending while queued and again while running),
219 contributed 62 and 220 contributed 64. The two independent runs on
that SHA were 3659 and 3721. There was no independent tag report,
cross-channel duplicate or unexplained status.

### Installed CLI and clean inputs

The [published CLI tag `v0.3.0`](https://github.com/circleci-orbs-mamono210/orb-lint/tree/v0.3.0)
resolved to `e6e254eb8f1a095ca0e96dd47c348cc5daa7335b`. The following
job numbers refer to the linked commits and logs above. All six jobs in
this table installed once and omitted `checker_ref`.

| Observation | B | Y | Evidence in that job |
| --- | --- | --- | --- |
| Measurement commit | 213 | 3622 | After the normal check, a temporary post-step read the installed package's `requested_revision=v0.3.0` and `commit_id` equal to the full tag SHA. JSON reported `tool_version=0.3.0`. |
| Adoption commit | 231 | 3659 | Normal install log resolved `v0.3.0` to that same full SHA. Text output `orb-lint: OK`, exit 0, status success. |
| Merged main | 238 | 3721 | Same resolution, text, exit and status as adoption. The PR head, merge result and main tip matched in each repository. |

The [black measurement removal](https://github.com/circleci-orbs-mamono210/black/compare/999719be4b35f98f221dd401c395edf2b918ce40...956f6d7bdb5b6de3272aee130cebf24dd4c76051)
and [yamllint measurement removal](https://github.com/circleci-orbs-mamono210/yamllint/compare/b67de56d31d1c3932e53fdd3f6aa6be7fd97149f...9e9e565977abb109d542a6b789d747ebcc182cb6)
removed the extra step. Neither adopted setup retained a probe or an
override. Removing the [old yamllint fixture](https://github.com/circleci-orbs-mamono210/yamllint/blob/3e146c72e234e8d38605b7dee9f6e88b9588928e/.circleci/orb-lint-phase-1-4-fail.yml#L1)
cleared one active `ORB-001` without an ignore.

The counts below come from **separate** `orb-lint . --format json` runs
on the adopted inputs, same CLI commit and evaluation date (2026-12-17
UTC for both). The production job emitted ordinary text.

| Adopted input | ORB-001 active errors | ORB-002 active warnings | ORB-004 active warnings | Ignored 001 / 002 / 004 | Input diagnostics | Exit 2 | Install failures |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| B · 231 | 0 | 0 | 0 | 0 / 0 / 0 | 0 | 0 | 0 |
| Y · 3659 | 0 | 0 | 0 | 0 / 0 / 0 | 0 | 0 | 0 |

### Branch policy at adoption

Both PRs targeted the default branch `main`. Times are JST (UTC+09:00).
Each public GitHub REST read covered effective branch rules and all
rulesets including parents. The owner's authenticated GitHub CLI reads
covered the branch and both classic protection endpoints.

| Key | Public REST | Owner CLI | Active rules / rulesets | Effective required names | Merge effect |
| --- | --- | --- | --- | --- | --- |
| B | Dec 17 2026, 23:08:23–30 | Dec 17, 23:07:28–29 | 0 / 0 | None (0) | No required-status block. The merge button stayed enabled on failure. |
| Y | Dec 18 2026, 00:42:34–39 and 00:56:58–00:57:08 | Dec 17, 23:45:55–56 and Dec 18, 00:58:43–44 | 0 / 0 | None (0) | No required-status block. Both failures were `unstable` with `mergeable=true`. |

Both authenticated branch summaries returned `protected=false`, enforcement
`off` and empty checks and contexts. Both classic requests returned HTTP
404 with the explicit reason `Branch not protected` in each observation.
The unauthenticated 401 and connector 403 responses supplied no evidence
of absence. A mergeable Git tree alone cannot establish enforcement.

## yamllint retry and tag

- [Pipeline 215](https://app.circleci.com/pipelines/gh/circleci-orbs-mamono210/yamllint/215/details?workflowId=39f9a931-4528-4903-8c51-4951a76f1062)
  retried only the failed job. Executions rose from 32 to 33 and status
  rows from 64 to 66. Jobs 3560 and 3589 both exited 1 for the same
  `ORB-001`. Five successful setup entries reappeared with their original
  IDs and no new start time. [Continue 3562](https://app.circleci.com/workflow/4a2b1db5-db1c-49fa-bf1b-5b6e0ae911f9/job/4c1832f1-d12a-4559-948c-99e965822f5c)
  kept ID `4c1832f1-d12a-4559-948c-99e965822f5c` and ran once.
  [The same test-deploy workflow](https://app.circleci.com/pipelines/gh/circleci-orbs-mamono210/yamllint/215/details?workflowId=a2087978-db91-40dd-95ce-5b4cdf247c78)
  ran once with all 26 job IDs, timestamps and results unchanged.
- Only yamllint's independent job has `filters.tags.ignore: /.*/` in
  both source and expanded setup. It runs on branches and skips **every
  tag**, including releases. The other five setup jobs still accept tags.
  The [non-release tag `verify-5642`](https://github.com/circleci-orbs-mamono210/yamllint/tree/verify-5642)
  at `9e9e565977abb109d542a6b789d747ebcc182cb6` triggered
  [pipeline 219](https://app.circleci.com/pipelines/gh/circleci-orbs-mamono210/yamllint/219/details?workflowId=a0732861-729b-4f20-b3b4-e9e9b55aac30)
  (`93dcdd08-b673-47ba-82db-b6e84509c322`).
  Five setup jobs, including [continue 3690](https://app.circleci.com/workflow/a0732861-729b-4f20-b3b4-e9e9b55aac30/job/8d0cbbce-572e-4633-8946-65817a597116),
  and all [26 downstream jobs](https://app.circleci.com/pipelines/gh/circleci-orbs-mamono210/yamllint/219/details?workflowId=cad8401a-2617-4168-bd07-c673736ddf59)
  passed. The only job missing relative to 218 was `orb-lint`. No
  production publish ran. This tag exercised exclusion only.

## Procedure for each remaining PR

1. **Fix the inputs.** Record the repository, PR URL, head branch and
   full SHA, base branch, default branch, CircleCI project slug and VCS,
   trigger, pipeline number and ID, workflow and job IDs and log links.
   Confirm the actual production Orb, invocation, display name, dependencies
   and filters in that repository. Trace the real pack and continuation path
   where applicable. Keep release jobs and their contexts unchanged.
2. **Match the execution.** On the clean adoption SHA require one production
   job in the PR pipeline. Match the checkout and pipeline revision, install
   ref and resolved CLI commit, text, exit and final report. Remove all
   probes and temporary post-steps. Verify the merged revision and retained
   configuration on the target branch. If merging changes the SHA, record
   both SHAs and verify the resulting tree and run separately.
3. **Count findings.** Run `orb-lint . --format json` separately with the
   same checkout bytes, configuration, CLI version and UTC evaluation date.
   Count active warnings and ignored findings separately by rule, including
   zeros. Preserve reasons, paths and expiry for exceptions. Require exit
   0, no active errors, input diagnostics, exit 2 or installation failure.
   Missing output or an unevaluated rule cannot establish zero. Follow
   [ADR-003](0003-severity-exit-and-diagnostic-contract.md) and
   [ADR-011](0011-self-checks-and-input-diagnostics.md).
4. **Reconcile the reports** and **evaluate branch policy** as below.
   Record each result with its query time, time zone, source and links in
   the rollout ticket. Identify the revision of this ADR used for the check.
   Keep credentials out of the evidence.

Use the ticket's exact repository API root
`https://api.github.com/repos/circleci-orbs-mamono210/{repo}`.
For each list request use `per_page=100` and follow every next page.
Retain page counts, IDs and timestamps. Reconcile totals where available.
A truncated or internally inconsistent result stays unresolved.

### Reconcile reports for the same full SHA

| GET path under the repository root | Retain |
| --- | --- |
| `/commits/{sha}/statuses` | Every ID, `context`, `creator.login`, `state`, timestamp and `target_url`. |
| `/commits/{sha}/check-runs?filter=all` | Every run ID, name, app ID and slug, status, conclusion, timestamps and details URL. |

Follow the report URL to the real job and log. Compare all CircleCI
workflow and job pages against both APIs. Group by execution, using the
workflow and job IDs, and order transitions by time and ID. Preserve
queue updates and separate retries, branch, tag and main executions on a
shared SHA. For each execution record the integration, report type, scope,
exact identity, issuer and transitions next to the job result and exit.
Account for unrelated jobs separately. Check for a second
report of the same job even under a different name. A matching context
alone cannot prove identity. The [snapshot helper](../../tools/status_identity.py)
requests one page and reduces history to the latest entry by type and
name. Its output or exit code alone cannot establish completeness.

### Evaluate branch policy independently

Read the PR base and repository default branch. If they differ, perform
the following checks for **both**. Encode the complete branch name as
one URL path segment, for example `release/1.x` becomes `release%2F1.x`.

| GET path | Check |
| --- | --- |
| `/rules/branches/{branch}` | Effective branch rules and the source of each required check. |
| `/rulesets?includes_parents=true` | Local and inherited rulesets. Inspect each relevant detail at its source for target, enforcement, repository selectors, ref inclusions and exclusions, conditions and bypasses. |
| `/branches/{branch}` | Exact name, tip SHA, protection flag and summary. |
| `/branches/{branch}/protection` | Classic protection and its status requirements. |
| `/branches/{branch}/protection/required_status_checks` | Strictness, contexts, check names and app bindings. |

For each branch report required names and sources, applicability,
enforcement, app constraints, relevant bypasses and the effect on merging.
Distinguish enforced rules from evaluation-only and disabled rules.
Record other required checks even if this context is optional. Declare
**none** only after resolving all sources. Insufficient access, unexplained
404s, missing pages and conflicting results mean **unknown** until resolved
with adequate evidence. An authorized read with a specific absence reason
and corroborating branch data can resolve an earlier access failure.

**Hold the affected ticket and Phase 4 acceptance** for a missing run,
missing final status, duplicate report, mismatched identity, unresolved
link or policy, or failed adoption. Preserve the evidence and identify the
missing check. Do not change existing protection to make a result pass.

## First yamllint production release · Redmine #5644

**Pending.** Owner `mamono210` will check the first normal release after
`9e9e565977abb109d542a6b789d747ebcc182cb6`, even if it precedes the
merge of this ADR. The [production job](https://github.com/circleci-orbs-mamono210/yamllint/blob/9e9e565977abb109d542a6b789d747ebcc182cb6/.circleci/test-deploy.yml#L1145-L1156)
requires only `orb-tools/pack`, uses `CIRCLECI_ORBS`, excludes branches
and selects a leading `v` followed by three numeric components.

Append the first result here and in #5644. Record the ADR update commit
in #5644 for #5655. If there is no tag yet, agree on the next check with
the owner. For missing records identify the evidence and retrieval source.
If the first release fails, keep that result, investigate its connection
to the independent job and return the decision to the owner. A later
success cannot replace the first attempt. Keep Phase 4 acceptance on hold
until the first publication is verified.

| First release evidence | Result |
| --- | --- |
| Date with time zone, tag and full commit SHA | Pending |
| Pipeline and complete job list, independent job absent | Pending |
| Production publish job link and result | Pending |
| Registry link and verified version | Pending |
| Verdict, evidence gaps or failure analysis | Pending |
