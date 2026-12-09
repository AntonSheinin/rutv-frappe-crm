from pathlib import Path


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected renewal UI source in {path}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


src = Path("apps/crm/frontend/src")
for page in ("Deal", "MobileDeal"):
    replace(src / f"pages/{page}.vue", "imported.value && !legacyPolicy.data?.editable",
            "imported.value && !legacyPolicy.data?.can_change_status")

deals = src / "pages/Deals.vue"
replace(deals, "    Object.assign(defaults, await call('rutv_crm_pipeline.deals.renewal_defaults', { deal: name }))", """    const renewal = await call('rutv_crm_pipeline.deals.renewal_defaults', { deal: name })
    if (renewal.renewal_deal) {
      await router.replace({ name: 'Deal', params: { dealId: renewal.renewal_deal } })
      return
    }
    Object.assign(defaults, renewal)""")
replace(deals, "    router.replace({ query })", "    if (renew === name) router.replace({ query })")

layout = src / "components/FieldLayout/FieldLayout.vue"
replace(layout, "&& (data.custom_credit_card_payment || (data.custom_bitrix_imported && data.custom_rutv_inclusive_end))",
        """&& (data.custom_credit_card_payment || data.custom_rutv_renewal_source
                  || (data.custom_bitrix_imported && data.custom_rutv_inclusive_end))""")
