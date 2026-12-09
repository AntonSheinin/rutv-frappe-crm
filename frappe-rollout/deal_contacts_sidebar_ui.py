from pathlib import Path
import re


def replace(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new), encoding="utf-8")


src = Path("apps/crm/frontend/src")
desktop = src / "pages/Deal.vue"
mobile = src / "pages/MobileDeal.vue"
replace(desktop, '''      <div
        class="flex h-[45px] cursor-copy items-center border-b px-5 py-2.5 text-lg-medium text-ink-gray-9"
        @click="copyToClipboard(dealId)"
      >
        {{ __(dealId) }}
      </div>
''', "")
replace(desktop, '  copyToClipboard,\n', '')
for page in (desktop, mobile):
    replace(page, 'crm.fcrm.doctype.crm_deal.api.get_deal_contacts', 'rutv_crm_pipeline.address_links.get_deal_contacts')
    replace(page, "cache: ['deal_contacts', props.dealId]", "cache: ['deal-contacts-with-address', props.dealId]")

replace(mobile, 'v-for="(contact, i) in section.contacts"', 'v-for="(contact, i) in dealContacts.data"')
replace(mobile, 'v-else-if="section.contacts.length"', 'v-else-if="dealContacts.data?.length"')
replace(mobile, 'v-if="i != section.contacts.length - 1"', 'v-if="i != dealContacts.data.length - 1"')
source = mobile.read_text(encoding="utf-8")
match = re.search(r"  onSuccess: \(data\) => \{\n    let contactSection = sections\.data\?\.find\([\s\S]*?\n  \},\n\}\)", source)
if not match:
    raise RuntimeError("Mobile deal contact callback was not found")
replace(mobile, match.group(), '''  transform: (data) => data.map((contact, index) => ({ ...contact, opened: index === 0 })),
})''')

details = src / 'components/DealContactDetails.vue'
replace(details, '''    <div
      v-if="!visibleFields.length"''', '''    <div
      v-if="contact.street_address || contact.address_city"
      class="flex items-start gap-1 pl-1"
    >
      <MapPinIcon class="mt-1.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <div class="min-w-0 flex-1 break-words px-2.5 py-1.5">
        <div v-if="contact.street_address" dir="auto">{{ contact.street_address }}</div>
        <div v-if="contact.address_city" dir="auto">{{ contact.address_city }}</div>
      </div>
    </div>
    <div
      v-if="!visibleFields.length && !contact.street_address && !contact.address_city"''')
replace(details, "import PhoneIcon from '@/components/Icons/PhoneIcon.vue'", "import PhoneIcon from '@/components/Icons/PhoneIcon.vue'\nimport MapPinIcon from '~icons/lucide/map-pin'")

fields = src / "components/FieldLayout/Field.vue"
source = fields.read_text(encoding="utf-8")
start = source.index('    <Dropdown\n      v-else-if="field.rutv_deal_status_badge"')
end = source.index('    <FormControl', start)
replace(fields, source[start:end], "")
replace(fields, ': field.rutv_named_owner ? dealOwnerName : data[field.fieldname]"', ': data[field.fieldname]"')
replace(fields, '''      :value="field.rutv_named_owner ? data[field.fieldname] : data[field.fieldname] && getUser(data[field.fieldname]).full_name"
      :selected-label="field.rutv_named_owner ? dealOwnerName : undefined"''',
        '      :value="data[field.fieldname] && getUser(data[field.fieldname]).full_name"')
replace(fields, "import { statusesStore } from '@/stores/statuses'\n", '')
replace(fields, '  isTranslatable,\n', '')
replace(fields, '  Dropdown,\n', '')
source = fields.read_text(encoding="utf-8")
start = source.index('const { getDealStatus, statusOptions } = statusesStore()')
end = source.index('\nlet triggerOnChange', start)
replace(fields, source[start:end], "")

sidebar = src / 'components/SidePanelLayout.vue'
replace(sidebar, '<div>{{ doc[field.fieldname] }}</div>', '''<div>{{ field.fieldtype === 'User' && doc[field.fieldname]
                              ? getUser(doc[field.fieldname]).full_name : doc[field.fieldname] }}</div>''')
replace(sidebar, '''                          :value="
                            doc[field.fieldname] &&
                            getUser(doc[field.fieldname]).full_name
                          "''', '''                          :value="doc[field.fieldname]"
                          :selected-label="doc[field.fieldname] ? getUser(doc[field.fieldname]).full_name : undefined"''')

data_fields = src / 'components/Activities/DataFields.vue'
replace(data_fields, "'DataFields-rutv-layout-v2'", "'DataFields-rutv-layout-v3'")
