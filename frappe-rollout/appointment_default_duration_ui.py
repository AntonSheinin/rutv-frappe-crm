from pathlib import Path


grid = Path("apps/crm/frontend/src/components/Controls/Grid.vue")
source = grid.read_text(encoding="utf-8")
original = """    if (field.default) {
      newRow[field.fieldname] = getDefaultValue(field.default, field.fieldtype)
    }"""
replacement = """    if (field.fieldname === 'appointment_duration') {
      newRow[field.fieldname] = 30 * 60
    } else if (field.default) {
      newRow[field.fieldname] = getDefaultValue(field.default, field.fieldtype)
    }"""
if source.count(original) != 1:
    raise RuntimeError("The grid row defaults have changed")
grid.write_text(source.replace(original, replacement), encoding="utf-8")
