from pathlib import Path


def replace_once(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


src = Path("apps/crm/frontend/src/components")
link = src / "Controls/Link.vue"
replace_once(
    link,
    '      :options="options.data"',
    '      :options="isAddress ? addressLinks.data?.options : options.data"\n'
    '      :selected-label="addressLabel"',
)
replace_once(
    link,
    "import { isTranslatable } from '@/utils'",
    "import { useDoctypeModal } from '@/composables/doctypeModal'\nimport { isTranslatable } from '@/utils'",
)
replace_once(link, "computed, ref, useId }", "computed, ref, useId, watch }")
replace_once(
    link,
    "const autocomplete = ref(null)",
    """const isAddress = computed(() => props.doctype === 'Address')
const addressLinks = createResource({
  url: 'rutv_crm_pipeline.address_links.get_address_links',
})
const addressLabel = computed(() => {
  if (!isAddress.value || !value.value) return undefined

  const links = addressLinks.data
  const current = links?.selected
  if (current?.value === value.value && current.label) return current.label
  return links?.options.find((option) => option.value === value.value)?.label || __('Address')
})

const addressModal = useDoctypeModal()
watch(
  () =>
    isAddress.value &&
    value.value &&
    addressModal.show.value &&
    addressModal.doctype.value === 'Address' &&
    addressModal.name.value === value.value,
  (editing, wasEditing) => {
    if (!editing && wasEditing && isAddress.value) reload(text.value)
  },
)

const autocomplete = ref(null)""",
)
replace_once(
    link,
    "  () => [autocomplete.value?.query || '', searchSource.value],",
    "  () => [autocomplete.value?.query || '', searchSource.value, isAddress.value ? value.value : ''],",
)
replace_once(
    link,
    "  if (!props.doctype) return\n  if (",
    """  if (!props.doctype) return
  if (isAddress.value) {
    addressLinks.reload({ txt: val, filters: props.filters, selected: value.value || null })
    return
  }
  if (""",
)

autocomplete = src / "frappe-ui/Autocomplete.vue"
replace_once(
    autocomplete,
    "{{ displayValue(selectedValue) }}",
    "{{ selectedLabel ?? displayValue(selectedValue) }}",
)
replace_once(
    autocomplete,
    "  options: {\n    type: Array,",
    "  selectedLabel: String,\n  options: {\n    type: Array,",
)
