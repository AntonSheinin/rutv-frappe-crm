from pathlib import Path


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


if __name__ == "__main__":
    patch_lead_address_ui()
