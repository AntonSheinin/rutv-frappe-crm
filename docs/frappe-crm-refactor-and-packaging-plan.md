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
| `docker-compose.yml` | Track one production-target Compose definition for the RuTV CRM stack. Accept the image reference selected by the deploy action and use it for every service running RuTV application code. Reference the existing production database and site storage. Declare existing Docker volumes as external with explicit names, or use validated existing mounts or database endpoints. Keep new-site setup and restore jobs behind separate explicit invocations. Mark what still needs deployment testing. |
| `.dockerignore` and `.env.example` | Keep the build context limited to the required source and assets. Document deployment variables with example values and secret references. Exclude real credentials, site data, backups, and the one-time Bitrix migration. |

### Future production deployment sequence

1. Commit the changes locally.
2. Push the commit to GitHub's `main` branch. A push by itself leaves production untouched.
3. Manually run the GitHub Actions **Deploy** workflow for `main`. The workflow should reject deployment from another branch and record the `main` commit selected when the run starts.
4. Build the Frappe CRM image from that commit using the tracked `Dockerfile`. Bake in all RuTV customizations and compiled assets. Tag the image with the commit SHA. If that tag is already published, reuse the existing image or stop the run. Never overwrite a tag that production or rollback could reference.
5. Push the image to a registry that the production server can pull from. If `docker-compose.yml` changed, stage the matching file on the server for preflight before making it active. The updated application assets travel inside the image.
6. On the production server, lock deployment, stage and validate the Compose definition and pull the image before entering maintenance. Apply the database safeguards below, then recreate only the named CRM services from the selected image. Apply any required migration with traffic and background work paused. Activate the matching assets, run health checks, and only then resume workers, webhook intake and traffic. Record the deployed commit and keep the previous Compose configuration, image tag and asset set available for rollback.

Document the registry location, production access, secret references, and rollback procedure when implementing the workflow. Keep production credentials in GitHub Actions repository secrets or on the server. Use a server-side lock that covers the complete activation, including retries and operator-initiated runs. Reject a stale run that would replace a newer deployment. Use the explicit rollback path for an intentional downgrade.

### Production database safeguards for the future workflow

1. **Fail before changing production if the target cannot be confirmed.** Document the existing Compose project name, RuTV site name, database identity and endpoint, and actual site and database storage. Use explicit production values from the host. Compare the rendered Compose configuration with the existing mounts and database, and verify the target through a read-only check against the existing site and known records. Abort if storage is missing, empty, or different, or if the database identity or version fails validation. The deploy job must have no fallback that initializes a fresh site or creates replacement volumes.
2. **Limit the deploy job to application updates.** Keep the running database service, version, data volume, and credentials in place. Block changes to database or site mounts in a routine deploy. Use a server-side deployment entry point that can pull and recreate only the approved application services. Exclude volume removal or pruning, database initialization, database restore, fresh-site creation, and database engine upgrades from that entry point. Keep any change of database or storage in a separate authorized maintenance procedure.
3. **Take and verify a recoverable backup before applying the release.** Back up the existing database and site files, and ensure the matching site configuration and decryption keys can be recovered. Store the backup outside the deployment and data volumes. Verify the backup completed and is readable, and rehearse restoration with an approved local copy before enabling production deployment. If backup verification fails, leave the current release running.
4. **Run schema changes as an explicit, serialized step.** Keep migrations out of ordinary container startup. For releases that change schema or site data, rehearse the exact migration against a representative local copy and verify record counts, links, and key business records. Use a maintenance window to stop writes and drain workers, confirm a backup taken after writes are paused, then run one approved migration against the identified site. A failed migration keeps traffic and workers gated for recovery. Destructive schema or data changes require a separate reviewed procedure.
5. **Distinguish image rollback from data recovery.** If the old image is compatible with the existing schema and data, roll back just the application. After an incompatible migration, keep the site gated while deciding between a forward fix and a verified restore. A restore requires separate approval and a plan to reconcile writes and external events after the backup.
6. **Keep release activation recoverable.** Preserve the active Compose configuration until the candidate passes preflight. During activation, prevent the old and new app versions from serving traffic or processing jobs together. Publish generated assets to a release-specific location and switch the active asset reference without overwriting site files. If a run is interrupted, keep the site in maintenance until the operator verifies which image and schema are active and explicitly resumes deployment or recovery.

Before enabling production deployment, rehearse adoption of the consolidated Compose definition and both routine and schema-changing updates in isolated local projects. Verify that records and files persist through the first adoption and subsequent updates. Test wrong or missing storage, failed backup and migration, a stale run, and interruption between application and asset activation. Confirm that publication and deployment remain disabled until these checks pass and the production storage mapping is verified during separately authorized setup.

Render the Compose definition locally with `.env.example` inputs without starting services. Check that production storage and credentials are required inputs and that examples cannot select production by default. Inspect the Dockerfile's build context and file references from a clean checkout. Every referenced local file must be present, or the recipe must document how it is generated during the future build. Record unknown upstream pins, missing local runtime dependencies, and checks that require an image build or deployment as pending. Keep any cleanup candidate that depends on those checks until it can be verified.

## 4. Create the README and changelog, then verify the GitHub handoff

1. Create a root `README.md` that explains the RuTV CRM scope, repository layout, local prerequisites and test commands, configuration examples and secret handling, and the GitHub development workflow. Document the intended manual `main` deployment and which deployment steps are still pending verification.
2. Create a root `CHANGELOG.md` with an `Unreleased` section. Record actual cleanup and repository or deployment-file changes as they land, including removals that affect maintainers. Add versioned sections when releases are made in the future.
3. Run relevant existing Python and JavaScript checks locally, along with import and asset-reference checks for the files changed. Use test inputs or local substitutes for integrations. Record the exact checks and any coverage gaps.
4. Confirm a clean checkout contains the intended source, tests, documentation and ignore files, and that the working tree is clean. Review the baseline and cleanup commits for confidential files before any future push.

**Done when** `/rutv/rutv-crm` is the Git root, the selected CRM files have moved there, and the baseline and cleanup commits are traceable. Redundant folders supported by the checks are retired with exceptions documented. `README.md`, `CHANGELOG.md`, `.gitignore`, `.dockerignore`, `.env.example`, `Dockerfile`, `docker-compose.yml` and the future CI/CD handoff are tracked in that repository.

This completion check applies to local source work. Proving full runtime parity, building the production image, and enabling GitHub Actions require their own verification and authorization.
