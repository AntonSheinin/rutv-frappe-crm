from pathlib import Path


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected status save markup in {path}: {original[:70]}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


src = Path("apps/crm/frontend/src")
status_import = "import { saveImportedDealStatus } from '@/utils/importedDealStatus'"
for page in ("Deal", "MobileDeal"):
    path = src / f"pages/{page}.vue"
    replace(path, "import { useDocument } from '@/data/document'", "import { useDocument } from '@/data/document'\n" + status_import)
    on_success = ", () => sections.reload()" if page == "Deal" else ""
    replace(path, """async function triggerStatusChange(value) {
  if (statusLocked.value) return
  await triggerOnChange('status', value)
  if (imported.value) {
    document.save.submit()
  } else {
    setLostReason()
  }
}""", f"""async function triggerStatusChange(value) {{
  if (statusLocked.value) return
  if (imported.value) {{
    return saveImportedDealStatus(document, value, legacyPolicy.data{on_success})
  }}
  await triggerOnChange('status', value)
  setLostReason()
}}""")
    replace(path, ":disabled=\"statusLocked\"", ":disabled=\"statusLocked || (imported && document.setValue.loading)\"")
    replace(path, """function beforeStatusChange(data) {
  if (
    !imported.value && Object.hasOwn(data ?? {}, 'status') &&""", """function beforeStatusChange(data) {
  if (imported.value && Object.hasOwn(data ?? {}, 'status')) {
    return triggerStatusChange(data.status)
  }
  if (
    Object.hasOwn(data ?? {}, 'status') &&""")

sidebar = src / "components/SidePanelLayout.vue"
replace(sidebar, """  await triggerOnChange(df.fieldname, value)

  const hasListener = attrs['onBeforeFieldChange'] !== undefined
""", """  const hasListener = attrs['onBeforeFieldChange'] !== undefined
  if (hasListener && props.doctype === 'CRM Deal' && doc.value.custom_bitrix_imported && df.fieldname === 'status') {
    emit('beforeFieldChange', { status: value })
    return
  }

  await triggerOnChange(df.fieldname, value)
""")

data = src / "components/Activities/DataFields.vue"
replace(data, "import { useDocument } from '@/data/document'", "import { useDocument } from '@/data/document'\n" + status_import)
replace(data, ':disabled="!document.isDirty || document.enriching || readOnly"', ':disabled="!canSave"')
replace(data, ':loading="document.save.loading"', ':loading="document.save.loading || (historicalDeal && document.setValue.loading)"')
replace(data, "{{ __('Imported record is read-only') }}", """{{ historicalDeal && policy.data?.can_change_status
      ? __('Only the status can be changed on this imported deal.')
      : __('Imported record is read-only') }}""")
replace(data, "const readOnly = computed(() => imported.value && !policy.data?.editable)", """const readOnly = computed(() => imported.value && !policy.data?.editable)
const statusChanged = computed(() => historicalDeal.value && policy.data?.can_change_status &&
  document.doc?.status && document.doc.status !== document.originalDoc?.status)
const canSave = computed(() => document.isDirty && !document.enriching && !document.save.loading &&
  !(historicalDeal.value && document.setValue.loading) && (!readOnly.value || statusChanged.value))""")
replace(data, "  if (!document.isDirty || document.enriching || readOnly.value) return", """  if (!canSave.value) return
  if (readOnly.value && statusChanged.value) {
    const status = document.doc.status
    if (attrs['onBeforeSave'] !== undefined) {
      emit('beforeSave', { status })
    } else {
      saveImportedDealStatus(document, status, policy.data, () => emit('afterSave', { status }))
    }
    return
  }""")
