from pathlib import Path


frontend = Path("apps/crm/frontend")
src = frontend / "src"


def replace(path, old, new, *, count=1):
    source = path.read_text(encoding="utf-8")
    if source.count(old) != count:
        raise RuntimeError(f"Expected {count} occurrence(s) in {path}: {old}")
    path.write_text(source.replace(old, new), encoding="utf-8")


def import_vue(path, statement):
    source = path.read_text(encoding="utf-8")
    script = '<script setup lang="ts">' if '<script setup lang="ts">' in source else '<script setup>'
    replace(path, script, f"{script}\n{statement}")


(src / "utils/dateDisplay.js").write_text('''export function dateDisplayFormat() {
  const format = globalThis.window?.sysdefaults?.date_format || 'dd/mm/yyyy'
  return format.replace(/yyyy|mm|dd/g, (token) => token.toUpperCase())
}
''', encoding="utf-8")

utils = src / "utils/index.js"
replace(utils, 'export function formatTime(seconds) {',
        "import { dateDisplayFormat } from '@/utils/dateDisplay'\n\nexport function formatTime(seconds) {")
replace(utils, '  return dayjsLocal(date).format(format)', '''  const calendarDate = typeof date === 'string' && /^\\d{4}-\\d{2}-\\d{2}$/.test(date)
  return (calendarDate ? dayjs(date) : dayjsLocal(date)).format(format)''')
replace(utils, """  let dateFormat =
    window.sysdefaults.date_format
      .replace('mm', 'MM')
      .replace('yyyy', 'YYYY')
      .replace('dd', 'DD') || 'YYYY-MM-DD'
  let timeFormat = window.sysdefaults.time_format || 'HH:mm:ss'
  format = format || 'ddd, MMM D, YYYY h:mm a'""", """  const dateFormat = dateDisplayFormat()
  const timeFormat = window.sysdefaults?.time_format || 'HH:mm:ss'
  format = format || `${dateFormat} ${timeFormat}`""")

task = src / "utils/task.js"
replace(task, "import { dayjs, dayjsLocal, getConfig } from 'frappe-ui'", "import { dayjs, dayjsLocal, getConfig } from 'frappe-ui'\nimport { dateDisplayFormat } from '@/utils/dateDisplay'")
replace(task, """const FORMATS = {
  short: { allDay: 'D MMM YYYY', timed: 'D MMM YYYY, hh:mm a' },
  long: { allDay: 'ddd, MMM D, YYYY', timed: 'ddd, MMM D, YYYY | hh:mm a' },
}

""", "")
replace(task, """  const format = FORMATS[length]
  if (task.all_day) return dayjs(dueDay(task)).format(format.allDay)
  return dayjsLocal(task.due_date).format(format.timed)""", """  const long = length === 'long'
  const dateFormat = `${long ? 'ddd, ' : ''}${dateDisplayFormat()}`
  if (task.all_day) return dayjs(dueDay(task)).format(dateFormat)
  return dayjsLocal(task.due_date).format(`${dateFormat}${long ? ' |' : ','} hh:mm a`)""")
task_test = frontend / "tests/unit/task.test.js"
replace(task_test, "'24 Oct 2026'", "'24/10/2026'")
replace(task_test, "'24 Oct 2026, 12:30 am'", "'24/10/2026, 12:30 am'")

dashboard = src / "utils/dashboard.ts"
replace(dashboard, "import { dayjs } from 'frappe-ui'", "import { dayjs } from 'frappe-ui'\nimport { dateDisplayFormat } from '@/utils/dateDisplay'")
replace(dashboard, """  const dateObj = new Date(date)
  return dateObj.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year:
      dateObj.getFullYear() === new Date().getFullYear()
        ? undefined
        : 'numeric',
  })""", """  return date ? dayjs(date).format(dateDisplayFormat()) : ''""")

page = src / "pages/Dashboard.vue"
import_vue(page, "import { dateDisplayFormat } from '@/utils/dateDisplay'")
replace(page, '  formatRange,\n', '')
replace(page, ':formatter="formatRange"', ':format="dateDisplayFormat()"')

field = src / "components/FieldLayout/Field.vue"
replace(field, '  getFormat,\n', '  getFormat,\n  formatDate,\n')
replace(field, '{{ row[key] }}', "{{ ['starts_at', 'ends_at'].includes(key) ? formatDate(row[key]) : row[key] }}")
replace(field, '      v-model="data[field.fieldname]"\n      type="text"\n      :placeholder="getPlaceholder(field)"\n      :disabled="true"', '''      :model-value="['Date', 'Datetime'].includes(field.fieldtype)
        ? formatDate(data[field.fieldname], '', true, field.fieldtype === 'Datetime')
        : data[field.fieldname]"
      type="text"
      :placeholder="getPlaceholder(field)"
      :disabled="true"''')

for filename, old, new in (
    ('components/Activities/CallArea.vue', "formatDate(call.creation, 'MMM D, dddd')", "formatDate(call.creation, '', true)"),
    ('components/Activities/WhatsAppArea.vue', "formatDate(whatsapp.creation, 'ddd, MMM D, YYYY')", "formatDate(whatsapp.creation, '', true)"),
    ('components/Home/Brief.vue', "formatDate(date, 'D MMM')", "formatDate(date, '', true)"),
    ('utils/trialCard.js', "formatDate(trial.deletes_on, 'D MMM')", "formatDate(trial.deletes_on, '', true)"),
    ('components/Telephony/TaskPanel.vue', ':formatter="(date) => getFormat(date, \'\', true, true)"', ':format="getFormat(\'\', \'\', true, true, false)"'),
):
    replace(src / filename, old, new)

follow_up = src / 'components/FollowUp/FollowUpDates.vue'
import_vue(follow_up, "import { dateDisplayFormat } from '@/utils/dateDisplay'")
replace(follow_up, '    <DatePicker\n', '    <DatePicker\n      :format="dateDisplayFormat()"\n')
replace(follow_up, ".format('ddd, D MMM')", '.format(dateDisplayFormat())')

sla = src / 'components/Settings/Sla/SlaPolicyView.vue'
import_vue(sla, "import { dateDisplayFormat } from '@/utils/dateDisplay'")
replace(sla, ':formatter="(date) => getFormattedDate(date)"', ':format="dateDisplayFormat()"', count=2)

schedule = src / 'components/ScheduleSendButton.vue'
import_vue(schedule, "import { getFormat } from '@/utils'")
replace(schedule, '    <DateTimePicker\n', '    <DateTimePicker\n      :format="getFormat(\'\', \'\', true, true, false)"\n')

conditions = src / 'components/ConditionsFilter/CFCondition.vue'
import_vue(conditions, "import { getFormat } from '@/utils'")
replace(conditions, 'return h(DateRangePicker, {\n', "return h(DateRangePicker, {\n      format: getFormat('', '', true, false, false),\n")
replace(conditions, "return h(fieldtype == 'Date' ? DatePicker : DateTimePicker, {\n",
        "return h(fieldtype == 'Date' ? DatePicker : DateTimePicker, {\n      format: getFormat('', '', true, fieldtype === 'Datetime', false),\n")

edit = src / 'components/Modals/EditValueModal.vue'
import_vue(edit, "import { dateDisplayFormat } from '@/utils/dateDisplay'")
replace(edit, 'h(DatePicker, { modelValue: newValue.value })', 'h(DatePicker, { modelValue: newValue.value, format: dateDisplayFormat() })')
