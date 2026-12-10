# RuTV Frappe CRM

RuTV's local source repository for the Frappe CRM customizations. The repository tracks the application source, deployment definitions, and historical references needed to verify the rollout. The original workspace move is recorded in the baseline commit.

## Repository layout

| Path | Contents |
| --- | --- |
| `rutv_crm_pipeline/` | App code, Frappe hooks, agreement templates, and schema for records retained from the completed migration. |
| `frontend/` and `deploy/frontend-files.json` | RuTV components, JavaScript and branding, with their destinations in the CRM app. |
| `deploy/patches/production.patch` | The effective RuTV changes to existing CRM and Frappe source files in the pinned upstream image. |
| `rutv_crm_pipeline/resources/` and `automation/` | Site schema, ten native automation definitions, and the generator for the automation fixture. |
| `tests/` and `tools/site/` | Local Node tests, upstream CRM frontend tests, and Bench checks and setup scripts. |
| `reference/` | Historical overlays and rollout scripts for parity review. Their original paths and the retired files are available in the baseline commit. The scripts here are reference material. |
| `Dockerfile`, `docker-compose.yml`, `.env.example` | Source files for the future build and deployment. |

The one-time Bitrix migration tools and exports stay in the original workspace. The legacy schema and lookup used by existing Leads, Deals, and other records are retained in the app.

## Local checks

These commands render configuration or run offline checks. Compose uses the example site and storage names.

```sh
docker compose --env-file .env.example config --quiet
node --test tests/node/zadarma_audio.test.mjs
node tests/node/test_deal_calling.mjs frontend/zadarma.js frontend/ZadarmaNumber.vue
docker buildx build --load -t rutv-crm:local .
bash deploy/smoke_image.sh rutv-crm:local
```

The Frappe checks in `tools/site/` require an isolated Bench site. Some create or modify records, so use disposable test data. The Vue tests in `tests/crm-frontend/` run in the matching upstream CRM frontend and require its dependencies and aliases.

## Git and deployment

From GitHub **Actions → Deploy RuTV CRM → Run workflow**, select `main` for the workflow definition. Use `operation=build` and enter the reviewed `source_branch`. The workflow builds that commit from the upstream image pinned in `Dockerfile`, publishes it to `ghcr.io/antonsheinin/rutv-frappe-crm`, and tests the published digest on a fresh site in a private Docker network.

For the first production release, restore a protected production copy to an isolated site and validate the exact digest from the successful build. Disable outbound integrations and use test vault keys and records. Check the CRM workflows, workers, shared-volume assets and PWA upgrade, and rehearse migration failure and restoration. If a merge changes the commit SHA, build and verify that commit before promotion. Use `operation=promote` with the successful `build_run` ID to deploy the verified digest without rebuilding.

In the GitHub `production` environment, set the `RUTV_DEPLOY_HOST` variable to the production SSH hostname or IP and add `RUTV_DEPLOY_SSH_KEY` and `RUTV_DEPLOY_KNOWN_HOSTS` as secrets. The deploy key must be authorized for `anton` on `hetzner2`. The known-hosts entry must match the SSH host. GHCR uses the workflow's `GITHUB_TOKEN`. If the package was created separately, grant this repository Actions access.

The [production script](deploy/production.sh) uses the server's existing `./crm-compose` wrapper and `.env`. It pulls the published digest, copies the active Compose override with the new image references, enters maintenance, backs up the site to `pipeline-release/backups/`, and runs `bench migrate` from the new image. It then switches `active-image.yaml` to the staged override and starts the application services. The repository's `docker-compose.yml` is available for local validation.

If a release fails after migration starts, the script reports the backup path, previous override, and migration container name. Confirm maintenance is enabled, the migration container has stopped, and the site schema is known before resuming the release or restoring the database and previous image together. The baseline Frappe patch adds missing managed site records. Use a new, explicit migration for future changes to already installed fields, layouts, permissions, or active automation flows.

## Clean-base source and site configuration

The pinned image is the exact clean Frappe CRM base used by the first RuTV rollout. It includes CRM 16.5.0, Frappe 16.61.0, and the frontend build dependencies. `deploy/build_overlay.py` applies the reviewed upstream patch, installs the RuTV app, and compiles the frontend once. The patch and file map reproduce 126 customized source and asset files, including changes to Frappe UI and the pinned `frappe-ui` dependency. The production comparison excluded generated HTML and type declarations, unused launch assets, and old Zadarma scripts. The three recovered first-generation patches are retained under `reference/recovered/`.

The site fixtures account for the six RuTV DocTypes, 81 RuTV fields including 17 automation fields, CRM stages and layouts, four public views, and ten native flows. Existing rows and flow activation are preserved. New flow definitions start disabled. Site-specific defaults, role assignments, permission overrides, notifications, private views, credentials, and customer records stay on the site. The import archive DocType and lookup are used by existing leads. The one-time importer and exports stay outside the image.
