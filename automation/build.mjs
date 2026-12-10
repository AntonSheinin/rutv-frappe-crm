import { writeFileSync } from 'node:fs'

const fields = []
const flows = []
const deal = 'CRM Deal'
const lead = 'CRM Lead'
const contact = 'Contact'
const task = 'CRM Task'
const agreement = 'RuTV Agreement'
const cutover = process.env.RUTV_AUTOMATION_CUTOVER
if (!/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(cutover || '')) {
  throw new Error('RUTV_AUTOMATION_CUTOVER must be a site-local YYYY-MM-DD HH:MM:SS timestamp.')
}
const field = (dt, fieldname, label, fieldtype, insert_after, extra = {}) => {
  fields.push({ doctype: 'Custom Field', dt, fieldname, label, fieldtype, insert_after, ...extra })
}
const dealField = (name, label, type, extra = {}) => {
  field(deal, 'custom_rutv_' + name, label, type, 'custom_deal_type', { no_copy: 1, ...extra })
}
dealField('inclusive_end', 'Inclusive Subscription End', 'Date', { read_only: 1 })
dealField('business_close', 'Business Close Date', 'Date', { read_only: 1 })
dealField('renewal_source', 'Renewal Source', 'Link', { options: deal, unique: 1, read_only: 1 })
dealField('callback', 'Renewal Callback Task', 'Link', { options: task, read_only: 1 })
dealField('callback_owner', 'Renewal Callback Owner', 'Link', { options: 'User' })
dealField('renewal_owner', 'In-Person Renewal Owner', 'Link', { options: 'User' })
dealField('latest_agreement', 'Latest Agreement', 'Link', { options: agreement, read_only: 1 })
dealField('agreement_pdf', 'Agreement PDF', 'Data', { options: 'URL', length: 255, read_only: 1 })
field('CRM Product', 'custom_rutv_subscription_months', 'Subscription Term (Months)', 'Int',
  'product_name', { non_negative: 1 })
field(task, 'custom_rutv_task_key', 'RuTV Automation Task Key', 'Data', 'title',
  { unique: 1, no_copy: 1, read_only: 1 })
field(task, 'custom_rutv_callback_end', 'Renewal Callback Subscription End', 'Date',
  'custom_rutv_task_key', { hidden: 1, no_copy: 1, read_only: 1 })
for (const dt of [lead, contact]) {
  field(dt, 'custom_rutv_phone_keys', 'Normalized Phone Keys', 'Small Text',
    dt === lead ? 'mobile_no' : 'phone_nos', { read_only: 1, no_copy: 1 })
}
field(lead, 'custom_rutv_matched_contact', 'Matched Contact', 'Link', 'custom_rutv_phone_keys',
  { options: contact, no_copy: 1 })
field(lead, 'custom_rutv_matched_lead', 'Matched Lead', 'Link', 'custom_rutv_matched_contact',
  { options: lead, no_copy: 1 })
field(lead, 'custom_rutv_phone_match_state', 'Phone Match Status', 'Data', 'custom_rutv_matched_lead',
  { read_only: 1, no_copy: 1 })
field(lead, 'custom_rutv_owner_notified', 'New Lead Owner Notified', 'Check', 'lead_owner',
  { read_only: 1, no_copy: 1, default: '0' })

function action(step_key, action_type, params, extra = {}) {
  const { related_condition, ...rest } = extra
  return { step_key, step_type: 'Action', action_type, params: JSON.stringify(params), ...rest,
    ...(related_condition ? { related_condition: JSON.stringify(related_condition) } : {}) }
}
const set = (key, values, extra) => action(key, 'SetFieldValue', { values }, extra)
const create = (key, doctype, values, extra) => action(key, 'CreateDocument', { doctype, values }, extra)
const notify = (key, to, text, extra) => create(key, 'CRM Notification', {
  from_user: '{{ context.queue_row.triggered_by or doc.owner }}', to_user: to, type: 'Automation',
  notification_text: text, reference_doctype: '{{ doc.doctype }}', reference_name: '{{ doc.name }}',
  notification_type_doctype: '{{ doc.doctype }}', notification_type_doc: '{{ doc.name }}',
}, extra)

function add(title, document_type, trigger_type, condition, actions, extra = {}) {
  const { relationships, current_condition, ...rest } = extra
  const current = current_condition ?? (trigger_type === 'Field Value Changed' ? condition : '')
  const guardedActions = current ? actions.map((step) => ({
    ...step,
    step_condition: step.step_condition ? '(' + current + ') and (' + step.step_condition + ')' : current,
  })) : actions
  flows.push({
    doctype: 'Automation Flow', title: 'RuTV | ' + title,
    document_type, trigger_type, enabled: 0,
    revalidate_on_run: trigger_type === 'Doc Created' ? 1 : 0,
    run_as: 'Triggering User', stop_on_error: 1, condition, actions: guardedActions, ...rest,
    ...(relationships ? { relationships: JSON.stringify(relationships) } : {}),
  })
}

const scope = '(doc.creation and "%s" % doc.creation >= "' + cutover + '")'
const dealScope = '(' + scope + ' or doc.custom_bitrix_imported)'
const phone = 'doc.custom_sales_pipeline == "Phone Sales"'
const dealOwner = '{{ doc.deal_owner or doc.owner or frappe.session.user }}'
const status = (stage) => 'doc.status == ' + JSON.stringify(stage)
const stageFlow = (title, stage, condition, actions) => add(title, deal, 'Field Value Changed',
  [dealScope, status(stage), condition].filter(Boolean).join(' and '),
  actions, { trigger_field: 'status', to_value: stage })

function linkedTask(key, title, days) {
  return create('create_task', task, {
    title, status: 'Todo', priority: 'Medium', reference_doctype: deal,
    reference_docname: '{{ doc.name }}', assigned_to: dealOwner,
    start_date: '{{ frappe.utils.nowdate() }}',
    due_date: '{{ frappe.utils.add_days(frappe.utils.nowdate(), ' + days + ') }} 17:00:00',
    custom_rutv_task_key: '{{ doc.name }}:' + key,
  }, { related_condition: { source: 'trigger', relationship: 'tasks',
    type: 'RelatedNotExists', filters: [['custom_rutv_task_key', '=', '{{ trigger.name }}:' + key]] } })
}
for (const [name, target, key, days, pipeline] of [
  ['Trial result', 'On Trial', 'trial-result', 5, phone],
  ['Disconnect trial', 'No Deal Reached', 'disconnect-trial', 1, phone],
  ['Disconnect canceled service', 'Deal Canceled', 'disconnect-cancel', 1],
  ['Disconnect ended service', 'Deal Ended', 'disconnect-end', 1],
]) {
  stageFlow(name, target, pipeline, [linkedTask(key, name, days)])
}

stageFlow('Follow up on declined trial', 'Trial Declined', phone,
  [linkedTask('declined-trial', 'Call customer about declined trial', 1)])

add('Create Payment Control at finalization', deal, 'Field Value Changed',
  status('Deal Finalized'),
  [action('create_payment_control', 'RuTVCreatePaymentControl', {})],
  { trigger_field: 'status', to_value: 'Deal Finalized', run_as: 'Automation User' })

const changed = (...fields) => '(' + fields.map((field) => 'doc.has_value_changed(' + JSON.stringify(field) + ')').join(' or ') + ')'
add('Update Payment Control after payment plan changes', deal, 'Doc Updated',
  status('Deal Finalized') + ' and not ' + changed('status') + ' and ' + changed(
    'custom_credit_card_payment', 'custom_credit_card_installment_amount', 'custom_credit_card_installment_count',
    'custom_recurring_card_payment', 'custom_recurring_card_payment_amount', 'custom_recurring_card_payment_count',
    'custom_paypal_payment', 'custom_paypal_payment_amount', 'custom_paypal_payment_count',
    'custom_cash_payment', 'custom_cash_installment_amount', 'custom_cash_installment_count'),
  [action('update_payment_control', 'RuTVCreatePaymentControl', { update_existing_only: true })],
  { run_as: 'Automation User' })
add('Create renewal callback at finalization', deal, 'Field Value Changed',
  status('Deal Finalized') + ' and doc.custom_rutv_inclusive_end',
  [action('create_callback', 'RuTVSyncRenewalCallback', { from_finalization: true })],
  { trigger_field: 'status', to_value: 'Deal Finalized', run_as: 'Automation User' })
add('Sync renewal callback', deal, 'Doc Updated',
  'doc.custom_rutv_callback and ' + changed('status', 'custom_rutv_inclusive_end', 'custom_rutv_callback_owner', 'deal_owner'),
  [action('sync_callback', 'RuTVSyncRenewalCallback', {})], { run_as: 'Automation User' })

const leadOwnerActions = [
  notify('notify_lead_owner', '{{ doc.lead_owner }}', 'New Lead assigned to you'),
  set('record_notification', { custom_rutv_owner_notified: 1 }),
]
add('Notify new Lead Owner', lead, 'Doc Created',
  'doc.lead_owner and not doc.custom_rutv_owner_notified', leadOwnerActions, { run_as: 'Automation User' })

const agreementType = {
  doctype: 'DocType',
  name: agreement,
  module: 'RuTV CRM',
  custom: 1,
  autoname: 'RUTV-.#####',
  track_changes: 1,
  fields: [
    { fieldname: 'deal', label: 'Deal', fieldtype: 'Link', options: deal, reqd: 1, in_list_view: 1 },
    { fieldname: 'issue_stage', label: 'Issued At Stage', fieldtype: 'Data', reqd: 1, in_list_view: 1 },
    { fieldname: 'contact', label: 'Primary Contact', fieldtype: 'Link', options: contact, reqd: 1 },
    { fieldname: 'first_name', label: 'First Name', fieldtype: 'Data' },
    { fieldname: 'last_name', label: 'Last Name', fieldtype: 'Data', reqd: 1 },
    { fieldname: 'pdf_contact', label: 'PDF Contact Name', fieldtype: 'Data', reqd: 1, read_only: 1 },
    { fieldname: 'issue_key', label: 'Issue Key', fieldtype: 'Data', reqd: 1, unique: 1, read_only: 1, no_copy: 1 },
  ],
  permissions: [
    { role: 'System Manager', read: 1 },
    { role: 'Sales Manager', read: 1 },
    { role: 'Sales User', read: 1 },
  ],
}
writeFileSync(new URL('../rutv_crm_pipeline/resources/native-records.json', import.meta.url),
  JSON.stringify({ cutover, agreement_records: [agreementType], fields, flows }, null, 2) + '\n')
