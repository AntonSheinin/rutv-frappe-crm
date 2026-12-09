import { useColumnResize } from '@framework/ui/experimental/List'
import { computed, ref, toValue, watch } from 'vue'
import { useColumnWidthPreferences } from '@/composables/useColumnWidthPreferences'

export function useTableColumnWidths(scope, columns) {
  const { widths, replaceWidths } = useColumnWidthPreferences(scope)
  const measured = ref({})
  const { drafts, resizingFieldname, startResize } = useColumnResize({
    onResize: (key, width) => replaceWidths({ ...widths.value, ...measured.value, [key]: width }),
    onReset: () => {},
  })
  watch(resizingFieldname, (field) => {
    if (!field) measured.value = {}
  })

  const tracks = computed(() => {
    const columnsInOrder = toValue(columns)
    const activeWidths = { ...widths.value, ...measured.value, ...drafts }
    if (!columnsInOrder.some((key) => activeWidths[key])) return {}
    return Object.fromEntries(columnsInOrder.map((key) => [key, activeWidths[key] || '120px']))
  })
  const total = computed(() => Object.values(tracks.value).reduce((sum, width) => sum + parseInt(width, 10), 0))
  const tableStyle = computed(() =>
    total.value ? { tableLayout: 'fixed', width: `${total.value}px` } : {},
  )

  function resize(key, event) {
    if (!event.isPrimary || event.button !== 0) return
    const header = event.currentTarget.parentElement
    if (!header) return
    const cells = Array.from(header.parentElement.children).filter((cell) => cell.dataset.resizeColumn)
    measured.value = Object.fromEntries(
      cells.map((cell) => [cell.dataset.resizeColumn, `${Math.round(cell.getBoundingClientRect().width)}px`]),
    )
    startResize({ fieldname: key, label: key }, event)
  }

  return { tracks, total, tableStyle, resize }
}
