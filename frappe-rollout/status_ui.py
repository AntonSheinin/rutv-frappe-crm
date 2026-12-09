from pathlib import Path


def replace_once(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


src = Path("apps/crm/frontend/src")
for doctype in ("Deal", "Lead"):
    page = src / f"pages/{doctype}.vue"
    replace_once(
        page,
        '            :label="statusLabel(doc.status)"',
        f'''            :label="statusLabel(doc.status)"
            :class="[get{doctype}Status(doc.status)?.color, 'rutv-status-fill']"''',
    )
    replace_once(
        page,
        f'<IndicatorIcon :class="get{doctype}Status(doc.status).color" />',
        "<IndicatorIcon />",
    )
    list_view = src / f"components/ListViews/{doctype}sListView.vue"
    replace_once(
        list_view,
        '''          <div v-else-if="column.key === 'status'">
            <IndicatorIcon :class="item.color" />
          </div>
''',
        "",
    )
    replace_once(
        list_view,
        '''        <template #default="{ label }">
          <div
''',
        '''        <template #default="{ label }">
          <span
            v-if="column.key === 'status' && label"
            class="rutv-status-fill inline-block max-w-full truncate rounded px-2 py-1 text-base font-medium"
            :class="item.color"
            @click="(event) => emit('applyFilter', { event, idx, column, item, firstColumn: columns[0] })"
          >
            {{ getLabel(label, column) }}
          </span>
          <div
''',
    )
    status_span = "          </span>\n          <div\n            v-if="
    replace_once(list_view, status_span, status_span.replace("v-if", "v-else-if"))
    replace_once(list_view, "import IndicatorIcon from '@/components/Icons/IndicatorIcon.vue'\n", "")

with (src / "index.css").open("a", encoding="utf-8") as css:
    css.write("""
.rutv-status-fill {
  background-color: color-mix(in srgb, currentColor 17%, transparent) !important;
}

.rutv-status-fill:hover {
  background-color: color-mix(in srgb, currentColor 25%, transparent) !important;
}
""")
