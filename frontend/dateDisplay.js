export function dateDisplayFormat() {
  const format = globalThis.window?.sysdefaults?.date_format || 'dd/mm/yyyy'
  return format.replace(/yyyy|mm|dd/g, (token) => token.toUpperCase())
}
