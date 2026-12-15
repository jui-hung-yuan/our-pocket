"""Rules a member accepts or rejects from the app's proposals (D-049). A rejected word is
kept so it isn't proposed again; removing a rule forgets the word."""

from sqlalchemy import Connection, delete, func, select
from sqlalchemy.dialects.postgresql import insert

from our_pocket.db.schema import DEFAULT_HOUSEHOLD, category_rule
from our_pocket.services.categorisation.categories import CategoryService
from our_pocket.services.categorisation.confirmations import ConfirmationService
from our_pocket.services.categorisation.models import Rule
from our_pocket.services.categorisation.rule_proposals import RuleProposal, propose_rules
from our_pocket.services.categorisation.suggestions import SuggestionService, accepted_rules


class RuleNotProposed(ValueError):
    """Only a current proposal can be accepted: no rule is written by hand (D-049)."""


class RuleService:
    """What a member decides about rule proposals, and the accepted rules that follow."""

    def __init__(self, conn: Connection, household_name: str = DEFAULT_HOUSEHOLD) -> None:
        self.conn = conn
        self.household_name = household_name
        self.categories = CategoryService(conn)

    def proposals(self) -> list[RuleProposal]:
        """Current rule proposals from every confirmed entry, most supporting entries first.
        Words already accepted or rejected are left out. Worked out on each call, never
        stored."""
        decided = set(self.conn.execute(select(category_rule.c.word)).scalars())
        return propose_rules(ConfirmationService(self.conn).confirmed(), decided)

    def accept(self, word: str, subcategory_id: int) -> int:
        """Accept word → subcategory; returns how many unconfirmed entries it now suggests
        that subcategory for."""
        word = word.lower()
        if not any(
            proposal.word == word and proposal.subcategory_id == subcategory_id
            for proposal in self.proposals()
        ):
            raise RuleNotProposed(
                f"{word!r} is not a rule proposal for that subcategory; see `rules proposals`"
            )
        self._decide(word, subcategory_id)
        unconfirmed = ConfirmationService(self.conn).unconfirmed()
        suggestions = SuggestionService(self.conn, self.household_name).suggestions(
            [e.entry_id for e in unconfirmed]
        )
        return sum(
            1
            for suggestion in suggestions.values()
            if suggestion is not None
            and suggestion.source == "rule"
            and suggestion.subcategory_id == subcategory_id
            and suggestion.reason == f"rule: {word}"
        )

    def reject(self, word: str) -> None:
        """Never propose `word` again (any case). Rejecting an accepted rule ends it: the
        entries it turned green lose that suggestion. A word not yet proposed can be rejected
        ahead of time. Confirmations are never touched."""
        self._decide(word.lower(), None)

    def remove(self, word: str) -> None:
        """Forget the decision about `word`, accepted or rejected, so it can be proposed
        again once confirmations support it. Removing an accepted rule takes back its
        suggestions; a word with no decision is ignored. Confirmations are never touched."""
        self.conn.execute(
            delete(category_rule).where(
                category_rule.c.household_id == self._household_id(),
                category_rule.c.word == word.lower(),
            )
        )

    def accepted(self) -> list[Rule]:
        """Accepted rules, each with the confirmed entries that back it."""
        return accepted_rules(self.conn, ConfirmationService(self.conn).confirmed())

    def _decide(self, word: str, subcategory_id: int | None) -> None:
        status = "rejected" if subcategory_id is None else "accepted"
        statement = insert(category_rule).values(
            household_id=self._household_id(),
            word=word,
            subcategory_id=subcategory_id,
            status=status,
        )
        self.conn.execute(
            statement.on_conflict_do_update(
                index_elements=[category_rule.c.household_id, category_rule.c.word],
                set_={
                    "subcategory_id": statement.excluded.subcategory_id,
                    "status": statement.excluded.status,
                    "decided_at": func.now(),
                },
            )
        )

    def _household_id(self) -> int:
        return self.categories.household_id(self.household_name)
