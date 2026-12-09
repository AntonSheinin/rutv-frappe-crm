from pathlib import Path


def replace_once(path, old, new):
    content = path.read_text(encoding="utf-8")
    if content.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(content.replace(old, new, 1), encoding="utf-8")


src = Path("apps/crm/frontend/src")
field = src / "components/FieldLayout/Field.vue"
replace_once(
    field,
    '      type="textarea"\n      :value="data[field.fieldname]"',
    '      type="textarea"\n      :rows="field.rows"\n      :value="data[field.fieldname]"',
)

for component, indent in (("Deal", "      "), ("MobileDeal", "    ")):
    page = src / f"pages/{component}.vue"
    replace_once(page, indent + '<AssignTo v-model="assignees.data" doctype="CRM Deal" :docname="dealId" />\n', "")
    replace_once(page, "import AssignTo from '@/components/AssignTo.vue'\n", "")

mobile = src / "pages/MobileDeal.vue"
replace_once(
    mobile,
    '''    v-if="doc.name"
    class="flex h-12 items-center justify-between gap-2 border-b px-3 py-2.5"''',
    '''    v-if="doc.name && (document._actions?.length || document.actions?.length)"
    class="flex h-12 items-center justify-end gap-2 border-b px-3 py-2.5"''',
)
replace_once(mobile, "  assignees,\n", "")
replace_once(mobile, '              @afterFieldChange="reloadAssignees"\n', "")
replace_once(mobile, '          @afterSave="reloadAssignees"\n', "")
replace_once(
    mobile,
    '''    document.save.submit(null, {
      onSuccess: () => reloadAssignees(data),
    })''',
    "    document.save.submit()",
)
replace_once(
    mobile,
    '''
function reloadAssignees(data) {
  if (Object.hasOwn(data ?? {}, 'deal_owner')) {
    assignees.reload()
  }
}
''',
    "",
)
