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
| `Dockerfile` | Build the customized CRM image and seed the baked assets link in new sites volumes. |
| `docker-compose.yml`, `.github/workflows/deploy.yml`, and `deploy/production.sh` | Fixed production Compose definition, manual GitHub Actions workflow, and server deploy script. |

The one-time Bitrix migration tools and exports stay in the original workspace. The legacy schema and lookup used by existing Leads, Deals, and other records are retained in the app.

## Local checks

These commands run source tests, render the example Compose configuration, and build the image locally.

```sh
node --test tests/node/zadarma_audio.test.mjs
node tests/node/test_deal_calling.mjs frontend/zadarma.js frontend/ZadarmaNumber.vue
docker compose --env-file .env.example config --quiet
docker buildx build --load -t rutv-crm:local .
```

The Frappe checks in `tools/site/` require an isolated Bench site. Some create or modify records, so use disposable test data. The Vue tests in `tests/crm-frontend/` run in the matching upstream CRM frontend and require its dependencies and aliases.

## Git and deployment

Open **Actions → Deploy RuTV CRM → Run workflow** and run it on `main`. The workflow runs the Node source tests, builds the dispatched `main` commit from the upstream image pinned in `Dockerfile`, and publishes it to `ghcr.io/antonsheinin/rutv-frappe-crm`. After a successful push to GHCR, the deployment job uses that exact image digest. The workflow requires a manual launch. Runs dispatched from other branches skip both jobs.

Select **Build and verify the production connection without deploying** to build the image on GitHub and run the server preflight before the first release. This mode leaves the image on the runner and the CRM online.

Before the first production run, rehearse deployment and recovery using a build of the release source and a protected production backup restored to an isolated site. Disable outbound integrations and use test vault keys and records. Check the CRM workflows, workers, shared-volume assets and PWA upgrade, and rehearse migration failure and restoration.

In GitHub **Settings → Secrets and variables → Actions**, set `RUTV_DEPLOY_HOST` and add the `RUTV_DEPLOY_SSH_KEY` and `RUTV_DEPLOY_KNOWN_HOSTS` secrets for `anton` on `hetzner2`. Restrict the deployment key to `/home/anton/rutv-crm/production.sh` with OpenSSH's `restrict` and `command=` options. The build job publishes to GHCR with its GitHub token. The deployment job passes its read-only job token over SSH, and the server uses a temporary Docker configuration for the pull. A manual invocation can use the deployment account's existing Docker credentials.

### One-time production cutover

Wait for any deployment using the old workflow or script to finish before cutover. Install `docker-compose.yml` and `deploy/production.sh` as `/home/anton/rutv-crm/docker-compose.yml` and `/home/anton/rutv-crm/production.sh` before switching the workflow. Set the following values in the server's `.env` from the existing stack.

- `RUTV_PROJECT`, `RUTV_SITE`, `RUTV_SITES_VOLUME`, `RUTV_DB_VOLUME`, `RUTV_REDIS_VOLUME`, and `RUTV_NETWORK`
- `RUTV_VAULT_KEY_DIR` and `DB_PASSWORD_SECRETS_FILE` with the existing absolute mount paths
- `HTTP_PUBLISH_PORT`, `FORWARDED_ALLOW_IPS`, and `UPSTREAM_REAL_IP_ADDRESS` with the existing frontend binding and trusted addresses

Set `RUTV_CRM_IMAGE` in `release.env` to the image reference verified against the running backend's image ID. Remove the redundant image setting from the production `.env` and keep both files private. Make sure `flock` is available to the deployment account. The production server hosts one CRM instance and its backup process owns the database, site files, configuration, key recovery, and retention.

Compare the effective Compose settings with the existing stack once, including service dependencies, ports, volume and network names, and the vault and secret paths. The fixed file declares the existing Docker volumes and network as external. On the existing sites volume, verify once that `sites/assets` resolves to `/home/frappe/frappe-bench/assets` inside the container. Fresh named volumes get the link from the image. Verify the previous image remains available for rollback. After the first healthy cutover, remove the confirmed unused files listed in the [cleanup plan](docs/frappe-crm-refactor-and-packaging-plan.md#remove-the-old-deployment-files-after-cutover).

During cutover, check scheduled backups and monitoring for direct references to `frappe-crm-db-1`. Rename the running MariaDB container in place with `docker container rename frappe-crm-db-1 rutv-crm-db-1`. Confirm that the renamed container has the same ID, is healthy, still mounts `frappe-crm_db-data` at `/var/lib/mysql`, and answers a read-only CRM query through the `db` network alias. Compose continues to identify it as service `db` in project `frappe-crm`. Routine deployments require the new container name and leave the database service running.

The live Nginx site for `crm.rutv.co.il` proxies to `127.0.0.1:8185`, including the Zadarma webhook route. Keep that loopback binding in the new Compose configuration. If the frontend binding changes during cutover, update the corresponding Nginx upstreams, run `nginx -t`, reload Nginx, and verify the public site and webhook route.

### Routine releases and recovery

The workflow serializes production runs and the installed script holds `.deploy.lock` for the full deployment. Use this same lock for manual recovery and keep the lock file in place. The script pulls the published image digest, records recovery state, stops the CRM application services, and runs `bench migrate` with the new image. It then updates `release.env`, verifies the API and frontend asset, and starts the flow server, workers, and scheduler. MariaDB, Redis, and host Nginx stay in place. Public CRM access is interrupted while the frontend is stopped.

After an interruption, check `/home/anton/rutv-crm/recovery.env` for the last recorded phase, site, image references, and migration container. If the record exists, a new deployment stops before changing services. During `migration` or `activation`, inspect the recorded container with `docker container inspect` and `docker container logs` if it exists. Confirm that the deploy script and migration have stopped and determine which schema is active before taking action. Resolve the failed migration or use the server's recovery procedure to restore a verified backup with its matching image. Verify the recovered release, remove the stopped migration container if present, and clear the recovery record. The baseline Frappe patch adds missing managed site records. Use a new migration to change already installed fields, layouts, permissions, or active automation flows.

## Clean-base source and site configuration

The pinned image is the exact clean Frappe CRM base used by the first RuTV rollout. It includes CRM 16.5.0, Frappe 16.61.0, and the frontend build dependencies. `deploy/build_overlay.py` applies the reviewed upstream patch, installs the RuTV app, and compiles the frontend once. The patch and file map reproduce 126 customized source and asset files, including changes to Frappe UI and the pinned `frappe-ui` dependency. The production comparison excluded generated HTML and type declarations, unused launch assets, and old Zadarma scripts.

The site fixtures account for the six RuTV DocTypes, 81 RuTV fields including 17 automation fields, CRM stages and layouts, four public views, and ten native flows. Existing rows and flow activation are preserved. New flow definitions start disabled. Site-specific defaults, role assignments, permission overrides, notifications, private views, credentials, and customer records stay on the site. The import archive DocType and lookup are used by existing leads. The one-time importer and exports stay outside the image.
