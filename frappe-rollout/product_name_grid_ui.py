from pathlib import Path


grid = Path("apps/crm/frontend/src/components/Controls/Grid.vue")
source = grid.read_text(encoding="utf-8")
original = """      gridFields?.filter((f) => f.in_list_view).map((f) => getFieldObj(f)) || []"""
replacement = """      gridFields.filter((field) => field.in_list_view || (
        props.parentDoctype === 'CRM Deal' && props.parentFieldname === 'products' &&
        parentDoc.value?.name && !parentDoc.value?.__newDocument && field.fieldname === 'product_name'
      )).map((field) => getFieldObj(field))"""
if source.count(original) != 1:
    raise RuntimeError("The default grid column markup has changed")
grid.write_text(source.replace(original, replacement), encoding="utf-8")
