from pathlib import Path


def replace(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new), encoding="utf-8")


frontend = Path("apps/crm/frontend")
src = frontend / "src"
legacy = frontend / "node_modules/frappe-ui/experimental/ListView"

replace(frontend / "vitest.config.js", "      { find: '@', replacement: path.resolve(import.meta.dirname, 'src') },", """      { find: '@', replacement: path.resolve(import.meta.dirname, 'src') },
      {
        find: '@framework/ui/experimental/List',
        replacement: path.resolve(import.meta.dirname, '../../frappe/ui/src/experimental/List/useColumnResize.ts'),
      },""")

view = legacy / "ListView.vue"
replace(view, "import { useReactiveSlots } from '../../src/composables/useReactiveSlots'",
        "import { useReactiveSlots } from '../../src/composables/useReactiveSlots'\nimport { useColumnWidthPreferences, useTableWidthScope } from '@/composables/useColumnWidthPreferences'")
replace(view, 'const props = defineProps({', 'const props = defineProps({\n  widthScope: { type: String, default: \'\' },')
replace(view, 'const slots = useReactiveSlots()', '''const slots = useReactiveSlots()
const { widths, setWidth } = useColumnWidthPreferences(useTableWidthScope(() => props.widthScope))
const draftWidths = reactive({})
const columns = computed(() => props.columns.map((column) => ({
  ...column,
  width: draftWidths[column.key] || widths.value[column.key] || column.width,
})))

function previewColumnWidth(key, width) {
  if (width) draftWidths[key] = width
  else delete draftWidths[key]
}

function saveColumnWidth(key, width) {
  setWidth(key, width)
  delete draftWidths[key]
}''')
replace(view, '    columns: props.columns,', '    columns: columns.value,\n    previewColumnWidth,\n    saveColumnWidth,')

header = legacy / "ListHeaderItem.vue"
replace(header, "import { ref, computed, inject, onScopeDispose } from 'vue'",
        "import { ref, inject, onScopeDispose } from 'vue'")
replace(header, '''const widthInPx = computed(() => {
  if (typeof props.item.width === 'string') {
    const parsedWidth = parseInt(props.item.width)
    if (props.item.width.includes('rem')) {
      return parsedWidth * 16
    } else if (props.item.width.includes('px')) {
      return parsedWidth
    }
  }
  return columnRef.value.offsetWidth
})

''', '')
replace(header, '''  const initialWidth = widthInPx.value
  const onPointerMove''', '''  const initialWidth = columnRef.value.getBoundingClientRect().width
  const key = props.item.key
  let width
  const onPointerMove''')
replace(header, '''    let newWidth = initialWidth + (e.clientX - initialX)

    const w = `${newWidth < 50 ? 50 : newWidth}px`
    emit('columnWidthUpdated', { key: props.item.key, width: w, save: false })
    triggerSave({ key: props.item.key, width: w })''', '''    width = `${Math.max(50, Math.round(initialWidth + e.clientX - initialX))}px`
    list.value.previewColumnWidth(key, width)''')
replace(header, '''  const onPointerEnd = (e) => {
    if (e.pointerId === pointerId) stopResize?.()
  }''', '''  const onPointerEnd = (e) => {
    if (e.pointerId !== pointerId) return
    if (e.type === 'pointerup' && width) {
      list.value.saveColumnWidth(key, width)
      triggerSave({ key, width })
    }
    stopResize?.()
  }''')
replace(header, '''  stopResize = () => {
    document.body.classList.remove''', '''  stopResize = () => {
    list.value.previewColumnWidth(key)
    document.body.classList.remove''')

for table in ("Leads", "Contacts", "Deals", "Organizations", "Tasks", "CallLogs", "DataImports", "LinkedDocs"):
    path = src / f"components/ListViews/{table}ListView.vue"
    replace(path, '  <ListView\n', f'  <ListView\n    width-scope="{table.lower()}-list"\n')

controls = src / 'components/ViewControls.vue'
replace(controls, "import { getMeta } from '@/stores/meta'", "import { getMeta } from '@/stores/meta'\nimport { useColumnWidthPreferences, useTableWidthScope } from '@/composables/useColumnWidthPreferences'")
replace(controls, 'function updateColumns(obj) {', '''const listWidthScope = computed(() => ({
  'CRM Lead': 'leads-list',
  'CRM Deal': 'deals-list',
  Contact: 'contacts-list',
  'CRM Organization': 'organizations-list',
  'CRM Task': 'tasks-list',
  'CRM Call Log': 'calllogs-list',
  'Data Import': 'dataimports-list',
})[props.doctype])
const { replaceWidths: resetColumnWidths } = useColumnWidthPreferences(useTableWidthScope(listWidthScope))

function updateColumns(obj) {
  if (obj?.reset) resetColumnWidths({})''')

home = src / "components/Home/HomeTable.vue"
replace(home, '    :columns="resizableColumns"', '    :columns="columns"\n    :width-scope="widthScope"')
replace(home, 'v-for="column in resizableColumns"', 'v-for="column in columns"')
replace(home, '        @columnWidthUpdated="({ width }) => (widths[column.key] = width)"\n', '')
replace(home, "import { computed, reactive } from 'vue'\n", '')
replace(home, 'const props = defineProps({', "defineProps({\n  widthScope: { type: String, required: true },")
replace(home, '''const widths = reactive({})
const resizableColumns = computed(() =>
  props.columns.map((column) => ({ ...column, width: widths[column.key] || column.width })),
)

''', '')
for widget in ("NoNextStep", "RecentlyOpened", "TopOpenDeals", "Tasks", "TeamRepliesWaiting", "OverdueAndUnassigned", "TeamOverview", "LeadsAndDeals"):
    path = src / f"components/Home/Widgets/{widget}.vue"
    scope = ''':width-scope="'home-records-' + tab"''' if widget == 'LeadsAndDeals' else f'width-scope="home-{widget.lower()}"'
    content = path.read_text(encoding="utf-8")
    if '<HomeTable\n' in content:
        replace(path, '<HomeTable\n', f'<HomeTable\n      {scope}\n')
    else:
        replace(path, '<HomeTable ', f'<HomeTable {scope} ')

grid = src / 'components/Controls/Grid.vue'
replace(grid, 'const { tracks, total, resize: resizeColumn } = useTableColumnWidths()', '''const { tracks, total, resize: resizeColumn } = useTableColumnWidths(
  () => `child:${props.parentDoctype}:${props.parentFieldname || props.doctype}`,
  () => fields.value.map((field) => field.fieldname),
)''')

field = src / 'components/FieldLayout/Field.vue'
replace(field, 'const { tracks, tableStyle, resize: resizeColumn } = useTableColumnWidths()\n\n', '')
replace(field, "const doctype = inject('doctype')", """const doctype = inject('doctype')
const { tracks, tableStyle, resize: resizeColumn } = useTableColumnWidths(
  () => `child:${unref(doctype)}:${props.field.fieldname}`,
  () => readOnlyColumns.value.map(([key]) => key),
)""")

setup = src / 'components/Setup/SetupImportReview.vue'
replace(setup, 'const { tracks, tableStyle, resize: resizeColumn } = useTableColumnWidths()\n\n', '')
replace(setup, '''    .map((column, key) => ({ key, label: column.df?.label, column }))''', '''    .map((column, key) => ({ key, widthKey: column.df?.fieldname || `column-${key}`, label: column.df?.label, column }))''')
replace(setup, ':data-resize-column="column.key"', ':data-resize-column="column.widthKey"')
replace(setup, 'resizeColumn(column.key, $event)', 'resizeColumn(column.widthKey, $event)')
replace(setup, 'const rows = computed', '''const { tracks, tableStyle, resize: resizeColumn } = useTableColumnWidths(
  'setup:lead-import-preview',
  () => columns.value.map((column) => column.widthKey),
)

const rows = computed''')

group = src / 'components/GroupSummaryTable.vue'
replace(group, ':groupBy="settings"', ':groupBy="displaySettings"')
replace(group, '@update:groupBy="(settings) => emit(\'update:settings\', settings)"', '@update:groupBy="updateSettings"')
replace(group, "import { computed } from 'vue'", "import { computed } from 'vue'\nimport { useColumnWidthPreferences, useTableWidthScope } from '@/composables/useColumnWidthPreferences'")
replace(group, "const { getUser } = usersStore()", '''const groupScope = computed(() => `summary:${props.doctype}:${props.settings.fields.join(',')}`)
const { saved, replaceWidths } = useColumnWidthPreferences(useTableWidthScope(groupScope))
const displaySettings = computed(() => ({ ...props.settings, widths: saved.value ?? props.settings.widths }))

function updateSettings(settings: GroupBySettings) {
  replaceWidths(settings.widths || {})
  emit('update:settings', settings)
}

const { getUser } = usersStore()''')
