# The Green Computer: technical architecture (10 points)

A code-level companion to `docs/architecture.md` (which covers the user workflow and status of each
part). Every module named here exists in `backend/app/`; descriptions follow each module's own
docstring.

```mermaid
flowchart LR
    UI[React + Vite UI<br/>pages/, twin/, workflow/] -->|/api/v1| API[FastAPI routers<br/>api/v1/*]
    SDK[sdk.py library API] --> ENG
    API --> AUTH[auth/deps.py<br/>who, which workspace, allowed?]
    AUTH --> SVC[services/*<br/>orchestration]
    SVC --> ENG[engine/ + twin/<br/>pure physics, search, advice]
    SVC --> DB[(db/ SQLAlchemy<br/>SQLite dev, Postgres prod)]
    SVC --> PROV[providers/<br/>storage, email, execution]
    PROV --> WORKER[execution/worker.py<br/>isolated subprocess]
    PROV --> AGENT[remote/ + agent/gc_agent.py<br/>signed device jobs]
    WORKER -->|measured trace| SVC
    AGENT -->|measured trace| SVC
```

## 1. Purpose and boundaries

Predict latency, memory, power, energy, heat, throttling, cost and carbon for an AI model on a
hardware system; recommend changes; compare plans; verify against real runs; export. It runs offline
with no API keys. It calls no LLM and no search provider. Unsupported inputs (schematic, PCB, RTL,
netlist, assembly, firmware) get an honest "planned" answer naming the format needed.

## 2. The engine: pure computation (`engine/`)

No I/O, no network, no LLM; same inputs always give the same outputs. Grouped by job:

| Job | Modules |
|---|---|
| Core physics | `roofline.py` (per-layer latency and memory with imperfect overlap), `power.py` (power and energy), `thermal.py` (lumped RC model), `thermal_nodes.py` (multi-node heat attribution), `solver.py` (coupled performance, power and thermal), `runtime_effects.py` (memory hierarchy effects), `assumptions.py` (default constants) |
| Evaluate and certify | `evaluator.py` (one model, hardware, config and workload point), `constraints.py` (five-state certification using pessimistic bounds), `verdict.py`, `verification.py` (is the project ready to analyse?) |
| Search | `optimise.py` (sweep, rank, Pareto frontier, software/hardware co-design), `alternatives.py`, `repair.py` (cheapest edits that turn a failing setup into a certified one), `whatif.py` |
| Advice | `advisor.py`, `recommendations.py` (structured records), `plan.py` and `changes.py` (apply and cost any selection of changes), `cooling_catalogue.py` |
| Models and layers | `workload/onnx_parser.py`, `workload/onnx_report.py`, `layers.py`, `coverage.py` (how much of a model could be costed), `llm.py` (tokens/s, time to first token for language models) |
| Calibration and trust | `calibration.py` (measurement-anchored, with a leave-one-out acceptance gate), `accuracy.py` (stated priors, never measurements), `measurement_quality.py` |
| Hardware intake | `hwbuild.py`, `hw_validate.py`, `datasheet_scan.py` and `datasheet_profile.py` (offline scan proposes values, a person confirms), `design_parsers.py`, `vendor_reports.py`, `elf_report.py`, `intake_formats.py`, `system_graph.py` |
| Output | `report.py` (rendered only from stored results), `pdf_writer.py` (dependency-free), `recipe.py`, `recipe_ecosystems.py` |

## 3. Digital twin v1 (`twin/`)

`trace.py` builds a predicted, operator-level execution trace of one batch on one device: operator
timeline, tensor lifetimes, memory timeline and component breakdown. `measured.py` builds the same
shape from what ONNX Runtime's profiler recorded on a real run, so predicted and measured traces can
be shown side by side. Traces are stored (`ExecutionTraceRow`, migration 0003).

## 4. Provenance and uncertainty

Every metric carries a value, a `low..high` band, a unit and a `provenance`: measured, calibrated,
analytical (predicted) or assumed. Analytical traces are "predicted"; only an execution backend or an
imported log produces "measured". The system never falls back silently from measured to predicted; it
shows both, labelled. Accuracy retention is an estimate unless measured on the user's data.

## 5. Providers (`providers/`)

Interfaces so no vendor is required: `storage.py` (blob store; local disk, or the database with
`GC_BLOB_BACKEND=database`), `s3.py` (S3-compatible: R2, S3, MinIO, B2), `email.py` (outgoing mail;
Brevo's HTTPS API in production), `execution.py` (where a model can actually run, as opposed to
predicted), `artifacts.py` (what is handed over and how far to trust each file), `errors.py` (error
reporting; the default writes to the log).

## 6. Execution and remote agents (`execution/`, `remote/`, `agent/`, `bench/`)

`execution/worker.py` is an isolated worker for anything that loads or runs a user's ONNX model;
`runner.py` starts it as a subprocess and collects its JSON answer (benchmark, quantise, compare).
For real devices, `remote/protocol.py` defines the `green-computer.agent/1` protocol (pure functions,
signing) and `remote/service.py` handles registration and pairing, signed run requests, claiming,
results and import. `agent/gc_agent.py` is the program that runs on the device. `bench/` holds GPU
benchmark scripts.

## 7. API and services (`api/v1/`, `services/`)

`mcp_server.py` serves the same engine to AI assistants at `/mcp`, read only and from built-in data only
(see `docs/mcp.md`).

Routers under `/api/v1`, additive only: `auth`, `workspace`, `routes` (projects, pipeline,
recommendations), `intake`, `files`, `hardware`, `estimate`, `physics`, `twin`, `system_graph`,
`plans`, `executions`, `measurements`, `remote`, `export`, `workflow`, `guide`, `try_example`,
`support`, `ops`. Routers stay thin; `services/` orchestrates the engine and the database (for
example `evaluation_service`, `advisor_service`, `plan_service`, `execution_service`,
`export_service`, `handoff_service`, `twin_service`, `payments`). `sdk.py` exposes the engine as a
library with no server and no database. `docs/api.md` is generated by `scripts/api_docs.py`.

## 8. Persistence (`db/`, `migrations/`)

SQLAlchemy models in `db/models.py` (projects and immutable versions, runs, measurements,
calibrations, execution traces, design plans, exports, system graphs, remote devices and jobs,
artifacts and blobs, audit log, usage events, rate limits, terms acceptances, feedback, payment
events), with `repository.py` and `session.py`. SQLite in development; Postgres (Neon) in production.
Alembic revisions `0001`–`0014` live in `migrations/versions/` and run at start-up
(`GC_AUTO_MIGRATE`); an applied revision is never edited. Earlier records are never deleted: they are
marked out of date.

## 9. Accounts, tenancy and safeguards (`auth/`, `security.py`, `observability.py`)

Accounts, sessions, workspaces, invitations and membership (`auth/service.py`), scrypt password
hashing, email verification and optional TOTP two-step sign-in (RFC 6238), secrets at rest in
`secret_box.py`. Every owned row has `workspace_id`; projects, models, devices and artifacts resolve
only through `auth/deps.py`, `routes.project_for`, `services/model_lookup.py` and
`data_loader.load_devices(workspace_id)`. Built-in library rows have `workspace_id = NULL` and are
read-only. `security.py` adds rate limits, body and id caps, origin checks, security headers and a
switch for heavy actions; `observability.py` adds request ids, structured logs and metrics.

## 10. Frontend, quality gates and delivery

`frontend/src/`: React + Vite. `pages/` holds the screens (landing, input, verify, results, impact,
constraints, explore, account, try-it); `twin/` holds the analysis views (memory, thermal and
energy, timeline, system map) with hand-built SVG charts in `twin/chart.tsx` and 3D views in
`twin/board3d` and `twin/map3d`. Gates: pytest, ruff and mypy; `npm run typecheck`, lint and build;
Playwright end-to-end tests with axe accessibility checks. Delivery: one Docker image served by
FastAPI (UI built into `app/static`), deployed on Google Cloud Run with Neon Postgres and Brevo
email (`deploy/cloudrun/`); configuration only through environment variables listed in `.env.example`.
