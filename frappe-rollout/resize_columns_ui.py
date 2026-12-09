from pathlib import Path
import re


root = Path("apps/crm/frontend")
src = root / "src"


def replace(path, old, new, count=1):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != count:
        raise RuntimeError(f"Expected {count} matches in {path}: {old}")
    path.write_text(source.replace(old, new), encoding="utf-8")


for name in ("Contact", "MobileContact", "Organization", "MobileOrganization"):
    path = src / f"pages/{name}.vue"
    count = 1 if name.endswith("Contact") else 2
    replace(path, ":options=\"{ selectable: false, showTooltip: false }\"",
            ":options=\"{ selectable: false, showTooltip: false, resizeColumn: true }\"", count)
    source = path.read_text(encoding="utf-8")
    source, n = re.subn(r"(import \{ )([^\n]+)( \} from 'vue')", r"\1reactive, \2\3", source)
    if n != 1:
        raise RuntimeError(f"Expected one Vue import in {path}")
    source, n = re.subn(r"const (dealColumns|contactColumns) = \[(.*?)\n\]", r"const \1 = reactive([\2\n])",
                        source, flags=re.DOTALL)
    if n != count:
        raise RuntimeError(f"Expected {count} linked-table column sets in {path}")
    path.write_text(source, encoding="utf-8")

home = src / "components/Home/HomeTable.vue"
replace(home, "resizeColumn: false,", "resizeColumn: true,")
replace(home, ':columns="columns"', ':columns="resizableColumns"')
replace(home, 'v-for="column in columns"', 'v-for="column in resizableColumns"')
replace(home, ':item="column"', ':item="column"\n        @columnWidthUpdated="({ width }) => (widths[column.key] = width)"')
replace(home, "defineProps({", "const props = defineProps({")
replace(home, "import { Tooltip } from 'frappe-ui'", "import { Tooltip } from 'frappe-ui'\nimport { computed, reactive } from 'vue'")
replace(home, "const sort = defineModel", """const widths = reactive({})
const resizableColumns = computed(() =>
  props.columns.map((column) => ({ ...column, width: widths[column.key] || column.width })),
)

const sort = defineModel""")

header = root / "node_modules/frappe-ui/experimental/ListView/ListHeaderItem.vue"
replace(header, "cursor-col-resize justify-center", "cursor-col-resize touch-none justify-center")
replace(header, '@mousedown="startResizing"', '@pointerdown.stop.prevent="startResizing"')
replace(header, "import { ref, computed, inject }", "import { ref, computed, inject, onScopeDispose }")
replace(header, """const startResizing = (e) => {
  const initialX""", """let stopResize
onScopeDispose(() => stopResize?.())

const startResizing = (e) => {
  if (!e.isPrimary || e.button !== 0) return
  stopResize?.()
  const pointerId = e.pointerId
  const initialX""")
replace(header, """  const onMouseMove = (e) => {
    document.body""", """  const onPointerMove = (e) => {
    if (e.pointerId !== pointerId) return
    document.body""")
replace(header, """  const onMouseUp = () => {
    document.body.classList.remove('select-none')
    document.body.classList.remove('cursor-col-resize')
    resizer.value.style.backgroundColor = ''
    window.removeEventListener('mousemove', onMouseMove)
    window.removeEventListener('mouseup', onMouseUp)
  }
  window.addEventListener('mousemove', onMouseMove)
  window.addEventListener('mouseup', onMouseUp)""", """  const onPointerEnd = (e) => {
    if (e.pointerId === pointerId) stopResize?.()
  }
  stopResize = () => {
    document.body.classList.remove('select-none', 'cursor-col-resize')
    if (resizer.value) resizer.value.style.backgroundColor = ''
    window.removeEventListener('pointermove', onPointerMove)
    window.removeEventListener('pointerup', onPointerEnd)
    window.removeEventListener('pointercancel', onPointerEnd)
    stopResize = undefined
  }
  window.addEventListener('pointermove', onPointerMove)
  window.addEventListener('pointerup', onPointerEnd)
  window.addEventListener('pointercancel', onPointerEnd)""")

framework_list = Path("apps/frappe/ui/src/experimental/List/index.ts")
with framework_list.open("a", encoding="utf-8") as file:
    file.write('\nexport { useColumnResize } from "./useColumnResize";\n')
replace(Path("apps/frappe/ui/src/components/GroupBy/GroupByTable.vue"),
        "w-2 cursor-col-resize items-center", "w-2 cursor-col-resize touch-none items-center")

handle_class = "absolute inset-y-0 right-0 w-2 cursor-col-resize touch-none hover:bg-surface-gray-4"
help_label = """              :aria-label="__('Resize column')"
              :title="__('Drag to resize column')" """

grid = src / "components/Controls/Grid.vue"
replace(grid, 'class="rounded-4 border border-outline-elevation-2"', 'class="overflow-x-auto rounded-4 border border-outline-elevation-2"')
replace(grid, 'class="grid-header flex', ':style="{ minWidth: gridMinimumWidth }"\n        class="grid-header flex')
replace(grid, 'class="grid-row flex', ':style="{ minWidth: gridMinimumWidth }"\n              class="grid-row flex')
replace(grid, 'class="border-r border-outline-gray-2 p-2 truncate"',
        ':data-resize-column="field.fieldname"\n            class="relative border-r border-outline-gray-2 p-2 truncate"')
replace(grid, """              >*</span
            >
          </div>""", f"""              >*</span
            >
            <button
              type="button"
              tabindex="-1"
              class="{handle_class}"
{help_label.rstrip()}
              @pointerdown.stop.prevent="resizeColumn(field.fieldname, $event)"
            />
          </div>""")
replace(grid, "import Draggable from 'vuedraggable'", """import Draggable from 'vuedraggable'
import { useTableColumnWidths } from '@/composables/useTableColumnWidths'""")
replace(grid, "const gridTemplateColumns = computed", """const { tracks, total, resize: resizeColumn } = useTableColumnWidths()
const gridMinimumWidth = computed(() => total.value ? `${total.value + 144}px` : undefined)

const gridTemplateColumns = computed""")
replace(grid, "return `minmax(0, ${gs?.columns || 2}fr)`",
        "return tracks.value[f.fieldname] || `minmax(0, ${gs?.columns || 2}fr)`")

for path, classes, key, header, text in (
    (src / "components/FieldLayout/Field.vue", "w-full text-sm text-ink-gray-8", "key",
     'class="p-2 text-left"', "{{ __(label) }}"),
    (src / "components/Setup/SetupImportReview.vue", "w-full text-sm", "column.key",
     'class="px-3 py-2"', "{{ column.label }}"),
):
    replace(path, f'<table class="{classes}">', f"""<table class="{classes}" :style="tableStyle">
        <colgroup v-if="Object.keys(tracks).length">
          <col v-for="(width, id) in tracks" :key="id" :style="{{ width }}" />
        </colgroup>""")
    replace(path, f':key="{key}" {header}>\n              {text}\n            </th>',
            f''':key="{key}" :data-resize-column="{key}" class="relative {header[7:-1]}">
              {text}
              <button
                type="button"
                tabindex="-1"
                class="{handle_class}"
{help_label.rstrip()}
                @pointerdown.stop.prevent="resizeColumn({key}, $event)"
              />
            </th>''')
    replace(path, "<script setup>", "<script setup>\nimport { useTableColumnWidths } from '@/composables/useTableColumnWidths'")
    replace(path, "const props = defineProps", """const { tracks, tableStyle, resize: resizeColumn } = useTableColumnWidths()

const props = defineProps""")
