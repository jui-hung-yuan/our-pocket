# Categories and Classical Baseline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Two-level categories, confirmations (blind or not), and a classical suggester (entry
type → accepted rules → counterparty memory) that the V2 benchmark can rebuild for any month.

**Architecture:** Four `core` tables (migration 0005). Everything else in `services/categorisation/`,
grouped by feature: pure modules (no database, held to that by an import-linter contract) take `ConfirmedEntry` values; thin services over the database
build them from current confirmations and rules. The CLI confirms the history by a CSV round trip.

**Tech Stack:** Python 3.13, SQLAlchemy Core, Alembic, Postgres, pytest, argparse.

**Spec:** [docs/superpowers/specs/2026-12-10-categories-baseline-design.md](../specs/2026-12-10-categories-baseline-design.md)

## Global Constraints

- Words from [docs/glossary.md](../../glossary.md): **confirm** (never "label"), blind, gold set,
  suggestion, source, rule, rule proposal, counterparty memory, intermediary, payment reference.
  Full-word names (CLAUDE.md).
- Memory key: counterparty name lowercased, runs of whitespace made one, stripped.
- Thresholds: memory high = 2+ confirmations and ≥ 90% in one subcategory; middle = exactly 1;
  low = under 90%. Rules: `MIN_ENTRIES = 5`, `MIN_SHARE = Decimal("0.9")`.
- Low counts as no suggestion (D-043). Suggestions are never stored and never become confirmations.
- Rules and memory never suggest for a confirmed entry; nothing overwrites a confirmation except
  another confirmation.
- Subcategories are passed by name; names are unique per household.
- Migration constraints named explicitly and passed through `op.f()` (CLAUDE.md).
- Committed data invented (e.g. "Frischmarkt"); no real merchants, amounts or counts.
- `make check` passes after every task. Commits: `type(scope): description`, scope `categories`
  or `cli`, footer `Refs: D-049` (etc.) and the co-author line.

## Review Focus

1. An entry with no counterparty name (fees, Trade Republic rows): memory gives nothing, rules
   still match on the payment reference (Task 2, Task 4 tests).
2. The same counterparty spelled two ways: two memory keys, neither borrowing from the other;
   case and spacing alone don't make a new key (Task 2 tests).
3. A CSV row whose `entry_id` is already confirmed: re-confirmed, not duplicated (Task 5 test).
4. A CSV with one unknown subcategory among valid rows: nothing confirmed, every bad row named
   (Task 5 test).
5. Accepting a rule whose word also appears in a confirmed entry of another subcategory: that
   entry keeps its confirmation (Task 6 test).

---

### Task 1: Docs first, tables, and `CategoryService`

**Files:**
- Modify: `docs/glossary.md` (new **Categories** section: the spec's eleven terms, plus category,
  subcategory, confidence, unreviewed moved out of Planned)
- Modify: `docs/decisions.md` (D-049, D-050, D-051 as in the spec's "Docs in the same change",
  Chose / Over / Why, dated 2026-12-10)
- Modify: `src/our_pocket/db/schema.py` (four tables after `ledger_entry`)
- Create: `migrations/versions/0005_categories_confirmations_rules.py`
- Create: `src/our_pocket/services/categorisation/__init__.py`, `src/our_pocket/services/categorisation/categories.py`
- Test: `tests/services/categorisation/test_categories.py`

**Interfaces:**
- Produces: tables `category`, `subcategory`, `confirmation`, `category_rule` (columns and
  constraints exactly as the spec's Database table); `RULE_STATUSES = ("accepted", "rejected")`.
- Produces: `STARTER_LIST: tuple[tuple[str, tuple[str, ...]], ...]` (D-041's table, in order);
  `CategoryNode(name: str, subcategories: tuple[str, ...])`;
  `class SubcategoryNotFound(LookupError)`;
  `CategoryService(conn)` with `add_starter_list(household: str = DEFAULT_HOUSEHOLD) -> int`
  (rows added), `tree(household=DEFAULT_HOUSEHOLD) -> list[CategoryNode]`,
  `subcategory_id(name: str, household=DEFAULT_HOUSEHOLD) -> int`.

- [ ] **Step 1: Write the failing tests** (`pytestmark = pytest.mark.db`; create the household
  through `AccountService(conn).add(...)` as `tr_account` does)

```python
def test_starter_list_is_seeded_in_order(conn, tr_account):
    added = CategoryService(conn).add_starter_list()
    tree = CategoryService(conn).tree()
    assert added == len(STARTER_LIST) + sum(len(s) for _, s in STARTER_LIST)
    assert [n.name for n in tree] == [name for name, _ in STARTER_LIST]
    assert tree[1].subcategories == ("Groceries", "Restaurants & cafés", "Delivery")


def test_seeding_twice_adds_nothing(conn, tr_account): ...  # second call returns 0


def test_subcategory_names_are_unique_in_the_starter_list(): ...  # no db


def test_unknown_subcategory_is_refused(conn, tr_account):
    with pytest.raises(SubcategoryNotFound):
        CategoryService(conn).subcategory_id("Groceriez")
```

- [ ] **Step 2: Run** `uv run pytest tests/services/categorisation/test_categories.py -v`. Expected: FAIL (import error).
- [ ] **Step 3: Add the tables to `schema.py`, write migration 0005 by hand** (upgrade creates the
  four tables with `op.f()` names; downgrade drops them in reverse), **then `CategoryService`.**
  `position` is the index in `STARTER_LIST`.
- [ ] **Step 4: Run** the tests, then `make migrations`. Expected: PASS; `alembic check` reports no drift.
- [ ] **Step 5: Commit** `feat(categories): two-level categories seeded from the starter list` (Refs: D-041, D-049–D-051).

### Task 2: Shared values, `words`, and `CounterpartyMemory`

**Files:**
- Create: `src/our_pocket/services/categorisation/models.py`, `src/our_pocket/services/categorisation/entry_words.py`,
  `src/our_pocket/services/categorisation/counterparty_memory.py`
- Modify: `.importlinter` (contract `pure-categorisation`: those three and, as they're added,
  `rule_proposals` and `baseline` may not import `our_pocket.db`, `our_pocket.interfaces` or `sqlalchemy`)
- Test: `tests/services/categorisation/test_counterparty_memory.py`, `tests/services/categorisation/test_entry_words.py`

**Interfaces:**
- Produces in `models.py` (frozen dataclasses):
  `Confidence = Literal["high", "middle", "low"]`, `Source = Literal["type", "rule", "memory"]`;
  `Entry(entry_id: int, booking_date: date, entry_type: str, counterparty_name: str | None, description: str | None)`;
  `ConfirmedEntry(Entry)` adds `subcategory: str`, `blind: bool`;
  `Suggestion(subcategory: str, source: Source, confidence: Confidence, reason: str)`;
  `Rule(word: str, subcategory: str, supporting: int)`.
- Produces: `words(counterparty_name: str | None, description: str | None) -> frozenset[str]`.
- Produces: `CounterpartyMemory.learn(confirmed: Iterable[ConfirmedEntry]) -> CounterpartyMemory`
  (classmethod); `.suggest(counterparty_name: str | None) -> Suggestion | None` (returns low too;
  `None` only for an unseen or empty name); `.is_intermediary(counterparty_name) -> bool`.
  Reasons: `"memory: 12 of 12"`, `"memory: confirmed once"`.

- [ ] **Step 1: Write the failing tests** (pure; a helper `confirmed(name, subcategory, description=None)` builds a `ConfirmedEntry`)

```python
def test_words_drop_digits_short_words_and_case():
    assert words("FRISCHMARKT Filiale 0815", "Ref 9A7 Kartenzahlung") == {
        "frischmarkt",
        "filiale",
        "ref",
        "9a7",
        "kartenzahlung",
    }
    # "9a7" contains a letter, so it stays; rare ids fail rule mining instead


def test_two_consistent_confirmations_are_high(): ...  # 2 of 2 → high, "memory: 2 of 2"
def test_one_confirmation_is_middle(): ...
def test_mixed_counterparty_is_low_and_an_intermediary():
    memory = CounterpartyMemory.learn(
        [
            confirmed("PayPal Europe", "Groceries"),
            confirmed("PayPal Europe", "Internet & phone"),
            confirmed("PayPal Europe", "Groceries"),
        ]
    )
    assert memory.suggest("PayPal Europe").confidence == "low"
    assert memory.is_intermediary("PayPal Europe")


def test_nine_of_ten_is_high_eight_of_ten_is_low(): ...  # the 90% edge
def test_other_spelling_is_another_counterparty(): ...  # "Frischmarkt GmbH-Zw" learned; "Frischmarkt GmbH Filiale 12" → None
def test_case_and_extra_spaces_are_the_same_counterparty(): ...  # learned "Stadtwerke Nord"; "STADTWERKE  NORD" → high
def test_entry_without_counterparty_is_not_learned(): ...  # suggest(None) is None
```

- [ ] **Step 2: Run** `uv run pytest tests/services/categorisation/test_counterparty_memory.py tests/services/categorisation/test_entry_words.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** `words` uses `re.findall(r"[^\W_]+", text.lower())`, keeping words
  of 3+ characters with at least one letter. Memory counts with a `Counter` per name; ties in
  the most frequent subcategory go to the most recently booked.
- [ ] **Step 4: Run** the tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat(categories): counterparty memory with confidence` (Refs: D-049, D-051).

### Task 3: Rule mining

**Files:**
- Create: `src/our_pocket/services/categorisation/rule_proposals.py`
- Test: `tests/services/categorisation/test_rule_proposals.py`

**Interfaces:**
- Consumes: `ConfirmedEntry`, `Rule`, `words` (Task 2).
- Produces: `MIN_ENTRIES = 5`, `MIN_SHARE = Decimal("0.9")`;
  `RuleProposal(word: str, subcategory: str, supporting: int, containing: int)` with
  `as_rule() -> Rule`; `propose_rules(confirmed: Iterable[ConfirmedEntry], decided_words: Collection[str] = (), *, min_entries: int = MIN_ENTRIES, min_share: Decimal = MIN_SHARE) -> list[RuleProposal]`,
  sorted by `supporting` descending, then word.

- [ ] **Step 1: Write the failing tests**

```python
def test_word_in_five_entries_of_one_subcategory_is_proposed():
    entries = [confirmed(f"Frischmarkt {n}", "Groceries") for n in range(5)]
    assert RuleProposal("frischmarkt", "Groceries", 5, 5) in propose_rules(entries)
def test_four_entries_are_not_enough(): ...
def test_word_under_ninety_percent_is_not_proposed(): ...   # 8 Groceries + 1 Delivery with the word → 8/9 = 88.9%, none
def test_intermediary_word_never_proposed_but_reference_word_is():
    entries = [confirmed("PayPal Europe", s, description=f"{m} purchase") for s, m in [("Internet & phone", "vodafone")] * 5 + [("Delivery", "lieferdienst")] * 5]
    proposed = {p.word for p in propose_rules(entries)}
    assert "paypal" not in proposed and {"vodafone", "lieferdienst"} <= proposed
def test_decided_words_are_not_proposed_again(): ...
def test_proposals_never_see_entries_booked_later():
    # time split: built from entries filtered by booking_date < M, a word only in M's entries is absent
```

- [ ] **Step 2: Run** `uv run pytest tests/services/categorisation/test_rule_proposals.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** one pass building `word → Counter[subcategory]` over each entry's
  `words`, then filter by the thresholds.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(categories): propose rules from confirmed entries` (Refs: D-049).

### Task 4: `baseline.suggest`: type, then rule, then memory

**Files:**
- Create: `src/our_pocket/services/categorisation/baseline.py`
- Test: `tests/services/categorisation/test_baseline.py`

**Interfaces:**
- Consumes: Task 2 and 3 types.
- Produces: `TYPE_SUBCATEGORIES: Mapping[str, str]` =
  `{"space_transfer_in": "Between own accounts / spaces", "space_transfer_out": "Between own accounts / spaces", "buy": "Buy", "sell": "Sell", "dividend": "Dividends", "interest": "Interest"}`;
  `suggest(entry: Entry, rules: Sequence[Rule], memory: CounterpartyMemory) -> Suggestion | None`.
  Reasons `"type: buy"`, `"rule: frischmarkt"`.

- [ ] **Step 1: Write the failing tests**

```python
def test_entry_type_wins_over_everything(): ...  # buy with a matching rule → source "type", "Buy", high
def test_rule_wins_over_memory(): ...  # rule says Groceries, memory says Delivery → rule
def test_disagreeing_rules_give_middle_with_better_backed_rule():
    rules = [Rule("frischmarkt", "Groceries", 30), Rule("lieferung", "Delivery", 6)]
    s = suggest(entry("Frischmarkt", "Lieferung 12"), rules, empty_memory)
    assert (s.subcategory, s.confidence) == ("Groceries", "middle")


def test_rule_matches_payment_reference_without_counterparty(): ...  # counterparty None, description "Vodafone ..." → rule
def test_low_memory_is_no_suggestion(): ...  # intermediary → None
def test_nothing_known_is_no_suggestion(): ...
```

- [ ] **Step 2: Run** `uv run pytest tests/services/categorisation/test_baseline.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `suggest`.**
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(categories): suggest from entry type, rules, then memory` (Refs: D-049, D-051).

### Task 5: `ConfirmationService`

**Files:**
- Create: `src/our_pocket/services/categorisation/confirmations.py`
- Modify: `src/our_pocket/services/categorisation/__init__.py`
- Test: `tests/services/categorisation/test_confirmations.py` (db; a fixture commits `synthetic_n26` the way
  `test_household_total_counts_every_space_once` in `tests/services/test_ledger.py` does, then seeds the starter list)

**Interfaces:**
- Consumes: `CategoryService.subcategory_id` (Task 1), `propose_rules` (Task 3), `TYPE_SUBCATEGORIES` (Task 4, `baseline.py`).
- Produces: `ConfirmationRow(entry_id: int, subcategory: str)`;
  `class ConfirmationRefused(ValueError)` with `problems: list[str]` (one per bad row:
  `"entry 123: no such entry"`, `"entry 124: no subcategory 'Groceriez'"`);
  `ConfirmationService(conn)` with
  `confirm(entry_id: int, subcategory: str, *, blind: bool) -> list[RuleProposal]`,
  `confirm_many(rows: Sequence[ConfirmationRow], *, blind: bool) -> int`,
  `confirmed(*, booked_before: date | None = None, blind: bool | None = None) -> list[ConfirmedEntry]`,
  `unconfirmed(*, booked_from: date | None = None, booked_to: date | None = None) -> list[Entry]`
  (oldest first; leaves out entry types in `TYPE_SUBCATEGORIES`).
  `confirm` returns proposals whose word is in this entry's `words`, decided words excluded.

- [ ] **Step 1: Write the failing tests**

```python
def test_confirming_again_replaces_and_updates_blind(conn, ledger):
    service.confirm(entry_id, "Groceries", blind=True)
    service.confirm(entry_id, "Delivery", blind=False)
    [c] = [c for c in service.confirmed() if c.entry_id == entry_id]
    assert (c.subcategory, c.blind) == ("Delivery", False)


def test_one_bad_row_refuses_the_whole_file(conn, ledger):
    with pytest.raises(ConfirmationRefused) as refused:
        service.confirm_many(
            [
                ConfirmationRow(a, "Groceries"),
                ConfirmationRow(b, "Groceriez"),
                ConfirmationRow(999_999, "Groceries"),
            ],
            blind=True,
        )
    assert len(refused.value.problems) == 2 and service.confirmed() == []


def test_booked_before_uses_booking_date_not_confirmation_order(conn, ledger): ...
def test_gold_set_is_blind_confirmations_only(conn, ledger): ...
def test_unconfirmed_leaves_out_confirmed_and_space_transfers(conn, ledger): ...
def test_fifth_confirmation_proposes_the_rule(
    conn, ledger
): ...  # 5 entries of one synthetic shop → proposal on the fifth
```

- [ ] **Step 2: Run** `uv run pytest tests/services/categorisation/test_confirmations.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Upsert with `postgresql.insert(...).on_conflict_do_update` on
  `ledger_entry_id`; `confirm_many` checks every row before writing any.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(categories): confirm entries, blind or not` (Refs: D-050).

### Task 6: `RuleService` and `SuggestionService`

**Files:**
- Create: `src/our_pocket/services/categorisation/rules.py`
- Create: `src/our_pocket/services/categorisation/suggestions.py` (`SuggestionService`)
- Modify: `src/our_pocket/services/categorisation/__init__.py`
- Test: `tests/services/categorisation/test_rules.py`

**Interfaces:**
- Consumes: Tasks 1–5.
- Produces: `RuleService(conn)`: `proposals() -> list[RuleProposal]`,
  `accept(word: str, subcategory: str) -> int` (unconfirmed entries now suggested by this rule),
  `reject(word: str) -> None`, `remove(word: str) -> None` (deletes the row, so the word may be
  proposed again), `accepted() -> list[Rule]` (`supporting` counted from current confirmations).
  `SuggestionService(conn)`: `suggestions(entry_ids: Collection[int]) -> dict[int, Suggestion | None]`;
  a confirmed entry maps to `None`.

- [ ] **Step 1: Write the failing tests** (db, same fixture as Task 5)

```python
def test_accepting_a_rule_suggests_for_matching_unconfirmed_entries(conn, ledger): ...
    # accept returns the count; those entries' suggestions are source "rule", high
def test_accepting_a_rule_never_changes_a_confirmed_entry(conn, ledger): ...
    # entry with the word confirmed as Delivery stays Delivery; its suggestion is None
def test_rejected_word_is_not_proposed_again(conn, ledger): ...
def test_removed_rule_can_be_proposed_again(conn, ledger): ...
def test_rule_results_never_become_confirmations(conn, ledger):
    # after accept, ConfirmationService.confirmed() is unchanged
```

- [ ] **Step 2: Run** `uv run pytest tests/services/categorisation/test_rules.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** `SuggestionService` loads confirmed entries once, builds memory and
  accepted rules once, then calls `baseline.suggest` per entry.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(categories): accept, reject and apply rules` (Refs: D-049, D-051).

### Task 7: CLI: `categories`, `confirm export|import`, `rules`

**Files:**
- Modify: `src/our_pocket/interfaces/cli.py`
- Test: `tests/interfaces/test_cli.py` (uses `shared_connection`, as the existing CLI tests do)

**Interfaces:**
- Consumes: Tasks 1, 5, 6.
- Produces: the commands in the spec's CLI block. Export columns, in order: `entry_id`,
  `booking_date`, `account`, `amount`, `counterparty_name`, `payment_reference`, `subcategory`,
  and `suggestion` last, only with `--with-suggestions`. UTF-8, comma. `--from`/`--to` take
  `YYYY-MM` (first and last day of the month). Import: `blind = "suggestion" not in header`;
  rows with an empty `subcategory` skipped; `ConfirmationRefused` prints every problem and exits 1;
  after a successful import it prints `RuleService.proposals()`. `categories show` counts
  confirmed entries per subcategory from `ConfirmationService.confirmed()`.

- [ ] **Step 1: Write the failing tests**

```python
def test_round_trip_without_suggestions_is_blind(tmp_path, shared_connection, ledger): ...
    # export → fill two rows' subcategory → import → 2 confirmed, both blind
def test_round_trip_with_suggestions_is_not_blind(tmp_path, shared_connection, ledger): ...
def test_import_with_a_bad_subcategory_confirms_nothing_and_names_the_row(...): ...
def test_rules_accept_prints_how_many_entries_turn_green(...): ...
```

- [ ] **Step 2: Run** `uv run pytest tests/interfaces/test_cli.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the subparsers and `cmd_*` functions in the file's existing style.
- [ ] **Step 4: Run.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(cli): confirm entries by CSV and manage rules` (Refs: D-050).

### Task 8: Docs that describe the code, and the full check

**Files:**
- Modify: `docs/architecture.md` (`services/categorisation/` in the layer diagram and module map;
  its pure modules and their contract in the layer table)
- Modify: `PROJECT_PLAN.md` (U24: "to accept a rule offered on an entry I confirm, so entries like
  it turn green | I confirm a merchant once, not every month | V2"; V2 row: categories, confirmations
  and the classical baseline ✅)
- Modify: `README.md` only if it names next steps that this changes (one line at most)

- [ ] **Step 1: Edit the docs.**
- [ ] **Step 2: Run** `make check`. Expected: `all checks passed`.
- [ ] **Step 3: Commit** `docs(categories): architecture and plan for the classical baseline`.

**Mockups (local, not committed, D-044):** after merge, update `docs/mockups/review.html` and
`categories.html` per the spec's Frontend section: the `how` → source table, the blind gold
sample, the rule proposal line, and rules under each subcategory.
