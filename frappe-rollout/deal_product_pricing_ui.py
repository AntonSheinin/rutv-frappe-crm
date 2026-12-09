from pathlib import Path


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected product editor markup in {path}: {original[:70]}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


src = Path("apps/crm/frontend/src")
grid = src / "components/Controls/Grid.vue"
replace(grid, "import { flt } from '@/utils/numberFormat.js'", """import { flt } from '@/utils/numberFormat.js'
import { updateDealProductTotals } from '@/utils/dealProductPricing'""")
replace(grid, "const fields = computed(() => {", """const dealProductsGrid = props.parentDoctype === 'CRM Deal' && props.parentFieldname === 'products'
const fields = computed(() => {""")
replace(grid, """      gridFields.filter((field) => field.in_list_view || (
        props.parentDoctype === 'CRM Deal' && props.parentFieldname === 'products' &&
        parentDoc.value?.name && !parentDoc.value?.__newDocument && field.fieldname === 'product_name'
      )).map((field) => getFieldObj(field))""", """      gridFields.filter((field) => field.in_list_view || (dealProductsGrid && (
        ['discount_percentage', 'net_amount'].includes(field.fieldname) ||
        (parentDoc.value?.name && !parentDoc.value?.__newDocument && field.fieldname === 'product_name')
      ))).map((field) => getFieldObj(field))""")
replace(grid, """  field = { ...field }

  // Merge script property overrides""", """  field = { ...field }
  if (dealProductsGrid && field.fieldname === 'net_amount') {
    field.read_only = 0
    field.depends_on = ''
  }

  // Merge script property overrides""")
replace(grid, "  rows.value = rows.value.filter((row) => !selectedRows.has(row.name))", """  rows.value = rows.value.filter((row) => !selectedRows.has(row.name))
  if (dealProductsGrid) updateDealProductTotals(parentDoc.value)""")

field = src / "components/FieldLayout/Field.vue"
replace(field, """  let field = { ...props.field }

  // ── Script property overrides ──""", """  let field = { ...props.field }
  if (isGridRow && data.value?.parenttype === 'CRM Deal' &&
      data.value.parentfield === 'products' && field.fieldname === 'net_amount') {
    field.read_only = 0
    field.depends_on = ''
  }

  // ── Script property overrides ──""")

document = src / "data/document.js"
replace(document, "import { getScript } from '@/data/script'", """import { getScript } from '@/data/script'
import { updateDealProductPrice } from '@/utils/dealProductPricing'""")
replace(document, """      await trigger(handler, row)
    } catch (error) {
      console.error(handler)""", """      await trigger(handler, row)
      if (doctype === 'CRM Deal' && row?.parentfield === 'products' && row[fieldname] === value) {
        const parent = documentsCache[doctype][docname || ''].doc
        if (!updateDealProductPrice(row, fieldname, parent)) {
          row[fieldname] = oldValue
          toast.error(__('Set a rate and quantity before entering a nonzero Net Amount.'))
        }
      }
    } catch (error) {
      console.error(handler)""")
