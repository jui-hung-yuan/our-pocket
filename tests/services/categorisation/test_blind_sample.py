"""The blind draw: what decides which picks reach the gold set (D-050, D-053)."""

from our_pocket.services.categorisation.blind_sample import is_shown_blind

NAMES = [f"Example Shop {i}" for i in range(2000)]


def test_about_one_counterparty_in_ten():
    blind = sum(is_shown_blind("month:2026-11", name) for name in NAMES)
    assert 150 <= blind <= 250


def test_a_name_is_drawn_as_memory_matches_it():
    for name in NAMES[:200]:
        assert is_shown_blind("batch:7", name) == is_shown_blind("batch:7", f"  {name.upper()} ")


def test_each_scope_draws_again():
    by_scope = [{n for n in NAMES if is_shown_blind(scope, n)} for scope in ("batch:7", "batch:8")]
    # Independent draws of ~10% share ~1% of names; the same draw would share all of them.
    assert len(by_scope[0] & by_scope[1]) < len(by_scope[0]) / 3
