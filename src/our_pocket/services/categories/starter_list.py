"""The list a household starts from (D-041), and the subcategories entry types are set to.
After seeding, members edit the list; these names are not looked up again (D-058)."""

from collections.abc import Mapping

# In display order. Subcategory names are unique across it.
STARTER_LIST: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Housing",
        (
            "Rent",
            "Utilities (power/gas/water)",
            "Internet & phone",
            "Home insurance",
            "Furniture & household",
        ),
    ),
    ("Food", ("Groceries", "Restaurants & cafés", "Delivery")),
    ("Transport", ("Public transport", "Taxi & ride-hailing", "Car & fuel", "Bike")),
    ("Shopping", ("Clothing", "Electronics", "General / online retail")),
    ("Health", ("Pharmacy", "Doctor & therapy", "Health insurance", "Fitness")),
    ("Leisure", ("Entertainment & events", "Hobbies", "Travel & holidays")),
    ("Subscriptions", ("Streaming & media", "Software & cloud", "Memberships")),
    ("Pets", ("Food & supplies", "Vet")),
    ("Admin & fees", ("Bank fees", "Taxes", "Government & fees", "Insurance (other)")),
    ("Gifts & giving", ("Gifts", "Donations")),
    ("Income", ("Salary", "Benefits", "Interest", "Dividends", "Refunds", "Other income")),
    ("Transfers", ("Between own accounts / spaces", "To/from household member")),
    ("Investments", ("Buy", "Sell", "Savings plan")),
)

# Left out of spending (D-041).
NOT_IN_SPENDING = frozenset({"Income", "Transfers", "Investments"})

# Entry types whose subcategory needs no learning, by starter-list name; seeding stores them
# by id in `type_subcategory`. Left out of the backlog and the benchmark (D-050, D-057).
TYPE_SUBCATEGORIES: Mapping[str, str] = {
    "space_transfer_in": "Between own accounts / spaces",
    "space_transfer_out": "Between own accounts / spaces",
    "buy": "Buy",
    "sell": "Sell",
    "dividend": "Dividends",
    "interest": "Interest",
    "tax": "Taxes",
    "tax_adjustment": "Taxes",
    "tax_base": "Taxes",
    "fee": "Bank fees",
}
