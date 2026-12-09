# RuTV Frappe CRM

RuTV's local source repository for the Frappe CRM customizations. The repository tracks the application source, deployment definitions, and historical references needed to verify the rollout. The original workspace move is recorded in the baseline commit.

## Repository layout

| Path | Contents |
| --- | --- |
| `rutv_crm_pipeline/` | App code, Frappe hooks, agreement templates, and schema for records retained from the completed migration. |
| `frontend/` and `deploy/patches/` | Owned frontend and branding sources, and the retained PWA and CRM shell patches. Some frontend source snapshots explain earlier in-place patches and stay out of the build context until their final state is reconstructed. |
| `automation/` | The ten native automation definitions and their generator. |
| `tests/` and `tools/site/` | Local Node tests, upstream CRM frontend tests, and Bench checks and setup scripts. |
| `reference/` | Historical overlays and rollout scripts for parity review. Their original paths and the retired files are available in the baseline commit. The scripts here are reference material. |
| `Dockerfile`, `compose.yaml`, `.env.example` | Source files for the future build and deployment. |

The one-time Bitrix migration tools and exports stay in the original workspace. The legacy schema and lookup used by existing Leads, Deals, and other records are retained in the app.

## Local checks

These commands render configuration or run offline checks. Compose uses the example site and storage names.

```sh
docker compose --env-file .env.example config --quiet
node --test tests/node/zadarma_audio.test.mjs
node tests/node/test_deal_calling.mjs frontend/zadarma.js frontend/ZadarmaNumber.vue
```

The Frappe checks in `tools/site/` require an isolated Bench site. Some create or modify records, so use disposable test data. The Vue tests in `tests/crm-frontend/` run in the matching upstream CRM frontend and require its dependencies and aliases.

## Git and deployment

Make local commits on a working branch or `main` and update [CHANGELOG.md](CHANGELOG.md) for meaningful changes. Once the remote is authorized, deploy by committing locally, pushing to GitHub `main`, and manually starting the **Deploy** action. That future action will build from the selected commit, upload the commit-tagged image, and let the existing production Compose project pull it. The compiled assets are part of the image. Ordinary pushes leave production untouched.

The [implementation plan](docs/frappe-crm-refactor-and-packaging-plan.md) records the workflow and database safeguards. The tracked Compose file assumes existing database and Redis services reachable from the configured external network, an existing site volume, and separately managed ingress. Populate real settings through a protected deployment environment. The example values are for local checks.

## Pending runtime verification

- Confirm the exact Bench, Frappe and CRM revisions, dependency versions, and a verified importer-free pre-PWA base for `RUTV_BASE_IMAGE`. The historical PWA overlay used `16.5.0-list-field-options-r57` as its starting point. That tag documents the frontend starting state. Its availability, contents, and suitability as a clean base remain unverified. The candidate Dockerfile deliberately keeps inherited patched components such as Contact Deals, Task Tab, and Card Vault instead of overwriting them with earlier source snapshots.
- Build and compare the candidate UI against an approved local reference. In particular, check the older Lead address and Contact creation dialogs, the agreement PDF and email flow, and PWA and Zadarma behavior. Retain unresolved overlays under `reference/` until parity is established.
- Verify the site schema and configuration setup against local fixtures. The automation export travels as a resource. Applying it requires explicit reconciliation with the site's existing flows and activation state.
- Confirm the automation flow server lifecycle, asset publication to reused site volumes, and migration and rollback against isolated copies. The Compose file includes an operator-only migration profile. New-site provisioning and restore require a separately tested procedure.
- Verify actual production project, storage and service bindings during separately authorized deployment setup. The repository does not contain an active GitHub Actions deployment workflow.
