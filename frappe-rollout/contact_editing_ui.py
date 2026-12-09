from pathlib import Path
import re


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected Contact editor markup in {path}: {original[:75]}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


src = Path("apps/crm/frontend/src")
field = src / "components/FieldLayout/Field.vue"
sidebar = src / "components/SidePanelLayout.vue"
control_import = "import ContactAddressControl from '@/components/Controls/ContactAddressControl.vue'"
for component in (field, sidebar):
    link_import = "import Link from '@/components/Controls/Link.vue'"
    replace(component, link_import, link_import + "\n" + control_import)

replace(field, '''    <Link
      v-else-if="field.read_only && field.fieldtype === 'Link' && field.options === 'Address' && data[field.fieldname]"''', '''    <ContactAddressControl
      v-else-if="doctype === 'Contact' && field.fieldname === 'address' && data.name && !data.__newDocument"
      :value="data.address"
      :disabled="Boolean(preview || field.read_only || field.disabled)"
      @change="(value) => fieldChange(value, field)"
    />
    <Link
      v-else-if="field.read_only && field.fieldtype === 'Link' && field.options === 'Address' && data[field.fieldname]"''')

replace(sidebar, '''                        <Link
                          v-if="field.read_only && field.fieldtype === 'Link' && field.options === 'Address' && doc[field.fieldname]"''', '''                        <ContactAddressControl
                          v-if="doctype === 'Contact' && field.fieldname === 'address'"
                          :value="doc.address"
                          :disabled="Boolean(preview || field.read_only)"
                          @change="(value) => fieldChange(value, field)"
                        />
                        <Link
                          v-else-if="field.read_only && field.fieldtype === 'Link' && field.options === 'Address' && doc[field.fieldname]"''')

data = src / "components/Activities/DataFields.vue"
replace(data, "DataFields-rutv-contact-v4", "DataFields-rutv-contact-v5")
replace(data, "const imported = computed(() => Boolean(document.doc?.custom_bitrix_imported))",
        "const imported = computed(() => props.doctype !== 'Contact' && Boolean(document.doc?.custom_bitrix_imported))")

contacts = src / "composables/useContactFields.ts"
replace(contacts, """    const updated = await call('crm.api.contact.set_as_primary', {
      contact: contact.doc.name,
      field,
      value,
    })""", """    const updated = await call('frappe.client.set_value', {
      doctype: 'Contact',
      name: contact.doc.name,
      fieldname: isEmailField(field) ? 'email_id' : field,
      value,
    })""")
replace(contacts, """  return function transformField(
    field: SidePanelField,
    {
      showAddressModal,
    }: { showAddressModal?: (address?: string) => void } = {},
  ): SidePanelField {""", """  return function transformField(field: SidePanelField): SidePanelField {""")
replace(contacts, """    if (field.fieldname === 'address') {
      return {
        ...field,
        create: (_value: unknown, close?: () => void) => {
          showAddressModal?.()
          close?.()
        },
        edit: (address: string) => showAddressModal?.(address),
      }
    }
""", "")

for page in ("Contact", "MobileContact"):
    path = src / f"pages/{page}.vue"
    replace(path, "sidePanelSections-rutv-layout-v1", "sidePanelSections-rutv-contact-details-v2")
    replace(path, "transformField(field, { showAddressModal })", "transformField(field)")
    replace(path, "import { useDoctypeModal } from '@/composables/doctypeModal'\n", "")
    replace(path, "import { useTelemetry } from '@framework/ui/telemetry'\n", "")
    replace(path, "const { capture } = useTelemetry()\n", "")
    source = path.read_text(encoding="utf-8")
    old_dialog = re.search(r"const \{ showModal \} = useDoctypeModal\(\)\n\nfunction showAddressModal\(_address\) \{.*?\n\}\n", source, re.S)
    if not old_dialog:
        raise RuntimeError(f"The former address dialog handler was not found in {path}")
    replace(path, old_dialog.group(), "")
