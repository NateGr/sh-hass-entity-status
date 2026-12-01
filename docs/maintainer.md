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

To sample-test a branch before merging, set the branch manifest to a beta
version such as `1.0.13b1` and publish a manual tag and GitHub pre-release.
Readiness accepts beta versions so CI passes on the branch. A beta is an
unreleased test build: the release workflow can prepare stable releases or RCs
and run dry runs from a beta manifest, but does not publish betas. The ignored
beta version does not block the next release, which can have a lower version
than the beta. Prefer restoring the manifest before merging.

### Dry runs

`dry-run` validates without pushing or publishing. To test a change before
merging, run the workflow on the feature branch with `dry-run` enabled
(optionally with `prerelease`). It uses the same release script and validation
action on a candidate based on the branch, but does not use the release
environment or App credentials, push, or publish. Non-dry runs and recovery are
restricted to `main`. Private repositories may run dry runs, but production
releases require public visibility and HACS validation.

### Card packaging POC

The POC bundles `www/sh-entity-status-poc.js` inside the integration directory,
which HACS already installs. The integration depends on `frontend`, serves the
file through `async_register_static_paths`, and calls the supported
`frontend.add_extra_js_url` API with a content-hashed query parameter. No
Lovelace resource collection internals, separate plugin listing, npm build,
manual resource entry, or changes to users' dashboard configuration are needed.
Only the harmless POC module is loaded globally; it does not subscribe to data
or perform actions.

Static routes and extra modules have process lifetime. Registration is
single-flight across entries and is retained across entry reload/unload.
Upgrades require an HA restart and a browser page refresh, not a cache clear.
The displayed build ID should change when the JavaScript content changes.

To prepare a branch beta, follow **Beta test builds** above using a version
newer than the current stable release (for example `1.0.14b1` while stable is
`1.0.13`). Do not bump the manifest on main for the POC. Run shared validation
or a branch dry run before publishing; the normal release workflow only
publishes from main and uses RC versions, not branch betas.

Before deciding to ship the full card this way, record results for:

- Fresh HACS prerelease installation and manual integration-directory copy.
- Adding `type: custom:sh-entity-status-poc` to UI/storage and YAML dashboards
  without adding dashboard resources.
- Upgrading between two builds with different card content: restart HA, refresh
  the page, and confirm the new build ID without clearing browser caches.
- Entry reload, HA restart, and multiple configured entries without duplicate
  resource/route or custom-element errors.
- Removing the final entry and restarting after integration removal.
- Minimum supported HA and current HA, desktop/mobile, and light/dark themes.

Automated tests cover serving, registration deduplication, failure/retry, and
content-based URL changes. Real HACS installation, browser upgrade behavior,
and dashboard-mode coverage must also be recorded during beta testing; passing
unit tests alone does not close the packaging decision.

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
2. Restrict the `release` environment to `main`. Add a required reviewer only
   if manual approval is wanted.
3. Store the App client ID as environment variable `RELEASE_APP_CLIENT_ID` and
   the private key as environment secret `RELEASE_APP_PRIVATE_KEY`. Never
   commit or share the key.
4. Require the `Validate` CI check and pull requests for `main`; let the App
   bypass that ruleset so it can push validated release commits.
5. Protect `main` from deletion and force pushes without an App bypass, and
   protect `v*` tags from updates and deletion while allowing release tag
   creation. Review existing rules and bypass actors first.

Actions are pinned to commits, but their wrappers may run mutable upstream
container images. A dry run does not exercise App token creation, the push or
publication; after a controlled release, verify the release/tag SHA and
installation in HACS.
