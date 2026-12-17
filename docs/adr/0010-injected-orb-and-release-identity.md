# ADR-010: Test and publish the same Orb file

- Status: proposed for Redmine #5632
- Date: 2026-12-17
- Basis: Phase 4, project 415, `100_ロードマップ` v6
- Related decision: [ADR-001](0001-python-cli-and-orb-responsibility.md)

## Context

The former pipeline published a development version to the Registry before
testing it. That required a publishing context even for a development build.
Comparing two Registry responses proved that those responses matched. It did
not identify the bytes supplied to a test by inline Orb injection.

## Decision

Use [Orb Tools 12.5.0](https://github.com/CircleCI-Public/orb-tools-orb/tree/78fe512bb2b1355667ef0f53bb8e7518f519332c)
and pin its pack and continue executors to `circleci/circleci-cli:0.1.38646`.
Keep the Python tests, lint, review and pack as prerequisites of continue.
There is no routine development publish or publishing context in this path.

1. Pack `src` once. The standard pack job persists `orb_source.tar.gz`.
   Continue attaches it, extracts `dist/orb.yml` and reads that file with
   `yq load` into `orbs.orb-lint` in `.circleci/test-deploy.yml`.
   [Workspace preparation](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/workspace-prep.sh)
   removes the archive. [Injection](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/continue.sh)
   writes the continuation to a separate path and leaves the input in place.
2. After injection, attach the workspace again under `/tmp/pack-reference`.
   [The capture step](../../.circleci/record-candidate.sh) compares the original
   archive member byte for byte with the remaining input. It checks the full
   pipeline revision against the job SHA and checkout, computes SHA-256 on
   the input and moves that very file into the `candidate` artifact directory.
   Keep `orb.yml`, `orb.yml.sha256` and `candidate.json` together. The JSON
   records the revision, digest and pipeline and job URLs. Neither the archive
   nor the generated configuration nor a fresh pack is a release candidate.
3. In development, pass `<< pipeline.git.revision >>` as `checker_ref` in
   both the normal job (exit 0) and the ORB-001 fixture (actual exit 1).
   Check pip's requested revision and installed commit against the job SHA.
   Only the installation-failure test uses an invalid ref. It must fail to
   install and skip the CLI. Inspect the logs for the invalid ref and rule
   finding, since an unrelated install or input failure is insufficient.
   Ordinary jobs keep the CLI exit code unchanged.
4. Publish the Orb and CLI in lockstep. Consumers select a fully pinned
   `orbss/orb-lint@X.Y.Z` and omit `checker_ref`. Its default must be
   `vX.Y.Z`, the Git tag for the same CLI release. This applies to 0.3.0 and
   subsequent releases, including 0.5.0. The migration itself does not bump
   the current release.

## Manual release checks

**Before publishing**, require a successful setup including capture, all
three E2E results and the release notes in the same candidate commit. Download
the three artifacts from that run. Verify the pipeline and job links,
the full SHA in the manifest and the tag peeled to a commit with
`git rev-parse "refs/tags/vX.Y.Z^{commit}"`. In the download directory run
`sha256sum -c orb.yml.sha256` and compare the recomputed digest against the
job log and manifest. Check the packaged default and CLI version. Hold
publication if any evidence is missing, a step failed, or any comparison
differs. A changed candidate needs a new run. Use the verified file itself
for the separately authorized manual publish.

**After publishing**, resolve the exact production version UUID through
the Registry and save the successful source response as below. Compare it
with the retained file using `cmp`. Even a single newline difference stops
rollout. If the source cannot be verified, keep rollout on hold. A human
determines the cause and response, including formatting differences. Correct
published content in a new version. Verify the production default, resolved
CLI commit and runtime version as well. Record the release date, candidate
SHA, job links, hashes, byte comparison and decision in the release ticket.

## Rehearsal on 2026-12-17 (no publication)

GitHub's `v0.2.0` and `main` both resolved to
`69b8cca99089b2312d1e307d08692d4a4e7ee607`, the commit in #5608, journal
11597. The [package metadata](https://circleci.com/api/v3/orb/packages/26af9f81-68bc-4635-98ed-427127662ae6)
identified [version 0.2.0](https://circleci.com/api/v3/orb/versions/b1a4fd5c-2126-477f-9633-8d876c4c0753)
of `orbss/orb-lint`. Use a clean directory with the archived `src` from
that commit. The local Linux CLI reported `0.1.38646+f96353c (release)`.
The [Orb Tools pack script](https://github.com/CircleCI-Public/orb-tools-orb/blob/78fe512bb2b1355667ef0f53bb8e7518f519332c/src/scripts/pack.sh)
with the default paths runs the following pack command.

```bash
set -euo pipefail
mkdir -p dist registry
circleci orb pack --skip-update-check src >dist/orb.yml
version_id=b1a4fd5c-2126-477f-9633-8d876c4c0753
curl -fsS "https://circleci.com/api/v3/orb/versions/$version_id/source" -o registry/orb.yml
wc -c dist/orb.yml registry/orb.yml
sha256sum dist/orb.yml registry/orb.yml
cmp dist/orb.yml registry/orb.yml
```

| Unmodified input | Bytes | SHA-256 |
| --- | ---: | --- |
| Pack stdout | 4,238 | `b7fed7a0be5df784184eea0f1be9bf0b1cfda3ef2e5aa1a386c4614e3d8b51b5` |
| Registry production source (HTTP 200) | 4,238 | `b7fed7a0be5df784184eea0f1be9bf0b1cfda3ef2e5aa1a386c4614e3d8b51b5` |

`cmp` returned 0. Both results also match the historical 4,238-byte digest.
That earlier check compared development and production Registry sources.

A separate pack with CLI `1.23.0` on the same input produced 4,235 bytes
(SHA-256 `e6278eea5ba7f17f57edc5f09a4b383c9e3222911348361789343b762883d6d6`,
`cmp` exit 1). Key ordering, the type of the example's `usage.version` and
the final blank line differed. This is why the executor version is explicit.
Keep any mismatched path on hold until a human reviews the cause and comparison
method. Repeat the rehearsal when changing the packer. No normalization is
permitted. Neither rehearsal substitutes for the 0.3.0 post-publication check.
