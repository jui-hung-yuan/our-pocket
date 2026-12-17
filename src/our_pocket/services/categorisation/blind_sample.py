"""Which counterparties Review shows without a suggestion, so their picks are blind and join
the gold set (D-050, D-053). Drawn per counterparty, not per row: a blind row beside rows of the
same counterparty showing their suggestion wouldn't be blind."""

import hashlib

from our_pocket.services.categorisation.counterparty_memory import counterparty_key

# About one counterparty in this many is shown blind within each scope.
BLIND_EVERY = 10


def is_shown_blind(scope: str, counterparty_name: str | None) -> bool:
    """Whether `counterparty_name`'s rows hide their suggestion within `scope` (a batch, or a
    month of the backlog), so a counterparty is blind in some scopes only. Fixed by its inputs,
    so a confirmation knows what the screen showed. Names match as counterparty memory does."""
    digest = hashlib.sha256(f"{scope}\x1f{counterparty_key(counterparty_name)}".encode()).digest()
    return int.from_bytes(digest[:4]) % BLIND_EVERY == 0
