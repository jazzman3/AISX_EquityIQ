# AISX EquityIQ | v1.0.0
Private equity AI transformation and value creation reference application. Built for local evaluation and controlled deployment preparation, not certified for commercial production. No affiliation with Saragossa or its client.

## Start locally (Python 3.12 recommended)
```bash
python -m venv .venv
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
export EQUITYIQ_ADMIN_TOKEN=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')
# PowerShell: $env:EQUITYIQ_ADMIN_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
python -m pytest -q
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000 for dashboard and http://127.0.0.1:8000/docs for API. In another terminal with the same token, run `python scripts/demo.py` once on disposable demo data. The script creates two synthetic companies, users, assessments, opportunities, documents, approvals, executed work items, evaluation and value records. Never run against a real instance. Swagger Authorize is not configured; use the `authorization` header field on each operation (Bearer TOKEN). Bootstrap token is stored hashed on initial DB use; changing the environment variable does not rotate the existing credential. Rotation requires an offline controlled database procedure. Do not publish tokens or databases.

## Docker
Set EQUITYIQ_ADMIN_TOKEN in your shell or private .env; run `docker compose up --build -d`, then `docker compose logs -f` and `docker compose ps`. Service binds localhost only. `docker compose down` retains the data volume; do not use `-v` unless intentionally deleting data. Container build not verified in this environment.

## Workflow
Create company -> create analyst and approver tokens -> assess readiness -> record architecture -> register opportunity -> ingest approved documents -> search evidence -> propose action -> independent approval -> execute internal work item -> record evaluation -> report savings -> independent verification -> handoff -> orchestrate briefing -> dashboard. All money is integer USD cents. Approval does not execute; execution is a separate transaction. No external payment, CRM or infrastructure actions are implemented. The API stores document text, not binary files; lexical retrieval is not a generative RAG system. All actors in a company can read company records; there is no document-level ACL. Administrators see all companies; scope is not equivalent to separate legal-tenant isolation. Evaluation results and readiness scores are user-entered, not independently measured. Financial verification is reviewer attestation, not audited EBITDA. Do not sum overlapping opportunity benefits without reconciliation.

## Optional MCP (not runtime-tested)
Install `pip install -r requirements-mcp.txt`; configure trusted local MCP host to run `python -m app.mcp_gateway` via stdio. Set EQUITYIQ_API_TOKEN to company-scoped analyst or viewer token and EQUITYIQ_API_URL to trusted instance. Tools: portfolio_dashboard, search_evidence, propose_work_item. No approval or execution tools. No outbound enterprise connectors. MCP SDK integration needs protocol tests before use.

## Operations and security
`/health` process probe; `/ready` verifies admin configured and database access; `/api/audit/verify` admin checks chained audit events. Backup: `python scripts/backup.py backups/equityiq.db` (destination must not exist). Restore only offline after verifying integrity, audit head and access; retain old DB and WAL files securely. SQLite is single-node; no HA or multi-region support. Hash-chain does not protect against privileged rewriting or tail truncation without external anchoring. No identity federation, MFA, token expiry, centralized rate limits, document redaction, immutable remote audit, external telemetry, or cloud deployment validation. Production gate: add SSO/OIDC, TLS, secrets manager, data retention, external audit, request/response size limits, network restrictions, backups and restore drills, dependency scanning, security review, concurrency/load testing, managed database migration, monitoring and on-call runbooks. Use synthetic data until approved. See docs/architecture.md and deployment manual PDF.

## Test evidence
`python -m pytest -q` — 20 local tests passing at packaging. No live model, MCP host, cloud service, browser automation, or container tests claimed. CI definition runs tests and Docker build when pushed to GitHub.
