from pathlib import Path


field = Path("apps/crm/frontend/src/components/FieldLayout/Field.vue")
source = field.read_text(encoding="utf-8")
old_column = "['ends_at', 'End Date and Time']"
if source.count(old_column) != 2:
    raise RuntimeError("The appointment display columns have changed")
source = source.replace(old_column, "['appointment_duration', 'Duration']")
source = source.replace("  formatDate,", "  formatDate,\n  formatDuration,", 1)
old_display = ": ['starts_at', 'ends_at'].includes(key) ? formatDate(row[key])"
if source.count(old_display) != 1:
    raise RuntimeError("The appointment date formatting has changed")
source = source.replace(old_display, """: key === 'starts_at' ? formatDate(row[key])
                : key === 'appointment_duration' ? formatDuration(row[key])""")
field.write_text(source, encoding="utf-8")
