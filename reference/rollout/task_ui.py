from pathlib import Path


def replace_once(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new, 1))


src = Path("apps/crm/frontend/src")
task_page = src / "pages/Tasks.vue"
replace_once(
    task_page,
    '    doctype="CRM Task"\n    :filters=',
    '    doctype="CRM Task"\n    data-url="rutv_crm_pipeline.task_views.get_task_data"\n    :filters=',
)
replace_once(
    task_page,
    '      (selections) => viewControls.updateSelections(selections)\n    "\n  />',
    '''      (selections) => viewControls.updateSelections(selections)
    "
  >
    <template #related-deal="{ row }">
      <RouterLink
        v-if="row.related_deal_name"
        :to="{ name: 'Deal', params: { dealId: row.reference_docname } }"
        :title="row.related_deal_name"
        class="block truncate text-base text-ink-gray-8 hover:underline"
        @click.stop
      >
        {{ row.related_deal_name }}
      </RouterLink>
    </template>
  </TasksListView>''',
)
replace_once(
    task_page,
    '    let _rows = {}\n    tasks.value?.data.rows.forEach',
    '    let _rows = { related_deal_name: task.related_deal_name }\n    tasks.value?.data.rows.forEach',
)
view_controls = src / "components/ViewControls.vue"
replace_once(
    view_controls,
    '  url: \'crm.api.doc.get_data\',',
    "  url: props.dataUrl || 'crm.api.doc.get_data',",
)
replace_once(
    view_controls,
    "const props = defineProps({\n",
    "const props = defineProps({\n  dataUrl: { type: String, default: '' },\n",
)
replace_once(
    src / "components/ListViews/TasksListView.vue",
    '''      <div v-if="column.key === 'due_date' && item">''',
    '''      <div
        v-if="column.key === 'reference_docname' && $slots['related-deal']"
        class="min-w-0"
      >
        <slot name="related-deal" :row="row" />
      </div>
      <div v-else-if="column.key === 'due_date' && item">''',
)
