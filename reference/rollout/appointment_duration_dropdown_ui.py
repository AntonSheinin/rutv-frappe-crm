from pathlib import Path


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected duration control markup in {path}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


src = Path("apps/crm/frontend/src/components")
grid = src / "Controls/Grid.vue"
field = src / "FieldLayout/Field.vue"
duration_import = "import DurationInput from '@/components/Controls/DurationInput.vue'"
for component in (grid, field):
    replace(component, duration_import, duration_import + "\nimport AppointmentDurationSelect from '@/components/Controls/AppointmentDurationSelect.vue'")

replace(grid, '''                      <DurationInput
                        v-else-if="field.fieldtype === 'Duration'"''', '''                      <AppointmentDurationSelect
                        v-else-if="field.fieldname === 'appointment_duration'"
                        :value="row[field.fieldname]"
                        variant="outline"
                        :disabled="Boolean(field.disabled)"
                        @change="(v) => fieldChange(v, field, row)"
                      />
                      <DurationInput
                        v-else-if="field.fieldtype === 'Duration'"''')

replace(field, '''    <DurationInput
      v-else-if="field.fieldtype === 'Duration'"''', '''    <AppointmentDurationSelect
      v-else-if="field.fieldname === 'appointment_duration' && !field.read_only"
      :value="data[field.fieldname]"
      :disabled="Boolean(field.disabled)"
      :description="field.description"
      @change="(v) => fieldChange(v, field)"
    />
    <DurationInput
      v-else-if="field.fieldtype === 'Duration'"''')
