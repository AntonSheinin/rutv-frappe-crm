app_name = "rutv_crm_pipeline"
app_title = "RuTV CRM Pipelines"
app_publisher = "RuTV"
app_description = "Lead and deal pipeline settings for the RuTV CRM site"
app_email = "admin@rutv.co.il"
app_license = "AGPL-3.0"
required_apps = ["crm"]
after_install = "rutv_crm_pipeline.site_metadata.execute"

extend_doctype_class = {
    "CRM Lead": ["rutv_crm_pipeline.lead_views.LeadListDefaults"],
    "CRM Deal": ["rutv_crm_pipeline.deal_views.DealListDefaults", "rutv_crm_pipeline.legacy_deals.LegacyDealValidation"],
    "Email Queue": ["rutv_crm_pipeline.agreements.AgreementEmailQueue"],
}

automation_actions = [
    "rutv_crm_pipeline.automation.SyncRenewalCallback",
    "rutv_crm_pipeline.payment_control.CreatePaymentControl",
]
has_permission = {
    "RuTV Agreement": "rutv_crm_pipeline.agreements.has_agreement_permission",
}
permission_query_conditions = {"RuTV Agreement": "rutv_crm_pipeline.agreements.agreement_query"}

# The import archive records the original target even after staff delete it.
ignore_links_on_delete = ["RuTV Bitrix Import Record"]

scheduler_events = {
    "hourly": ["rutv_crm_pipeline.card_vault.purge_expired_cards"],
}

doc_events = {
    "CRM Lead": {
        "before_validate": [
            "rutv_crm_pipeline.owners.default_entity_owner",
            "rutv_crm_pipeline.phone_matching.index_phone_numbers",
        ],
        "on_update": "rutv_crm_pipeline.phone_matching.refresh_phone_matches",
        "validate": "rutv_crm_pipeline.legacy_deals.protect_person",
        "on_trash": "rutv_crm_pipeline.phone_matching.refresh_phone_matches",
    },
    "CRM Task": {"before_validate": "rutv_crm_pipeline.owners.default_task_assignee"},
    "Address": {"validate": "rutv_crm_pipeline.legacy_deals.protect_person"},
    "Contact": {
        "before_validate": "rutv_crm_pipeline.deals.sync_primary_contact_fields",
        "validate": [
            "rutv_crm_pipeline.deals.validate_contact",
            "rutv_crm_pipeline.phone_matching.index_phone_numbers",
        ],
        "on_update": "rutv_crm_pipeline.phone_matching.refresh_phone_matches",
        "on_trash": "rutv_crm_pipeline.phone_matching.refresh_phone_matches",
    },
    "CRM Deal": {
        "before_validate": [
            "rutv_crm_pipeline.owners.default_entity_owner",
            "rutv_crm_pipeline.pipeline.prepare_deal",
        ],
        "validate": [
            "rutv_crm_pipeline.pipeline.validate_deal",
            "rutv_crm_pipeline.agreements.validate_agreement_number",
        ],
        "after_insert": "rutv_crm_pipeline.lead_addresses.attach_to_contact",
        "on_update": [
            "rutv_crm_pipeline.agreements.issue_on_agreement",
            "rutv_crm_pipeline.deals.create_on_renewed",
            "rutv_crm_pipeline.card_vault.clear_card_on_settlement",
        ],
        "on_trash": "rutv_crm_pipeline.card_vault.clear_card_on_delete",
    },
}

override_whitelisted_methods = {
    "crm.fcrm.doctype.crm_lead.crm_lead.convert_to_deal": "rutv_crm_pipeline.deals.convert",
    "crm.fcrm.doctype.crm_deal.crm_deal.create_deal": "rutv_crm_pipeline.deals.create",
    "crm.fcrm.doctype.crm_fields_layout.crm_fields_layout.get_fields_layout":
        "rutv_crm_pipeline.layouts.get_fields_layout",
}

override_whitelisted_methods[
    "crm.fcrm.doctype.crm_fields_layout.crm_fields_layout.get_sidepanel_sections"
] = "rutv_crm_pipeline.layouts.get_sidepanel_sections"

override_whitelisted_methods["crm.integrations.api.get_recording_url"] = "rutv_crm_pipeline.zadarma.get_recording_url"

doc_events.setdefault("CRM Call Log", {})["before_validate"] = "rutv_crm_pipeline.zadarma.allow_unavailable_number"
