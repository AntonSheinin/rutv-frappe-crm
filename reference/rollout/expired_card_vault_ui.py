from pathlib import Path


def replace(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new), encoding="utf-8")


src = Path("apps/crm/frontend/src/components")
vault = src / "CardVault.vue"
replace(vault, 'v-if="summary?.allowed"', 'v-if="summary?.allowed && (!storedOnly || summary.last_four)"')
replace(vault, "{{ __('Card ending in {0}', [summary.last_four]) }} · {{ __('Expires {0}', [summary.expiry]) }}", """{{ __('Card ending in {0}', [summary.last_four]) }} · {{ summary.expired
        ? __('Expired {0}', [summary.expiry]) : __('Expires {0}', [summary.expiry]) }}""")
replace(vault, 'const props = defineProps({', 'const props = defineProps({\n  storedOnly: { type: Boolean, default: false },')

layout = src / "FieldLayout/FieldLayout.vue"
replace(layout, '''                && !section.hidden && data.name && !data.__newDocument && data.custom_credit_card_payment"
              :key="data.name" :deal="data.name" :balance="data.custom_outstanding_balance"''', '''                && !section.hidden && data.name && !data.__newDocument
                && (data.custom_credit_card_payment || (data.custom_bitrix_imported && data.custom_rutv_inclusive_end))"
              :key="data.name" :deal="data.name" :balance="data.custom_outstanding_balance"
              :stored-only="!data.custom_credit_card_payment"''')
