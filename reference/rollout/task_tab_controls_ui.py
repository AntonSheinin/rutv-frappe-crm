from pathlib import Path


path = Path("apps/crm/frontend/src/components/Activities/Activities.vue")
source = path.read_text(encoding="utf-8")
changes = [
    (
        """    <QuotationsList v-if="title == 'Quotations'" :deal="docname" />
""",
        """    <QuotationsList v-if="title == 'Quotations'" :deal="docname" />
    <TaskTab
      v-else-if="title == 'Tasks'"
      :key="docname"
      :tasks="activities"
      :modalRef="modalRef"
      :loading="all_activities.loading"
    >
      <EmptyState
        :title="emptyText"
        :description="emptyTextDescription"
        :icon="emptyTextIcon"
        :top="top"
      />
    </TaskTab>
""",
    ),
    (
        """      <div v-else-if="title == 'Tasks'" class="px-3 pb-3 sm:px-10 sm:pb-5">
        <TaskArea :modalRef="modalRef" :tasks="activities" :doctype="doctype" />
      </div>
""",
        "",
    ),
    (
        "import TaskArea from '@/components/Activities/TaskArea.vue'",
        "import TaskTab from '@/components/Activities/TaskTab.vue'",
    ),
    (
        "return sortByModified(all_activities.data.tasks)",
        "return sortByModified([...all_activities.data.tasks])",
    ),
]

for before, after in changes:
    if source.count(before) != 1:
        raise RuntimeError(f"Expected one match in {path}: {before}")
    source = source.replace(before, after, 1)
path.write_text(source, encoding="utf-8")
