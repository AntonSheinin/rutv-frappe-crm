from pathlib import Path


def replace_once(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


crm = Path("apps/crm")
replace_once(
    crm / "crm/api/contact.py",
    '\t\t\t"name",\n\t\t\t"organization",',
    '\t\t\t"name",\n\t\t\t"lead_name",\n\t\t\t"organization",',
)
src = crm / "frontend/src"
for component in ("Contact", "MobileContact"):
    page = src / f"pages/{component}.vue"
    replace_once(page, "import { organizationsStore } from '@/stores/organizations.js'\n", "")
    replace_once(page, "const { getOrganization } = organizationsStore()\n", "")
    replace_once(
        page,
        """    organization: {
      label: deal.organization,
      logo: getOrganization(deal.organization)?.organization_logo,
    },""",
        "    lead_name: deal.lead_name || deal.name,",
    )
    replace_once(
        page,
        """    label: __('Organization'),
    key: 'organization',
    width: '11rem',""",
        """    label: __('Deal Name'),
    key: 'lead_name',
    width: '18rem',""",
    )
    replace_once(page, "cache: ['deals', props.contactId]", "cache: ['contact-linked-deals-v2', props.contactId]")
    replace_once(page, "tab.label === 'Deals' && rows.length", "tab.value === 'deals' && rows.length")
replace_once(src / "pages/MobileContact.vue", "tab.label === 'Deals' && !rows.length", "tab.value === 'deals' && !rows.length")

replace_once(
    src / "components/Activities/DataFields.vue",
    "cache: ['DataFields-rutv-layout-v1', props.doctype],",
    """cache: [props.doctype === 'Contact' ? 'DataFields-rutv-contact-v2' : 'DataFields-rutv-layout-v1', props.doctype],""",
)
