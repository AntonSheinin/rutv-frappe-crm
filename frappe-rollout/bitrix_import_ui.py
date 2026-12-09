from pathlib import Path


def replace(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise ValueError(f"Unexpected frontend source in {path}: {old}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


src = Path("apps/crm/frontend/src")
data = src / "components/Activities/DataFields.vue"
replace(data, ':tabs="tabs.data"', ':tabs="displayTabs"')
replace(data, ':disabled="!document.isDirty || document.enriching"', ':disabled="!document.isDirty || document.enriching || readOnly"')
replace(data, '    <FadedScrollableDiv', '''    <p v-if="readOnly" class="pb-2 text-sm text-ink-gray-6">{{ __('Imported record is read-only') }}</p>
    <FadedScrollableDiv''')
replace(data, "'DataFields-rutv-layout-v1'", "'DataFields-rutv-layout-v2'")
replace(data, "'DataFields-rutv-contact-v2'", "'DataFields-rutv-contact-v3'")
replace(data, 'function saveChanges() {', '''const imported = computed(() => Boolean(document.doc?.custom_bitrix_imported))
const historicalDeal = computed(() => imported.value && props.doctype === 'CRM Deal')
const policy = createResource({
  url: 'rutv_crm_pipeline.legacy_deals.deal_policy',
  cache: ['bitrix-deal-policy', props.docname],
  params: { deal: props.docname },
})
watch(historicalDeal, (value) => { if (value) policy.fetch() }, { immediate: true })
const readOnly = computed(() => imported.value && !policy.data?.editable)
const displayTabs = computed(() => {
  if (!tabs.data) return []
  const allowed = new Set(policy.data?.fields || [])
  return tabs.data.map((tab) => ({
    ...tab,
    sections: tab.sections.flatMap((section) => {
      if (!imported.value && section.name.startsWith('rutv_bitrix_')) return []
      if (section.headingOnly) return [section]
      const columns = section.columns.map((column) => ({
        ...column,
        fields: column.fields.filter((field) => imported.value || !field.fieldname.startsWith('custom_bitrix_')).map((field) => {
          if (!imported.value) return field
          const name = field.fieldname
          const locked = readOnly.value || !allowed.has(name)
          const unknown = name === 'custom_outstanding_balance' && !policy.data?.balance_known
          return {
            ...field,
            reqd: false,
            read_only: locked,
            disabled: locked,
            ...(unknown ? { fieldname: 'legacy_unknown_balance_display', fieldtype: 'Data', placeholder: __('Unknown') } : {}),
          }
        }),
      })).filter((column) => column.fields.length)
      return columns.length ? [{ ...section, columns }] : []
    }),
  }))
})

function saveChanges() {''')
replace(data, 'if (!document.isDirty || document.enriching) return', 'if (!document.isDirty || document.enriching || readOnly.value) return')

field = src / "components/FieldLayout/Field.vue"
replace(field, 'const data = inject(\'data\')', '''const readOnlyColumns = computed(() => ({
  custom_payments: [['amount', 'Amount']],
  custom_paid_to: [['recipient', 'Recipient']],
  custom_customer_appointments: [['starts_at', 'Start Date and Time'], ['ends_at', 'End Date and Time'], ['service', 'Service']],
  custom_deal_appointments: [['starts_at', 'Start Date and Time'], ['ends_at', 'End Date and Time'], ['service', 'Service']],
  phone_nos: [['phone', 'Phone']],
  email_ids: [['email_id', 'Email']],
})[props.field.fieldname] || productColumns)

const data = inject('data')''')
for expr in ('([key, label])', '([key])'):
    replace(field, f'{expr} in productColumns', f'{expr} in readOnlyColumns')

for component in ('Deal', 'MobileDeal'):
    page = src / f"pages/{component}.vue"
    replace(page, 'const doc = computed(() => document.doc || {})', '''const doc = computed(() => document.doc || {})
const imported = computed(() => Boolean(doc.value.custom_bitrix_imported))
const legacyPolicy = createResource({
  url: 'rutv_crm_pipeline.legacy_deals.deal_policy',
  cache: ['bitrix-deal-policy', props.dealId],
  params: { deal: props.dealId },
})
watch(imported, (value) => { if (value) legacyPolicy.fetch() }, { immediate: true })
const statusLocked = computed(() => imported.value && !legacyPolicy.data?.editable)''')
    replace(page, ':label="statusLabel(doc.status)"', ':label="statusLabel(doc.status)"\n            :disabled="statusLocked"')
    replace(page, '''async function triggerStatusChange(value) {
  await triggerOnChange('status', value)
  setLostReason()
}''', '''async function triggerStatusChange(value) {
  if (statusLocked.value) return
  await triggerOnChange('status', value)
  if (imported.value) {
    document.save.submit()
  } else {
    setLostReason()
  }
}''')
    replace(page, "function beforeStatusChange(data) {\n  if (\n    Object.hasOwn(data ?? {}, 'status') &&",
            "function beforeStatusChange(data) {\n  if (\n    !imported.value && Object.hasOwn(data ?? {}, 'status') &&")

replace(src / 'data/document.js', '    const missingFields = findMissingMandatory(fields, doc, {',
        "    const missingFields = doctype === 'CRM Deal' && doc.custom_bitrix_imported ? [] : findMissingMandatory(fields, doc, {")

replace(src / 'components/Modals/ConvertToDealModal.vue', '  contact: props.lead.custom_rutv_matched_contact,',
        '  contact: props.lead.custom_bitrix_primary_contact || props.lead.custom_rutv_matched_contact,')
