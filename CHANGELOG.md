# Changelog

## Unreleased

### Added

- Created a dedicated local Git repository and recorded the reviewed CRM source baseline.
- Added a Dockerfile, externally scoped Compose definition, safe example inputs, and a manual GitHub Actions deployment handoff.

### Changed

- A single manual run on `main` now builds RuTV CRM from the pinned upstream image, publishes it to GHCR, and deploys that exact digest after migrating the production site.
- Fixed-directory deployments use repository SSH settings and a temporary read-only registry login. The cutover preserves the existing Nginx upstream.
- Each deployment validates and installs the Compose file and deployment script from the same commit as the image. Production settings stay in the server's `.env`.
- Set the production MariaDB container name to `rutv-crm-db-1` for the fixed-directory cutover.
- Organized active app code, frontend assets, automation definitions, tests, and site tools separately from historical overlays.
- Preserved the legacy runtime schema and Lead conversion lookup independently of the completed Bitrix migration.
- Consolidated the established PWA patch sequence into one intended build recipe. The CRM shell patch uses the Zadarma hooks already defined by the app.

- Folded the Deal-linking and callable-number changes from the historical frontend overlays into the retained Zadarma number component.

### Fixed

- Deployments stop the backend container directly to shut down the flow server.
- Seed the frontend asset link on new sites volumes. CRM containers can start concurrently without rewriting the shared link.
- Serialize production deployments in GitHub Actions and on the host. Record deployment progress and the named migration container for recovery after an interruption.

### Removed

- Removed historical CRM overlays and rollout recipes from the working tree. These files remain available in Git history.
- Removed completed site rollout scripts and the obsolete payment-recipient migration. Kept the contact address and deal automation checks as verification tools.
- Removed the separate image promotion step and post-build image smoke tests.
- Removed deploy-time backups. The server owns production backup and restore.
- Retired the r50 Deal status measurement component and patch. The r51 rollout restored the earlier Contact pages, installed the replacement width handling, and removed that component.
- Retired the earlier agreement verification script that required the removed print format and retired agreement API. The current agreement smoke checks are retained under `tools/site/`.
- Left the one-time Bitrix importer and migration materials outside the repository.
