# Imports screen: the first React screen, over a thin FastAPI

*2026-12-08 · stories U8, U9 · decisions D-039, D-042, new D-045*

## Why

Every V2 screen still to come is mocked for React (D-042), so building them in Streamlit first
means building them twice. Imports is the smallest real slice through the new stack: read-only,
one small rule (stale after 14 days, D-039), and it proves the path Postgres → service → API →
screen. React can't read Postgres, so it needs an API; D-032 deferred FastAPI until a second
client needed it, and the React app is that client.

## Goals

- **D-045:** a thin FastAPI over `services/`, in `interfaces/api/`, served locally next to the
  React app. Supersedes D-032's "FastAPI later".
- **Freshness per account (U8):** days since the last commit, data through, batches to review,
  red when stale.
- **Batch history (U9):** every batch, any status, newest first, filterable by status; a batch
  opens to its details.
- **The React shell:** Vite, TypeScript, Tailwind, shadcn/ui, the tokens and rules of
  [design.md](../../design.md); the tab bar with Imports live.
- `make app` starts both; `make check` checks both.

## Non-goals

- Upload in the app (U10): no Import button or sheet yet.
- Review in React: a staged batch's details say "Review in Streamlit" for now, no button.
- Net worth, Spending, Categories in React: their tabs are shown but disabled.
- `make build` and FastAPI serving `dist/`: later, for deploying in one container. This slice
  only keeps every route under `/api` so that change touches no route.
- Auth: localhost only, like the Streamlit app (D-032).

## Anti-goals

- SQL or business rules in `interfaces/api/` or in React. The 14-day rule exists once, in Python.
- The API importing `etl/` or `db/` directly: it reaches data only through `services/`, as agent
  tools will (architecture §6).
- Words on screen, in routes or in code that the glossary doesn't have.

## Approaches considered

How the React page knows the shape of the API's data:

| Approach | Trade-off | |
|---|---|---|
| **Types generated from FastAPI's OpenAPI** (`openapi-typescript`) | One dev dependency and a make target; a field renamed in Python fails the frontend type check | **chosen** |
| Hand-written TypeScript types | No tooling; a rename shows up as `undefined` on screen, which no cheap test catches | rejected |
| API reads `BatchStore` directly, no service | Less code; breaks interfaces → services only, and the agent will want the same data | rejected |

Running it: Vite's dev server proxies `/api` to uvicorn, `make app` starts both (hot reload
now). Chosen over FastAPI serving built files (a build step after every UI change).

## Glossary first

Added to [glossary.md](../../glossary.md) before code (CLAUDE.md), and "stale" moves from Planned
to Import:

| Term | Means | In code |
|---|---|---|
| freshness | Per account: days since its last committed batch, data through, batches to review | `AccountFreshness`, `BatchService.freshness` |
| data through | The latest booking date in a batch's rows; for an account, in its committed batches | `data_through` |
| batch history | Every batch of the household, whatever its status | `BatchService.history`, Imports page |

## Design

### Service: `services/batches.py`

`BatchService(conn)`, read-only, built on the tables `BatchStore` writes (services may read
`db` and `etl.load`).

- `freshness(today: date) -> list[AccountFreshness]`: one per account, stale first, then by
  days since commit, longest first; never-committed accounts count as stale and sort first.
  `AccountFreshness`: `account` (name), `institution`, `last_committed_on: date | None`
  (the batch's `decided_at` date), `days_since_commit: int | None`, `data_through: date | None`,
  `staged_count: int`, `is_stale: bool`. Stale: no committed batch, or
  `days_since_commit > STALE_AFTER_DAYS` (`= 14`). Staged and rejected batches never refresh it
  (D-039).
- `history(status: str | None = None) -> list[BatchSummary]`: newest first.
  `BatchSummary`: `batch_id`, `account`, `file_name`, `status`, `imported_on` (`created_at`
  date), `decided_on`, `data_through`, `row_count`, `duplicate_count`, `new_count`
  (`row_count − duplicate_count`), `decision_note`. An unknown `status` raises `ValueError`.
- Queries: one per method, grouped, no N+1. `data_through` = `max(staged_row.booking_date)`
  per batch; `duplicate_count` = staged rows with `duplicate_of` set.
- `today` is a parameter so tests fix the date; the API passes `date.today()`. Timestamps
  become dates in the server's local time zone, so a commit at 23:30 counts on that day.

"Last commit" is when the batch was committed (`decided_at`), not imported: a batch staged 20
days ago and committed today makes the account fresh.

### API: `interfaces/api/`

One thing per module:

| Module | Holds |
|---|---|
| `app.py` | `create_app()`: mounts the routers under `/api`; uvicorn entry `our_pocket.interfaces.api.app:create_app --factory` |
| `database.py` | `get_connection()`: FastAPI dependency, one connection per request from one engine per process |
| `responses.py` | Pydantic response models: `AccountFreshnessResponse`, `BatchSummaryResponse` |
| `routes/accounts.py` | `GET /api/accounts/freshness` |
| `routes/batches.py` | `GET /api/batches?status=` (422 on an unknown status, via a `Literal` of `BATCH_STATUSES`) |

Routes call a service and return its result; models are built `from_attributes` of the service
dataclasses, so the service stays free of Pydantic. Dates are ISO strings.

Boundaries: `tests/repo/test_architecture.py` gains `interfaces/api` must not import
`our_pocket.etl`, `our_pocket.db.schema` or `sqlalchemy` except via `database.py`
(`Connection` type and the engine).

Dependencies: `fastapi`, `uvicorn` in a new `api` group (default), like `ui` for Streamlit.

### Frontend: `frontend/`

- Vite + React + TypeScript (strict), Tailwind, shadcn/ui; npm (Node 22, as installed).
- Tokens from design.md as CSS variables in `src/index.css`, shadcn names; Onest.
- `src/api/schema.ts`: generated from the OpenAPI schema, committed. `make api-types`
  regenerates it by dumping `create_app().openapi()` to JSON (no server needed) and running
  `openapi-typescript`. `src/api/client.ts`: typed `fetch` helpers; TanStack Query in pages.
- `src/pages/imports/`: `ImportsPage.tsx`, `FreshnessList.tsx`, `BatchList.tsx`,
  `BatchSheet.tsx`, as in the approved mockup (hero: number of stale accounts; Accounts · today;
  Batches with status pills; a batch opens a sheet).
- `src/format.ts`: `formatDaysSince` ("Today", "12 days", "Never"), `formatDay` ("8 Dec"),
  `formatCount` (US). Vitest covers these and nothing else for now.
- Shell: tab bar with the five tabs of the mockup; only Imports enabled, with the stale count as
  its badge.

### Running and checks

- `make app`: uvicorn on :8000 and Vite on :5173 (proxy `/api` → :8000), both stopped by one
  Ctrl-C. `make streamlit`: the old app on :8501 until Net worth and Review are ported.
- `make check` adds `frontend`: `npm ci` skipped locally if `node_modules` is current;
  `tsc --noEmit`, `eslint`, `vitest run`, and `api-types` regenerated with
  `git diff --exit-code frontend/src/api/schema.ts`.
- CI: `actions/setup-node` with npm cache before `make check`.
- `frontend/node_modules`, `frontend/dist` git-ignored. The real-data guard already scans every
  committed file.

### Tests (by the risk they guard)

- `tests/services/test_batches.py` (db): stale exactly at 14 vs 15 days; staged and rejected
  batches don't refresh; never-committed is stale; data through ignores uncommitted batches;
  committed late counts from `decided_at`; history filter and order; new = rows − duplicates.
- `tests/interfaces/api/test_routes.py` (db, `TestClient`): each route's JSON shape; 422 on a bad
  status. Catches a route that drifts from its response model.
- `tests/repo/test_architecture.py`: the API's import rule.
- Vitest: the formatting rules above.

### Docs in the same change

D-045 in decisions.md; glossary lines; architecture.md (layer diagram, module map, the API
rule); checks.md (`frontend` step); README run command; PROJECT_PLAN V2 row ticks freshness and
batch history.

## Left to the builder

Component internals, query shapes, shadcn components picked, ESLint config (the Vite default),
how `make app` runs two processes (e.g. a shell trap).
