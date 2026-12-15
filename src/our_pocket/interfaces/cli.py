"""our-pocket command line.

our-pocket account add "TR Depot" --institution trade_republic --owner Alex
our-pocket import data/synthetic/trade_republic/transactions_seed42.csv --account "TR Depot"
our-pocket account add "N26 Main" --institution n26 --owner Alex --export-name "Alex Example"
our-pocket import data/synthetic/n26/main_seed42.csv --account "N26 Main"   # one file per space
our-pocket batch show 1
our-pocket batch commit 1 --accept-warnings
our-pocket ledger --account "TR Depot"
our-pocket reconcile data/raw/trade_republic/app_2026-11-24.json   # ledger vs the app
our-pocket synth fixtures          # regenerate everything under data/synthetic/
our-pocket categories seed         # D-041's starter list
our-pocket confirm export data/confirm.csv --from 2025-01 --to 2025-06
our-pocket confirm import data/confirm.csv   # after filling the subcategory column
our-pocket rules accept market Groceries
"""

import argparse
import calendar
import csv
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy.exc import IntegrityError

from our_pocket.db import get_engine
from our_pocket.db.schema import DEFAULT_HOUSEHOLD
from our_pocket.etl.extract import ExtractionError
from our_pocket.etl.load import BatchError, BatchReport, BatchStore
from our_pocket.etl.pipeline import ImportPipeline
from our_pocket.services import (
    AccountNotFound,
    AccountService,
    AppSnapshot,
    Institution,
    LedgerService,
    Reconciliation,
    ReconciliationService,
)
from our_pocket.services.categories import (
    CategoryService,
    HouseholdNotFound,
    SubcategoryNotFound,
)
from our_pocket.services.categorisation import (
    ConfirmationRefused,
    ConfirmationRow,
    ConfirmationService,
    RuleService,
    SuggestionService,
)
from our_pocket.services.categorisation.rule_proposals import RuleProposal
from our_pocket.synthetic import FIXTURES, write_fixtures
from our_pocket.synthetic import trade_republic as synth_tr


def _print_report(report: BatchReport, *, max_flags: int) -> None:
    schema = (
        f"{report.schema_id} v{report.schema_version} (parser {report.parser_version})"
        if report.schema_id
        else "unknown"
    )
    print(f"batch {report.batch_id}  [{report.status}]  {report.file_name} -> {report.account}")
    print(f"  schema:     {schema}")
    print(f"  rows:       {report.row_count} ({report.duplicate_count} already in ledger)")
    counts = ", ".join(f"{n} {s}" for s, n in sorted(report.flag_counts.items())) or "none"
    print(f"  flags:      {counts}")
    by_code = Counter((f["severity"], f["code"]) for f in report.flags)
    for (severity, code), n in sorted(by_code.items()):
        print(f"    {severity:<7} {code:<28} x{n}")
    shown = [f for f in report.flags if f["severity"] != "info"][:max_flags]
    for f in shown:
        where = f"line {f['line_number']}" if f["line_number"] else "file"
        print(f"    - {where}: [{f['code']}] {f['message']}")
    if report.status == "staged":
        if report.errors:
            print("  next: fix the export and re-import, or `batch reject`")
        elif report.warnings:
            print(
                f"  next: review warnings, then `batch commit {report.batch_id} --accept-warnings`"
            )
        else:
            print(f"  next: `batch commit {report.batch_id}`")


def cmd_account_add(args: argparse.Namespace) -> None:
    with get_engine().begin() as conn:
        account = AccountService(conn).add(
            args.name,
            args.institution,
            owner=args.owner,
            household_name=args.household,
            export_account_name=args.export_name,
        )
    print(f"account {account.id} {account.name!r} created")


def cmd_import(args: argparse.Namespace) -> None:
    engine = get_engine()
    with engine.begin() as conn:
        batch_id = ImportPipeline(conn).run_path(
            Path(args.file), AccountService(conn).get(args.account)
        )
    with engine.connect() as conn:
        _print_report(BatchStore(conn).report(batch_id), max_flags=args.max_flags)


def cmd_batch_show(args: argparse.Namespace) -> None:
    with get_engine().connect() as conn:
        _print_report(BatchStore(conn).report(args.batch_id), max_flags=args.max_flags)


def cmd_batch_commit(args: argparse.Namespace) -> None:
    with get_engine().begin() as conn:
        result = BatchStore(conn).commit(args.batch_id, accept_warnings=args.accept_warnings)
    print(
        f"batch {result.batch_id} committed: {result.inserted} ledger entries, "
        f"{result.skipped_duplicates} duplicates skipped"
    )


def cmd_batch_reject(args: argparse.Namespace) -> None:
    with get_engine().begin() as conn:
        BatchStore(conn).reject(args.batch_id, args.reason)
    print(f"batch {args.batch_id} rejected")


def cmd_ledger(args: argparse.Namespace) -> None:
    with get_engine().connect() as conn:
        account_id = None if args.account is None else AccountService(conn).get(args.account).id
        ledger = LedgerService(conn)
        totals = ledger.totals_by_type(account_id)
        taxes = ledger.taxes(account_id)
        held = ledger.positions(account_id)
    print(f"{'entry type':<16}{'count':>7}{'cash effect':>16}")
    for entry_type, (n, cash) in totals.items():
        print(f"{entry_type:<16}{n:>7}{'—' if cash is None else f'{cash:,.2f}':>16}")
    print(f"\n{'tax by type':<16}{'count':>7}{'tax':>16}")
    for entry_type, (n, tax) in taxes.items():
        print(f"{entry_type:<16}{n:>7}{tax:>16,.2f}")
    net = sum((tax for _, tax in taxes.values()), Decimal(0))
    print(f"{'net':<23}{net:>16,.2f}  (negative = paid, positive = refunded)")
    print(f"\npositions ({len(held)})")
    for isin, qty in held.items():
        print(f"  {isin}  {qty.normalize():f}")


def _number(value: Decimal | None) -> str:
    return "—" if value is None else f"{value.normalize():,f}"


def _print_reconciliation(result: Reconciliation) -> None:
    snapshot, cash = result.snapshot, result.cash
    print(f"{snapshot.account!r}: ledger entries booked up to {snapshot.as_of} vs the app")
    if result.positions:
        print(f"\n{'position':<14}{'ledger':>16}{'app':>16}{'difference':>16}")
        for p in result.positions:
            verdict = "ok" if p.matches else "MISMATCH"
            print(
                f"{p.isin:<14}{_number(p.ledger):>16}{_number(p.app):>16}"
                f"{_number(p.difference):>16}  {verdict}"
            )
    print(f"\n{'cash':<14}{'ledger':>16}{'app':>16}{'difference':>16}")
    verdict = "ok" if cash.matches else "MISMATCH"
    print(
        f"{'':<14}{cash.ledger.known:>16,.2f}{cash.app:>16,.2f}{cash.difference:>16,.2f}  {verdict}"
    )
    if cash.ledger.unverified_entries:
        count = cash.ledger.unverified_entries
        print(
            f"  left out: {count} {'entry' if count == 1 else 'entries'} with unverified cash "
            f"meaning, amount {cash.ledger.unverified_amount:,.2f}"
        )
        if cash.matches_if_unverified_is_cash:
            print("  counting their amount as cash closes the gap: they move cash")
        elif cash.matches:
            print("  the cash matches without them: they move no cash")
    print("\nresult: " + ("matches" if result.matches else "differs"))


def cmd_reconcile(args: argparse.Namespace) -> None:
    snapshot = AppSnapshot.from_json(Path(args.snapshot).read_text())
    with get_engine().connect() as conn:
        result = ReconciliationService(conn).reconcile(snapshot)
    _print_reconciliation(result)
    if not result.matches:
        sys.exit(1)


def cmd_synth_fixtures(args: argparse.Namespace) -> None:
    for path in write_fixtures(Path(args.root)):
        print(f"wrote {path}")


def cmd_synth_tr(args: argparse.Namespace) -> None:
    export = synth_tr.generate(seed=args.seed, months=args.months)
    export.write_csv(Path(args.out))
    print(f"wrote {len(export.rows)} rows to {args.out}")


# --- categories, confirmations and rules (D-049, D-050) -------------------------------

EXPORT_COLUMNS = (
    "entry_id",
    "booking_date",
    "account",
    "amount",
    "counterparty_name",
    "payment_reference",
    "subcategory",
)


def _month(value: str) -> tuple[int, int]:
    """`YYYY-MM` as (year, month)."""
    try:
        year, month = (int(part) for part in value.split("-"))
        date(year, month, 1)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a month (YYYY-MM): {value!r}") from None
    return year, month


def _print_proposals(proposals: list[RuleProposal], names: dict[int, str]) -> None:
    if not proposals:
        return
    print("rule proposals (accept with `rules accept WORD SUBCATEGORY`):")
    for proposal in proposals:
        print(
            f"  {proposal.word} → {names[proposal.subcategory_id]}"
            f"  ({proposal.supporting} of {proposal.containing})"
        )


def cmd_categories_seed(args: argparse.Namespace) -> None:
    with get_engine().begin() as conn:
        added = CategoryService(conn).add_starter_list(args.household)
    print(f"{added} categories and subcategories added")


def cmd_categories_show(args: argparse.Namespace) -> None:
    with get_engine().connect() as conn:
        tree = CategoryService(conn).tree(args.household)
        counts = Counter(c.subcategory_id for c in ConfirmationService(conn).confirmed())
    for node in tree:
        print(node.name)
        for child in node.subcategories:
            print(f"  {child.name:<34}{counts[child.subcategory_id]:>6}")


def cmd_confirm_export(args: argparse.Namespace) -> None:
    booked_from = booked_to = None
    if args.from_month:
        year, month = args.from_month
        booked_from = date(year, month, 1)
    if args.to_month:
        year, month = args.to_month
        booked_to = date(year, month, calendar.monthrange(year, month)[1])
    with get_engine().connect() as conn:
        entries = ConfirmationService(conn).unconfirmed(
            booked_from=booked_from, booked_to=booked_to
        )
        suggestions = (
            SuggestionService(conn).suggestions([e.entry_id for e in entries])
            if args.with_suggestions
            else {}
        )
        names = CategoryService(conn).subcategory_names() if args.with_suggestions else {}
    header = [*EXPORT_COLUMNS, "suggestion"] if args.with_suggestions else list(EXPORT_COLUMNS)
    # A half-filled file is a member's work; don't lose it to a second export.
    if Path(args.file).exists() and not args.force:
        raise FileExistsError(f"{args.file} already exists; use --force to overwrite it")
    with Path(args.file).open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        for entry in entries:
            row = [
                entry.entry_id,
                entry.booking_date.isoformat(),
                entry.account,
                entry.amount,
                entry.counterparty_name or "",
                entry.description or "",
                "",
            ]
            if args.with_suggestions:
                suggestion = suggestions.get(entry.entry_id)
                row.append(
                    ""
                    if suggestion is None
                    else f"{names[suggestion.subcategory_id]} · {suggestion.source}"
                    f" · {suggestion.confidence}"
                )
            writer.writerow(row)
    blind = "" if args.with_suggestions else ", blind"
    print(f"{len(entries)} unconfirmed entries written to {args.file}{blind}")


def cmd_confirm_import(args: argparse.Namespace) -> None:
    with Path(args.file).open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        columns = reader.fieldnames or []
        if not {"entry_id", "subcategory"} <= set(columns):
            raise ValueError(
                f"{args.file} needs the columns entry_id, subcategory (comma-separated, "
                "as `confirm export` writes them)"
            )
        blind = "suggestion" not in columns
        with get_engine().connect() as conn:
            ids = {name: i for i, name in CategoryService(conn).subcategory_names().items()}
        rows = []
        problems = []
        for row in reader:
            subcategory_name = (row["subcategory"] or "").strip()
            if not subcategory_name:
                continue
            entry_id = (row["entry_id"] or "").strip()
            if not entry_id.isdigit():
                problems.append(f"line {reader.line_num}: entry_id {entry_id!r} is not a number")
                continue
            if subcategory_name not in ids:
                problems.append(f"entry {entry_id}: no subcategory {subcategory_name!r}")
                continue
            rows.append(ConfirmationRow(int(entry_id), ids[subcategory_name]))
    try:
        if problems:
            raise ConfirmationRefused(problems)
        with get_engine().begin() as conn:
            confirmed = ConfirmationService(conn).confirm_many(rows, blind=blind)
    except ConfirmationRefused as refused:
        print("error: nothing confirmed:", file=sys.stderr)
        for problem in refused.problems:
            print(f"  {problem}", file=sys.stderr)
        sys.exit(1)
    print(f"{confirmed} entries confirmed, {'blind' if blind else 'not blind'}")
    with get_engine().connect() as conn:
        _print_proposals(RuleService(conn).proposals(), {v: k for k, v in ids.items()})


def cmd_rules_proposals(args: argparse.Namespace) -> None:
    with get_engine().connect() as conn:
        proposals = RuleService(conn).proposals()
        names = CategoryService(conn).subcategory_names()
    _print_proposals(proposals, names)
    if not proposals:
        print("no rule proposals")


def cmd_rules_accept(args: argparse.Namespace) -> None:
    with get_engine().begin() as conn:
        subcategory_id = CategoryService(conn).subcategory_id(args.subcategory)
        suggested = RuleService(conn).accept(args.word, subcategory_id)
    print(
        f"rule {args.word.lower()} → {args.subcategory}: "
        f"{suggested} unconfirmed entries now suggested as {args.subcategory}"
    )


def cmd_rules_reject(args: argparse.Namespace) -> None:
    with get_engine().begin() as conn:
        RuleService(conn).reject(args.word)
    print(f"{args.word.lower()} won't be proposed again")


def cmd_rules_remove(args: argparse.Namespace) -> None:
    with get_engine().begin() as conn:
        RuleService(conn).remove(args.word)
    print(f"rule {args.word.lower()} removed")


def cmd_rules_list(args: argparse.Namespace) -> None:
    with get_engine().connect() as conn:
        rules = RuleService(conn).accepted()
        names = CategoryService(conn).subcategory_names()
    for rule in rules:
        print(f"{rule.word} → {names[rule.subcategory_id]}  ({rule.supporting} confirmed)")
    if not rules:
        print("no rules")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="our-pocket", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(required=True)

    account_parser = sub.add_parser("account", help="manage accounts").add_subparsers(required=True)
    add = account_parser.add_parser("add", help="create an account")
    add.add_argument("name")
    add.add_argument(
        "--institution",
        required=True,
        type=Institution,
        choices=AccountService.supported_institutions(),
    )
    whose = add.add_mutually_exclusive_group(required=True)
    whose.add_argument("--owner", help="person owning the account")
    whose.add_argument("--joint", action="store_true", help="shared by the household")
    add.add_argument("--household", default=DEFAULT_HOUSEHOLD)
    add.add_argument(
        "--export-name",
        help="the account's name inside the export (N26: the `Account Name` column)",
    )
    add.set_defaults(func=cmd_account_add)

    imp = sub.add_parser("import", help="stage a file as a new import batch")
    imp.add_argument("file")
    imp.add_argument("--account", required=True, help="account to import into")
    imp.add_argument("--max-flags", type=int, default=20)
    imp.set_defaults(func=cmd_import)

    batch = sub.add_parser("batch", help="review, commit or reject a batch").add_subparsers(
        required=True
    )
    show = batch.add_parser("show")
    show.add_argument("batch_id", type=int)
    show.add_argument("--max-flags", type=int, default=50)
    show.set_defaults(func=cmd_batch_show)
    commit = batch.add_parser("commit")
    commit.add_argument("batch_id", type=int)
    commit.add_argument("--accept-warnings", action="store_true")
    commit.set_defaults(func=cmd_batch_commit)
    reject = batch.add_parser("reject")
    reject.add_argument("batch_id", type=int)
    reject.add_argument("--reason", required=True)
    reject.set_defaults(func=cmd_batch_reject)

    led = sub.add_parser("ledger", help="summarise committed entries")
    led.add_argument("--account")
    led.set_defaults(func=cmd_ledger)

    rec = sub.add_parser("reconcile", help="compare the ledger with numbers from the app")
    rec.add_argument("snapshot", help="JSON: account, as_of, cash, optional positions")
    rec.set_defaults(func=cmd_reconcile)

    categories = sub.add_parser(
        "categories", help="the categories entries are confirmed against"
    ).add_subparsers(required=True)
    seed = categories.add_parser("seed", help="add the starter list (D-041)")
    seed.add_argument("--household", default=DEFAULT_HOUSEHOLD)
    seed.set_defaults(func=cmd_categories_seed)
    show = categories.add_parser("show", help="categories, with confirmed entries per subcategory")
    show.add_argument("--household", default=DEFAULT_HOUSEHOLD)
    show.set_defaults(func=cmd_categories_show)

    confirm = sub.add_parser(
        "confirm", help="confirm entries' subcategories through a CSV"
    ).add_subparsers(required=True)
    export = confirm.add_parser("export", help="write unconfirmed entries to fill in")
    export.add_argument("file", help="keep it under data/: it holds real entries")
    export.add_argument("--from", dest="from_month", type=_month, help="YYYY-MM")
    export.add_argument("--to", dest="to_month", type=_month, help="YYYY-MM")
    export.add_argument(
        "--with-suggestions",
        action="store_true",
        help="add a suggestion column; confirmations from the file are then not blind",
    )
    export.add_argument("--force", action="store_true", help="overwrite an existing file")
    export.set_defaults(func=cmd_confirm_export)
    load = confirm.add_parser("import", help="confirm every row with a subcategory filled in")
    load.add_argument("file")
    load.set_defaults(func=cmd_confirm_import)

    rules = sub.add_parser("rules", help="accept or reject proposed rules").add_subparsers(
        required=True
    )
    rules.add_parser("proposals").set_defaults(func=cmd_rules_proposals)
    accept = rules.add_parser("accept")
    accept.add_argument("word")
    accept.add_argument("subcategory")
    accept.set_defaults(func=cmd_rules_accept)
    reject_rule = rules.add_parser("reject")
    reject_rule.add_argument("word")
    reject_rule.set_defaults(func=cmd_rules_reject)
    remove = rules.add_parser("remove")
    remove.add_argument("word")
    remove.set_defaults(func=cmd_rules_remove)
    rules.add_parser("list").set_defaults(func=cmd_rules_list)

    synth = sub.add_parser("synth", help="generate synthetic exports").add_subparsers(required=True)
    fixtures = synth.add_parser(
        "fixtures", help=f"regenerate the {len(FIXTURES)} committed synthetic file(s)"
    )
    fixtures.add_argument("--root", default=".")
    fixtures.set_defaults(func=cmd_synth_fixtures)
    tr = synth.add_parser("trade-republic", help="write one export with any seed")
    tr.add_argument("--out", required=True)
    tr.add_argument("--seed", type=int, default=42)
    tr.add_argument("--months", type=int, default=14)
    tr.set_defaults(func=cmd_synth_tr)
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except IntegrityError as exc:
        print(f"error: {exc.orig}", file=sys.stderr)
        sys.exit(1)
    except (
        BatchError,
        AccountNotFound,
        HouseholdNotFound,
        SubcategoryNotFound,
        ExtractionError,
        ValueError,
        OSError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
