"""words(): what a rule can match in a counterparty name and payment reference."""

from our_pocket.services.categorisation.entry_words import words


def test_words_drop_digits_short_words_and_case():
    # "9a7" contains a letter, so it stays; ids that rare fail rule mining instead.
    assert words("FRISCHMARKT Filiale 0815", "Ref 9A7 Kartenzahlung") == {
        "frischmarkt",
        "filiale",
        "ref",
        "9a7",
        "kartenzahlung",
    }


def test_punctuation_and_umlauts_split_and_stay_whole():
    assert words("Bäckerei Korn GmbH-Zw", "1043/Vodafone_GmbH") == {
        "bäckerei",
        "korn",
        "gmbh",
        "vodafone",
    }


def test_missing_name_and_reference_give_no_words():
    assert words(None, None) == frozenset()
