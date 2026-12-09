from pathlib import Path


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected date picker markup in {path}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


frontend = Path("apps/crm/frontend")
picker = frontend / "node_modules/frappe-ui/src/components/DatePicker"
replace(picker / "types.ts", "export interface DateTimePickerProps extends CommonDatePickerProps {",
        "export interface DateTimePickerProps extends CommonDatePickerProps {\n  panelClass?: string")
replace(picker / "DateTimePicker.vue", "$slots.actions ? 'w-fit divide-x divide-outline-gray-2' : 'w-56'",
        "[$slots.actions ? 'w-fit divide-x divide-outline-gray-2' : 'w-56', props.panelClass]")
replace(picker / "CalendarPanel.vue", '''                :aria-selected="ariaSelected(cell)"
                :aria-disabled="cell.isUnavailable ? 'true' : undefined"''', '''                :aria-selected="ariaSelected(cell)"
                :aria-current="cell.isToday ? 'date' : undefined"
                :aria-disabled="cell.isUnavailable ? 'true' : undefined"''')

components = frontend / "src/components"
replace(components / "Controls/Grid.vue", '''                        v-else-if="field.fieldtype === 'Datetime'"
                        :model-value="row[field.fieldname]"''', '''                        v-else-if="field.fieldtype === 'Datetime'"
                        :model-value="row[field.fieldname]"
                        :panel-class="['RuTV Customer Appointment', 'RuTV Deal Appointment'].includes(doctype)
                          ? 'rutv-appointment-calendar' : undefined"''')
replace(components / "FieldLayout/Field.vue", '''      v-else-if="field.fieldtype === 'Datetime'"
      :model-value="data[field.fieldname]"''', '''      v-else-if="field.fieldtype === 'Datetime'"
      :model-value="data[field.fieldname]"
      :panel-class="field.fieldname === 'custom_meeting_at' || ['RuTV Customer Appointment', 'RuTV Deal Appointment'].includes(doctype)
        ? 'rutv-appointment-calendar' : undefined"''')

with (frontend / "src/index.css").open("a", encoding="utf-8") as css:
    css.write("""
[data-theme='dark'] .rutv-appointment-calendar [aria-current='date']:not([data-outside-view]) {
  border-radius: 4px;
  outline: 2px solid #93c5fd;
  outline-offset: -2px;
}

[data-theme='dark'] .rutv-appointment-calendar [aria-current='date'][aria-selected='true'] {
  outline-color: currentColor;
}

[data-theme='dark'] .rutv-appointment-calendar [aria-current='date']:focus-visible {
  outline-offset: 1px;
}
""")
