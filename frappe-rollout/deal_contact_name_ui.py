from pathlib import Path


src = Path("apps/crm/frontend/src")


def replace(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise ValueError(f"Unexpected frontend source in {path}: {old}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


modal = src / "components/Modals/DealModal.vue"
replace(modal, "import { Dialog, createResource } from 'frappe-ui'",
        "import { Dialog, call, createResource } from 'frappe-ui'")
replace(modal, "import { computed, ref, onMounted, watch } from 'vue'",
        "import { computed, provide, ref, onMounted, watch } from 'vue'")
replace(modal, "const { document: deal, triggerOnBeforeCreate } = useDocument('CRM Deal')\n",
        """const { document: deal, triggerOnBeforeCreate } = useDocument('CRM Deal')

const selectedContact = ref(null)
const relatedContactLabel = computed(() => {
  const name = deal.doc?.contact
  if (!name) return undefined
  return (selectedContact.value?.name === name && selectedContact.value.full_name) || __('Contact')
})
provide('rutv-deal-contact-label', relatedContactLabel)

watch(() => deal.doc?.contact, async (name, _previous, onCleanup) => {
  if (!name) {
    selectedContact.value = null
    return
  }
  let current = true
  onCleanup(() => { current = false })
  try {
    const contact = await call('frappe.client.get_value', {
      doctype: 'Contact',
      fieldname: 'full_name',
      filters: { name },
    })
    if (current) selectedContact.value = { name, full_name: contact?.full_name }
  } catch {
    if (current) selectedContact.value = null
  }
}, { immediate: true })
""")

field = src / "components/FieldLayout/Field.vue"
replace(field, """        :value="data[field.fieldname]"
        :doctype="
          field.fieldtype == 'Link' ? field.options : data[field.options]""",
        """        :value="data[field.fieldname]"
        :selected-label="selectedContactLabel"
        :doctype="
          field.fieldtype == 'Link' ? field.options : data[field.options]""")
replace(field, "const data = inject('data')\n", """const data = inject('data')
const dealContactLabel = inject('rutv-deal-contact-label', null)
const selectedContactLabel = computed(() =>
  props.field.fieldname === 'contact' && props.field.options === 'Contact'
    ? dealContactLabel?.value
    : undefined,
)
""")
