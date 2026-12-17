# Architecture and extension points
```mermaid
flowchart TD
 U[Portfolio admin / Company users] --> A[FastAPI + company scope + RBAC]
 M[Optional MCP stdio server] --> A
 A --> O[Deterministic orchestration]
 O --> D[Diligence and readiness]
 O --> R[Architecture and feasibility]
 O --> V[Financial tracking]
 A --> K[Scoped lexical evidence retrieval]
 A --> W[Propose / approve / execute]
 W --> I[Internal work item]
 A --> E[Evaluation and handoff]
 D --> S[(SQLite records)]
 R --> S
 V --> S
 K --> S
 I --> S
 E --> S
 A --> H[Hash-chained audit]
 S --> B[Portfolio dashboard]
```
Future architecture: shared AISX core (LangGraph checkpoints, retrieval, enterprise model gateways, MCP clients), TransformIQ strategy, FinanceIQ reconciled value, GovernIQ controls, DataIQ data. These are planned interfaces, not linked runtime services. Adopt explicit API contracts, company identity mapping, scoped service identities, schema versioning and idempotency keys. LLMs should emit typed proposals only; policy and approval must be enforced by API outside model context. Add provider adapters behind allowlists, timeouts and circuit breakers. External writes require durable outbox, idempotent downstream requests, reconciliation and compensation; never claim exactly-once external delivery. Model evaluation needs curated golden tasks, independent graders, attack tests, cost and latency metrics and regression gates. Use hybrid/vector retrieval and ACL filtering before retrieval, with source references and no-answer threshold. Validate data contracts before sharing financial estimates.
