from pathlib import Path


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


if __name__ == "__main__":
    patch_deal_creation_ui()
