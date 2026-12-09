from pathlib import Path


def replace_once(path, old, new):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


pages = Path("apps/crm/frontend/src/pages")
for component in ("Contact", "MobileContact"):
    page = pages / f"{component}.vue"
    replace_once(
        page,
        "<template>\n  <LayoutHeader",
        '<template>\n  <DealStatusColumnMeasure v-model="statusColumnWidth" />\n  <LayoutHeader',
    )
    replace_once(
        page,
        "import DealsListView from '@/components/ListViews/DealsListView.vue'",
        "import DealsListView from '@/components/ListViews/DealsListView.vue'\n"
        "import DealStatusColumnMeasure from '@/components/DealStatusColumnMeasure.vue'",
    )
    replace_once(
        page,
        "const columns = computed(() => dealColumns)",
        """const statusColumnWidth = ref('14rem')
const columns = computed(() =>
  dealColumns.map((column) =>
    column.key === 'status' ? { ...column, width: statusColumnWidth.value } : column,
  ),
)""",
    )
    replace_once(page, "key: 'lead_name',\n    width: '18rem',", "key: 'lead_name',\n    width: '14rem',")
    replace_once(page, "key: 'status',\n    width: '10rem',", "key: 'status',")
