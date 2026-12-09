from pathlib import Path


src = Path("apps/crm/frontend/src")


def replace(path, before, after):
    source = path.read_text(encoding="utf-8")
    if source.count(before) != 1:
        raise RuntimeError(f"Unexpected source in {path}: {before}")
    path.write_text(source.replace(before, after, 1), encoding="utf-8")


tasks = src / "components/Activities/TaskTab.vue"
replace(tasks, "import SortBy from '@/components/SortBy.vue'\n",
        "import SortBy from '@/components/SortBy.vue'\n"
        "import { sessionStore } from '@/stores/session'\n"
        "import { useStorage } from '@vueuse/core'\n")
replace(tasks, "const controls = ref({ data: true, params: { filters: {}, order_by: '' } })", """const { user } = sessionStore()
const filters = useStorage(`rutv:record-tasks:filters:${user}`, {})
const orderBy = useStorage(`rutv:record-tasks:sort:${user}`, '')
const controls = ref({ data: true, params: { filters, order_by: orderBy } })""")
replace(tasks, """  [
    tasksByName,
    () => controls.value.params.filters,
    () => controls.value.params.order_by,
  ],""", "  [tasksByName, filters, orderBy],")
replace(tasks, "    } finally {\n      if (current) querying.value = false\n    }\n  },\n)", """    } finally {
      if (current) querying.value = false
    }
  },
  { immediate: true },
)""")

deals = src / "components/ContactDeals.vue"
replace(deals, "import { computed, ref } from 'vue'", "import { computed, ref, watch } from 'vue'")
replace(deals, "const filters = useSessionStorage(`rutv:contact-deals:filters:${user}:${props.contact}`, {})", """const previousFilters = useSessionStorage(
  `rutv:contact-deals:filters:${user}:${props.contact}`,
  {},
  { writeDefaults: false },
)
const filters = useStorage(`rutv:contact-deals:filters:${user}`, previousFilters.value)""")
replace(deals, """function updateFilters(values) {
  filters.value = values
  pageLength.value = pageLengthCount.value
  reload()
}

function updateSort(value) {
  orderBy.value = value || 'modified desc'
  pageLength.value = pageLengthCount.value
  reload()
}""", """watch([filters, orderBy], () => {
  pageLength.value = pageLengthCount.value
  reload()
})

function updateFilters(values) {
  filters.value = values
}

function updateSort(value) {
  orderBy.value = value || 'modified desc'
}""")

for page in ("Contact", "MobileContact"):
    replace(src / f"pages/{page}.vue", ':contact="contact.doc.name" />',
            ':key="contact.doc.name" :contact="contact.doc.name" />')
