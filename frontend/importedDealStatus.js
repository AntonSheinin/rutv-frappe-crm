export function saveImportedDealStatus(document, status, policy, onSuccess) {
  if (!policy?.can_change_status || !status || document.enriching ||
      document.setValue.loading || document.save.loading) return

  const original = document.originalDoc || {}
  const changes = status === original.status ? {} : { status }
  if (policy.editable) {
    for (const field of policy.fields || []) {
      if (field !== 'status' && JSON.stringify(document.doc[field]) !== JSON.stringify(original[field])) {
        changes[field] = document.doc[field]
      }
    }
  }
  if (Object.keys(changes).length) {
    return document.setValue.submit(changes, { onSuccess })
  }
}
