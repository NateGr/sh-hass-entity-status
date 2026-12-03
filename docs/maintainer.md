# Maintainer Guide

## Supported Baseline

The integration supports Home Assistant 2026.9.0 or newer, declared in
`hacs.json`. CI uses Ubuntu 24.04 and Python 3.14.2 with two isolated fixture
environments:

- **Minimum** (`requirements_test.txt`): the declared minimum Home Assistant.
  Excluded from Dependabot; update its plugin, pytest, pytest-asyncio,
  pytest-cov and pytest-socket together only when intentionally changing the
  minimum.
- **Latest** (`requirements/latest/requirements.txt`): the newest Home
  Assistant version supported by the fixture plugin. Dependabot proposes
  updates; merge only after both suites pass.

Validation checks that the installed Home Assistant matches `hacs.json`, so
changing the minimum without updating its stack fails. When changing the
minimum, keep setup-python, Ruff, test requirements, HACS metadata and user
documentation aligned. Each environment runs the full suite and requires at
least 80% integration-only line coverage; mypy and Ruff run once.

Runtime files belong in `custom_components/sh_entity_status`. HACS installs
from tagged repository files; there is no ZIP release.

## Validation

CI and releases share `.github/actions/validate` (readiness, Ruff, mypy, tests
on both stacks, hassfest, and HACS for public repositories). Run locally:

```bash
python scripts/release.py check --require-integration
```

The readiness check verifies integration files, manifest and HACS metadata,
the minimum Home Assistant version in `hacs.json`, a matching `homeassistant`
pin in `requirements_test.txt`, and integration tests. Keep
`tool.smarthass.integration-ready = true` only while these pass.

## Releases

Run **Actions → Release → Run workflow** on `main`. Inputs: `bump`
(patch/minor/major), optional `version`, `prerelease`, `dry-run` and
`recover-version`.

1. `prepare` (protected by the `release` environment) freezes `main`, picks the
   next version above the higher of the stable manifest version and published
   stable releases, and creates a local commit changing only `manifest.json`,
   with a `SmartHass-Release: X.Y.Z` trailer. A beta manifest is ignored; if
   the manifest is beta and there are no published stable releases, the baseline
   is `0.0.0`.
2. The candidate is validated with the shared validate action.
3. A short-lived GitHub App token atomically pushes the commit and annotated
   `vX.Y.Z` tag, aborting if `main` moved during validation.
4. `publish` verifies the tag still points at the validated commit and creates
   the GitHub release with generated notes.

If publishing fails after the tag exists, rerun with `recover-version` set (no
bump); `scripts/release.py recover` re-verifies the tagged commit.

### Prereleases

Select `prerelease` for a tester version such as `1.0.12rc1`, then `rc2`.
Leave `version` blank to use the bump, or enter the stable target (`1.0.12`,
not the `rc` suffix). The workflow validates a separate candidate, pushes only
its tag and publishes a GitHub prerelease. It does not update `main` or the
latest stable release. Testers enable HACS's **Pre-release** switch; the
prerelease must be newer than the latest stable release to be offered. See
[Home Assistant's prerelease guide](https://contributors.home-assistant.io/marketplace/guides/releases/#pre-releases).
To recover, pass the full version (for example `1.0.12rc1`) to
`recover-version`.

### Beta test builds

Run **Actions → Release** on any branch other than `main` (leave `dry-run`
disabled; `prerelease` is ignored there). A non-main run is always a beta. On
`main`, `prerelease` still publishes an RC and an unchecked run publishes a
stable release.

The workflow picks the next stable version from `bump`/`version` plus the next
free `bN` (for example `1.1.2b1`, then `1.1.2b2`), writes it into the manifest
only inside a local release commit whose parent is the branch commit, validates
that commit, pushes only its annotated tag and publishes a GitHub prerelease
(not latest). The branch is never modified, so there is nothing to merge and
the manifest on the branch does not need editing. Betas are ignored when
calculating the next stable release baseline. Testers enable HACS's
**Pre-release** switch.

If the tag push succeeds but publication fails, rerun the workflow on the same
branch commit with `recover-version` set to the full beta version (for example
`1.1.2b1`). Recovery resumes only an annotated tag whose manifest-only release
commit sits directly on the current branch commit, then publishes the
prerelease; a compatible existing prerelease is reported as already published.
Tags that are lightweight or point elsewhere, drafts, non-prerelease releases,
or a branch that has since advanced are rejected and need manual maintainer
resolution. Rerunning without `recover-version` after the branch moves creates
the next `bN` instead. Never move or delete a pushed beta tag to force a retry.

### Dry runs

`dry-run` validates without pushing or publishing. To test a change before
merging, run the workflow on the feature branch with `dry-run` enabled. It uses
the same release script and validation action on a candidate based on the
branch, but does not use either release environment or App credentials, push,
or publish. Non-dry branch runs are always beta prereleases; stable releases, RCs
and non-beta recovery remain restricted to `main`. Private repositories may run dry
runs, but production releases require public visibility and HACS validation.

### Bundled dashboard card

The card bundles `www/sh-entity-status-card.js` inside the integration directory,
which HACS already installs. The integration depends on `frontend` and `http`, serves
the file through `async_register_static_paths`, and calls the supported
`frontend.add_extra_js_url` API with a content-hashed query parameter. No
Lovelace resource collection internals, separate plugin listing, npm build,
or manual resource entry is needed. The module is loaded globally and registers
the custom card; data and actions are used only when a card is present.

Static routes and extra modules have process lifetime. Registration is
single-flight across entries and is retained across entry reload/unload.
Upgrades require an HA restart and a browser page refresh, not a cache clear.
The dashboard action uses the configured label and requires admin access for
user-initiated requests. Run `npm ci && npm test` for the card interaction tests.
The browserless tests supplement, but do not replace, real HA dashboard checks.

Both fixture environments pin the matching `home-assistant-frontend` package
because integration setup now loads `frontend`. Keep that pin aligned with the
frontend requirement in the respective Home Assistant package when updating
the fixture stack.

## Home Assistant Compatibility Monitoring

CI runs weekly and compares the newest stable Home Assistant on PyPI, the
version pinned by the newest fixture plugin, and the configured latest plugin.
The update-check job fails if the plugin lags Home Assistant, a plugin update
is unapplied, or metadata cannot be verified. That is a compatibility gap, not
evidence the integration is broken; the pinned test jobs still run. Check the
scheduled run logs and Dependabot PRs; GitHub notification settings determine
how failures reach maintainers.

## Stale Issues and Pull Requests

The stale workflow runs weekly on Monday at 03:00 UTC. It marks issues and pull
requests stale after 60 days of inactivity and closes them after another 14
days without activity. The `pinned` and `security` labels exempt both issues
and pull requests. This auto-close policy matches Chore Tracker; do not
manually run it without authorization.

## GitHub Setup

Configure hosting settings separately from the repository files. Pushes made
with `GITHUB_TOKEN` cannot bypass branch protection, so releases use a GitHub
App token.

1. Install the release App only on `NateGr/sh-hass-entity-status` with
   **Contents: read and write** and required metadata access. Avoid
   administration or workflow permissions.
2. Limit the `release` environment's deployment branches to `main`. Create a
   separate `beta-release` environment with **No restriction** on deployment
   branches and tags so any branch name can publish a beta. Configure it before
   running the workflow: GitHub can otherwise create a missing environment
   without protection rules or secrets. Require reviewers for both environments
   and enable "prevent self-review" if others can approve. Before approving a
   beta, review the selected branch's workflow and all scripts and actions it
   invokes, and limit who can push branches.
3. Configure both environments with the App client ID as environment variable
   `RELEASE_APP_CLIENT_ID` and the private key as environment secret
   `RELEASE_APP_PRIVATE_KEY`. Never commit or share the key or store it as a
   repository secret. The separate beta environment does not limit the App or
   workflow token to beta releases: they have repository write access. Only
   approve trusted branch code.
4. Require the `Validate` CI check and pull requests for `main`; let the App
   bypass that ruleset so it can push validated release commits.
5. Protect `main` from deletion and force pushes without an App bypass, and
   protect `v*` tags from updates and deletion while allowing release tag
   creation. Review existing rules and bypass actors first.

Actions are pinned to commits, but their wrappers may run mutable upstream
container images. A dry run does not exercise App token creation, the push or
publication. After configuring the environments, perform a controlled beta
publication and recovery on the same trusted branch commit; verify the
release/tag SHA and installation in HACS.
