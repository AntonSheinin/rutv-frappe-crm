# RuTV Frappe CRM

This repository contains RuTV's Frappe CRM customizations, the Docker image build, and the production deployment workflow. The original workspace move is recorded in the baseline commit.

## Repository layout

| Path | Contents |
| --- | --- |
| `rutv_crm_pipeline/` | App code, Frappe hooks, agreement templates, and schema for records retained from the completed migration. |
| `frontend/` and `deploy/frontend-files.json` | RuTV components, JavaScript and branding, with their destinations in the CRM app. |
| `deploy/patches/production.patch` | The effective RuTV changes to existing CRM and Frappe source files in the pinned upstream image. |
| `rutv_crm_pipeline/resources/` and `automation/` | Site schema, ten native automation definitions, and the generator for the automation fixture. |
| `tests/` and `tools/site/` | Local Node tests, upstream CRM frontend tests, and Bench checks and setup scripts. |
| `reference/` | Historical overlays and rollout scripts for parity review. Their original paths and the retired files are available in the baseline commit. The scripts here are reference material. |
| `Dockerfile` and `deploy/entrypoint.sh` | Build the customized CRM image and publish its baked assets when the containers start. |
| `docker-compose.yml` and `.env.example` | Compose configuration and example values for local validation. |
| `.github/workflows/deploy.yml` and `deploy/production.sh` | Manual GitHub Actions workflow and production deployment script. |

The one-time Bitrix migration tools and exports stay in the original workspace. The legacy schema and lookup used by existing Leads, Deals, and other records are retained in the app.

## Local checks

These commands render the Compose configuration, run source tests, and build the image locally. Compose uses the example site and storage names.

```sh
docker compose --env-file .env.example config --quiet
node --test tests/node/zadarma_audio.test.mjs
node tests/node/test_deal_calling.mjs frontend/zadarma.js frontend/ZadarmaNumber.vue
docker buildx build --load -t rutv-crm:local .
```

The Frappe checks in `tools/site/` require an isolated Bench site. Some create or modify records, so use disposable test data. The Vue tests in `tests/crm-frontend/` run in the matching upstream CRM frontend and require its dependencies and aliases.

## Git and deployment

Open **Actions → Deploy RuTV CRM → Run workflow** and run it on `main`. The workflow runs the Node source tests, builds the dispatched `main` commit from the upstream image pinned in `Dockerfile`, and publishes it to `ghcr.io/antonsheinin/rutv-frappe-crm`. After a successful push to GHCR, the deployment job uses that exact image digest. The workflow requires a manual launch. Runs dispatched from other branches skip both jobs.

Before the first production run, rehearse deployment and recovery using a build of the release source and a protected production backup restored to an isolated site. Disable outbound integrations and use test vault keys and records. Check the CRM workflows, workers, shared-volume assets and PWA upgrade, and rehearse migration failure and restoration.

In the GitHub repository, open **Settings → Secrets and variables → Actions**. Set `RUTV_DEPLOY_HOST` as a repository variable with the production SSH hostname or IP. Add `RUTV_DEPLOY_SSH_KEY` and `RUTV_DEPLOY_KNOWN_HOSTS` as repository secrets. The deploy key must be authorized for `anton` on `hetzner2`. The known-hosts entry must match the SSH host. GHCR uses the workflow's `GITHUB_TOKEN`. If the package was created separately, grant this repository Actions access.

The [production script](deploy/production.sh) reads `/home/anton/rutv-crm/.env` and uses the Compose files from the running stack in `/home/anton/frappe-crm`. It pulls the published digest, copies the active Compose override with the new image references, enters maintenance, backs up the site to `pipeline-release/backups/`, and runs `bench migrate` from the new image. It then switches `active-image.yaml` to the staged override and starts the application services. The repository's `docker-compose.yml` is available for local validation.

If a release fails after migration starts, the script reports the backup path, previous override, and migration container name. Confirm maintenance is enabled, the migration container has stopped, and the site schema is known before resuming the release or restoring the database and previous image together. The baseline Frappe patch adds missing managed site records. Use a new, explicit migration for future changes to already installed fields, layouts, permissions, or active automation flows.

## Clean-base source and site configuration

The pinned image is the exact clean Frappe CRM base used by the first RuTV rollout. It includes CRM 16.5.0, Frappe 16.61.0, and the frontend build dependencies. `deploy/build_overlay.py` applies the reviewed upstream patch, installs the RuTV app, and compiles the frontend once. The patch and file map reproduce 126 customized source and asset files, including changes to Frappe UI and the pinned `frappe-ui` dependency. The production comparison excluded generated HTML and type declarations, unused launch assets, and old Zadarma scripts. The three recovered first-generation patches are retained under `reference/recovered/`.

The site fixtures account for the six RuTV DocTypes, 81 RuTV fields including 17 automation fields, CRM stages and layouts, four public views, and ten native flows. Existing rows and flow activation are preserved. New flow definitions start disabled. Site-specific defaults, role assignments, permission overrides, notifications, private views, credentials, and customer records stay on the site. The import archive DocType and lookup are used by existing leads. The one-time importer and exports stay outside the image.
