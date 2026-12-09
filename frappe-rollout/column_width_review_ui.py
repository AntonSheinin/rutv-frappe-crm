from pathlib import Path


frontend = Path("apps/crm/frontend")
src = frontend / "src"


def replace(path, old, new, count=1):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != count:
        raise ValueError(f"Unexpected source in {path}: {old}")
    path.write_text(source.replace(old, new), encoding="utf-8")


widths = src / "composables/useColumnWidthPreferences.js"
replace(widths, "export function useTableWidthScope(table) {",
        "export function useTableWidthScope(table, perView = true) {")
replace(widths,
        "    return name && [name, route?.name || '', route?.params?.viewType || '', route?.query?.view || ''].join(':')",
        """    const view = toValue(perView)
    return name && [name, route?.name || '', view ? route?.params?.viewType || '' : '',
      view ? route?.query?.view || '' : ''].join(':')""")
replace(widths, """export function useColumnWidthPreferences(scope) {
  const session = sessionStore()
  const key = computed(() => {
    const table = toValue(scope)
    return session.user && table ? JSON.stringify(['rutv-crm-column-widths', session.user, table]) : ''
  })""", """export function useColumnWidthPreferences(scope, previousScope) {
  const session = sessionStore()
  function storageKey(table) {
    return session.user && table ? JSON.stringify(['rutv-crm-column-widths', session.user, table]) : ''
  }
  const key = computed(() => storageKey(toValue(scope)))
  const previousKey = computed(() => storageKey(toValue(previousScope)))""")
replace(widths, """    saved.value = key.value ? readColumnWidths(storage(), key.value) : null
  }""", """    saved.value = key.value ? readColumnWidths(storage(), key.value) : null
    if (saved.value === null && key.value && previousKey.value && previousKey.value !== key.value) {
      const previous = readColumnWidths(storage(), previousKey.value)
      if (previous !== null) replaceWidths(previous)
    }
  }""")
replace(widths, "  watch(key, load, { immediate: true, flush: 'sync' })",
        "  watch([key, previousKey], load, { immediate: true, flush: 'sync' })")
replace(widths, "  return { saved, widths, replaceWidths, setWidth }", """  function removeWidth(column) {
    if (!Object.hasOwn(widths.value, column)) return
    const next = { ...widths.value }
    delete next[column]
    replaceWidths(next)
  }

  return { saved, widths, replaceWidths, setWidth, removeWidth }""")

legacy = frontend / "node_modules/frappe-ui/experimental/ListView"
replace(legacy / "ListView.vue", "  widthScope: { type: String, default: '' },",
        "  widthScope: { type: String, default: '' },\n  widthPerView: { type: Boolean, default: true },")
replace(legacy / "ListView.vue",
        "const { widths, setWidth } = useColumnWidthPreferences(useTableWidthScope(() => props.widthScope))",
        """const table = () => props.widthScope
const { widths, setWidth } = useColumnWidthPreferences(
  useTableWidthScope(table, () => props.widthPerView),
  useTableWidthScope(table),
)""")
replace(legacy / "ListHeaderItem.vue", """const triggerSave = useDebounceFn((payload) => {
  emit('columnWidthUpdated', { ...payload, save: true })
}, props.debounce)""", """const triggerSave = useDebounceFn((payload) => {
  const current = list.value.columns.find((column) => column.key === payload.key)
  if (current?.width === payload.width) emit('columnWidthUpdated', { ...payload, save: true })
}, props.debounce)""")

listviews = src / "components/ListViews"
for name, scope_line in (
    ("Deals", """    :width-scope="options.widthScope || 'deals-list'"\n"""),
    ("Contacts", '    width-scope="contacts-list"\n'),
):
    replace(listviews / f"{name}ListView.vue", scope_line,
            scope_line + '    :width-per-view="options.widthPerView ?? true"\n')
replace(listviews / "LinkedDocsListView.vue", '    width-scope="linkeddocs-list"\n',
        '    width-scope="linkeddocs-list"\n    :width-per-view="false"\n')
replace(src / "components/Home/HomeTable.vue", '    :width-scope="widthScope"\n',
        '    :width-scope="widthScope"\n    :width-per-view="false"\n')
for name in ("Organization", "MobileOrganization"):
    replace(src / f"pages/{name}.vue",
            ':options="{ selectable: false, showTooltip: false, resizeColumn: true }"',
            ':options="{ selectable: false, showTooltip: false, resizeColumn: true, widthPerView: false }"',
            count=2)

failure_logs = src / "components/Settings/LeadSyncing/FailureLogs.vue"
replace(failure_logs, '    :rows="failedLeadSyncLogList?.data"',
        '    :rows="failedLeadSyncLogList?.data"\n    row-key="name"\n    width-scope="lead-sync-failure-logs"\n    :width-per-view="false"')
replace(failure_logs, "      resizeColumn: false,", "      resizeColumn: true,")

columns = src / "components/ColumnSettings.vue"
replace(columns, """function updateColumn(c) {
  edit.value = false""", """function updateColumn(c) {
  const widthKey = c.old?.width !== c.width ? c.key : undefined
  edit.value = false""")
replace(columns, """  apply()
}

function cancelUpdate()""", """  apply(false, false, false, widthKey)
}

function cancelUpdate()""")
replace(columns, "function apply(reload = false, isDefault = false, reset = false) {",
        "function apply(reload = false, isDefault = false, reset = false, widthKey) {")
replace(columns, "    reset,\n  }", "    reset,\n    widthKey,\n  }")

controls = src / "components/ViewControls.vue"
replace(controls, """const { replaceWidths: resetColumnWidths } = useColumnWidthPreferences(useTableWidthScope(listWidthScope))

function updateColumns(obj) {
  if (obj?.reset) resetColumnWidths({})""", """const { replaceWidths, removeWidth } = useColumnWidthPreferences(useTableWidthScope(listWidthScope))

function updateColumns(obj) {
  if (obj?.reset || obj?.isDefault) replaceWidths({})
  else if (obj?.widthKey) removeWidth(obj.widthKey)""")
