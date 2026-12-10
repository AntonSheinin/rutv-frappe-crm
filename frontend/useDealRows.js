import { statusesStore } from '@/stores/statuses'
import { getMeta } from '@/stores/meta'
import { usersStore } from '@/stores/users'
import { organizationsStore } from '@/stores/organizations'
import { formatDate, timeAgo, website, formatTime } from '@/utils'
import { timestampCell } from '@/composables/useTimelinePreferences'

export function useDealRows() {
  const { getDealStatus } = statusesStore()
  const { getFormattedPercent, getFormattedFloat, getFormattedCurrency } =
    getMeta('CRM Deal')
  const { getUser } = usersStore()
  const { getOrganization } = organizationsStore()

  return function parseRows(rows, fields, columns, view_type) {
    let key = view_type === 'kanban' ? 'fieldname' : 'key'
    let type = view_type === 'kanban' ? 'fieldtype' : 'type'

    return rows.map((deal) => {
      let _rows = {}
      fields.forEach((row) => {
        _rows[row] = deal[row]

        let fieldType = columns?.find((col) => (col[key] || col.value) == row)?.[
          type
        ]

        if (
          fieldType &&
          ['Date', 'Datetime'].includes(fieldType) &&
          !['modified', 'creation'].includes(row)
        ) {
          _rows[row] = formatDate(deal[row], '', true, fieldType == 'Datetime')
        }

        if (fieldType && fieldType == 'Currency') {
          _rows[row] = getFormattedCurrency(row, deal)
        }

        if (fieldType && fieldType == 'Float') {
          _rows[row] = getFormattedFloat(row, deal)
        }

        if (fieldType && fieldType == 'Percent') {
          _rows[row] = getFormattedPercent(row, deal)
        }

        if (row == 'organization') {
          _rows[row] = {
            label: deal.organization,
            logo: getOrganization(deal.organization)?.organization_logo,
          }
        } else if (row === 'website') {
          _rows[row] = website(deal.website)
        } else if (row == 'status') {
          _rows[row] = {
            label: deal.status,
            color: getDealStatus(deal.status)?.color,
          }
        } else if (row == 'sla_status') {
          let value = deal.sla_status
          let tooltipText = value
          let color =
            deal.sla_status == 'Failed'
              ? 'red'
              : deal.sla_status == 'Fulfilled'
                ? 'green'
                : 'amber'
          if (value == 'First Response Due' || value == 'Rolling Response Due') {
            value = __(timeAgo(deal.response_by))
            tooltipText = formatDate(deal.response_by)
            if (new Date(deal.response_by) < new Date()) {
              color = 'red'
            }
          }
          _rows[row] = {
            label: tooltipText,
            value: value,
            color: color,
          }
        } else if (row == 'deal_owner') {
          _rows[row] = {
            label: deal.deal_owner && getUser(deal.deal_owner).full_name,
            ...(deal.deal_owner && getUser(deal.deal_owner)),
          }
        } else if (row == '_assign') {
          let assignees = JSON.parse(deal._assign || '[]')
          _rows[row] = assignees.map((user) => ({
            name: user,
            image: getUser(user).user_image,
            label: getUser(user).full_name,
          }))
        } else if (['modified', 'creation'].includes(row)) {
          _rows[row] = timestampCell(deal[row])
        } else if (
          ['first_response_time', 'first_responded_on', 'response_by'].includes(
            row,
          )
        ) {
          let field = row == 'response_by' ? 'response_by' : 'first_responded_on'
          _rows[row] = {
            label: deal[field] ? formatDate(deal[field]) : '',
            timeAgo: deal[row]
              ? row == 'first_response_time'
                ? formatTime(deal[row])
                : __(timeAgo(deal[row]))
              : '',
          }
        }
      })
      _rows['_email_count'] = deal._email_count
      _rows['_note_count'] = deal._note_count
      _rows['_task_count'] = deal._task_count
      _rows['_comment_count'] = deal._comment_count
      return _rows
    })
  }
}
