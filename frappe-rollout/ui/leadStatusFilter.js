export const CONVERTED_STATUS = '__rutv_converted__'

export function isConvertedFilter(value) {
  const selected = Array.isArray(value) && value[0] === '=' ? value[1] : value
  return selected === true || selected === 1 || selected === '1'
}

export function defaultFiltersFor(doctype, filters, defaults) {
  if (doctype !== 'CRM Lead' || !Object.hasOwn(filters || {}, 'converted')) return defaults
  const { converted, ...otherDefaults } = defaults
  return otherDefaults
}

export function selectLeadStatus(filters, status) {
  const { converted, status: previousStatus, ...otherFilters } = filters
  if (status === CONVERTED_STATUS) return { ...otherFilters, converted: 1 }
  return status ? { ...otherFilters, status } : otherFilters
}
