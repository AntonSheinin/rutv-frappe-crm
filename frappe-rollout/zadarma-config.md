# Zadarma CRM activation

The main CRM image contains the WebRTC phone, signed call-end intake, native Call Log, Missed Zadarma Calls view, manual statistics recovery, and permission-checked recording playback. Calling and ingestion default to disabled. Store configuration in the site's private `site_config.json` under `rutv_zadarma`. Set API credentials through the server's secret handling procedure.

| Setting | Value for the live test |
| --- | --- |
| `account` | Stable name for the PBX account. Keep it unchanged across key rotations. |
| `api_key`, `api_secret` | Zadarma API credentials. Use a replacement pair before enabling live integration. |
| `provider_timezone`, `region` | Verified provider timezone as an IANA name and country code for number parsing. |
| `agents` | Map each dedicated PBX extension as a string to its Frappe user ID. |
| `sip_logins` | Map an extension to its full SIP login when the widget requires it. |
| `inbound_dids` | Approved inbound lines in E.164 format. |
| `fallback_extensions` | Extensions allowed to count as answered for inbound logs when PBX fallback takes the call. Set routing in Zadarma. |
| `verified_single_leg_dids` | Inbound lines whose negative terminal events are sufficient to establish a confirmed missed call. Leave empty until verified. |
| `source_networks` | Zadarma webhook source CIDRs. Defaults to the range documented by Zadarma. |
| `cutover` | Earliest accepted call start as an ISO timestamp. Include an offset when the timezone is ambiguous. |
| `visibility_approved` | Enable after RuTV approves native Call Log visibility and timeline access. |
| `widget_enabled`, `logging_enabled` | Independent switches for browser calling and webhook writes. |
| `recording_roles` | Roles allowed to play Zadarma recordings, in addition to Call Log and linked record access. An empty list disables playback. |

The webhook URL is `https://crm.rutv.co.il/api/method/rutv_crm_pipeline.zadarma.webhook`. Register the same HTTPS hostname in Zadarma WebRTC settings when ready. Set up the PBX fallback first, then configure PBX call notifications and test the approved number. The widget dial pad is available on authenticated CRM pages for mapped agents after activation.

System Managers can use the `rutv_crm_pipeline.zadarma.reconcile` method to review and import a bounded PBX-local statistics window. It reports counts for stored, duplicate, unresolved, and excluded rows. Shorten the window if a direction reaches 1,000 rows. An inbound negative leg stays unresolved when the provider's final outcome cannot be established.

The native Call Log player uses the first available recording segment. The permission-checked `rutv_crm_pipeline.zadarma.recording` endpoint accepts a zero-based `segment` for additional segments. Audio streams from Zadarma. Configure recording and retention in the PBX.

## Active RuTV configuration

The main CRM accepts new outbound call-end events for extension 103 and confirmed inbound calls to +972 72-271-3340 answered on extension 103. Cloud recording is enabled on extension 103. CRM playback requires the System Manager role and read access to the call and any linked record. The CRM streams audio from Zadarma under the provider account's retention policy.

The main Nginx configuration restores the original client IP from trusted Cloudflare edges on the exact Zadarma webhook route. Preserve that location during future deployments. CRM validates both the original source IP and the Zadarma signature. Treat unanswered inbound legs as unresolved until the applicable PBX route confirms a missed customer call.
