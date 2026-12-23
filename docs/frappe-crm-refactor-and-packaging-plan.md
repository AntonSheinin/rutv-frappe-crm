# RuTV Frappe CRM cleanup and Git repository plan

Create the dedicated local RuTV Frappe CRM project and Git repository at `/rutv/rutv-crm`, which resolves on this workstation to `D:/Private/Python/rutv/rutv-crm`. Move the needed CRM files there from `D:/Private/Python/agent-folder`, remove verified redundant code and assets in the new repository, and leave a reviewed source baseline for continued development with Git and GitHub.

**Scope.** Work on local copies only. This phase ends with clean source, local Git commits, a versioned Dockerfile and Compose definition for future deployment, and a record of the checks and remaining work. Image builds and tags, product releases, activating GitHub Actions, and deployment are future work. Production servers and integrations stay outside the scope. GitHub hosting, remote creation, and pushes require separate authorization.

## 1. Create the local repository and capture a baseline

1. Create `D:/Private/Python/rutv/rutv-crm` under the existing RuTV projects directory. Initialize Git on `main` inside `rutv-crm` and confirm it is the Git root. Use that directory for all project files and subsequent cleanup.
2. Inventory the RuTV app, frontend, templates, automation definitions, tests, plan, and deployment references in `D:/Private/Python/agent-folder`. Record the selected source and destination paths before moving anything. Check that they resolve inside the intended directories and that no destination would be overwritten. Move the selected files, preserving relative paths where needed for the baseline, then verify the destination contents before staging. If interrupted, reconcile the remaining paths against the inventory before resuming. Leave unrelated projects, private data, one-time migration materials, and unclassified files in the original workspace. Create `.gitignore` and `.dockerignore` before staging the baseline, retain dependency lockfiles and example configuration, and stage explicit paths.
3. Keep the one-time Bitrix importer, exports, backfills, and source data outside the repository. Before the baseline commit, move the import-record constant used by Lead conversion out of the importer and into a runtime module. Preserve the existing DocType identifier, lookup and any schema definitions still required by active code. Check for dangling references in runtime code, hooks and Docker source files after the exclusion.
4. Review the staged files for secrets and unintended data, then make a baseline commit before general cleanup. Record where the files came from, the minimal compatibility edits needed to exclude one-time tooling, and behaviors that cannot be confirmed from the local copies.

### Required ignore files

| File | Coverage to verify |
| --- | --- |
| `.gitignore` | Exclude local environment files except committed examples, private site configuration, credentials and keys, customer and payment data, backups, one-time migration materials, local data directories, dependency and tool caches, image archives, and generated output. Verify that source assets, tests, dependency lockfiles, approved fixtures, `.env.example`, `README.md`, and `CHANGELOG.md` remain trackable. |
| `.dockerignore` | Place it at the selected build-context root. Exclude `.git`, private inputs and data, backups, one-time migration tooling, image archives, local dependencies and caches, and build artifacts the Dockerfile regenerates. Check that every file required by the Dockerfile's `COPY` or `ADD` instructions remains available. If a Dockerfile-specific ignore file is introduced later, verify the exclusions against the effective rules for that build. |

Test both sides of the ignore rules with harmless representative filenames. Use Git's ignore check and review the staged paths before committing. Review the Docker rules against the planned build context and record any checks that require a future image build.

## 2. Remove redundant code and assets

| Area | What to review and preserve |
| --- | --- |
| Python and app setup | Compare `frappe-rollout/app` against the older agreement and lead-layout copies. Check imports, Frappe hooks, dynamic calls, site setup references, and supported upgrade paths before removing anything. Preserve app and schema identifiers and behavior used by existing sites. |
| Frontend and assets | Check Vue imports, routes, templates, runtime asset paths, and Dockerfile copy steps. Remove duplicate or orphaned components, styles, images, fonts, and generated output where the evidence supports removal. Preserve assets used by the RuTV interface, agreements, and Zadarma. |
| Site features | Preserve all existing RuTV automations, custom fields, Lead and Deal statuses and boards, payments, agreements, vault behavior, and Zadarma. The workspace includes ten native flows and 17 fixture custom fields, plus app hooks and additional schema setup. Use these as an inventory starting point and keep definitions with unresolved active use. |
| Deployment leftovers | Trace the historical Dockerfiles, wrappers, and patch scripts before retiring any copy. Some revisions inherit changes from earlier images or copy files across branches. Keep the references needed to reproduce or explain behavior and document the remaining consolidation work for a future single-Compose deployment. |

For each removal, record the obsolete path, its replacement where applicable, and the evidence that current behavior is preserved. Keep cleanup commits focused so each can be reviewed or reverted. Keep files whose use cannot be verified locally and record what evidence is missing.

### Consolidate and retire redundant folders

Apply these decisions in `/rutv/rutv-crm` after the selected files have moved. Use the baseline commit and files left in the original workspace as references during cleanup.

| Existing folder | Planned disposition |
| --- | --- |
| `frappe-rollout/` | Use `app/` and `ui/` as the primary sources. Move retained app code, assets, tests, and deployment references into the repository's documented locations. Retire the catch-all rollout folder once its retained files have destinations and references are updated. |
| `frappe-lead-layout/` | Keep one copy of each active customization. Before retiring the older folder, verify the Lead address dialog, Contact creation, inline Contact creation from a Deal, and Deal totals against the retained source or an available local reference. Preserve any older patch still needed or whose replacement cannot be verified. |
| `frappe-agreement/` | Compare the older agreement templates, scripts, and setup with their rollout equivalents. Consolidate any unique behavior into the retained agreement code. Retire the older folder after verifying PDF generation, the form action, and email behavior with local test inputs. |
| `frappe-automation/` | Keep the automation generator and any definitions or fixtures still used by setup or verification. Consolidate their location only after updating references. |
| Bitrix export and diagram folders, `.diagram-tools/`, and `output/` | Leave unrelated migration history, tooling, and generated outputs outside the new repository. Treat assets that active CRM code references as retained source and move those individually. |

Record each folder's outcome and any exceptions. Before removing a tracked folder, check runtime imports, Frappe hooks, frontend paths, test references, and Docker build inputs for references to the old path. Confirm that a clean checkout uses the retained paths and that any unresolved historical references remain documented.

## 3. Version the Docker and Compose files for future GitHub Actions deployment

| File | Deliverable for this phase |
| --- | --- |
| `Dockerfile` | Track one intended CRM build recipe using `rutv-crm` as its build context, with the RuTV app, assets, and known dependency pins. It must not require files from `agent-folder`. Document any base revision or inherited dependency that still needs verification. Keep historical recipes as references where they explain retained behavior. |
| `docker-compose.yml` | Track the single fixed definition for the live production stack. Use the release image for the CRM services and preserve existing database and site storage. Declare existing Docker volumes as external with explicit names, or use validated existing mounts or database endpoints. Keep new-site setup and restore jobs behind separate explicit invocations. |
| `.dockerignore` and `.env.example` | Keep the build context limited to the required source and assets. Document deployment variables with example values and secret references. Exclude real credentials, site data, backups, and the one-time Bitrix migration. |

### Fixed production deployment directory

Use `/home/anton/rutv-crm` on `hetzner2` as the fixed production deployment directory. The GitHub workflow calls its restricted SSH launcher with the published GHCR image digest and streams the Compose file and deployment script from the same commit. The launcher validates the files against the server settings before installing them and handing off to the deployment script.

Provision the SSH launcher, `.env`, and the initial `release.env` in the fixed directory at cutover. Keep environment settings in the server's `.env`. GitHub Actions installs `production.sh` and `docker-compose.yml` on every release, and the deployment script maintains `release.env`. Build the production Compose definition from these inputs used by the currently running stack.

- `upstream/compose.yaml` and the `compose.mariadb.yaml`, `compose.mariadb-secrets.yaml`, `compose.redis.yaml`, and `compose.noproxy.yaml` files in `upstream/overrides/`.
- `pilot.yaml`, `images.lock.yaml`, and the override selected by `pipeline-release/active-image.yaml` at cutover.

Keep Compose project `frappe-crm` and preserve MariaDB, both Redis services, and `configurator` in the fixed definition. As a one-time cutover check, compare the rendered definition with the live project and verify service settings, dependency wiring, ports, the sites and database volumes, the network, the vault mount, and secret file paths. Keep credentials outside version control. Seed `release.env` with the image reference verified against the running backend's image ID, and keep that image available as the first rollback target. Use `release.env` as the sole source of the active CRM image. Existing Docker data stays at its current locations.

Routine deployment renders the uploaded Compose file before replacing the installed one and writes release and recovery state at predefined paths. The full comparison with the live stack belongs to cutover. Directory provisioning and changes to the SSH launcher belong to server maintenance.

At cutover, rename the existing MariaDB container from `frappe-crm-db-1` to `rutv-crm-db-1` using `docker container rename`. Verify the same container ID, health, data volume, and access through the `db` network alias before the first release. Keep the Compose service and project labels so both the deployed application and server backup procedures can still locate the database.

### Routine production deployment sequence

Run one production deployment at a time. Use a GitHub Actions concurrency group that lets an active run finish. The SSH launcher takes an exclusive `flock` on `.deploy.lock` before validating and installing files, and hands the lock to the deployment script through cleanup. Use the same lock for manual recovery.

Accept a short CRM outage during deployment. Host Nginx proxies the CRM and Zadarma webhook to `127.0.0.1:8185`. Preserve that binding when changing the deployment directory. If the binding changes in a future cutover, update both Nginx upstreams, run `nginx -t`, reload Nginx, and verify the public routes. Requests may receive a proxy error while the CRM frontend is stopped.

1. Push the commit to GitHub's `main` branch and run **Deploy RuTV CRM** to publish and deploy that commit. A push alone leaves production untouched.
2. Build the image from the pinned upstream base using the tracked `Dockerfile`, with the RuTV customizations and compiled frontend baked in. Publish it to GHCR under a tag containing the source commit and run identifier. Keep the OCI revision label for traceability. Remove the source revision, workflow run number, run attempt, and registry username from the deployment arguments.
3. Validate the digest-pinned image reference and the production target. Pull the image before taking the CRM offline. The deploy job supplies its short-lived, read-only GHCR credential over SSH for a temporary Docker login.
4. Write `recovery.env` atomically with the shutdown phase, site, previous image, candidate image, and designated migration container name. Stop the frontend, websocket, and scheduler, then stop the backend container and its flow server. Gracefully drain the workers so their active jobs can finish. If they cannot finish within the configured shutdown period, abort before migration.
5. Record the migration phase and run `bench migrate` once in the named one-off container. Override `RUTV_CRM_IMAGE` with the candidate digest for that command only. Use `--no-deps --pull never` and wait for the container's exit status.
6. After migration succeeds, record the activation phase and write the candidate image to `release.env`. Recreate only the named CRM web services with `--no-deps` and check the API and frontend assets. Start the RuTV flow server in the new backend using `bench flow-server start` and confirm it is running with `bench flow-server status`. Start only the named workers and scheduler with `--no-deps` and verify that they are running. Public requests resume when the frontend starts. Retain the previous image reference for recovery.
7. Once migration and all activation checks succeed, remove the migration container and clear `recovery.env`. Report any cleanup failure and keep the healthy release online. If migration or activation fails, attempt to stop the migration container and CRM services. Keep the recovery record and any remaining migration container for inspection.

Document the registry location, production access, secret references, and rollback procedure when implementing the workflow. Use separate job-scoped GitHub tokens to publish and pull the image. Pass the pull credential over SSH standard input and remove the temporary Docker configuration after the pull. Use the explicit rollback path for an intentional downgrade.

### Remove the old deployment files after cutover

After the first healthy release from the fixed directory, verify that routine deployment and image rollback both use `docker-compose.yml` and `release.env`. Check operator commands and scheduled jobs for references to the old setup. Then remove the retired `crm-compose` wrapper, the unused upstream Compose files and overrides, `pilot.yaml`, `images.lock.yaml`, the obsolete image overrides and `active-image.yaml` symlink, the old deployment lock file, unused maintenance-page files, and the superseded `.env` after confirming each has no remaining consumer. Remove references to those paths from the workflow, script, and operator documentation.

Limit cleanup to confirmed unused deployment files. Preserve the active Nginx configuration, live vault and secret files, Docker volumes and networks, the previous image needed for rollback, and any backup files still needed for recovery. The old directory can be removed if it is empty after cleanup.

### Production database safeguards for the future workflow

1. **Fail before changing production if the target cannot be confirmed.** Keep one CRM instance on the production server. Use the production values verified at cutover. Before stopping services, check the fixed files, running backend image, site and database mounts, database container name, image and health, network, and site database host. Confirm the RuTV app is installed through a read-only site check. The deploy job must have no fallback that initializes a fresh site or creates replacement volumes.
2. **Limit the deploy job to application updates.** Keep the running database service, version, data volume, and credentials in place. Block changes to database or site mounts in a routine deploy. Use a server-side deployment entry point that can pull and recreate only the approved application services. Exclude volume removal or pruning, database initialization, database restore, fresh-site creation, and database engine upgrades from that entry point. Keep any change of database or storage in a separate authorized maintenance procedure.
3. **Use the server's backup and recovery process.** The server manages database and site file backups, configuration and key recovery, and retention. Rehearse restoration with an approved isolated copy before enabling production deployment.
4. **Run schema changes as an explicit step.** Keep migrations out of ordinary container startup. For releases that change schema or site data, rehearse the exact migration against a representative local copy and verify record counts, links, and key business records. After the CRM services are stopped, run one approved migration against the identified site. If migration fails, leave the CRM services stopped for recovery. Destructive schema or data changes require a separate reviewed procedure.
5. **Distinguish image rollback from data recovery.** If the old image is compatible with the existing schema and data, roll back just the application. After an incompatible migration, keep the CRM services stopped while deciding between a forward fix and a verified restore. A restore requires separate approval and a plan to reconcile writes and external events after the backup.
6. **Keep release activation recoverable.** Once shutdown begins, any failure before migration starts must attempt to restart the previous CRM services and flow server using the current `release.env`. Report any failed restart. Clear the shutdown record after the previous release is healthy. Record activation and update `release.env` atomically after a successful migration. Serve the assets baked into the selected image using the pre-provisioned layout. If `recovery.env` or the migration container exists when a deployment starts, stop before touching services. During recovery, verify the migration container, running services, image, and schema.

Before enabling production deployment, rehearse adoption of the fixed Compose definition and both routine and schema-changing updates in isolated local projects. Verify that records and files persist and that migration uses the candidate image. Rehearse server backup restoration, concurrent invocation, a worker drain timeout, a failed recovery-record write, migration failure, an SSH disconnect during migration, interruption before updating `release.env`, and failures starting the flow server, workers, or scheduler. Verify that a cleanup failure leaves a healthy release online. Confirm the production storage mapping during separately authorized setup.

Render `docker-compose.yml` with disposable environment values without starting services. Check that production storage and credentials are required inputs and that examples cannot select production by default. Inspect the Dockerfile's build context and file references from a clean checkout. Every referenced local file must be present, or the recipe must document how it is generated during the future build. Record unknown upstream pins, missing local runtime dependencies, and checks that require an image build or deployment as pending. Keep any cleanup candidate that depends on those checks until it can be verified.

## 4. Create the README and changelog, then verify the GitHub handoff

1. Create a root `README.md` that explains the RuTV CRM scope, repository layout, local prerequisites and test commands, configuration examples and secret handling, and the GitHub development workflow. Document the intended manual `main` deployment and which deployment steps are still pending verification.
2. Create a root `CHANGELOG.md` with an `Unreleased` section. Record actual cleanup and repository or deployment-file changes as they land, including removals that affect maintainers. Add versioned sections when releases are made in the future.
3. Run relevant existing Python and JavaScript checks locally, along with import and asset-reference checks for the files changed. Use test inputs or local substitutes for integrations. Record the exact checks and any coverage gaps.
4. Confirm a clean checkout contains the intended source, tests, documentation and ignore files, and that the working tree is clean. Review the baseline and cleanup commits for confidential files before any future push.

**Done when** `/rutv/rutv-crm` is the Git root, the selected CRM files have moved there, and the baseline and cleanup commits are traceable. Redundant folders supported by the checks are retired with exceptions documented. `README.md`, `CHANGELOG.md`, `.gitignore`, `.dockerignore`, `.env.example`, `Dockerfile`, `docker-compose.yml` and the future CI/CD handoff are tracked in that repository.

This completion check applies to local source work. Proving full runtime parity, building the production image, and enabling GitHub Actions require their own verification and authorization.
