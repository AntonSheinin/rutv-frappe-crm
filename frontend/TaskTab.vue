<template>
  <div class="px-3 pb-3 sm:px-10 sm:pb-5">
    <div class="mb-2 flex flex-wrap justify-end gap-2">
      <Filter v-model="controls" doctype="CRM Task" @update="updateFilters" />
      <SortBy v-model="controls" doctype="CRM Task" @update="updateSort" />
    </div>
    <div
      v-if="loading || querying || !modalRef"
      role="status"
      class="flex items-center justify-center gap-2 py-8 text-ink-gray-5"
    >
      <LoadingIndicator class="h-4 w-4" />
      {{ __('Loading...') }}
    </div>
    <p v-else-if="error" role="alert" class="py-8 text-center text-ink-red-3">
      {{ error }}
    </p>
    <TaskArea
      v-else-if="visibleTasks.length"
      :tasks="visibleTasks"
      :modalRef="modalRef"
    />
    <p v-else-if="tasks.length" class="py-8 text-center text-ink-gray-5">
      {{ __('No tasks match these filters.') }}
    </p>
    <slot v-else />
  </div>
</template>

<script setup>
import TaskArea from '@/components/Activities/TaskArea.vue'
import Filter from '@/components/Filter.vue'
import SortBy from '@/components/SortBy.vue'
import { sessionStore } from '@/stores/session'
import { useStorage } from '@vueuse/core'
import { call, LoadingIndicator } from 'frappe-ui'
import { computed, ref, watch } from 'vue'

const props = defineProps({
  tasks: { type: Array, required: true },
  modalRef: { type: Object, default: null },
  loading: { type: Boolean, default: false },
})

const { user } = sessionStore()
const filters = useStorage(`rutv:record-tasks:filters:${user}`, {})
const orderBy = useStorage(`rutv:record-tasks:sort:${user}`, '')
const controls = ref({ data: true, params: { filters, order_by: orderBy } })
const orderedNames = ref(null)
const querying = ref(false)
const error = ref('')

const tasksByName = computed(
  () => new Map(props.tasks.map((task) => [String(task.name), task])),
)

const visibleTasks = computed(() => {
  if (!orderedNames.value) return [...tasksByName.value.values()]
  return orderedNames.value
    .map((name) => tasksByName.value.get(name))
    .filter(Boolean)
})

function updateFilters(filters) {
  controls.value.params.filters = filters
}

function updateSort(orderBy) {
  controls.value.params.order_by = orderBy
}

watch(
  [tasksByName, filters, orderBy],
  async ([tasks, filters, orderBy], _previous, onCleanup) => {
    let current = true
    onCleanup(() => {
      current = false
    })
    error.value = ''

    const conditions = Object.entries(filters).flatMap(([field, filter]) => {
      const [operator, value] = Array.isArray(filter) ? filter : ['=', filter]
      // Date controls emit a blank value before a date or range is picked.
      if (value == null || (operator === 'between' && (!value[0] || !value[1]))) {
        return []
      }
      return [[field, operator, value]]
    })

    if (!tasks.size || (!conditions.length && !orderBy)) {
      orderedNames.value = null
      querying.value = false
      return
    }

    querying.value = true
    try {
      const rows = await call('frappe.client.get_list', {
        doctype: 'CRM Task',
        fields: ['name'],
        filters: [['name', 'in', [...tasks.keys()]], ...conditions],
        order_by: orderBy || 'modified desc',
        limit_page_length: tasks.size,
      })
      if (current) orderedNames.value = rows.map(({ name }) => String(name))
    } catch {
      if (current) error.value = __('Could not load the task results.')
    } finally {
      if (current) querying.value = false
    }
  },
  { immediate: true },
)
</script>
