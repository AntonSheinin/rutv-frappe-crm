from pathlib import Path
import re

root = Path("apps/crm/frontend/src")


def edit(path, action):
    file = root / path
    text = file.read_text()
    changed = action(text)
    if changed != text:
        file.write_text(changed)


def replace(text, before, after=""):
    if text.count(before) != 1:
        raise ValueError(f"Expected one occurrence of {before[:90]!r}")
    return text.replace(before, after, 1)


def remove_block(text, start, end):
    i = text.index(start)
    j = text.index(end, i + len(start))
    return text[:i] + text[j:]


def conversion(text):
    text = remove_block(text,
        '      <div class="mb-4 flex items-center gap-2 text-ink-gray-5">',
        '      <div class="mb-4 mt-6 flex items-center gap-2 text-ink-gray-5">')
    text = replace(text, 'mb-4 mt-6 flex items-center gap-2', 'mb-4 flex items-center gap-2')
    for line in (
        "import OrganizationsIcon from '@/components/Icons/OrganizationsIcon.vue'\n",
        "const existingOrganizationChecked = ref(false)\n",
        "const existingOrganization = ref('')\n",
        "    existing_organization: existingOrganization.value,\n",
        "    existingOrganizationChecked.value = false\n",
        "    existingOrganization.value = ''\n",
    ):
        if line == "    existingOrganization.value = ''\n":
            continue
        text = replace(text, line)
    text = remove_block(text, "  if (existingOrganizationChecked.value && !existingOrganization.value) {",
                        "  if (!existingContactChecked.value && existingContact.value) {")
    text = remove_block(text, "  if (!existingOrganizationChecked.value && existingOrganization.value) {",
                        "  await triggerConvertToDeal")
    text = replace(text, "    existingOrganization.value = ''\n")
    return text


def desktop_deal(text):
    text = remove_block(text, '        <Tooltip :text="__(\'Organization Logo\')">',
                        '        <div class="flex flex-col gap-2.5 truncate text-ink-gray-9">')
    text = replace(text, '        <div class="flex flex-col gap-2.5 truncate text-ink-gray-9">',
                   '        <Avatar size="3xl" class="size-12" :label="title" />\n'
                   '        <div class="flex flex-col gap-2.5 truncate text-ink-gray-9">')
    text = remove_block(text, '          <Tooltip :text="organization?.name || __(\'Set an Organization\')">',
                        '          <div class="flex gap-1.5">')
    text = replace(text, '          <div class="flex gap-1.5">',
                   '          <div class="truncate text-3xl-medium">{{ title }}</div>\n'
                   '          <div class="flex gap-1.5">')
    text = remove_block(text, '            <Button\n              :tooltip="__(\'Go to Website\')"',
                        '            <Button\n              :tooltip="__(\'Attach a File\')"')
    text = remove_block(text, '  <OrganizationModal\n', '  <ContactModal\n')
    text = remove_block(text, 'const organizationDocument = ref(null)\n', 'const { markVisited }')
    text = remove_block(text, 'function getParsedSections(_sections) {', 'const showContactModal')
    for line in (
        "import OrganizationModal from '@/components/Modals/OrganizationModal.vue'\n",
        "  openWebsite,\n",
        "const showOrganizationModal = ref(false)\n",
        "const _organization = ref({})\n",
        "  transform: (data) => getParsedSections(data),\n",
    ):
        text = replace(text, line)
    icon = "import LinkIcon from '@/components/Icons/LinkIcon.vue'\n"
    if icon in text and text.count("LinkIcon") == 2:  # import binding and source filename
        text = replace(text, icon)
    return replace(text, "  return doc.value?.[t] || props.dealId", "  return doc.value?.lead_name || doc.value?.[t] || props.dealId")


def remove_displayed_company(text):
    text,n=re.subn(r'(?ms)^\s*<div\s+v-if="contact\.doc\.company_name"[^>]*>\s*{{ contact\.doc\.company_name }}\s*</div>', '', text)
    if n != 1:
        raise ValueError("Expected the contact company display")
    return text


edit("components/Modals/ConvertToDealModal.vue", conversion)
edit("components/Modals/LeadModal.vue", lambda t: replace(t, "  lead.doc.no_of_employees = '1-10'\n"))
edit("components/Modals/DealModal.vue", lambda t: replace(t, "  deal.doc.no_of_employees = '1-10'\n"))
edit("pages/Deal.vue", desktop_deal)
edit("pages/Contact.vue", remove_displayed_company)

for path in (
    "components/Modals/LeadModal.vue",
    "components/Modals/ContactModal.vue",
    "components/Modals/DealModal.vue",
    "components/Modals/ConvertToDealModal.vue",
    "components/Modals/QuickEntryModal.vue",
    "components/Modals/CreateDocumentModal.vue",
    "components/Modals/DataFieldsModal.vue",
    "components/Activities/DataFields.vue",
    "pages/Lead.vue",
    "pages/Contact.vue",
    "pages/MobileLead.vue",
    "pages/MobileDeal.vue",
    "pages/MobileContact.vue",
):
    edit(path, lambda text: re.sub(
        r"cache: \['(QuickEntry|QuickEntryModal|RequiredFields|DataFields|DataFieldsModal|sidePanelSections)'",
        lambda m: f"cache: ['{m[1]}-rutv-layout-v1'", text,
    ))

def statuses(text):
    for cache, mapping in (('lead', 'leadStatusesByName'), ('deal', 'dealStatusesByName')):
        text = replace(text, f"cache: '{cache}-statuses'", f"cache: '{cache}-statuses-rutv-v1'")
        anchor = f"      for (let status of statuses) {{\n        status.color = parseColor(status.color)\n        {mapping}"
        text = replace(text, anchor,
            f"      for (const name of Object.keys({mapping})) delete {mapping}[name]\n" + anchor)
    return text

edit("stores/statuses.js", statuses)

def hide_enrichment(text):
    text = remove_block(text, "      <EnrichFromWebsite\n", "      <AssignTo")
    text = replace(text, "import EnrichFromWebsite from '@/components/EnrichFromWebsite.vue'\n")
    return replace(text, "function onEnriched() {\n  document.reload?.()\n  sections.reload()\n}\n\n")


def desktop_lead(text):
    text = hide_enrichment(text)
    text = remove_block(text, '                <Button\n                  :tooltip="__(\'Go to Website\')"',
                        '                <Button\n                  :tooltip="__(\'Attach a File\')"')
    text = replace(text, "import LinkIcon from '@/components/Icons/LinkIcon.vue'\n")
    return replace(text, "  openWebsite,\n")


def mobile_deal(text):
    text = remove_block(text, "  <OrganizationModal\n", "  <ContactModal\n")
    text = remove_block(text, "function getParsedFields(sections) {", "const showContactModal")
    for line in (
        "import OrganizationModal from '@/components/Modals/OrganizationModal.vue'\n",
        "const showOrganizationModal = ref(false)\n",
        "const _organization = ref({})\n",
        "  transform: (data) => getParsedFields(data),\n",
        "                          company_name: doc.organization,\n",
    ):
        text = replace(text, line)
    return replace(text, ':title="doc.organization"', ':title="doc.lead_name || dealId"')


def mobile_contact(text):
    text, n = re.subn(r'(?ms)^\s*<Avatar\s+v-if="contact\.doc\.company_name".*?/>', '', text)
    if n != 1:
        raise ValueError("Expected the mobile company display")
    return text


edit("pages/Lead.vue", desktop_lead)
edit("pages/Deal.vue", lambda text: replace(hide_enrichment(text), "                      company_name: doc.organization,\n"))
edit("pages/MobileDeal.vue", mobile_deal)
edit("pages/MobileContact.vue", mobile_contact)
edit("components/Modals/ContactModal.vue", lambda text: replace(
    text, 'class="bg-surface-elevation-2 px-4 pb-6 pt-5 sm:px-6"',
    'class="max-h-[calc(100dvh-8rem)] overflow-y-auto bg-surface-elevation-2 px-4 pb-6 pt-5 sm:px-6"',
))

edit("components/Modals/DealModal.vue", lambda text: replace(
    text, "onMounted(() => {\n  Object.assign(deal.doc, props.defaults)",
    "onMounted(() => {\n  deal.doc = { __newDocument: true, doctype: 'CRM Deal' }\n"
    "  Object.assign(deal.doc, props.defaults)",
))

edit("components/Modals/LeadModal.vue", lambda text: replace(
    replace(text, "getLeadStatus(lead.doc.status).color", "getLeadStatus(lead.doc.status)?.color"),
    "  if (!lead.doc?.status && leadStatuses.value[0]?.value) {\n"
    "    lead.doc.status = leadStatuses.value[0].value\n  }",
    "  lead.doc.status ||= 'New'",
))
edit("components/Modals/DealModal.vue", lambda text: replace(
    text, "  if (!deal.doc.status && dealStatuses.value[0].value) {\n"
    "    deal.doc.status = dealStatuses.value[0].value\n  }",
    "  deal.doc.status = 'New'",
))


def contact_appointments(text):
    text = replace(
        text,
        "import SidePanelLayout from '@/components/SidePanelLayout.vue'\n",
        "import SidePanelLayout from '@/components/SidePanelLayout.vue'\n"
        "import ContactAppointments from '@/components/ContactAppointments.vue'\n",
    )
    pattern = r'(?m)^([ ]*)<SidePanelLayout'
    text, count = re.subn(
        pattern,
        r'\1<ContactAppointments :contact="contact.doc" @saved="contact.reload()" />\n\1<SidePanelLayout',
        text,
    )
    if count != 1:
        raise ValueError("Expected one Contact side panel")
    return text


edit("pages/Contact.vue", contact_appointments)
edit("pages/MobileContact.vue", contact_appointments)
(root / "components/ContactAppointments.vue").write_text("""<template>
  <div v-if="Array.isArray(contact.custom_customer_appointments)" class="px-3 pt-3">
    <Button
      class="w-full"
      variant="subtle"
      iconLeft="lucide-calendar-days"
      :label="__('Appointments')"
      @click="open"
    />
    <Dialog v-model:open="visible" :title="__('Appointments')" size="xl" showCloseButton>
      <template #default>
        <Grid
          v-model="rows"
          v-model:parent="draft"
          doctype="RuTV Customer Appointment"
          parentDoctype="Contact"
          parentFieldname="custom_customer_appointments"
        />
        <ErrorMessage v-if="error" class="mt-3" :message="error" />
      </template>
      <template #actions>
        <Button variant="solid" :label="__('Save')" :loading="saving" @click="save" />
      </template>
    </Dialog>
  </div>
</template>

<script setup>
import Grid from '@/components/Controls/Grid.vue'
import { Dialog, call } from 'frappe-ui'
import { provide, ref } from 'vue'

const props = defineProps({ contact: { type: Object, required: true } })
const emit = defineEmits(['saved'])
const visible = ref(false)
const draft = ref({})
const rows = ref([])
const saving = ref(false)
const error = ref('')

provide('triggerOnChange', (field, value, row) => {
  row[field] = value
})

function open() {
  draft.value = { name: props.contact.name, modified: props.contact.modified }
  rows.value = JSON.parse(JSON.stringify(props.contact.custom_customer_appointments))
  error.value = ''
  visible.value = true
}

async function save() {
  saving.value = true
  error.value = ''
  try {
    const result = await call('rutv_crm_pipeline.customer_fields.save_contact_appointments', {
      contact: draft.value.name,
      modified: draft.value.modified,
      rows: rows.value,
    })
    emit('saved', result)
    visible.value = false
  } catch (err) {
    error.value = err.messages?.[0] || err.message
  } finally {
    saving.value = false
  }
}
</script>
""")


def child_currency(text):
    return replace(
        text,
        "        // TODO: Handle this case\n",
        "        const [parentType, linkField, currencyField] = df.options.split(':')\n"
        "        if (linkField === 'parent' && parentDoc?.doctype === parentType && parentDoc[currencyField]) {\n"
        "          currency = parentDoc[currencyField]\n"
        "        }\n",
    )


edit("stores/meta.js", child_currency)


edit("components/FieldLayout/Field.vue", lambda text: replace(
    text,
    "  let hideEmptyReadOnlyField =\n    isNull",
    "  let hideEmptyReadOnlyField =\n    !field.show_empty_read_only &&\n    isNull",
))


def patch_lead_address_ui():
    path = Path("apps/crm/frontend/src/components/Modals/LeadModal.vue")
    source = path.read_text(encoding="utf-8")
    changes = {
        "import { useDocument } from '@/data/document'":
            "import { useDocument } from '@/data/document'\n"
            "import { useDoctypeModal } from '@/composables/doctypeModal'",
        "const leadStatuses = computed(() => statusOptions('lead'))":
            """const leadStatuses = computed(() => statusOptions('lead'))
const { showModal } = useDoctypeModal()

function showLeadAddress(address) {
  showModal({
    name: address || null,
    doctype: 'Address',
    callbacks: {
      afterInsert: (doc) => {
        capture('address_created')
        lead.doc.custom_address = doc.name
      },
    },
  })
}""",
        "cache: ['QuickEntry-rutv-layout-v1', 'CRM Lead']":
            "cache: ['QuickEntry-rutv-layout-v2', 'CRM Lead']",
        "            if (field.fieldtype === 'Table') {":
            """            if (field.fieldname === 'custom_address') {
              field.create = (_value, close) => {
                showLeadAddress()
                close()
              }
              field.edit = showLeadAddress
            }

            if (field.fieldtype === 'Table') {""",
    }
    for original, replacement in changes.items():
        if source.count(original) != 1:
            raise ValueError(f"Expected one occurrence of {original}")
        source = source.replace(original, replacement, 1)
    path.write_text(source, encoding="utf-8")


patch_lead_address_ui()


def patch_contact_creation_ui():
    path = Path("apps/crm/frontend/src/components/Modals/ContactModal.vue")
    source = path.read_text(encoding="utf-8")
    changes = {
        """:size="'xl'" bare>""": """:size="'3xl'" bare>""",
        "cache: ['QuickEntry-rutv-layout-v1', 'Contact']":
            "cache: ['QuickEntry-rutv-layout-v3', 'Contact']",
        """            if (field.fieldname == 'email_id') {
              field.read_only = false
            } else if (field.fieldname == 'mobile_no') {
              field.read_only = false
            } else if (field.fieldname == 'address') {
              field.create = (value, close) => {
                _contact.doc.address = value""":
            """            if (['email_id', 'mobile_no', 'phone'].includes(field.fieldname)) {
              field.read_only = false
            } else if (field.fieldname == 'address') {
              field.create = (_value, close) => {""",
        """  if (_contact.doc.email_id) {
    _contact.doc.email_ids = [
      { email_id: _contact.doc.email_id, is_primary: 1 },
    ]
    delete _contact.doc.email_id
  }

  if (_contact.doc.mobile_no) {
    _contact.doc.phone_nos = [
      { phone: _contact.doc.mobile_no, is_primary_mobile_no: 1 },
    ]
    delete _contact.doc.mobile_no
  }

  await triggerOnBeforeCreate?.()

  insertContact.submit({
    doc: {
      doctype: 'Contact',
      ..._contact.doc,
    },
  })
}""":
            """  await triggerOnBeforeCreate?.()

  const { email_id, mobile_no, phone, ...doc } = _contact.doc
  if (email_id) doc.email_ids = [{ email_id, is_primary: 1 }]
  if (phone || mobile_no) {
    doc.phone_nos = withPrimaryContactNumbers(doc.phone_nos, phone, mobile_no)
  }

  insertContact.submit({ doc: { doctype: 'Contact', ...doc } })
}

function withPrimaryContactNumbers(existingRows, phone, mobileNo) {
  const rows = (existingRows || []).map((row) => ({ ...row }))
  for (const [number, flag] of [
    [phone, 'is_primary_phone'],
    [mobileNo, 'is_primary_mobile_no'],
  ]) {
    if (!number) continue
    for (const row of rows) row[flag] = 0
    let row = rows.find((entry) => entry.phone === number)
    if (!row) {
      row = { phone: number }
      rows.push(row)
    }
    row[flag] = 1
  }
  return rows
}""",
    }
    for original, replacement in changes.items():
        if source.count(original) != 1:
            raise ValueError(f"Expected one occurrence of {original}")
        source = source.replace(original, replacement, 1)
    path.write_text(source, encoding="utf-8")


patch_contact_creation_ui()


def patch_deal_creation_ui():
    path = Path("apps/crm/frontend/src/components/Modals/DealModal.vue")
    source = path.read_text(encoding="utf-8")
    changes = {
        """              <div
                v-if="hasContactSections"
                class="flex items-center gap-3 text-sm text-ink-gray-5"
              >
                <div>{{ __('Choose Existing Contact') }}</div>
                <Switch v-model="chooseExistingContact" />
              </div>
""": "",
        "</Dialog>\n</template>": """</Dialog>
  <ContactModal
    v-if="showContactModal"
    v-model="showContactModal"
    :options="contactModalOptions"
  />
</template>""",
        "import EditIcon from '@/components/Icons/EditIcon.vue'":
            "import ContactModal from '@/components/Modals/ContactModal.vue'\n"
            "import EditIcon from '@/components/Icons/EditIcon.vue'",
        "const hasContactSections = ref(true)\n": "",
        "const chooseExistingContact = ref(false)": """const showContactModal = ref(false)
const contactModalOptions = {
  redirect: false,
  afterInsert: (contact) => { deal.doc.contact = contact.name },
}""",
        "cache: ['QuickEntry-rutv-layout-v1', 'CRM Deal']":
            "cache: ['QuickEntry-rutv-layout-v2', 'CRM Deal']",
        """          } else if (
            ['contact_section', 'contact_details_section'].includes(
              section.name,
            )
          ) {
            hasContactSections.value = true
""": "",
        """            if (field.fieldtype === 'Table') {
              deal.doc[field.fieldname] = []
""": """            if (field.fieldname === 'contact') {
              field.create = (_value, close) => {
                close()
                showContactModal.value = true
              }
            }

            if (field.fieldtype === 'Table') {
              deal.doc[field.fieldname] ??= []
""",
        """  [chooseExistingOrganization, chooseExistingContact, () => tabs.data],
  ([organization, contact]) => {""": """  [chooseExistingOrganization, () => tabs.data],
  ([organization]) => {""",
        """        } else if (section.name === 'contact_section') {
          section.hidden = !contact
        } else if (section.name === 'contact_details_section') {
          section.hidden = contact
""": "",
        "  if (chooseExistingContact.value) {": "  if (deal.doc.contact) {",
        "  } else deal.doc['contact'] = null": "  }",
        "  chooseExistingContact.value = Boolean(props.defaults.contact)\n": "",
    }
    for original, replacement in changes.items():
        if source.count(original) != 1:
            raise ValueError(f"Expected one occurrence of {original}")
        source = source.replace(original, replacement, 1)
    source = source.replace("hasOrganizationSections || hasContactSections", "hasOrganizationSections")
    path.write_text(source, encoding="utf-8")


patch_deal_creation_ui()


def patch_deal_totals_ui():
    path = Path("apps/crm/frontend/src/components/Modals/DealModal.vue")
    source = path.read_text(encoding="utf-8")
    start = source.index('            <div\n              v-if="hasOrganizationSections"')
    end = source.index("            <FieldLayout", start)
    source = source[:start] + source[end:]
    changes = {
        "import { Dialog, Switch, createResource } from 'frappe-ui'":
            "import { Dialog, createResource } from 'frappe-ui'",
        "const hasOrganizationSections = ref(true)\n\n": "",
        "const chooseExistingOrganization = ref(false)\n": "",
        "  chooseExistingOrganization.value = Boolean(props.defaults.organization)\n": "",
        "cache: ['QuickEntry-rutv-layout-v2', 'CRM Deal']":
            "cache: ['QuickEntry-rutv-layout-v3', 'CRM Deal']",
        "    hasOrganizationSections.value = false\n": "",
        """          if (
            ['organization_section', 'organization_details_section'].includes(
              section.name,
            )
          ) {
            hasOrganizationSections.value = true
          }
""": "",
        """watch(
  [chooseExistingOrganization, () => tabs.data],
  ([organization]) => {
    tabs.data?.forEach((tab) => {
      tab.sections.forEach((section) => {
        if (section.name === 'organization_section') {
          section.hidden = !organization
        } else if (section.name === 'organization_details_section') {
          section.hidden = organization
        }
      })
    })
  },
  { immediate: true },
)""":
            """watch(
  [() => deal.doc, () => deal.doc.net_total],
  ([doc, netTotal]) => {
    doc.deal_value = netTotal ?? 0
  },
  { immediate: true },
)""",
    }
    for original, replacement in changes.items():
        if source.count(original) != 1:
            raise ValueError(f"Expected one occurrence of {original}")
        source = source.replace(original, replacement, 1)
    path.write_text(source, encoding="utf-8")

    layout = Path("apps/crm/frontend/src/components/FieldLayout/FieldLayout.vue")
    source = layout.read_text(encoding="utf-8")
    original = '            <Section :section="section" :data-name="section.name" />'
    replacement = """            <h3
              v-if="section.headingOnly && !section.hidden"
              :data-name="section.name"
              class="border-t border-outline-elevation-2 mt-5 pt-5 text-lg font-medium text-ink-gray-9"
            >
              {{ __(section.label) }}
            </h3>
            <Section v-else :section="section" :data-name="section.name" />"""
    if source.count(original) != 1:
        raise ValueError("Expected one section renderer")
    layout.write_text(source.replace(original, replacement, 1), encoding="utf-8")


patch_deal_totals_ui()
