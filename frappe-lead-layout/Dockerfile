FROM rutv/frappe-crm-pipelines:16.5.0-r14
COPY --chown=frappe:root customer_fields.py layouts.py hooks.py lead_addresses.py /home/frappe/frappe-bench/apps/rutv_crm_pipeline/rutv_crm_pipeline/
RUN env/bin/python -c 'import rutv_crm_pipeline.customer_fields, rutv_crm_pipeline.layouts, rutv_crm_pipeline.lead_addresses'
