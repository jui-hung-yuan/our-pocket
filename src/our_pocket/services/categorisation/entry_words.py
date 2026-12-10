"""The words a rule can match in an entry's counterparty name and payment reference."""

import re

_WORD = re.compile(r"[^\W_]+")


def words(counterparty_name: str | None, description: str | None) -> frozenset[str]:
    """Lowercased words of 3+ characters with at least one letter. Amounts and ids made of
    digits drop out here; ids with letters are too rare to become rules."""
    text = f"{counterparty_name or ''} {description or ''}".lower()
    return frozenset(
        word
        for word in _WORD.findall(text)
        if len(word) >= 3 and any(character.isalpha() for character in word)
    )
