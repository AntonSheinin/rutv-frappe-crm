FROM rutv/frappe-crm-pipelines:16.5.0-r27
COPY --chown=frappe:root app/ apps/rutv_crm_pipeline/rutv_crm_pipeline/
COPY --chown=frappe:root patch_ui.py /tmp/rutv-rollout-ui.py
RUN env/bin/python /tmp/rutv-rollout-ui.py \
    && cp -a apps/crm/crm/public/frontend/assets /tmp/prior-crm-assets \
    && cd apps/crm/frontend \
    && RAYON_NUM_THREADS=2 NODE_OPTIONS=--max-old-space-size=2048 nice -n 10 yarn build \
    && cp -an /tmp/prior-crm-assets/. ../crm/public/frontend/assets/ \
    && rm -rf /tmp/prior-crm-assets /tmp/rutv-rollout-ui.py
