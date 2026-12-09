app_name = "rutv_crm_pipeline"
app_title = "RuTV CRM Pipelines"
app_publisher = "RuTV"
app_description = "Lead and deal pipeline settings for the RuTV CRM site"
app_email = "admin@rutv.co.il"
app_license = "AGPL-3.0"
required_apps = ["crm"]

doc_events = {
    "CRM Deal": {
        "before_validate": "rutv_crm_pipeline.pipeline.prepare_deal",
        "validate": [
            "rutv_crm_pipeline.pipeline.validate_deal",
            "rutv_crm_pipeline.agreements.validate_agreement_number",
        ],
        "after_insert": "rutv_crm_pipeline.lead_addresses.attach_to_contact",
    },
}

override_whitelisted_methods = {
    "crm.fcrm.doctype.crm_fields_layout.crm_fields_layout.get_fields_layout":
        "rutv_crm_pipeline.layouts.get_fields_layout",
}

override_whitelisted_methods[
    "crm.fcrm.doctype.crm_fields_layout.crm_fields_layout.get_sidepanel_sections"
] = "rutv_crm_pipeline.layouts.get_sidepanel_sections"
