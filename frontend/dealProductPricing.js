import { flt } from '@/utils/numberFormat'

const pricingFields = ['product_code', 'qty', 'rate', 'discount_percentage', 'net_amount']

export function updateDealProductPrice(row, field, parent) {
  if (!pricingFields.includes(field)) return true

  const precision = Number(window.sysdefaults?.currency_precision || 2)
  const round = (value) => flt(value, precision)
  const amount = round(flt(row.qty) * flt(row.rate))
  if (field === 'net_amount') {
    const net = round(row.net_amount)
    if (!amount && net) return false
    row.discount_percentage = amount ? flt((amount - net) * 100 / amount, 9) : 0
    row.discount_amount = round(amount - net)
    row.net_amount = net
  } else {
    row.discount_amount = round(amount * flt(row.discount_percentage) / 100)
    row.net_amount = round(amount - row.discount_amount)
  }
  row.amount = amount
  updateDealProductTotals(parent)
  return true
}

export function updateDealProductTotals(parent) {
  const precision = Number(window.sysdefaults?.currency_precision || 2)
  const rows = parent.products || []
  parent.total = flt(rows.reduce((sum, row) => sum + flt(row.amount), 0), precision)
  parent.net_total = flt(rows.reduce((sum, row) => sum + flt(row.net_amount), 0), precision)
  parent.deal_value = parent.net_total
}
