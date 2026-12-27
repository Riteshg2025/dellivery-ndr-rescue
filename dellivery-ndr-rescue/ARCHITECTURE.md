# Architecture — Dellivery NDR Rescue

```mermaid
flowchart LR
  TMS[(Dellivery TMS)] -->|NDR events / paginated reads| API[FastAPI orchestration API]
  C[Customer web chat simulator] <-->|messages| API
  API --> A[Reason-aware conversation state machine]
  A --> P[Policy & validation gates]
  P -->|confirmed action| AD[TMS adapter: pacing, retry, idempotency]
  AD --> TMS
  API --> DB[(SQLite pilot event store)]
  DB --> O[Operations console]
  O -->|human takeover| API
  API --> TL[Per-AWB event timeline]
```

## Components
- **Customer UI:** `app/static.html` + `app/style.css`; AWB-based web chat simulator.
- **API/orchestrator:** `app/main.py`; customer endpoints, operations endpoints, reminder runner, webhook receiver, and challenge evaluation hooks.
- **Conversation agent:** `app/agent.py`; deterministic multilingual state machine. It is not an LLM; this avoids unconstrained model-generated shipment mutations in the prototype.
- **TMS adapter:** `app/tms.py`; isolates external API calls, serializes request pacing per process, retries transient failures, supports pagination, and supplies deterministic idempotency keys.
- **State and audit store:** `app/store.py`; conversations, masked transcript, shipment timeline, and action metadata.
- **Ops console:** `app/ops.html`; live refresh, status/search filters, transcript/timeline view, and human takeover.

## Key trade-offs
- Deterministic rules over a generative LLM for the first pilot: predictable allowed actions and no invented promises; lower language flexibility.
- SQLite over Postgres for quick single-instance deployment; not suitable for horizontal scaling.
- Web-chat simulator over WhatsApp integration to keep the assignment runnable without provider credentials; real WhatsApp needs an approved provider, templates, webhooks, and consent handling.
- Idempotency header is sent by the adapter, but exactly-once behavior depends on the TMS honoring that key. Verify the sandbox's semantics.

## Safety boundaries
- STOP/opt-out blocks further automated messages and attempts an opt-out write to TMS.
- No refund/discount promises and no exact ETA promises.
- Corrected address requires a 6-digit pincode and positive serviceability response before write-back.
- Human takeover suppresses further automated responses.
- Transcript text is masked before persistence; secrets belong in environment variables only.
