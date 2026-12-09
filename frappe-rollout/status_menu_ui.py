from pathlib import Path


path = Path("apps/crm/frontend/src/stores/statuses.js")
source = path.read_text(encoding="utf-8")
full_row = """        icon: () => h(IndicatorIcon, { class: color }),
        slots: { item: () => h(StatusMenuItem, { label, color }) },"""
status_label = "        slots: { label: () => h(StatusMenuItem, { label, color }) },"
indicator_import = "import IndicatorIcon from '@/components/Icons/IndicatorIcon.vue'"
status_import = "import StatusMenuItem from '@/components/StatusMenuItem.vue'"

replacements = (
    (
        indicator_import,
        status_import,
    ),
    (
        """      options.push({
        label: translatable
          ? __(statusesByName[status]?.name)
          : statusesByName[status]?.name,
        value: statusesByName[status]?.name,
        icon: () => h(IndicatorIcon, { class: statusesByName[status]?.color }),""",
        """      const choice = statusesByName[status]
      if (!choice) continue

      const { name, color } = choice
      const label = translatable ? __(name) : name
      options.push({
        label,
        value: name,
{status_label}""",
    ),
    (
        "await triggerStatusChange?.(statusesByName[status]?.name)",
        "await triggerStatusChange?.(name)",
    ),
)

if full_row in source:
    replacements = ((f"{indicator_import}\n{status_import}", status_import), (full_row, status_label))

for old, new in replacements:
    if source.count(old) != 1:
        raise RuntimeError(f"Expected one match in {path}: {old}")
    source = source.replace(old, new, 1)
path.write_text(source, encoding="utf-8")
