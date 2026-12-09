from pathlib import Path


def replace_once(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


src = Path("apps/crm/frontend/src")
page = src / "pages/Contacts.vue"
replace_once(
    page,
    '    doctype="Contact"\n  />',
    '    doctype="Contact"\n    data-url="rutv_crm_pipeline.address_links.get_contact_list"\n  />',
)
replace_once(
    page,
    """      } else if (['modified', 'creation'].includes(row)) {""",
    """      } else if (row === 'address') {
        _rows[row] = { name: contact.address, label: contact.address_label }
      } else if (['modified', 'creation'].includes(row)) {""",
)
replace_once(
    src / "components/ListViews/ContactsListView.vue",
    '            v-else-if="label"\n            class="truncate text-base"',
    '            v-else-if="label"\n            :title="column.key === \'address\' ? label : undefined"\n'
    '            class="truncate text-base"',
)
replace_once(
    src / "components/ViewControls.vue",
    """    route.params.viewType,
    ...pageFiltersKey,""",
    """    route.params.viewType,
    ...(props.dataUrl ? [props.dataUrl] : []),
    ...pageFiltersKey,""",
)
