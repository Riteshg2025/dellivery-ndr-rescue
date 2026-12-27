# Dellivery NDR Rescue — delivery recovery pilot

A FastAPI web application prototype for recovering failed deliveries through multilingual, reason-specific customer conversations and an operations console.

## What is included
- Customer-facing WhatsApp-style web chat simulator.
- English, Hindi, Hinglish and Tamil templates with reason-specific NDR entry points.
- Workflow branches for reattempt scheduling, corrected address + pincode serviceability, prepaid request, refusal/RTO, STOP opt-out, and abuse closure.
- TMS adapter with request pacing, retry/backoff, pagination support, and deterministic idempotency keys.
- Ops console with filters, conversation transcript, shipment event timeline, metrics, and human takeover.
- Exact challenge evaluation routes, gated by `ENABLE_EVAL=true`.

## Architecture
FastAPI serves both the chat UI and ops console. A deterministic state-machine agent orchestrates the interaction. `app/tms.py` isolates external TMS calls, and `app/store.py` stores the conversation state and event timeline. See [ARCHITECTURE.md](ARCHITECTURE.md) and [docs/IMPLEMENTATION_NOTES.md](docs/IMPLEMENTATION_NOTES.md).

## Run locally (Windows PowerShell)
```powershell
py -m venv .venv
.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and set TMS_API_KEY to your sandbox key
uvicorn app.main:app --reload --port 8000
```
Open `http://localhost:8000` for the chat and `http://localhost:8000/ops` for the operations console.

## Run locally (macOS/Linux)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set TMS_API_KEY
uvicorn app.main:app --reload --port 8000
```

## Create a sandbox tenant key
```bash
curl -X POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants \\
  -H 'Content-Type: application/json' \\
  -d '{"name":"ndr-rescue-pilot"}'
```
Store the returned key in `.env`; never commit it.

## Evaluation API (keep exact routes and schema)
Set `ENABLE_EVAL=true`.

`POST /api/eval/conversations`
```json
{"awb":"YOUR_AWB","tms_api_key":"YOUR_SANDBOX_KEY"}
```
Returns `{"conversation_id":"...","messages":[{"text":"..."}]}`.

`POST /api/eval/conversations/{id}/messages`
```json
{"text":"Tomorrow afternoon please"}
```
Returns replies after the workflow has processed the message and any applicable TMS write-back attempt.

## Deployment
A Render blueprint is included in `render.yaml`. Create a Render Web Service from the repository and configure `TMS_API_KEY` as a secret environment variable. Keep `ENABLE_EVAL=true` if the evaluator needs the challenge hooks. After deploy, test `/health`, `/`, `/ops`, and both evaluation routes from an incognito window. Attach a persistent disk or use PostgreSQL; ephemeral local storage can lose SQLite data on redeploy.

## Before submission — verify, do not assume
1. Confirm the sandbox API endpoint paths and payload fields against the official sandbox docs.
2. Test one NDR read, one successful write, one simulated timeout-after-write, one 429, and pagination.
3. Run `pytest -q` and fix any failures.
4. Confirm the deployed URL is publicly reachable and the evaluation routes return the exact required schema.
5. Do not tick the submission attestation unless the repository is public, README/ARCHITECTURE are present, and you personally understand the code.

## Honest prototype status
This is a functional prototype scaffold, not a verified production WhatsApp bot. The official pilot dataset was not bundled because it could not be retrieved in the build environment; consequently there are no dataset-derived benchmark scores. The TMS adapter endpoint assumptions require sandbox verification. See [docs/IMPLEMENTATION_NOTES.md](docs/IMPLEMENTATION_NOTES.md).
