# Changelog

## 0.3.0

### Upgrading from 0.2.0

Pin the Orb to `orbss/orb-lint@0.3.0` and omit `checker_ref`. The job
installs the CLI from the matching Git tag `v0.3.0`.

```yaml
version: 2.1

orbs:
  orb-lint: orbss/orb-lint@0.3.0

workflows:
  lint-orb:
    jobs:
      - orb-lint/lint
```

### Two new warnings

- **ORB-002** flags Registry references to `orbss/orb-lint` without a
  literal `x.y.z` version. A partial version such as `@0.3` or a pipeline
  parameter triggers the warning even if the parameter defaults to a full
  version. Orb Tools v12 can replace an alias during injection. The check
  skips that alias on the injecting route and still checks the others.
- **ORB-004** flags an explicit `checker_ref` on an orb-lint `lint` job,
  including a value that matches the release tag. This also covers jobs
  identified through [Orb Tools injection](docs/adr/0011-self-checks-and-input-diagnostics.md#orb-tools-v12-injection).

Warnings alone exit `0`. The existing `ORB-001` error still exits `1` when
active. If development tests need an explicit CLI revision, scope the
[ignore entry](docs/configuration-contract.md#file-format) to `ORB-004`
and the exact development file. Ignored findings remain visible in JSON.

### YAML errors can now fail a previously passing build

**INPUT-003** reports a YAML syntax error after a successful read and
UTF-8 decode. It applies to the CircleCI entry configuration, selected
local continuation files, and the matched pack's `@orb.yml` and
`jobs/lint.yml`. Fix the YAML in the reported file. Input diagnostics
cannot be ignored and cause exit `1` even when there are no active errors.
Read or decoding failures still use `INPUT-001`. Invalid or unreadable
`.orb-lint.yml` still uses `INPUT-002`.

The JSON schema stays at version 1. Consumers that enumerate
`diagnostics[].diagnostic` must allow `INPUT-003`. Inspect both
`findings` and `diagnostics` because independent checks can still report
findings in the same run. See the [exit code contract](docs/failure-model.md#exit-codes).
