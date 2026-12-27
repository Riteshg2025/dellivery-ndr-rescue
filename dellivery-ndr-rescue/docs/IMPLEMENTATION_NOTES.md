# Implementation notes and honest status

## Product concept
A delivery-rescue workflow for non-delivery reports (NDR). The customer web-chat simulator starts from an AWB, identifies the broad failure reason, guides the customer to an allowed resolution, and records the result in the shipment timeline. Operations staff can inspect conversations and take over.

## Distinctive workflow logic
1. **Reason-first rescue:** unreachable, address issue, refusal, and not-ordered cases receive different opening prompts rather than one generic chatbot script.
2. **Constrained actions:** only supported outcomes are offered: reattempt, corrected address after a serviceability check, prepaid request, return/refusal, or human support. The agent does not promise refunds, discounts, or exact delivery times.
3. **Confirmation-before-write:** the conversation gathers an explicit customer response before a shipment mutation. A successful response is recorded in the event timeline.
4. **Idempotent write intent:** each TMS mutation carries a deterministic key derived from AWB, action, and canonical payload so a retried request can be safely recognized by an idempotency-aware TMS.
5. **Human-first control:** once an operator takes over, automated replies stop for that conversation.
6. **Privacy-by-minimization:** customer text is masked before it is persisted in the conversation transcript. Do not put raw messages, API keys, or full addresses in logs.

## Operational limits
- TMS requests are paced at approximately 2.1 seconds per process (under the 30 requests/minute limit), with retry/backoff for transient errors and 429 responses.
- The client includes paginated NDR retrieval. Confirm the exact pagination contract against the sandbox docs before production use.
- SQLite is suitable for a single-instance demo only. Use PostgreSQL and a durable queue for a multi-instance production deployment.
- The included chat is a WhatsApp-style web simulator, not a connected WhatsApp Business channel.

## Integration verification still required
The sandbox API's exact paths, request/response fields, pagination metadata, pincode response, and write idempotency behavior must be checked against the live sandbox documentation. The adapter currently uses conventional endpoint paths and field names as an integration hypothesis. Do not claim a successful real TMS write until a sandbox test confirms it.

## Dataset status
The supplied challenge dataset was not available in the build environment. No 2,000-event or 300-conversation benchmark is bundled, and no measured model accuracy or rescue uplift is claimed. Add the official pack and map its schema before reporting evaluation results.

## Production hardening still needed
Authentication and role-based authorization for the ops console; durable Postgres storage; webhook signature validation; retention/deletion policy; WhatsApp provider integration; monitoring/alerting; and human-agent outbound reply support.
