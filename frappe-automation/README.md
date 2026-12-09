# RuTV CRM automations

Set `RUTV_AUTOMATION_CUTOVER` to `2026-11-29 18:43:17` and run `node frappe-automation/build.mjs` to regenerate the ten flow definitions. The fixture ships with each flow disabled. The live deployment enables the flows. Trial and disconnection task conditions use Frappe's `creation` timestamp at the configured Asia/Jerusalem cutoff.

**RuTV | Create renewal callback at finalization** creates the task when a Deal enters **Deal Finalized**. **RuTV | Sync renewal callback** maintains existing callbacks. The two meeting stages are unavailable for new transitions. **Meeting Did Not Take Place** remains available for historical reporting.

**RuTV | Create Payment Control at finalization** creates one same-day task for the Deal Owner when a finalized Deal has an enabled single installment with a positive amount. The task totals all qualifying payment methods in ILS and lists each included amount.

**RuTV | Update Payment Control after payment plan changes** refreshes the title and description on an existing To Do task when its finalized Deal's payment plan changes. Re-finalization also refreshes a To Do task. A task is canceled if no qualifying payments remain.

The custom app updates Lead phone matches when Lead or Contact numbers change. Matching uses the Lead owner's record access. When a Deal enters **Deal Agreed** to issue a new agreement, staff must provide the subscription start date. The app calculates the end date before issuing a private agreement PDF. The Email Queue uses the saved File attachment ID, and agreement access follows the linked Deal.

Moving a Deal to **Contract Renewed** creates one linked renewal. Use **Renewal Deal** on the original record to open it. Review the copied products and payment terms before moving the renewal to **Deal Agreed**. Set **Renewal Callback Owner** on the original Deal to assign its callback task.
