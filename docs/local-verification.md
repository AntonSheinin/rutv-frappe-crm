# Local verification

The production server, registries and integrations were outside the local implementation scope. No image build or site startup was part of this phase.

The baseline was captured before general cleanup. The move inventory with hashes is stored locally under `.git/local-move-inventory.csv`.

## Cleanup decisions

| Removed from the working tree | Evidence |
| --- | --- |
| `DealStatusColumnMeasure.vue`, `contact_deal_widths_ui.py`, and the r50 recipe | The historical r51 recipe restores the r49 Contact pages, applies the replacement resize patch, and explicitly removes the component. The r50 files remain in the baseline history. |
| Older agreement `verify.py` | It imports `PREFIX`, `PRINT_FORMAT`, and `open_agreement` from the old agreement API. The rollout source uses saved agreement PDFs and checks that the obsolete print formats are absent. The current agreement and PDF smoke scripts remain available for a local Bench site. |
| Repeated Zadarma hook insertion in the active shell patch | Both hook entries already exist in the retained application hooks and are copied into the candidate image. The shell patch still inserts and deduplicates the browser script. |

The old Lead-layout and agreement overlays, recovered patches, and rollout recipes are available in Git at `82726b3`. Historical Dockerfiles refer to source locations and image tags from their original rollout. Use the baseline commit to inspect the pre-reorganization layout.

## Checks completed locally

- `docker compose --env-file .env.example config --quiet` rendered the fixed Compose definition using the checked-in example. The example uses placeholder storage and network names and publishes the frontend on loopback.
- The deployment script passed a Linux shell rehearsal with mocked Docker and HTTP commands. It covered a healthy release, worker drain failure, migration failure, activation failure, concurrent invocation, hangup during migration, and an abrupt kill that left the recovery record in place.
- Parsed 128 Python files and checked the Dockerfile's nine explicit source inputs against the build-context allowlist.
- Regenerated the checked-in automation export in a temporary directory. All ten flows and 17 custom fields matched.
- Passed the Zadarma audio and Deal calling checks. Ran the CRM shell patch twice against synthetic shells and confirmed the browser script appears once in each shell.
- Checked that Git ignores representative environment files, private data, archives and caches, and permits the required examples, source and documentation.

Full Frappe and Vue runtime checks, Docker build execution, and production database safeguards remain unverified. They are listed in the README and the implementation plan.
