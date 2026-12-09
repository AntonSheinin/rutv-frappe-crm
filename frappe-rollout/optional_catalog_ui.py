from pathlib import Path


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected product table markup in {path}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


src = Path("apps/crm/frontend/src/components")
grid = src / "Controls/Grid.vue"
replace(grid, """        ['discount_percentage', 'net_amount'].includes(field.fieldname) ||
        (parentDoc.value?.name && !parentDoc.value?.__newDocument && field.fieldname === 'product_name')""",
        """        ['product_name', 'discount_percentage', 'net_amount', 'custom_rutv_subscription_months'].includes(field.fieldname)""")
replace(grid, """  field = { ...field }
  if (dealProductsGrid && field.fieldname === 'net_amount')""", """  field = { ...field }
  if (dealProductsGrid && field.fieldname === 'product_code') field.label = 'Catalog Product'
  if (dealProductsGrid && field.fieldname === 'net_amount')""")
replace(grid, "  merged.disabled = Boolean(merged.read_only || isFetchedFromLink(merged, row))",
        """  const catalogName = dealProductsGrid && merged.fieldname === 'product_name'
  merged.disabled = Boolean(merged.read_only || (!catalogName && isFetchedFromLink(merged, row)))""")

field = src / "FieldLayout/Field.vue"
replace(field, "})[props.field.fieldname] || productColumns)", """})[props.field.fieldname] || (showProductTerm.value
  ? [...productColumns, ['custom_rutv_subscription_months', 'Subscription Months']] : productColumns))""")
replace(field, "const doctype = inject('doctype')\n", """const doctype = inject('doctype')
const showProductTerm = computed(() => unref(doctype) === 'CRM Deal' && props.field.fieldname === 'products' && !data.value.custom_bitrix_imported)
""")
replace(field, "      effectiveReadOnly || isFetchedFromLink(field, data.value),",
        """      effectiveReadOnly || (
        !(isGridRow && data.value.parenttype === 'CRM Deal' && field.fieldname === 'product_name') &&
        isFetchedFromLink(field, data.value)
      ),""")
replace(field, """              <template v-else>{{ key === 'payment_date' ? formatDate(row[key], '', true)""", """              <FormControl
                v-else-if="key === 'custom_rutv_subscription_months' && !data.custom_rutv_latest_agreement"
                type="number"
                min="1"
                :aria-label="__('Subscription Months')"
                :model-value="row[key] || ''"
                @update:model-value="(value) => triggerOnChange(key, value ? Number(value) : null, row)"
              />
              <template v-else>{{ key === 'payment_date' ? formatDate(row[key], '', true)""")
