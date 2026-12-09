import { call } from 'frappe-ui'
import { onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useTelemetry } from '@framework/ui/telemetry'
import router from '@/router'
import {
  commandPaletteOpen,
  commandPaletteQuery,
  commandPaletteSearching,
  setCommandPaletteProvider,
} from '@/composables/useCommandPalette'
import { activityHashFor } from '@/utils/activityHash'
import { activityCommand } from './activityCommands'
import ContactsIcon from '@/components/Icons/ContactsIcon.vue'
import DealsIcon from '@/components/Icons/DealsIcon.vue'
import LeadsIcon from '@/components/Icons/LeadsIcon.vue'
import {
  readRecent,
  recentNamesByDoctype,
  rememberRoute,
  sortByRecency,
} from '@/utils/recentRecords'
import { sessionStore } from '@/stores/session'

const RECORD_TYPES = {
  'CRM Lead': { group: 'Leads', icon: LeadsIcon },
  'CRM Deal': { group: 'Deals', icon: DealsIcon },
  Contact: { group: 'Contacts', icon: ContactsIcon },
}

export function useCRMCommands() {
  const { capture } = useTelemetry()
  const { user } = sessionStore()
  const route = useRoute()
  const results = ref([])
  let requestId = 0
  let timer

  setCommandPaletteProvider(() => results.value)

  watch(route, () => rememberRoute(route, user), { immediate: true })
  watch(commandPaletteOpen, (open) => {
    if (open) capture('command_palette_opened')
  })
  watch([commandPaletteOpen, commandPaletteQuery], ([open, rawQuery]) => {
    clearTimeout(timer)
    const id = ++requestId
    const query = rawQuery.trim()
    results.value = []
    commandPaletteSearching.value = open && query.length >= 2
    if (!open || query.length === 1) return
    if (query) timer = setTimeout(() => fetchResults(id, query), 180)
    else fetchResults(id, '')
  })

  onBeforeUnmount(() => {
    clearTimeout(timer)
    requestId++
    commandPaletteSearching.value = false
  })

  async function fetchResults(id, query) {
    const recent = query ? [] : readRecent(user)
    try {
      const data = await call('rutv_crm_pipeline.record_search.search', {
        query,
        recent_names: JSON.stringify(recentNamesByDoctype(recent)),
      })
      if (id !== requestId) return
      results.value = query
        ? [
            ...(data.matches || []).map((record) => recordCommand(record, false)),
            ...(data.activity || []).map((hit) => track(activityCommand(hit, openActivity), 'activity')),
          ]
        : sortByRecency(data.recent || [], recent).map((record) => recordCommand(record, true))
    } catch (error) {
      if (id !== requestId) return
      results.value = [{
        id: 'record-search-error',
        title: 'Record search is unavailable',
        subtitle: __('Try again shortly'),
        icon: 'circle-alert',
        rank: 0,
        disabled: true,
      }]
      console.error('CRM record search failed', error)
    } finally {
      if (id === requestId) commandPaletteSearching.value = false
    }
  }

  function recordCommand(record, recent) {
    const { group, icon } = RECORD_TYPES[record.doctype]
    return track({
      id: `record-${record.doctype}-${record.name}`,
      title: record.title,
      translate: false,
      subtitle: record.title === record.name ? __(record.route) : record.name,
      group: recent ? 'Recent' : group,
      icon: recent ? 'clock' : icon,
      // The server matched and ranked the records, including linked fields.
      rank: 1,
      perform: () => router.push(recordRoute(record.route, record.name)),
    }, 'record')
  }

  function track(command, type) {
    return {
      ...command,
      perform: () => {
        capture('command_palette_command_selected', { id: command.id, type })
        return command.perform?.()
      },
    }
  }
}

function recordRoute(route, name) {
  return { name: route, params: { [`${route.toLowerCase()}Id`]: name } }
}

function openActivity(hit) {
  return router.push({ ...recordRoute(hit.route, hit.route_name), hash: activityHashFor(hit) })
}
