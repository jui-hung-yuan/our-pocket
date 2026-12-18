# Architecture

How the modules in `src/our_pocket/` fit together, and where new code goes.
The diagrams are Mermaid: GitHub renders them, and so does VS Code with the
*Markdown Preview Mermaid Support* extension.

## 1. Layers

```mermaid
flowchart TB
    subgraph interfaces["interfaces/  (how people and agents get in)"]
        CLI["cli.py"]
        API["api/<br/>FastAPI, for the React app"]
        TOOLS["agent tools / MCP server<br/><i>V3, not built yet</i>"]
    end

    subgraph services["services/  (the application API)"]
        ACC["AccountService"]
        BAT["batches/<br/>BatchService: freshness, history<br/>ImportService, ReviewService"]
        LED["LedgerService<br/>read-only, month ends and positions at cost"]
        REC["ReconciliationService<br/>ledger vs app snapshot"]
        CATL["categories/<br/>the category list"]
        CAT["categorisation/<br/>confirmations, rules, suggestions<br/>pure baseline beside them"]
    end

    subgraph etl["etl/  (getting data in)"]
        PIPE["ImportPipeline"]
        EX["extract/<br/>Extractor → CsvExtractor"]
        REG["registry<br/>SchemaRegistry"]
        TR["parse/<br/>Parser → TradeRepublicV1, N26V1"]
        LD["load/<br/>BatchStore"]
        PIPE --> EX
        PIPE --> REG
        PIPE --> TR
        PIPE --> LD
        REG --> TR
    end

    subgraph db["db/  (storage)"]
        SCHEMA["schema.py: tables"]
        PG[("Postgres")]
    end

    CLI --> ACC
    CLI --> LED
    CLI --> REC
    CLI --> CATL
    CLI --> CAT
    CAT --> CATL
    API --> BAT
    API --> CATL
    API --> CAT
    BAT --> PIPE
    BAT --> LD
    BAT --> CAT
    API --> LED
    API --> ACC
    REC --> LED
    CLI --> PIPE
    CLI --> LD
    TOOLS -.-> LED
    ACC --> SCHEMA
    BAT --> SCHEMA
    LED --> SCHEMA
    CAT --> SCHEMA
    CATL --> SCHEMA
    LD --> SCHEMA
    SCHEMA --- PG
```

Dependencies point **down only**. [`.importlinter`](../.importlinter) enforces it ([D-046](decisions.md#d-046-layer-rules-as-import-linter-contracts)):

| Package | May import | Must not import |
|---|---|---|
| `interfaces/` | everything below | — |
| `interfaces/api/` | `services`, `db` (the engine) | `etl`, `db.schema`, and `sqlalchemy` outside `dependencies.py`: it reads data through services only ([D-045](decisions.md#d-045-a-thin-fastapi-over-services-for-the-react-app)) |
| `services/` | `etl` (models, registry, load), `db` | `interfaces` |
| `services/categorisation/` `models`, `entry_words`, `counterparty_memory`, `rule_proposals`, `baseline`, `blind_sample` | each other | `db`, `sqlalchemy`, `interfaces` (they're **pure**, so the benchmark can rebuild them for any month, D-049) |
| `etl/` | `db` (only from `load/`) | `services`, `interfaces` |
| `etl/extract/`, `etl/parse/` | `etl.models` | `db`, `sqlalchemy`, `services`, `interfaces` (they're **pure**) |
| `db/` | `config` | anything above it |

Why this split:

- **`etl/` gets data in. `services/` is the API for using it.** The CLI uses both. Agent tools
  will only use `services/` (`LedgerService`), so they can read the reviewed ledger but never
  reach staging tables or start an import.
- **Extract and parse are pure functions of their input**: no database, no network. They're
  fast to test and can re-run over stored raw rows after a parser fix.
- **`config.py` stays at the top level** because every layer may read settings. **`synthetic/`
  sits beside the layers**, not inside them: it produces test input and nothing in the app
  depends on it.

## 2. ETL, step by step

```mermaid
flowchart LR
    A["<b>Acquire</b><br/>download the CSV<br/>from the app<br/><i>manual, outside code</i>"]
    E["<b>Extract</b><br/>bytes → RawFile<br/>decode, delimiter,<br/>header fingerprint,<br/>rows as strings"]
    I["<b>Identify</b><br/>fingerprint →<br/>Parser<br/>(or reject)"]
    T["<b>Parse</b><br/>RawRow → ParsedRow<br/>types, signs,<br/>arithmetic, flags"]
    S["<b>Load: stage</b><br/>raw_row, staged_row,<br/>import_flag"]
    R{"<b>Review</b><br/>human"}
    C["<b>Load: commit</b><br/>ledger_entry"]
    X["rejected"]
    A --> E --> I --> T --> S --> R
    R -- "no errors,<br/>warnings accepted" --> C
    R -- reject --> X
```

**Is extraction already done because the CSV is downloaded by hand?** Not quite. The manual
download is **acquisition**: getting the document onto disk. That's done by hand because the
project uses no bank APIs or scraping. **Extraction** is the first step in
code: turning the file's bytes into rows *without interpreting any value*. That covers which
encoding, which delimiter, what the header is, and each cell as the exact string in the file.
Even for a CSV that step can fail (wrong encoding, ragged lines), and its output is what gets
stored losslessly as L1.

**Load happens in two phases** on purpose: staging writes everything plus the flags; committing
moves reviewed rows to the ledger. Between them is the human review step (decision D-006).

## 3. Classes

```mermaid
classDiagram
    direction LR

    class Extractor {
        <<abstract>>
        +extract(content, name) RawFile
        +extract_path(path) RawFile
    }
    class CsvExtractor {
        +encodings
        +delimiters
    }
    class PdfExtractor {
        <<future>>
    }
    Extractor <|-- CsvExtractor
    Extractor <|-- PdfExtractor

    class Parser {
        <<abstract>>
        +institution
        +schema_name
        +schema_version
        +parser_version
        +columns
        +account_column
        +fingerprint
        +parse(rows) list~ParsedRow~
        +parse_row(raw) ParsedRow
        #decimal(row, data, key) Decimal
        #timestamp(row, data, key) datetime
        #iso_date(row, data, key) date
        #require(row, data, keys, why)
    }
    class TradeRepublicV1
    class N26V1
    Parser <|-- TradeRepublicV1
    Parser <|-- N26V1

    class SchemaRegistry {
        +register(parser)
        +match(signature) Parser
        +explain_mismatch(signature) str
    }
    SchemaRegistry o-- Parser

    class BatchStore {
        +ensure_not_imported(account, raw_file)
        +reject_at_intake(account, raw_file, flag) int
        +stage(account, raw_file, parser, parsed) int
        +commit(batch_id, accept_warnings) CommitResult
        +reject(batch_id, reason)
        +report(batch_id) BatchReport
    }

    class ImportPipeline {
        +run(content, file_name, account) int
        +run_path(path, account) int
    }
    ImportPipeline --> Extractor
    ImportPipeline --> SchemaRegistry
    ImportPipeline --> BatchStore

    class AccountService {
        +add(name, institution, owner) Account
        +get(name) Account
    }
    class LedgerService {
        +positions(account) dict
        +totals_by_type(account) dict
    }
```

Data passed between the steps (`etl/models.py`):

| Type | Produced by | Holds |
|---|---|---|
| `RawFile` | Extractor | file name, `FileSignature` (sha256, encoding, delimiter, columns, header fingerprint), `RawRow`s |
| `RawRow` | Extractor | line number + `{column: string}` |
| `ParsedRow` | Parser | typed fields (dates, Decimals, normalised `entry_type`) + `Flag`s |
| `Flag` | Parser, pipeline, BatchStore | code, severity (error / warning / info), message, field |
| `Account` | AccountService | the load target: id, name, institution, household |

### Why extractors are per *format* and parsers per *institution*

Trade Republic and N26 both export CSV. A `TradeRepublicExtractor` and an `N26Extractor` would be
the same code twice: decode, find the delimiter, split rows. What differs between institutions is
what the columns **mean**: N26's `Amount (EUR)` vs Trade Republic's `amount` + `fee` + `tax`, their
sign conventions, their type vocabularies. That's parsing. So:

- **Extractor subclasses** = file formats: `CsvExtractor` now, `PdfExtractor` if PDFs come back
  (V2). A PDF extractor would be where an LLM or docling step lives.
- **Parser subclasses** = one institution at one schema version: `TradeRepublicV1`,
  `N26V1`. When Trade Republic changes its export, `TradeRepublicV2` is added and V1 stays, because
  old batches were read with it.
- The **registry** connects them: the extractor computes the header fingerprint, and the registry
  finds the parser that declared exactly those columns.

## 4. One import, in sequence

`our-pocket import tr.csv --account "TR Depot"`

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant CLI as interfaces/cli
    participant AS as AccountService
    participant P as ImportPipeline
    participant X as CsvExtractor
    participant R as SchemaRegistry
    participant T as TradeRepublicV1
    participant B as BatchStore
    participant DB as Postgres

    U->>CLI: import tr.csv --account "TR Depot"
    CLI->>AS: get("TR Depot")
    AS->>DB: SELECT account
    AS-->>CLI: Account
    CLI->>P: run_path(tr.csv, account)
    P->>X: extract(bytes)
    X-->>P: RawFile (signature + raw rows)
    P->>B: ensure_not_imported (same sha256?)
    P->>R: match(signature)
    alt unknown header, or wrong institution
        R-->>P: None
        P->>B: reject_at_intake(flag)
        B->>DB: INSERT import_batch (rejected) + flag
    else known schema
        R-->>P: TradeRepublicV1
        P->>T: parse(raw rows)
        T-->>P: ParsedRows + flags
        P->>B: stage(...)
        B->>DB: INSERT import_batch, raw_row, staged_row, import_flag
    end
    P-->>CLI: batch_id
    CLI->>B: report(batch_id)
    CLI-->>U: flags summary + next step

    U->>CLI: batch commit 1 --accept-warnings
    CLI->>B: commit(1, accept_warnings=True)
    B->>DB: INSERT ledger_entry SELECT … FROM staged_row ON CONFLICT DO NOTHING
```

**N26:** imported with `--account` like Trade Republic. `N26V1.account_column` is
`"account name"`, so after parsing, the pipeline checks each row's space against the
account's `export_account_name`: another account's space is an `other_account` error, an unknown
one an `unknown_space` warning (D-022).

## 5. Where data lives

Each layer has its own Postgres schema (D-017).

| Layer | Table(s) | Written by | Read by |
|---|---|---|---|
| L0 file | `staging.import_batch` (sha256, signature) | `BatchStore` | audit |
| L1 raw | `raw.raw_row`: append-only, enforced by a trigger | `BatchStore.stage` | re-parsing, audit |
| L2 staged | `staging.staged_row`, `staging.import_flag` | `BatchStore.stage` | review (`ReviewService`, `batch show`), `commit` |
| L3 ledger | `core.ledger_entry` (accounts also in `core`; `export_account_name` names N26 spaces) | `BatchStore.commit` | `LedgerService`, and the categorisation services |
| Categories | `core.category`, `core.subcategory`, `core.type_subcategory`, `core.confirmation`, `core.category_rule`, `core.mixed_counterparty`; suggestions are never stored (D-051) | `CategoryService`, `ConfirmationService`, `RuleService`, `MixedCounterpartyService` | `SuggestionService`, the benchmark |

## 6. Adding things

**A new institution (e.g. comdirect):**
1. `Institution.COMDIRECT` in `etl/models.py`, and its name in `frontend/src/format.ts` (the
   frontend build fails until it has one).
2. `etl/parse/comdirect.py`: `class ComdirectV1(Parser)` with its `institution`,
   `columns` and `parse_row`. Reuse the base helpers (`decimal`, `iso_date`, `require`). Set
   `account_column` if rows name their account, so imports check it.
3. Register it in `etl/registry.py:default_registry()`.
4. `synthetic/comdirect.py`: a seeded generator, with its files in `synthetic.FIXTURES`.
5. Tests: `tests/etl/parse/test_comdirect.py` for its own rules. Add it to each suite in
   `tests/eval/`: ground truth, a planted defect per flag it can raise (a test fails otherwise),
   and its export in the drift cases.

New entry types need a migration that replaces the `ck_ledger_entry_entry_type` CHECK.

**A changed Trade Republic export:** add `TradeRepublicV2` next to V1 (subclass V1 if most logic
carries over) and register both.

**A new file format (PDF):** `etl/extract/pdf_extractor.py: class PdfExtractor(Extractor)`, and the
pipeline picks the extractor by file type. This is where LLM extraction and its evals would go.

**Agent tools (V3):** `interfaces/agent_tools.py` (or an MCP server) exposes `LedgerService`
methods as tools. Tools are read-only and go through services, never through `etl/` or raw SQL.
Every member sees every account ([D-037](decisions.md#d-037-the-household-sees-every-account-no-row-level-security-for-now)).

## 7. Module map

| Module | Responsibility |
|---|---|
| `config.py` | Settings from the environment (`DATABASE_URL`) |
| `db/__init__.py` | `get_engine()` |
| `db/schema.py` | All tables (SQLAlchemy Core); Alembic migrations are written from this |
| `etl/models.py` | `Account`, `Flag`, `RawRow`, `ParsedRow`, `ENTRY_FIELDS` |
| `etl/extract/base.py` | `Extractor` ABC, `RawFile`, `FileSignature`, `ExtractionError` |
| `etl/extract/csv_extractor.py` | `CsvExtractor`, `header_fingerprint()` |
| `etl/parse/base.py` | `Parser` ABC: schema identity, duplicate-ID check, value parsers |
| `etl/parse/trade_republic.py` | `TradeRepublicV1`: column list, type map, sign/arithmetic/FX checks |
| `etl/parse/n26.py` | `N26V1`: column list, type map, content-hash ids, sign/FX checks |
| `etl/parse/validators.py` | ISIN and IBAN check digits |
| `etl/registry.py` | `SchemaRegistry`, `default_registry()` |
| `etl/load/batch_store.py` | `BatchStore`: stage / commit / reject / report |
| `etl/pipeline.py` | `ImportPipeline`: extract → identify → parse → check the account → stage |
| `services/accounts.py` | `AccountService`: create and look up accounts |
| `services/batches/` | `batches.py` `BatchService`: freshness per account and batch history, read-only. `imports.py` `ImportService`: an export imported from the app (U10). `review.py` `ReviewService`: a staged batch's new rows with suggestions, committed with the picks confirmed in the same transaction, or rejected (U11, D-053) |
| `services/ledger.py` | `LedgerService`: read-only queries over the ledger, incl. `history()` and `month_ends()` for the Net worth screen (cash and positions at cost per asset class), `positions_at_cost()`, `net_worth_by_account()` |
| `services/cost_basis.py` | `CostBasis`: average cost of the shares still held (D-031) |
| `services/reconciliation.py` | `ReconciliationService`: the ledger against a typed app snapshot (D-026) |
| `services/categories/` | `CategoryService`: the category list (D-041), seeded from `starter_list.py`; the tree with ids and counts, a typed subcategory name turned into its id (D-052), and members' edits (D-058) |
| `services/categorisation/` | Confirmations, rules and suggestions (D-049–D-051). Its `models.py` holds the records passed between its modules, as `etl/models.py` does for the ETL steps; how they're stored is in `db/schema.py`. Pure: `entry_words.py` `words()`, `counterparty_memory.py`, `rule_proposals.py` `propose_rules()`, `baseline.py` `suggest()`, `blind_sample.py` `is_shown_blind()`. Over the database: `confirmations.py`, `rules.py`, `suggestions.py`, `backlog.py` (Review's backlog, D-054), `mixed_counterparties.py` (D-056) |
| `interfaces/cli.py` | `our-pocket` command line |
| `interfaces/api/` | FastAPI for the React app (D-045): `app.py` `create_app()`, `dependencies.py` services on one connection per request (the only module importing SQLAlchemy), `responses.py` what it sends, `routes/` one router per resource |
| `frontend/` | React app (`make app`, D-042): one folder per screen in `src/pages/`, API types generated into `src/api/schema.ts` |
| `synthetic/trade_republic.py` | Seeded generator for Trade Republic test exports |
| `synthetic/n26.py` | Seeded generator for N26 exports: three spaces, space transfers between them, and one-legged ones from another member's space |
