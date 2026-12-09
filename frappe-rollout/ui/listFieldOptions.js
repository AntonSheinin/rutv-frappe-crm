const importedFields = new Set([
  'custom_bitrix_imported',
  'custom_bitrix_open_without_end',
  'custom_bitrix_balance_known',
  'custom_bitrix_opening_balance',
  'custom_bitrix_opening_received',
])

export function isListFieldOption(doctype, fieldname) {
  return (
    !importedFields.has(fieldname) &&
    !(doctype === 'CRM Deal' && fieldname === 'first_name')
  )
}
