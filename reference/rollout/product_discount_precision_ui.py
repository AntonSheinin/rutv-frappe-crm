from pathlib import Path


def replace(path, original, replacement):
    source = path.read_text(encoding="utf-8")
    if source.count(original) != 1:
        raise RuntimeError(f"Unexpected discount field markup in {path}")
    path.write_text(source.replace(original, replacement), encoding="utf-8")


src = Path("apps/crm/frontend/src/components")
grid = src / "Controls/Grid.vue"
replace(grid, "import { flt } from '@/utils/numberFormat.js'", "import { flt, formatNumber } from '@/utils/numberFormat.js'")
replace(grid, '''                        v-else-if="field.fieldtype === 'Percent'"
                        class="[&_input]:text-right"
                        type="text"
                        variant="outline"
                        :value="getFloatWithPrecision(field.fieldname, row)"
                        :formattedValue="(row[field.fieldname] || '0') + '%'"''', '''                        v-else-if="field.fieldtype === 'Percent'"
                        class="[&_input]:text-right"
                        type="text"
                        variant="outline"
                        :value="dealProductsGrid && field.fieldname === 'discount_percentage'
                          ? formatNumber(row[field.fieldname] || 0, '', 2) : getFloatWithPrecision(field.fieldname, row)"
                        :formattedValue="(dealProductsGrid && field.fieldname === 'discount_percentage'
                          ? formatNumber(row[field.fieldname] || 0, '', 2) : row[field.fieldname] || '0') + '%'"''')

field = src / "FieldLayout/Field.vue"
replace(field, ''':value="getFormattedPercent(field.fieldname, data)"''', ''':value="data.parenttype === 'CRM Deal' && data.parentfield === 'products' && field.fieldname === 'discount_percentage'
          ? formatNumber(data[field.fieldname] || 0, '', 2) + '%' : getFormattedPercent(field.fieldname, data)"''')
replace(field, '''                : ['starts_at', 'ends_at'].includes(key) ? formatDate(row[key]) : row[key] }}</template>''', '''                : ['starts_at', 'ends_at'].includes(key) ? formatDate(row[key])
                : key === 'discount_percentage' && field.fieldname === 'products' && row.parenttype === 'CRM Deal'
                  ? formatNumber(row[key] || 0, '', 2) + '%' : row[key] }}</template>''')
