from pathlib import Path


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


if __name__ == "__main__":
    patch_deal_totals_ui()
