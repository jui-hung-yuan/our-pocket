# Decision log

Short entries: what I chose, over what, and why. Newest at the bottom. A decision is changed
by adding an entry that supersedes it, not by editing the old one.

---

### D-001: PostgreSQL, not BigQuery
*2026-11-19*

The data is small and transactional (thousands of rows a year), and row-level security is how the personal vs household views will be enforced in V3,
inside the database rather than in prompts. BigQuery is a GCP-only warehouse built for scale this
project doesn't have.

*Row-level security deferred by D-037: every member sees every account for now.*

### D-002: V1 is CSV only
*2026-11-19*

**Chose:** institutions' own CSV exports (Trade Republic transaction CSV, N26 CSV). **Over:** Trade
Republic and Scalable PDFs with LLM extraction, the original plan.

**Why:** Trade Republic now exports a transaction CSV, so the main broker no longer needs PDF
extraction to get a correct ledger. Building the ledger on deterministic parsers first gives a
trustworthy base, and later gives ground truth for any LLM extractor.

**Cost:** V1 loses the "LLM extractor vs Portfolio Performance's parsers" benchmark, which was the
strongest eval story. The V1 eval story becomes "zero unflagged errors and schema
drift caught at intake" (PROJECT_PLAN §6). LLM work moves to V2 (categorisation, and PDFs if they're
still needed), where it can be measured against the CSV-derived ledger.

### D-003: Deterministic parsers for structured exports
*2026-11-19*

A CSV with a known header is a solved problem; an LLM would add cost, latency and a hallucination
risk for nothing. The README will say so: knowing when *not* to use GenAI is the point.

### D-004: SQLAlchemy Core + Alembic, not the ORM
*2026-11-19*

The pipeline moves sets of rows between layers (`INSERT … SELECT … ON CONFLICT`), which Core
expresses directly. No identity map or lazy-loading to reason about. Alembic gives versioned
migrations; `make migrations` fails if `db/schema.py` and the migrations disagree.

### D-005: Identify file formats by header fingerprint; refuse unknown ones
*2026-11-19*

**Chose:** sha256 of the normalised column names (in order) plus the delimiter, looked up in an
explicit registry of versioned schemas. Unknown → batch rejected at intake with a diff against the
closest known schema.

**Over:** "best effort" parsing by column name, which silently keeps working when a column is renamed
and then writes NULLs into the ledger.

Column order is part of the fingerprint on purpose: a reorder is cheap to register (reuse the parser,
bump the version) and it is a signal that the export changed. Case, whitespace and BOM are ignored.

### D-006: Stage → review → commit, with no partial commits
*2026-11-19*

Every file becomes an `import_batch`. Parsing writes only to staging tables. Any `error` flag blocks
the whole batch; warnings need an explicit `--accept-warnings`, which is recorded on the batch.

Partial commits were rejected: committing 299 of 300 rows leaves a hole in the ledger that nothing
points to. A blocked batch is visible and gets fixed.

### D-007: Trade Republic CSV conventions (v1)
*2026-11-19*

Profiled on a real export (only column shapes were looked at):

- 23 columns, comma-delimited, every value quoted, UTF-8 without BOM, rows in ascending time order.
- `amount` is gross. `fee` and `tax` are separate signed columns. BUY: `shares` > 0 and
  `amount = −shares × price`. SELL: `shares` < 0 and `amount = |shares| × price`. Held on every
  trade to within 0.02.
- Foreign dividends: `amount = original_amount × fx_rate` (every row).
- `datetime` is UTC with either 3 or 6 fractional digits. `date` is the local booking date and
  can differ from the UTC date (late trades).
- 12 `type` values, mapped to 9 normalised `entry_type`s; the raw type is kept in `source_type`.

`cash_effect = amount + fee + tax` for most types. For `EARNINGS`, `PRE_DETERMINED_TAX_BASE`
(Vorabpauschale bases), `TAX_OPTIMIZATION` and `STOCKPERK`, `amount` doesn't obviously relate to
`tax`, so `cash_effect` is left NULL with a `cash_semantics_unverified` warning, instead of guessed.
Open question Q1: settle by reconciling against the app's cash balance. *Superseded for the three
tax types by D-016, and for `STOCKPERK` by D-035.*

### D-008: Deduplicate by file hash and by (account, external id)
*2026-11-19*

The same bytes can't be staged twice while an earlier batch is still active. Overlapping exports are
expected (monthly vs yearly downloads), so rows whose `transaction_id` is already in the ledger are
flagged `already_in_ledger` and skipped. A unique constraint plus `ON CONFLICT DO NOTHING` also
covers rows committed by another batch between staging and commit.

### D-009: Synthetic data from a seeded generator with invented identifiers
*2026-11-19*

Instruments, people, ISINs and IBANs are invented, but their check digits are valid, so the
validators are exercised for real. The committed fixture must equal `generate(seed=42)` byte for
byte (tested), so nobody hand-edits it. Ground truth (holdings) comes from the generator's own
bookkeeping, never from parsing its output. Real exports stay in git-ignored `data/raw/`, and CI
fails if anything outside `data/synthetic/` under `data/` is tracked.

### D-010: TEXT + CHECK constraints instead of Postgres ENUMs
*2026-11-19*

Adding a value to a native enum needs special migration handling; changing a CHECK is one line.
New entry types are expected as more institutions are added.

### D-011: `household_id` and `owner_person_id` from day one
*2026-11-19*

V1 has one user, but adding ownership columns to a populated ledger later means a data migration.
`owner_person_id = NULL` means a joint account. Row-level security policies come in V3.

*Superseded by D-037: every member sees every account; no row-level security for now.*

### D-012: Raw rows stored losslessly as JSONB strings
*2026-11-19*

L1 keeps every value exactly as read, keyed by column name, with its line number. A parser bug
is fixed by re-parsing from L1. Every ledger entry links back via
`staged_row → raw_row → import_batch` (tested).

### D-013: Boring tooling
*2026-11-19*

uv, ruff, pytest, argparse, a Makefile, Docker Compose. No orchestration framework. DB tests run against a real Postgres; CI sets `REQUIRE_DB=1` so they can't silently skip.

### D-014: ETL packages and layers; extractors per format, transformers per institution
*2026-11-19*

**Chose:** `etl/` (extract → transform → load, wired by `ImportPipeline`), `services/` (the API),
`interfaces/` (CLI; agent tools later), `db/`. Abstract base classes `Extractor` and
`Transformer`, with one subclass per file format and one per (institution, schema version)
respectively. Diagrams in [architecture.md](architecture.md).

**Over:** flat modules at the package root (`accounts.py`, `batches.py`, `ledger.py`), and one
extractor class per institution.

**Why:** the root layout hid which code touches the database and which is pure. Splitting by ETL
stage makes the data flow visible and lets agent tools (V3) depend on `services/` only, never on the
import machinery. Extractors are per format because Trade Republic and N26 are both CSV: what
differs is the meaning of columns, which is transformation. The layer rules are enforced by
`.importlinter` (D-046).

*Names superseded by D-040: `Transformer` is `Parser`, `etl/transform/` is `etl/parse/`.*

### D-015: One `make check`; real-data guard by content, not just by path
*2026-11-20*

CI runs only `make check`, so local and CI checks can't drift apart. The migration check uses
`alembic check` plus a downgrade/upgrade round trip on the test database, replacing the earlier
pytest comparison. mypy runs strict on `src/` and `migrations/`.

The guard runs both as a pre-commit hook and in `make check` over every committable file, so
`--no-verify` can't get real data past CI. It blocks by extension, by location, and by content
(PDF magic bytes; headers matching a registered institution format), and accepts files under
`data/synthetic/` only if they're byte-identical to a registered generator's output. Relying on
`.gitignore` alone was rejected: a single `git add -f`, or a CSV saved outside `data/`, would leak a
household's transactions into a public repo.

### D-016: Tax-only rows move cash through `tax` (parser v2)
*2026-11-21*

Profiling the real export answered Q1 for three of the four types. On every `TAX_OPTIMIZATION`,
`EARNINGS` and `PRE_DETERMINED_TAX_BASE` row, `amount` is 0 and the money is in `tax`:

- `TAX_OPTIMIZATION`: `tax` > 0 on every row. These are refunds of tax withheld earlier, when
  later realised losses (or the allowance) offset gains. They carry no ISIN, so they can't be
  linked to a single sell: the loss pot is account-wide.
- `EARNINGS`, `PRE_DETERMINED_TAX_BASE`: `tax` < 0, booked in January. This is the Vorabpauschale
  tax being debited.

**Chose:** for these types `cash_effect = amount + fee + tax` like every other type (so it equals
`tax`), with a `tax_row_has_amount` warning and NULL `cash_effect` if `amount` is ever non-zero.
`ledger` reports tax per entry type and the net, so refunds aren't lost in the totals. Parser
version 2; schema version unchanged (the file format didn't change, only its reading).

**Over:** keeping them NULL until a cash-balance reconciliation. That dropped every tax refund
from the ledger, so net tax came out wrong.

**Still open:** `STOCKPERK` (amount > 0, no shares, no tax) stays `cash_semantics_unverified`
(settled by D-035). The
synthetic generator previously put the money in `amount` for these types; it now matches the real
shape, which is the circularity caveat in the eval plan in action.

### D-017: One Postgres schema per layer; `raw` is append-only in the database
*2026-11-22*

**Chose:** `raw` (`raw_row`), `staging` (`import_batch`, `staged_row`, `import_flag`) and `core`
(`household`, `person`, `account`, `ledger_entry`), moved out of `public` by migration 0002. A
trigger refuses UPDATE, DELETE and TRUNCATE on `raw.raw_row` (tested in `tests/db/test_raw_layer.py`).
`alembic_version` stays in `public`.

**Over:** everything in `public`, with L1 immutability resting on convention in `BatchStore`.

**Why:** D-012's promise ("a parser bug is fixed by re-parsing from L1") only holds if nothing can
edit L1, and a trigger holds for ad-hoc SQL and future code too, not just today's code. Schemas also
make the trust level visible in every query and give V3 a natural grant boundary (agent tools get
`USAGE` on `core` only). `import_batch` sits in `staging`, not `raw`, because review updates its
`status`; its file-identity columns are written once, but splitting the table wasn't worth it yet.
An `analytics` schema for report views comes when the first view does.

### D-018: One account per N26 space, routed by `Account Name`
*2026-11-22*

**Chose:** each N26 space is its own account, matched by `account.export_account_name`, which is
unique per household (two households can both have a "Main Account"). An N26 file is imported
without `--account` (with `--household` when not the default); its rows are grouped by
`Account Name` and each group is staged as its own batch. If any space has no account, nothing
is staged and the error lists the `account add` command per space. Spaces already committed from
the same file are skipped on re-import, so a rejected space can be imported again. Migration 0003
adds the column and the bank entry types (`card_payment`, `card_refund`, `transfer_in`,
`transfer_out`, `direct_debit`, `fee`, `tax`).

**Over:** one account per N26 login, with the space kept on each row.

**Why:** ownership is per space (a shared space is joint, `owner_person_id = NULL`), and most
transfers are between spaces, which P2 can only match if they're movements between accounts.
Real exports are mostly one file per space but can include rows of another space (Q4).
*Superseded by D-022: imports name their account, and `Account Name` is only checked.*

### D-019: N26 external id is a content hash plus an occurrence number
*2026-11-22*

**Chose:** `external_id = "n26:" + sha256(every value except Account Name)[:32] + ":" + n`,
where `n` numbers identical rows within a space in file order.

**Over:** a hash alone (identical rows are real: two equal card payments on one day), hashing
`Account Name` too, or no deduplication for N26.

**Why:** N26 exports no transaction id. The ledger is unique per account already, and a space can
be renamed in the app, which would otherwise give every overlapping row a new id. N26 exports
whole days, so a group of identical rows is never split between overlapping exports, and their
numbers match. **Limit:** if N26 edits a past row (a cleaned-up merchant name), a re-export gives
it a new id and it's imported twice.
*Partner name on space moves and numbering per space superseded by D-023.*

### D-020: N26 fees and taxes go in the `fee` and `tax` columns
*2026-11-22*

**Chose:** Fee rows carry their money in `fee` and Tax rows in `tax`, with `amount = 0`. Dates
have no time, so `booked_at` is the booking date at 00:00 Europe/Berlin.

**Over:** the money in `amount`, typed `fee` or `tax`.

**Why:** `cash_effect = amount + fee + tax` then holds across institutions, and tax totals cover
N26 too.

### D-021: Flag moves between N26 spaces; don't pair transfer legs
*2026-11-23*

**Chose:** an N26 Credit or Debit Transfer without a partner IBAN is typed `space_transfer_in` or
`space_transfer_out` (parser v2, migration 0004). Every other transfer stays `transfer_in` or
`transfer_out`. Nothing links the two legs of a move.

**Over:** matching transfer pairs across accounts by amount and date (the original P2), with
precision/recall targets.

**Why:** balances and net worth are right without any link, because the two legs cancel. What
breaks without help is one-sided totals (spending, income), and a flag is enough to keep space
moves out of those. In the real exports the rule has no exceptions: every transfer without an
IBAN names a space, and none with an IBAN does. Pairing would also fail often: most moves
involving the shared space go to or from the other member's spaces, which aren't imported yet.
Transfers to other institutions (N26 → Trade Republic) stay ordinary outflows and inflows.

### D-022: N26 imports name their account; `Account Name` is only checked
*2026-11-23*

**Chose:** an N26 file is imported with `--account`, like Trade Republic: one file, one account,
one batch. A row whose `Account Name` is another account's export name is an `other_account`
error; any other foreign space name is an `unknown_space` warning, and accepting it keeps the
row in this account. Export names are no longer unique (migration 0004).

**Over:** routing rows to accounts by `Account Name` (D-018), which then needed `--owner` and
per-owner uniqueness once a second member's spaces are imported: both members' exports call
their main space by the same default name.

**Why:** exports are one file per space. The rows of another space that do turn up come from a
deleted space and belong to Main anyway; transfers between it and Main have both legs in Main
and cancel. Rows of a space that has its own account would count twice, so they block commit;
that also catches a file imported into the wrong account.

### D-023: N26 ids leave out the partner name on space moves; numbered per file
*2026-11-23*

**Chose:** on a `space_transfer_*` row the hash skips `Partner Name` as well as `Account Name`.
Identical rows are numbered within the file instead of within the space.

**Over:** hashing `Partner Name` on every row (D-019).

**Why:** on a space move the partner name is a space name, which the user can rename; if N26
shows the new name on old rows, an overlapping re-import would add them again. Numbering per
file follows from D-022: a file goes into one account, so a deleted space's row identical to a
Main row needs its own number. **Limit:** two moves on one day with the same amount and reference
are told apart only by their order in the file.

### D-024: `account add` needs `--owner` or `--joint`
*2026-11-23*

**Chose:** the CLI requires exactly one of them. **Over:** a missing `--owner` meaning joint.
**Why:** a forgotten flag silently made a personal account joint, visible to the whole household.

### D-025: Eval suites are tests, not a separate harness
*2026-11-24*

**Chose:** the §6 suites as pytest files (`tests/eval/`) in `make check`. Each one
asserts its target directly: a planted defect must be flagged on its row and nowhere else, a
drifted header refused with the change named. Defects no row check can see are listed as blind
spots, asserted to pass unflagged, each naming what catches it instead (mostly reconciliation).

**Over:** a harness with its own runner and a score report.

**Why:** V1 has no model, so every target is exact (0 unflagged, 100% detected) and a failed
assertion is the report. A harness earns its place in V2, where an LLM's accuracy is a rate
to track, not a pass/fail.

### D-026: Reconcile against a hand-typed app snapshot
*2026-11-24*

**Chose:** `our-pocket reconcile SNAPSHOT.json` compares the ledger up to `as_of` with cash
and positions typed from the app. A value matches when it differs by less than one unit of the
last digit typed. Exit code 1 on any difference. Snapshots live with the exports in `data/raw/`.

**Over:** exact equality (apps round or cut off share counts), and parsing a position statement.

**Why:** the app's own numbers are the only ground truth that doesn't come from my reading of
the format. Typing a few numbers is cheaper than a PDF parser that would need its own checks.

### D-027: A parser fix means reset and import again; no re-parse command yet
*2026-11-24*

**Chose:** after a parser fix, `make reset-db` and import the files in `data/raw/` again.
**Over:** a command re-parsing stored batches from `raw.raw_row` (D-012's promise).
**Why:** at this scale a rebuild is fast and loses nothing. That changes once something lives
only in the database. Manual corrections and LLM categories (V2) will be kept outside it (a
file keyed by external id, a cache keyed by input), so a rebuild keeps them; if that turns out
not to be possible, re-parse gets built then.

### D-028: Trade Republic booking date may be a few days before its timestamp
*2026-11-24*

**Chose:** warn when `date` is after the Berlin date of `datetime`, or more than 4 days
before it (parser 3). **Over:** requiring them to be equal, as the generator assumed.
**Why:** real exports book some rows, tax refunds most often, 1–2 days before their timestamp,
so an equality check would flag good rows. The window still catches a date moved by a week,
which was a blind spot. The generator now books tax refunds a day early, as real exports do.

### D-029: Tests mirror `src/`; the eval suites and repo checks sit apart
*2026-11-25*

**Chose:** tests of code in `src/our_pocket/<path>/` live in `tests/<path>/`, named after the
module they test where there is one (`etl/transform/test_n26.py`).
`tests/eval/` holds the suites that ask one question of every parser (D-025), and `tests/repo/`
the rules about the codebase (layers, real-data guard). pytest runs with `--import-mode=importlib`,
so two folders can each have a `test_n26.py`.
**Over:** one flat folder, or folders split by whether a test needs the database (the `db`
marker does that).
**Why:** a failing test points at the module to open, and a new module's tests have one obvious place.

### D-030: N26 `Authorization` is typed by sign, its cash meaning unverified (N26 parser 3)
*2026-11-26*

**Chose:** an `Authorization` row becomes `card_payment` if negative and `card_refund` if
positive, with `cash_effect` left NULL and a `cash_semantics_unverified` warning, as for
`STOCKPERK` (D-007). **Over:** refusing the type (the batch could never be committed), or
counting it as cash.
**Why:** a real Main export holds one, from 2023: a positive card authorization that never became
a `Presentment`, with no other row from that partner. Whether N26 counted it in the balance
can't be read from the file. Reconciling the account against the app's balance settles it:
`reconcile` reports whether counting it closes a gap (Q1). **Settled by D-034.**

### D-031: Positions in the chart are valued at cost, by average cost
*2026-11-25*

**Chose:** what the shares still held cost: a buy adds the cash it took, fees included; a sale
removes the average cost of the shares sold, per account and ISIN. A sale larger than the
holding stops the chart (`MissingBuys`) instead of guessing.
**Over:** the last trade price seen in the export, and FIFO.
**Why:** cost is exact and checkable against the export; a last trade price can be months old
for a stock bought once. FIFO is what German tax uses, but it only changes which cost a sale
removes, not the picture, and the tax view isn't V1. Market value needs daily prices (V2).

### D-032: One local Streamlit app for balances and review; no stored aggregates, FastAPI later
*2026-11-25*

**Chose:** `make app`, a Streamlit app with two pages that call the services directly: Balances
(total, cash and positions at cost over time for all accounts, one institution or one account,
and the accounts side by side) and Review (a staged batch's flags, then commit or reject under
the CLI's rules). It serves on localhost only. History is computed from the ledger on each
request and cached by Streamlit until the next commit (`last_entry_id` is the cache key).
**Over:** a static HTML chart from the CLI (no way to switch views); FastAPI (an API, still
needing a frontend: it earns its place when another program reads the data, like the V3 agent);
a stored layer of daily balances (it would go stale after every import and repeat the logic).
**Why:** one app covers V1 items 5 and 6. Computing history takes milliseconds at this size;
revisit stored aggregates when it doesn't, or when a tool other than this code reads the database.
*FastAPI brought forward by D-045: the React app is that second client. The Streamlit app is
retired by D-048.*

### D-033: Conventional Commits and one pull request template
*2026-11-26*

**Chose:** commit headers as `type(scope): description`, checked by a local commit-msg hook;
a body for why and a footer for `Refs: D-NNN`; one PR template; "Squash and merge", with the
PR title in the same form, since it becomes the commit on `main`.
**Over:** free-form messages, as in most earlier commits, and rebase merging (every commit of
a PR on `main`).
**Why:** the history is read back to study and review changes: a type and scope make `git log`
filterable (`git log --grep '^fix(n26)'`), and one commit per PR keeps `main` short while the
PR page keeps its commits. A local hook needs no dependency; the earlier commits stay as they are.

### D-034: N26 `Authorization` is cash (N26 parser 4)
*2026-11-26*

**Chose:** count an `Authorization` row's amount as cash, with no flag; the type still comes
from the sign (D-030). **Over:** keeping `cash_effect` NULL.
**Why:** reconciling Main against the app, the app's balance was higher than the ledger by
exactly the one positive `Authorization` row, so N26 counted it. An account imported with
parser 3 is reset and imported again (D-027).

### D-035: Trade Republic `STOCKPERK` is cash (TR parser 4)
*2026-11-26*

**Chose:** count a `STOCKPERK` row's amount as cash, with no flag. `UNVERIFIED_CASH_TYPES` stays,
empty, for the next type whose cash meaning can't be read from the export.
**Over:** keeping `cash_effect` NULL; removing the rule with its last type.
**Why:** reconciling against the app, the ledger's cash was lower by exactly the one `STOCKPERK`
row's amount. That answers Q1 for every type it named. An account imported with parser 3 is
reset and imported again (D-027).

### D-036: Positions are split by the export's asset class
*2026-11-27*

**Chose:** Trade Republic's own `asset_class` per trade, one cost basis per class, so the
Balances page shows cash, stocks and ETFs at cost. A trade without a class is held as
"Unclassified"; a sale filed under another class than its buys stops the chart (`MissingBuys`).
`FUND` is shown as "ETFs", the only funds held.
**Over:** a stored asset class per ISIN.
**Why:** every real trade has a class and an ISIN never changes it; a table earns its place
when a second source disagrees with the export.

### D-037: The household sees every account; no row-level security for now
*2026-12-06*

**Chose:** both members import their own exports and see every account; `owner_person_id`
stays as a label. Supersedes the row-level security planned in D-011.
**Over:** each person seeing only their own and joint accounts.
**Why:** that is how we want to use it, and per-person visibility would cost policies and
tests for no one's benefit. Consent to import a member's accounts (Q6) is still asked.
Row-level security stays possible later (a member wanting a private account, or the V3 agent
answering per person): `owner_person_id` and `household_id` are already on every account.

### D-038: Corrections may change any field and keep the original
*2026-12-06*

**Chose:** an entry's fields can be corrected while proofreading and after commit; each
correction keeps the original value, who changed it and when. `raw.raw_row` is never touched.
**Over:** correcting labels only (category, type, note), with wrong amounts fixed by a parser
fix and re-import.
**Why:** one wrong entry should cost one edit, not a reset. Keeping the original keeps every
number traceable, and reconciliation shows corrected amounts as such. Corrections must survive
a rebuild (D-027); undoing a whole batch waits until single edits prove too slow.

### D-039: An account is stale after 14 days, shown in the app only
*2026-12-06*

**Chose:** an account with no committed batch in the last 14 days shows red in the app; staged
and rejected batches don't count, since nothing of theirs reached the ledger.
**Over:** a scheduled reminder by email or push.
**Why:** we import every two to four weeks, by hand; nothing runs unattended yet, so the app is
where the reminder is seen. A scheduled reminder needs a host and comes with one.

### D-040: One glossary; parser, batch and schema
*2026-12-06*

**Chose:** [docs/glossary.md](glossary.md) names each idea once. Where two words meant one thing,
one won: **parser** (`Transformer` → `Parser`, `etl/transform/` → `etl/parse/`; the docs and
`parser_version` already said parser), **batch** (also on screen; "import" is only the verb),
**schema** (`FormatRegistry` → `SchemaRegistry`, `UnknownFormat` → `UnknownSchema`; format is the
file type), and **space transfer**, **position**, **member**, **counterparty**. Supersedes the
names in D-014.
**Over:** keeping both words of each pair, defined in the glossary.
**Why:** the same idea under two names slows every review. The code base is small, so renaming
now is cheap; no column or stored value changed.

### D-041: Two-level categories; an entry gets a subcategory only
*2026-12-06*

**Chose:** categories hold subcategories (Food › Groceries, Housing › Rent). An entry is set to a
subcategory, and its category follows; moving a subcategory to another category moves its
entries' totals with it. Transfers and Investments are set from the entry type (space
transfers, buys and sells) and, with Income, left out of spending. No subcategory means
uncategorised, not a category of its own. Starter list:

| Category | Subcategories |
|---|---|
| Housing | Rent; Utilities (power/gas/water); Internet & phone; Home insurance; Furniture & household |
| Food | Groceries; Restaurants & cafés; Delivery |
| Transport | Public transport; Taxi & ride-hailing; Car & fuel; Bike |
| Shopping | Clothing; Electronics; General / online retail |
| Health | Pharmacy; Doctor & therapy; Health insurance; Fitness |
| Leisure | Entertainment & events; Hobbies; Travel & holidays |
| Subscriptions | Streaming & media; Software & cloud; Memberships |
| Pets | Food & supplies; Vet |
| Admin & fees | Bank fees; Taxes; Government & fees; Insurance (other) |
| Gifts & giving | Gifts; Donations |
| Income | Salary; Benefits; Interest; Dividends; Refunds; Other income |
| Transfers | Between own accounts / spaces; To/from household member |
| Investments | Buy; Sell; Savings plan |

**Over:** one flat list, or setting both levels on each entry.
**Why:** one choice per entry is the least review work, and totals by category can't disagree
with their subcategories when they are derived from them.

### D-042: Light, lean UI from design.md; shadcn/ui and Tailwind
*2026-12-06*

**Chose:** one light theme, numbers before words, one accent, row actions behind a handle;
the rules live in [design.md](design.md) and every repeated fix is added there. The app will
be React with shadcn/ui, Tailwind and Recharts; the mockups use the same token names.
**Over:** the Streamlit look (D-032), and a dark theme.
**Why:** the first all-in-one mockup had too many words and buttons; screens built to a short
rulebook, and checked against it, stayed lean. Supersedes the Streamlit app of D-032 once the
React app replaces it (done: D-048).

### D-043: The LLM rates each suggestion high, middle or low; spending counts suggestions
*2026-12-08*

**Chose:** the LLM returns a subcategory and a confidence of high, middle or low. High shows as
looks right; middle stays to check and unreviewed; low counts as no suggestion. Spending counts an
unreviewed entry under its suggested subcategory, marked "N unreviewed"; only entries without a
suggestion are uncategorised. The V2 benchmark checks each level against confirmed entries.
**Over:** a numeric score with cut-offs, and a separate Unreviewed bucket in spending.
**Why:** three words are easier to ask for and to check than a number a model tends to
overstate. Counting by suggestion shows where the money most likely went, and the marker says
how much of it is still a guess.

### D-044: Mockups stay local
*2026-12-08*

**Chose:** the clickable HTML mockups live in `docs/mockups/`, ignored by git; what they settled
is written into [design.md](design.md), the stories and the decisions.
**Over:** committing them next to the code.
**Why:** they are throwaway sketches that drift from the React app once it exists; the rules
and decisions they produced are what needs to last.

### D-045: A thin FastAPI over services, for the React app
*2026-12-08*

**Chose:** `interfaces/api/`, FastAPI routes under `/api` that call `services/` and return their
results; it reaches no `etl/` or tables directly. Local only. In development Vite proxies `/api`
to it and `make app` starts both; later FastAPI serves the built app on one port. The frontend's
types are generated from its OpenAPI schema (`make api-types`), and `make check` fails when they
are out of date.
**Over:** building V2 screens in Streamlit first; hand-written TypeScript types; routes reading
`BatchStore` directly.
**Why:** the React app (D-042) can't read Postgres, so it is the second client D-032 waited for.
Going through services keeps one rule per idea for the app and, later, the agent.

### D-046: Layer rules as import-linter contracts
*2026-12-09*

**Chose:** the layer rules of [architecture.md](architecture.md) as contracts in `.importlinter`,
checked by `lint-imports` in `make boundaries`.
**Over:** a pytest that parsed each file's imports against a dict of forbidden packages
(`tests/repo/test_architecture.py`); the same contracts inside `pyproject.toml`.
**Why:** the rules become config instead of code, and import-linter follows imports through other
modules, so a lower layer can't reach a higher one by a detour; a failure prints the import chain.
The API rule stays direct-only, since the services it calls use `etl` and `sqlalchemy` themselves.
A file of its own keeps `pyproject.toml` short.

### D-047: Net worth shows every month end at cost, scrolls back, filters to one account
*2026-12-10*

**Chose:** monthly stacked bars (cash, then each asset class at cost) for every month since the
first entry; the chart opens at today and scrolls left, the axis fixed. A pill row filters
everything to one account. Month ends are computed in `LedgerService.month_ends`, not in React.
The hero's delta is the change since the month before (a first try counted from a year back: it
switched base after the first year and said little about the month shown).
**Over:** 1Y / 3Y / All pills, a year-by-year pager, and bars stacked by account (tried in a
mockup); an at-market toggle before daily prices exist.
**Why:** scrolling shows all history with no extra control, and on a wide screen most of it fits.
Filtering keeps the asset split that stacking by account would lose. The screen says positions
are at cost until prices arrive (U19).

### D-048: Streamlit retired before Review moves to React; review with the CLI meanwhile
*2026-12-10*

**Chose:** delete the Streamlit app once Net worth is in React; staged batches are reviewed with
`our-pocket batch show / commit / reject` until the React Review screen (U11).
**Over:** porting the Streamlit Review page first, or keeping Streamlit for Review only.
**Why:** the Streamlit page can't correct an entry, so a port would be replaced by U11; the CLI
applies the same rules, since both call `BatchStore`. One app to run and keep in step.

### D-049: The classical baseline learns from confirmed entries; no rule is written by hand
*2026-12-10*

**Chose:** a suggestion comes from the first that answers: the entry type (space transfers,
buys, sells, dividends, interest), an accepted **rule** (a word in the counterparty name or
payment reference → a subcategory, proposed by the app from confirmed entries: in 5+ of them,
90%+ in one subcategory), or **counterparty memory** (the subcategory most often confirmed for
the same name, case ignored). Code in `services/categorisation/`.
**Over:** hand-written rules; memory alone; cleaning names (GmbH, branch suffixes) before memory.
**Why:** the benchmark's curve counts what a method has learned from; a rule written from what a
member knows isn't counted, so the classical line would start above zero. Memory alone misses
every new branch name and every intermediary; a mined word (`frischmarkt`, or `vodafone` in a
PayPal reference) covers both without a list of patterns to maintain. Dividends and interest go
beyond D-041's Transfers and Investments because their type already says what they are.

### D-050: One evaluation: a learning curve over a time split, scored on blind confirmations
*2026-12-10*

**Chose:** for each month M, a method learns only from entries *booked* before M and is scored
on the gold set booked in M: entries confirmed **blind**, with no suggestion on screen. x: entries
learned from; y: accuracy; one line per method. Intermediaries (memory low) are their own slice;
entries with a type suggestion are left out. The history is confirmed by a CSV round trip,
blind when exported without suggestions; Review will show about one entry in ten blind.
**Over:** a random train/test split; scoring against every confirmation; confirming in an
interactive CLI.
**Why:** a random split lets a method learn from the future; confirmations made while looking at
a suggestion lean toward it. Booking date, not confirmation date, decides the split, because years
of history are confirmed in a few sittings.

### D-051: Every source rates its suggestion; suggestions are computed, never stored or confirmed
*2026-12-10*

**Chose:** type suggestions and rules are high; memory is high at 2+ confirmations with 90%+ in
one subcategory, middle at exactly one, low otherwise; disagreeing rules give middle. Low counts
as no suggestion (D-043). Suggestions are computed on read and never overwrite a confirmation;
entries a rule turns green stay unconfirmed.
**Over:** storing suggestions; counting rule results as confirmations.
**Why:** one scale for every source keeps Review's colours and the benchmark's levels the same.
Computing on read lets an accepted rule turn entries green at once. If rule results became
confirmations, rules would learn from their own output and the benchmark would score it as
accuracy.

### D-052: Accounts are keyed by id below the edges; institutions are an enum
*2026-12-14*

**Chose:** services, the API (`?account_id=`) and React state pass account ids; names are turned
into ids only where a person types them (CLI, snapshot files). `Institution` is a `StrEnum`
the parsers declare, typed through the API into the frontend. Subcategories follow the same rule:
the categorisation services take and return `subcategory_id`.
**Over:** account names as keys (the account name is editable in principle); institution as free
text checked at runtime; a Postgres enum type (adding a value needs a migration).
**Why:** a rename must not lose an account's history or a client's filter. The enum makes a typo
a type error and makes the frontend name every institution. Numbered after D-049 to D-051 on
the categories branch.

### D-053: Review keeps picks on screen and sends them with the commit; one counterparty in ten blind
*2026-12-15*

**Chose:** the Review screen (U11) lists a staged batch's new rows with their flags and the
baseline's suggestion, worked out for staged rows as for entries. Picked subcategories and
accepted warnings stay in the browser; Commit sends the picks, and `ReviewService.commit`
commits the batch and confirms each pick on the entry its row became, in one transaction. A pick
is blind when review showed no suggestion. "Confirm N" on Look right picks each of those rows as
suggested, like a pick by hand. About one counterparty in ten per batch is shown
blind, all its rows without a suggestion: drawn from a hash of the batch and the name
(`blind_sample.py`), so commit knows what review showed. Commit stays
disabled until every warning is accepted; the batch stores `warnings_accepted` as before. Upload
(U10) is a multipart `POST /api/batches` (`python-multipart`) through the same pipeline as the
CLI. Supersedes the CLI-only review of D-048.
**Over:** storing confirmations on staged rows (a second confirmation table, moved at commit);
confirming each pick as it's made (needs a ledger entry first); one row in ten blind (a first
try: a blind row beside rows of the same counterparty showing their suggestion isn't blind); a
random draw (commit couldn't tell which rows were blind); storing accepted warnings per row.
**Why:** confirmations stay keyed on ledger entries, so suggestions, rules and the benchmark read
one table, and a rejected batch leaves no confirmations behind. A fixed sample keeps the gold set
growing from everyday review. Rows a member doesn't pick stay unreviewed, as D-051 says.

### D-054: The backlog: committed entries confirmed a counterparty at a time, at once
*2026-12-15*

**Chose:** Review has two modes, Batches and Backlog. The backlog lists committed entries no
member has confirmed, a month at a time (newest first), grouped by counterparty as memory
matches names, the biggest group first. A pick on a group confirms all its entries; a pick on an
entry confirms that one; "Confirm N" confirms the month's green entries as suggested. Each is
stored at once (`BacklogService.confirm`), blind when the backlog shows no suggestion, and the
backlog is fetched again, so two confirmations of a name turn its other entries green. Blind
counterparties are drawn per month, as per batch in D-053. Rule proposals come later (U24).
**Over:** a separate Backlog screen; a CSV round trip for the history; resetting the database
and reviewing the history again as batches (loses the confirmations made so far); rows without
grouping.
**Why:** years of history are confirmed in a few picks per merchant, with the suggestions
improving as they go; picks are stored at once because the entries already exist.


### D-055: A backlog month in three sections: To check, Looks right, Done
*2026-12-16*

**Chose:** a month lists what to check (no suggestion, or one to check) first and open; then
Looks right (high suggestions) and Done (confirmed this month, in Review or the backlog), both
folded, a group split between them where its entries differ. "Confirm N" sits on Looks right. A
pick on a Done entry changes its subcategory and keeps its blind flag. An entry with a
suggestion, or a group whose entries share one, has a Confirm button: the suggestion as
shown, stored not blind. Inside a group, an
entry's payment reference is its title; a tap on an entry opens the picker with the whole
reference above the list.
**Over:** green entries mixed in with the ones to check (the list never looks done); one green
section for suggested and confirmed (hides which a member decided); a changed pick stored
blind or not by today's screen (would move a pick in or out of the gold set, D-050).
**Why:** the work comes first and green is one tap; a wrong pick is fixed where it was made;
for a mixed counterparty (PayPal) the reference is the only clue to what the entry was.

### D-056: A member marks a counterparty mixed; its entries are never green
*2026-12-16*

**Chose:** a switch, "Mixed", in the picker of any entry or group with a counterparty name. A
mixed counterparty gets no suggestion from memory and none above middle from a rule, so its
entries stay in To check; its group has no pick for all, starts open, and its "Mixed" label
opens the switch, so a mark set by mistake is one tap to undo. Marks are stored in
`core.mixed_counterparty` per household, by the name as memory matches it (a counterparty has
no row of its own; the bank sets the name, so no member can change it). "Intermediary" is
renamed "mixed"; `looks_mixed` is the old detection (2+ picks that disagree).
**Over:** detecting it from disagreeing picks alone (two PayPal picks the same way already turn
every PayPal entry green); a list of known providers (misses a person who pays for others);
grouping by the merchant parsed from the reference (each provider writes it differently; the
LLM reads the reference later).
**Why:** one tap stops wrong greens from spreading through years of history, and the switch
is where the entry is looked at.

### D-057: Tax and fee lines are set by their type, like interest
*2026-12-17*

**Chose:** `tax`, `tax_adjustment` and `tax_base` are Admin & fees › Taxes and `fee` is
Admin & fees › Bank fees, from the entry type, extending D-049's list. Like the other
type-set entries they never reach the backlog and are left out of the benchmark (D-050).
**Over:** picking them by hand (an N26 tax line has no name or reference, so nothing learns
from it, and every interest payment brings two); a rule on a word (there is no word).
**Why:** the type already says what they are; a member's time goes to entries only a person
can place.

### D-058: Members edit the category list; a merge or removal takes entries along
*2026-12-18*

**Chose:** a Categories screen (U15, U17), built to the approved mockup: a card per category
in two sections, Spending and Not in spending (`category.in_spending`, chosen when a category
is added). Categories are added, renamed and removed; subcategories added, renamed, moved
(menu or drag), merged and removed. A merge, or a removal into another subcategory, moves its
confirmations (each keeping its blind flag), rules and entry types there; a removal to
Uncategorised deletes its confirmations and rules, so its entries return to the backlog. A
subcategory an entry type is set to can only go into another. A category is removed with its
subcategories moved to another. Entry types are set to subcategories by id, in
`core.type_subcategory`, seeded from `TYPE_SUBCATEGORIES`. Names stay unique per household
(D-052). A move can be undone from its note; a merge or removal can't, so every one, even of
an empty subcategory, opens a sheet: picking a destination only selects it, and the one button
says what will happen ("Remove Pets · 12 entries move to Leisure").
**Over:** type suggestions found by starter name (renaming Taxes lost them, and kept tax lines
out of the backlog too); a removal that keeps confirmations on a hidden subcategory; undo for
merges and removals (needs the removed rows kept somewhere); a second "are you sure" after the
pick; spending decided by category name.
**Why:** the list has to fit how we think about money without any entry silently losing its
subcategory. A blind pick merged elsewhere is still the member's answer under the new list, so
it stays in the gold set (D-050).

### D-059: Phone checks in emulated WebKit, not a resized Chrome window
*2026-12-18*

**Chose:** a `phone-checker` agent on the Playwright MCP server (`.mcp.json`, pinned), running
headless WebKit with iPhone 15 emulation: touch, 3× pixels, a mobile user agent and Safari's
engine; `make phone-browser` installs WebKit once per machine. It resizes the viewport through
[design.md](design.md#phone)'s widths and reports each phone rule as OK or Wrong, from measured
values and style-rule text, never by eye. `frontend-checker` keeps the desktop check in Chrome.
Both run only against `make app-demo`: a `pocket_demo` database rebuilt from `data/synthetic/`
on every start, whose `… Demo` account names they check before anything else.
**Over:** resizing the person's Chrome window (desktop engine, no touch, and macOS won't make it
narrower than about 500px); the iOS Simulator (needs Xcode, and an agent can't tap in it).
**Why:** the app is opened on phones, so the check should run Safari's engine at real phone widths
against fixed rules, not judge by eye. An isolated headless browser also keeps the agent out of
the person's own tabs and sign-ins. "Read-only" is an instruction, not a lock: an agent that can
tap and run scripts can change data. A throwaway demo database makes that harmless, and keeps
real names and amounts out of screenshots.
