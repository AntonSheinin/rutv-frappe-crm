from pathlib import Path


src = Path("apps/crm/frontend/src")


def replace(path, old, new):
    path = src / path
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise ValueError(f"Unexpected frontend source in {path}: {old}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


control = "components/Controls/ContactAddressControl.vue"
replace(control, '''    :label="currentAddress?.label || (value ? __('Address') : __('Add Address'))"
    :title="currentAddress?.label"''', '''    :label="currentAddress?.label || (value ? __('Address') : legacyText || emptyLabel || __('Add Address'))"
    :title="currentAddress?.label || (!value ? legacyText : undefined)"''')
replace(control, "  disabled: Boolean,", """  disabled: Boolean,
  legacyText: String,
  emptyLabel: String,""")
replace(control, "    name: props.value || null,", """    name: props.value || null,
    defaults: !props.value && props.legacyText ? { address_line1: props.legacyText } : {},""")

field = "components/FieldLayout/Field.vue"
replace(field, '''      v-else-if="doctype === 'Contact' && field.fieldname === 'address' && data.name && !data.__newDocument"
      :value="data.address"''', '''      v-else-if="doctype === 'Contact' && ['address', 'custom_additional_address_link'].includes(field.fieldname) && data.name && !data.__newDocument"
      :value="data[field.fieldname]"
      :legacy-text="field.fieldname === 'custom_additional_address_link' ? data.custom_additional_address : undefined"
      :empty-label="field.fieldname === 'custom_additional_address_link' ? __('Add Additional Address') : undefined"''')

section = "components/FieldLayout/Section.vue"
replace(section, '''      class="flex sm:flex-row flex-col gap-4 text-lg-medium"
      :class="{ 'px-3 sm:px-5': hasTabs }"''', '''      class="flex gap-4 text-lg-medium"
      :class="[section.singleRow ? 'flex-row' : 'flex-col sm:flex-row', { 'px-3 sm:px-5': hasTabs }]"''')
replace(section, ''':class="{ 'mt-6': section.label && !section.hideLabel }"''',
        ''':class="{ 'mt-6': section.label && !section.hideLabel, 'min-w-0': section.singleRow }"''')

sidebar = "components/SidePanelLayout.vue"
replace(sidebar, '                class="column flex flex-col gap-1.5 overflow-y-auto"',
        '''                class="column gap-1.5 overflow-y-auto"
                :class="doctype === 'Contact' ? 'grid grid-cols-2' : 'flex flex-col'"''')
replace(sidebar, '''                    :class="
                      isTextareaField(field) ? 'items-start' : 'items-center'
                    "''', '''                    :class="[
                      contactAddress(field) ? 'min-w-0 flex-col items-stretch' : isTextareaField(field) ? 'items-start' : 'items-center',
                      doctype === 'Contact' && !contactAddress(field) ? 'col-span-2' : '',
                    ]"''')
replace(sidebar, '''                        class="w-[35%] min-w-20 shrink-0 flex items-center gap-0.5"
                        :class="{ 'pt-[9px]': isTextareaField(field) }"''',
        '''                        class="shrink-0 flex items-center gap-0.5"
                        :class="[
                          contactAddress(field) ? 'w-full min-w-0' : 'w-[35%] min-w-20',
                          { 'pt-[9px]': isTextareaField(field) },
                        ]"''')
replace(sidebar, "                        ['Button', 'HTML'].includes(field.fieldtype)\n",
        "                        contactAddress(field) || ['Button', 'HTML'].includes(field.fieldtype)\n")
replace(sidebar, '''                          v-if="doctype === 'Contact' && field.fieldname === 'address'"
                          :value="doc.address"''', '''                          v-if="contactAddress(field)"
                          :value="doc[field.fieldname]"
                          :legacy-text="field.fieldname === 'custom_additional_address_link' ? doc.custom_additional_address : undefined"
                          :empty-label="field.fieldname === 'custom_additional_address_link' ? __('Add Additional Address') : undefined"''')
replace(sidebar, "const doc = computed(() => document.doc || {})\n", """const doc = computed(() => document.doc || {})

function contactAddress(field) {
  return props.doctype === 'Contact' && ['address', 'custom_additional_address_link'].includes(field.fieldname)
}
""")

for page in ("Contact", "MobileContact"):
    replace(f"pages/{page}.vue", "'sidePanelSections-rutv-contact-details-v2'", "'sidePanelSections-rutv-contact-details-v3'")
replace("components/Activities/DataFields.vue", "'DataFields-rutv-contact-v5'", "'DataFields-rutv-contact-v6'")
