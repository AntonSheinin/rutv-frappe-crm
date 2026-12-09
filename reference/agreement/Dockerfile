FROM rutv/frappe-crm-pipelines:16.5.0-r13
COPY --chown=frappe:root agreements.py pipeline.py setup.py /home/frappe/frappe-bench/apps/rutv_crm_pipeline/rutv_crm_pipeline/
COPY --chown=frappe:root agreement.js /home/frappe/frappe-bench/apps/rutv_crm_pipeline/rutv_crm_pipeline/agreement_files/
RUN env/bin/python -c 'import rutv_crm_pipeline.agreements, rutv_crm_pipeline.pipeline, rutv_crm_pipeline.setup'
