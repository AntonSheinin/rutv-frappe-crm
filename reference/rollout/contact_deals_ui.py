from pathlib import Path


src = Path("apps/crm/frontend/src")


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Unexpected frontend source: {old}")
    return source.replace(old, new, 1)


deal_page = src / "pages/Deals.vue"
source = deal_page.read_text(encoding="utf-8")
start = source.index("function parseRows(rows, columns = []) {")
end = source.index("\nfunction onNewClick(", start)
formatters = (
    "import { getMeta } from '@/stores/meta'",
    "import { usersStore } from '@/stores/users'",
    "import { organizationsStore } from '@/stores/organizations'",
    "import { formatDate, timeAgo, website, formatTime } from '@/utils'",
    "import { timestampCell } from '@/composables/useTimelinePreferences'",
)
store_lines = """const { getFormattedPercent, getFormattedFloat, getFormattedCurrency } =
  getMeta('CRM Deal')"""
setup_lines = (
    store_lines,
    "const { getUser } = usersStore()",
    "const { getOrganization } = organizationsStore()",
)
parser = source[start:end].rstrip().replace(
    "function parseRows(rows, columns = []) {\n  let view_type = deals.value.data.view_type",
    "return function parseRows(rows, fields, columns, view_type) {",
    1,
)
parser = replace_once(parser, "deals.value.data.rows.forEach", "fields.forEach")
helpers = ("import { statusesStore } from '@/stores/statuses'", *formatters)
composable = "\n".join(helpers) + "\n\nexport function useDealRows() {\n"
for line in ("const { getDealStatus } = statusesStore()", *setup_lines, "", parser):
    composable += "\n".join(f"  {part}" if part else "" for part in line.splitlines() or [""]) + "\n"
(src / "composables/useDealRows.js").write_text(composable + "}\n", encoding="utf-8")
source = source[:start] + """function parseRows(rows, columns = []) {
  return formatDealRows(rows, deals.value.data.rows, columns, deals.value.data.view_type)
}
""" + source[end:]
source = replace_once(source, formatters[0], "import { useDealRows } from '@/composables/useDealRows'")
source = replace_once(source, store_lines, "const formatDealRows = useDealRows()")
for line in (*formatters[1:], *setup_lines[1:]):
    source = replace_once(source, line + "\n", "")
deal_page.write_text(source, encoding="utf-8")

for page_name in ("Contact", "MobileContact"):
    page = src / f"pages/{page_name}.vue"
    source = page.read_text(encoding="utf-8")
    start = source.index("        <DealsListView\n")
    end = source.index("      </template>", start)
    condition = "v-if" if page_name == "Contact" else "v-else-if"
    source = source[:start] + f"""        <ContactDeals {condition}="tab.value === 'deals'" :contact="contact.doc.name" />
""" + source[end:]
    source = replace_once(source, "import DealsListView from '@/components/ListViews/DealsListView.vue'",
                          "import ContactDeals from '@/components/ContactDeals.vue'")
    source = replace_once(source, "url: 'crm.api.contact.get_linked_deals'",
                          "url: 'rutv_crm_pipeline.contact_deals.count_contact_deals'")
    source = replace_once(source, "cache: ['contact-linked-deals-v2', props.contactId]",
                          "cache: ['contact-deal-count', props.contactId]")
    source = replace_once(source, "count: computed(() => deals.data?.length)", "count: computed(() => deals.data)")
    start = source.index("const rows = computed(() => {")
    end = source.index("const sections = createResource", start)
    source = source[:start] + source[end:]
    start = source.index("const { getFormattedCurrency } = getMeta('CRM Deal')")
    end = source.index("// Setup custom actions" if page_name == "Contact" else "</script>", start)
    source = source[:start] + source[end:]
    for line in (
        "import { timestampCell } from '@/composables/useTimelinePreferences'",
        "import { usersStore } from '@/stores/users.js'",
        "import { statusesStore } from '@/stores/statuses'",
        "const { getUser } = usersStore()",
        "const { getDealStatus } = statusesStore()",
    ):
        source = replace_once(source, line + "\n", "")
    if page_name == "Contact":
        source = replace_once(source, "import EmptyState from '@/components/ListViews/EmptyState.vue'\n", "")
        source = replace_once(source, "import { reactive, ref, computed, watch, onMounted } from 'vue'",
                              "import { ref, computed, watch, onMounted } from 'vue'")
    else:
        source = replace_once(source, "import { reactive, ref, computed, h, onMounted } from 'vue'",
                              "import { ref, computed, h, onMounted } from 'vue'")
    page.write_text(source, encoding="utf-8")

list_view = src / "components/ListViews/DealsListView.vue"
source = replace_once(list_view.read_text(encoding="utf-8"), '    width-scope="deals-list"',
                      '    :width-scope="options.widthScope || \'deals-list\'"')
list_view.write_text(source, encoding="utf-8")
