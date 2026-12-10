<template>
  <div class="flex h-full min-h-0 flex-col overflow-hidden">
    <div class="flex shrink-0 justify-end gap-2 px-3 py-3 sm:px-5">
      <Filter v-model="list" doctype="CRM Deal" @update="updateFilters" />
      <SortBy v-model="list" doctype="CRM Deal" @update="updateSort" />
      <div v-show="list.data">
        <ColumnSettings v-model="list" doctype="CRM Deal" @update="updateColumns" />
      </div>
    </div>
    <DealsListView
      v-if="rows.length"
      v-model="pageLengthCount"
      v-model:list="list"
      :rows="rows"
      :columns="list.data.columns"
      :options="{
        selectable: false,
        showTooltip: false,
        resizeColumn: true,
        widthScope: 'contact-deals-list',
        widthPerView: false,
        rowCount: list.data.row_count,
        totalCount: list.data.total_count,
      }"
      @loadMore="loadMore"
      @updatePageCount="updatePageCount"
      @columnWidthUpdated="saveColumnWidths"
      @applyLikeFilter="applyLikeFilter"
      @likeDoc="likeDoc"
    />
    <ErrorMessage v-else-if="list.error" class="px-3 sm:px-5" :message="list.error.message" />
    <EmptyState
      v-else-if="list.data && !list.loading"
      :icon="DealsIcon"
      name="Deals"
      :description="Object.keys(filters).length
        ? __('No linked Deals match these filters.')
        : __('Use New Deal to create a deal for this contact.')"
    />
  </div>
</template>

<script setup>
import ColumnSettings from '@/components/ColumnSettings.vue'
import Filter from '@/components/Filter.vue'
import SortBy from '@/components/SortBy.vue'
import DealsIcon from '@/components/Icons/DealsIcon.vue'
import DealsListView from '@/components/ListViews/DealsListView.vue'
import EmptyState from '@/components/ListViews/EmptyState.vue'
import { useDealRows } from '@/composables/useDealRows'
import { useColumnWidthPreferences, useTableWidthScope } from '@/composables/useColumnWidthPreferences'
import { sessionStore } from '@/stores/session'
import { useSessionStorage, useStorage } from '@vueuse/core'
import { call, createResource } from 'frappe-ui'
import { computed, ref, watch } from 'vue'

const props = defineProps({ contact: { type: String, required: true } })
const { user } = sessionStore()
const columns = useStorage(`rutv:contact-deals:columns:${user}`, [])
const previousFilters = useSessionStorage(
  `rutv:contact-deals:filters:${user}:${props.contact}`,
  {},
  { writeDefaults: false },
)
const filters = useStorage(`rutv:contact-deals:filters:${user}`, previousFilters.value)
const previousOrderBy = useSessionStorage(
  `rutv:contact-deals:sort:${user}:${props.contact}`,
  'modified desc',
  { writeDefaults: false },
)
const orderBy = useStorage(`rutv:contact-deals:sort:${user}`, previousOrderBy.value)
const pageLengthCount = ref(20)
const pageLength = ref(pageLengthCount.value)
const formatDealRows = useDealRows()
const { removeWidth, replaceWidths } = useColumnWidthPreferences(useTableWidthScope('contact-deals-list', false))
const list = ref(createResource({
  url: 'rutv_crm_pipeline.contact_deals.get_contact_deals',
  makeParams() {
    return {
      contact: props.contact,
      filters: filters.value,
      columns: columns.value,
      order_by: orderBy.value,
      page_length: pageLength.value,
      page_length_count: pageLengthCount.value,
    }
  },
  auto: true,
}))

const rows = computed(() => {
  const data = list.value.data
  if (!data) return []
  return formatDealRows(
    data.data.map((deal) => ({ ...deal, lead_name: deal.lead_name || deal.name })),
    data.rows,
    data.columns,
    'list',
  )
})

function reload() {
  if (list.value.loading) list.value.abort()
  list.value.reload()
}

watch([filters, orderBy], () => {
  pageLength.value = pageLengthCount.value
  reload()
})

function updateFilters(values) {
  filters.value = values
}

function updateSort(value) {
  orderBy.value = value || 'modified desc'
}

function updateColumns({ columns: selected, isDefault, reset, widthKey, reload: refresh }) {
  columns.value = isDefault ? [] : selected.map(({ old, ...column }) => column)
  if (reset || isDefault) replaceWidths({})
  else if (widthKey) removeWidth(widthKey)
  if (refresh || reset) reload()
}

function saveColumnWidths() {
  columns.value = list.value.data.columns.map(({ old, ...column }) => column)
}

function updatePageCount(count) {
  pageLengthCount.value = count
  pageLength.value = count
  reload()
}

function loadMore() {
  if (list.value.loading) return
  pageLength.value += pageLengthCount.value
  reload()
}

function applyLikeFilter() {
  const values = { ...filters.value }
  if (values._liked_by) delete values._liked_by
  else values._liked_by = ['like', '%@me%']
  updateFilters(values)
}

async function likeDoc({ name, liked }) {
  await call('frappe.desk.like.toggle_like', { doctype: 'CRM Deal', name, add: liked ? 'No' : 'Yes' })
  reload()
}
</script>
