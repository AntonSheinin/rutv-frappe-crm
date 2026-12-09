# syntax=docker/dockerfile:1
# Supply a verified, importer-free Bench base with the pre-PWA RuTV frontend.
ARG RUTV_BASE_IMAGE
FROM ${RUTV_BASE_IMAGE}

WORKDIR /home/frappe/frappe-bench

# Refuse a base that would leave the old one-time importer in the application.
RUN test -f apps/rutv_crm_pipeline/rutv_crm_pipeline/__init__.py \
    && test ! -e apps/rutv_crm_pipeline/rutv_crm_pipeline/bitrix_import.py

COPY --chown=frappe:root rutv_crm_pipeline/ apps/rutv_crm_pipeline/rutv_crm_pipeline/
COPY --chown=frappe:root automation/native-records.json apps/rutv_crm_pipeline/rutv_crm_pipeline/resources/native-records.json
COPY --chown=frappe:root frontend/branding/ apps/crm/crm/public/rutv-brand/
COPY --chown=frappe:root frontend/pwa-chrome-colors.js apps/crm/crm/public/rutv-brand/
COPY --chown=frappe:root frontend/zadarma.js apps/crm/crm/public/rutv-zadarma-v4.js
# Keep earlier in-place Vue patches provided by the reviewed base.
COPY --chown=frappe:root frontend/ZadarmaPhoneButton.vue frontend/ZadarmaNumber.vue apps/crm/frontend/src/components/
COPY --chown=frappe:root frontend/useZadarmaPhone.js apps/crm/frontend/src/composables/
COPY --chown=frappe:root deploy/patches/ /tmp/rutv-patches/

# The later patches update the generated manifest and shells after Vite builds.
RUN env/bin/python /tmp/rutv-patches/rutv_crm_pwa_ui.py \
    && (cd apps/crm/frontend && RAYON_NUM_THREADS=2 NODE_OPTIONS=--max-old-space-size=2048 yarn build) \
    && env/bin/python /tmp/rutv-patches/zadarma_shell.py \
    && env/bin/python /tmp/rutv-patches/pwa_dark_launch_ui.py \
    && env/bin/python /tmp/rutv-patches/pwa_payments_logo_ui.py \
    && env/bin/python /tmp/rutv-patches/pwa_white_splash_ui.py \
    && env/bin/python /tmp/rutv-patches/pwa_android_nav_ui.py \
    && env/bin/python -c 'import rutv_crm_pipeline.hooks, rutv_crm_pipeline.deals, rutv_crm_pipeline.legacy_records'
