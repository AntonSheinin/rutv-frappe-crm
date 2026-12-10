# Changelog

## Unreleased

### Added

- Created a dedicated local Git repository and recorded the reviewed CRM source baseline.
- Added a Dockerfile, externally scoped Compose definition, safe example inputs, and a manual GitHub Actions deployment handoff.

### Changed

- A single manual run on `main` now builds RuTV CRM from the pinned upstream image, publishes it to GHCR, and deploys that exact digest after backing up and migrating the production site.
- Deployment credentials now use GitHub repository variables and secrets.
- Organized active app code, frontend assets, automation definitions, tests, and site tools separately from historical overlays.
- Preserved the legacy runtime schema and Lead conversion lookup independently of the completed Bitrix migration.
- Consolidated the established PWA patch sequence into one intended build recipe. The CRM shell patch uses the Zadarma hooks already defined by the app.

- Folded the Deal-linking and callable-number changes from the historical frontend overlays into the retained Zadarma number component.

### Fixed

- Publish the shared frontend asset link atomically so CRM containers can start concurrently.
- Keep each deployment backup in its own directory so a retry cannot mix backup files from separate attempts.

### Removed

- Removed the separate image promotion step and post-build image smoke tests.
- Retired the r50 Deal status measurement component and patch. The r51 rollout restored the earlier Contact pages, installed the replacement width handling, and removed that component.
- Retired the earlier agreement verification script that required the removed print format and retired agreement API. The current agreement smoke checks are retained under `tools/site/`.
- Left the one-time Bitrix importer and migration materials outside the repository.
