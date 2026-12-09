class CRMDeal {
  onRender() {
    this.syncAgreementAction()
  }

  status() {
    this.syncAgreementAction()
  }

  onSave() {
    this.syncAgreementAction()
  }

  syncAgreementAction() {
    const actions = this.actions.filter(action => action.id !== 'rutv-agreement')
    const number = this.doc.custom_contract_number
    if (this.doc.name && (number || this.doc.status === 'Deal Agreed')) {
      actions.push({
        id: 'rutv-agreement',
        label: number ? __('Print Agreement') : __('Create Agreement'),
        icon: 'lucide-file-text',
        onClick: () => this.openAgreement(),
      })
    }
    this.actions = actions
  }

  async openAgreement() {
    if (this.openingAgreement) return
    this.openingAgreement = true
    const preview = window.open('about:blank', '_blank')
    if (preview) preview.opener = null
    const deal = this.doc.name
    try {
      const result = await this.call('rutv_crm_pipeline.agreements.open_agreement', { deal })
      this.doc.custom_contract_number = result.number
      this.syncAgreementAction()
      const params = new URLSearchParams({
        doctype: 'CRM Deal',
        name: deal,
        format: result.format,
        no_letterhead: '1',
      })
      const url = '/printview?' + params.toString()
      if (preview && !preview.closed) preview.location.replace(url)
      else window.location.assign(url)
    } catch (error) {
      if (preview && !preview.closed) preview.close()
      this.toast.error(error?.messages?.[0] || error?.message || __('Could not open the agreement.'))
    } finally {
      this.openingAgreement = false
    }
  }
}
