export function validColumnWidths(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return {}
  return Object.fromEntries(
    Object.entries(value).filter(([, width]) => typeof width === 'string' && /^\d+(?:\.\d+)?px$/.test(width) && parseFloat(width) > 0),
  )
}

export function readColumnWidths(storage, key) {
  try {
    const value = storage.getItem(key)
    return value === null ? null : validColumnWidths(JSON.parse(value))
  } catch {
    return null
  }
}

export function writeColumnWidths(storage, key, widths) {
  try {
    storage.setItem(key, JSON.stringify(validColumnWidths(widths)))
    return true
  } catch {
    // Widths still apply for the current page if storage is unavailable.
    return false
  }
}
