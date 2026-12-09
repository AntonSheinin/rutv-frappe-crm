class CRMDeal {
  onLoad() {
    this.refreshRuTVActions()
  }

  onSave() {
    this.refreshRuTVActions()
  }

  onRender() {
    this.refreshRuTVActions()
  }

  refreshRuTVActions() {
    const actions = this.actions.filter((action) => !action.rutvAgreementAction)
    const add = (action) => actions.push({ ...action, rutvAgreementAction: true })
    if (this.doc.custom_rutv_agreement_pdf) {
      const file = this.doc.custom_rutv_agreement_pdf
      add({
        label: __('View Agreement PDF'),
        onClick: () => window.open(file, '_blank', 'noopener,noreferrer'),
      })
    }
    if (this.doc.status === 'Contract Renewed') {
      add({
        label: __('Renewal Deal'),
        onClick: () => {
          this.router.push({ name: 'Deals', query: { renew: this.doc.name } })
        },
      })
    }
    this.actions = actions
  }
}
