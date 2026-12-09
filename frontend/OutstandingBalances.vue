<template>
  <LayoutHeader>
    <template #left-header>
      <h1 class="text-base font-semibold text-ink-gray-9">{{ __('Outstanding Balances') }}</h1>
    </template>
    <template #right-header>
      <Button :label="__('Refresh')" icon-left="lucide-refresh-cw" :loading="report.loading" @click="report.reload()" />
    </template>
  </LayoutHeader>

  <div class="min-h-0 flex-1 overflow-auto px-3 pb-5 sm:px-5">
    <p v-if="report.error" class="py-4 text-ink-red-4" role="alert">
      {{ report.error.messages?.[0] || __('Could not load outstanding balances.') }}
    </p>
    <p v-else-if="report.loading && !report.data" class="py-4 text-ink-gray-5">{{ __('Loading…') }}</p>
    <table v-else class="w-full min-w-[20rem] text-sm text-ink-gray-8" :style="tableStyle">
      <colgroup v-if="Object.keys(tracks).length">
        <col v-for="(width, key) in tracks" :key="key" :style="{ width }" />
      </colgroup>
      <thead class="sticky top-0 z-10 bg-surface-gray-2 text-ink-gray-6">
        <tr>
          <th
            v-for="column in columns"
            :key="column.key"
            :data-resize-column="column.key"
            scope="col"
            class="relative px-3 py-2.5 font-medium"
            :class="column.key === 'balance' ? 'w-52 pr-5 text-right' : 'text-left'"
          >
            {{ __(column.label) }}
            <button
              type="button"
              tabindex="-1"
              class="absolute inset-y-0 right-0 w-2 cursor-col-resize touch-none hover:bg-surface-gray-4"
              :aria-label="__('Resize column')"
              @pointerdown.stop.prevent="resize(column.key, $event)"
            />
          </th>
        </tr>
      </thead>
      <tbody class="divide-y divide-outline-gray-1">
        <tr v-for="deal in report.data?.deals || []" :key="deal.name" class="hover:bg-surface-gray-2">
          <td class="px-3 py-2.5">
            <RouterLink
              :to="{ name: 'Deal', params: { dealId: deal.name } }"
              class="block truncate font-medium text-ink-gray-9 hover:underline"
              :title="deal.lead_name || deal.name"
              dir="auto"
            >{{ deal.lead_name || deal.name }}</RouterLink>
          </td>
          <td class="px-5 py-2.5 text-right tabular-nums">
            {{ formatCurrency(deal.custom_outstanding_balance, '', deal.currency) }}
          </td>
        </tr>
        <tr v-if="!report.data?.deals?.length">
          <td colspan="2" class="px-3 py-4 text-ink-gray-5">{{ __('No outstanding balances') }}</td>
        </tr>
      </tbody>
      <tfoot class="border-t border-outline-gray-2 bg-surface-gray-2 font-semibold text-ink-gray-9">
        <tr v-for="total in report.data?.totals?.length ? report.data.totals : [{ currency: '', amount: 0 }]" :key="total.currency">
          <th scope="row" class="px-3 py-3 text-left">
            {{ report.data?.totals?.length > 1 ? __('Total Outstanding Balance ({0})', [total.currency]) : __('Total Outstanding Balance') }}
          </th>
          <td class="px-5 py-3 text-right tabular-nums">{{ formatCurrency(total.amount, '', total.currency) }}</td>
        </tr>
      </tfoot>
    </table>
  </div>
</template>

<script setup>
import { Button, createResource } from 'frappe-ui'
import LayoutHeader from '@/components/LayoutHeader.vue'
import { useTableColumnWidths } from '@/composables/useTableColumnWidths'
import { formatCurrency } from '@/utils/numberFormat.js'

const columns = [
  { key: 'deal', label: 'Deal Name' },
  { key: 'balance', label: 'Outstanding Balance' },
]
const { tracks, tableStyle, resize } = useTableColumnWidths('report:outstanding-balances', () => columns.map((column) => column.key))
const report = createResource({
  url: 'rutv_crm_pipeline.outstanding_balances.get_report',
  method: 'GET',
  auto: true,
})
</script>
