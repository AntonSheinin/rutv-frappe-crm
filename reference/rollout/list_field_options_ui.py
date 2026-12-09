from pathlib import Path


components = Path("apps/crm/frontend/src/components")


def update(component, edits):
    path = components / f"{component}.vue"
    source = path.read_text(encoding="utf-8")
    source = source.replace(
        "<script setup>\n",
        "<script setup>\nimport { isListFieldOption } from '@/utils/listFieldOptions'\n",
        1,
    )
    for before, after, count in edits:
        if source.count(before) != count:
            raise RuntimeError(f"Unexpected source in {path}: {before}")
        source = source.replace(before, after)
    path.write_text(source, encoding="utf-8")


update("SortBy", [
    ("(sortOptions.data || []).map((o) => ({ ...o, value: o.fieldname })),",
     "(sortOptions.data || [])\n"
     "    .filter((field) => isListFieldOption(props.doctype, field.fieldname))\n"
     "    .map((field) => ({ ...field, value: field.fieldname })),", 1),
    (':placeholder="__(\'First Name\')"', ':placeholder="__(\'Search fields\')"', 3),
    ("{ open, setOpen, displayValue }", "{ open, setOpen, selectedOption }", 1),
    (':label="displayValue"', ':label="selectedOption?.label || getFieldLabel(sort.fieldname)"', 1),
    ("""  let values = Array.from(sortValues.value)
  let label = sortOptions.data?.find(
    (option) => option.fieldname === values[0].fieldname,
  )?.label
  return label || values[0].fieldname
}""", """  return getFieldLabel(Array.from(sortValues.value)[0].fieldname)
}

function getFieldLabel(fieldname) {
  return sortOptions.data?.find((option) => option.fieldname === fieldname)?.label || fieldname
}""", 1),
])

update("Filter", [
    ("const fields = fieldList.value || []",
     "const fields = (fieldList.value || []).filter(\n"
     "    (field) => isListFieldOption(props.doctype, field.fieldname),\n  )", 1),
    (':placeholder="__(\'First Name\')"\n                    @update:selected-option="(e) => updateFilter(e, i)"',
     ':placeholder="f.field.label || __(\'Search fields\')"\n                    @update:selected-option="(e) => updateFilter(e, i)"', 1),
    (':placeholder="__(\'First Name\')"\n                      @update:selected-option="(e) => updateFilter(e, i)"',
     ':placeholder="f.field.label || __(\'Search fields\')"\n                      @update:selected-option="(e) => updateFilter(e, i)"', 1),
    (':placeholder="__(\'First Name\')"', ':placeholder="__(\'Search fields\')"', 1),
])

update("ColumnSettings", [
    ("        !columns.value.find((column) => column.key === field.fieldname) &&",
     "        isListFieldOption(props.doctype, field.fieldname) &&\n"
     "        !columns.value.find((column) => column.key === field.fieldname) &&", 1),
    (':placeholder="__(\'First Name\')"', ':placeholder="__(\'Column label\')"', 1),
])
