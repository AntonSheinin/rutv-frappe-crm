from pathlib import Path


root = Path("apps/crm/frontend/src")


def replace_once(path, old, new):
    content = path.read_text(encoding="utf-8")
    if content.count(old) != 1:
        raise ValueError(f"Unexpected frontend source in {path}: {old}")
    path.write_text(content.replace(old, new, 1), encoding="utf-8")


data = root / "components/Activities/DataFields.vue"
replace_once(data, "const canSave = computed", """const startDateField = 'custom_subscription_start_date'
const canEditStartDate = computed(() => historicalDeal.value && policy.data?.fields?.includes(startDateField))
const startDateChanged = computed(() => canEditStartDate.value &&
  document.doc?.[startDateField] !== document.originalDoc?.[startDateField])
const canSave = computed""")
replace_once(data, "(!readOnly.value || statusChanged.value)",
             "(!readOnly.value || statusChanged.value || startDateChanged.value)")
replace_once(data, "const locked = readOnly.value || !allowed.has(name)", "const locked = !allowed.has(name)")
replace_once(data, 'historicalDeal && policy.data?.can_change_status\n',
             """canEditStartDate
      ? __('You can update the status and subscription start date on this imported deal.')
      : historicalDeal && policy.data?.can_change_status
""")
replace_once(data, "  if (readOnly.value && statusChanged.value) {", """  if (readOnly.value && startDateChanged.value) {
    const status = document.doc.status
    saveImportedDealStatus(document, status, policy.data, () => {
      policy.fetch()
      emit('afterSave', { status, [startDateField]: document.doc[startDateField] })
    })
    return
  }
  if (readOnly.value && statusChanged.value) {""")

status_utils = root / "utils/importedDealStatus.js"
replace_once(status_utils, """  if (policy.editable) {
    for (const field of policy.fields || []) {
      if (field !== 'status' && JSON.stringify(document.doc[field]) !== JSON.stringify(original[field])) {
        changes[field] = document.doc[field]
      }
    }
  }""", """  for (const field of policy.fields || []) {
    if (field !== 'status' && JSON.stringify(document.doc[field]) !== JSON.stringify(original[field])) {
      changes[field] = document.doc[field]
    }
  }""")
