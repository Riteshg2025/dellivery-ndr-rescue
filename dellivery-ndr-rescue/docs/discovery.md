# Discovery — NDR Rescue pilot

## Users and jobs to be done
- **Recipient:** understand why delivery failed and resolve it quickly in a familiar chat experience.
- **Operations agent:** see the reason, customer responses, action history and unresolved queue; take over when needed.
- **Delivery operations lead:** monitor contact, resolution, rescue and handling-time trends.

## Current problem and target journey
An NDR is created in the TMS after a failed delivery attempt. The recipient may be unreachable, the address may be incomplete, delivery may be refused, or the order may not have been placed by the recipient. Today these cases can require manual calls and fragmented updates.

Target journey: NDR enters TMS → rescue conversation starts with reason-specific context → customer chooses/enters a valid resolution → policy checks run → confirmed action is written to TMS → per-shipment timeline updates → unresolved or sensitive cases are handed to an operator.

## Success metrics
- Contact rate = customers who respond / conversations initiated.
- Resolution rate = conversations reaching a terminal resolution / conversations initiated.
- Rescue rate = shipments successfully reattempted, address-corrected or payment-mode converted / conversations initiated. Report RTO separately; do not count a return as a rescue.
- Median and p90 time to resolution.
- TMS write success rate, retry rate, duplicate mutation count (target 0), opt-out compliance and human takeover rate.
- Cost per rescued shipment once channel/model/provider costs are available.

## MVP scope
- English, Hindi, Hinglish and Tamil text interaction.
- Reason-specific flows for unreachable, address issue, refusal and not-ordered.
- Reattempt slot capture, address correction with pincode serviceability, prepaid request, refusal/RTO confirmation.
- TMS read/write adapter, timeline, retry/backoff, rate pacing, idempotency key.
- Ops list, filters, conversation/timeline, human takeover, metrics.
- STOP handling and PII masking before transcript persistence.

## Out of scope for this pilot
Official WhatsApp Business production onboarding, voice calling, payments/refunds, discounting, route optimization, courier-driver app, multi-tenant RBAC, and fully autonomous generative responses.

## Risks and mitigations
- **Duplicate write after timeout:** deterministic idempotency key; verify server-side support and reconcile shipment state before retry if unsupported.
- **Rate-limit breach:** serialize requests and pace below 30/min/process; use a distributed limiter for multiple instances.
- **Invalid slot/address:** validate date window, slot, six-digit pincode and serviceability before write.
- **Wrong intent or abuse:** constrained intents, polite closure and operator handoff.
- **Privacy leakage:** mask phone/email/pincode in persisted transcript; never log API keys; define retention.
- **Language ambiguity:** template-first responses and human takeover for unclear cases; evaluate with native speakers.
- **Operational downtime:** health endpoint, alerting and retry queue required before production.

## Assumptions to validate with stakeholders
TMS API schemas and idempotency semantics; definition of a rescued shipment; allowed reattempt windows and slots; pincode serviceability response; approved customer messaging channel and consent; escalation SLA; data retention period.
