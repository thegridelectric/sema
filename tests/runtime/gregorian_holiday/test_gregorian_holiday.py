"""gregorian.holiday 000: one rule form per holiday, proved by mutation of the examples."""

import yaml

from sema.runtime.codec import default_codec
from sema.runtime.types.gregorian_holiday import GregorianHoliday
from tests.runtime.refusal import TYPES_DIR, assert_refused, axioms, example, mutated

FIXED = example("gregorian.holiday", "000")


def ordinal_example() -> dict:
    schema = yaml.safe_load((TYPES_DIR / "gregorian.holiday" / "000.yaml").read_text())
    import json

    return json.loads(schema["examples"][1])


def test_every_axiom_has_a_mutation() -> None:
    assert axioms("gregorian.holiday", "000") == {1: ["a", "b"]}


def test_both_forms_round_trip() -> None:
    assert GregorianHoliday.model_validate(FIXED).to_dict() == FIXED
    ordinal = ordinal_example()
    assert GregorianHoliday.model_validate(ordinal).to_dict() == ordinal


def test_axiom_1_a_refuses_both_forms_at_once() -> None:
    def mutate(p: dict) -> None:
        p.update({"Month": 12, "Weekday": "Friday", "Ordinal": 5})

    assert_refused(default_codec, mutated(FIXED, mutate), 1, "a")


def test_axiom_1_a_refuses_neither_form() -> None:
    def mutate(p: dict) -> None:
        del p["MonthDay"]

    assert_refused(default_codec, mutated(FIXED, mutate), 1, "a")


def test_axiom_1_b_refuses_a_partial_triple() -> None:
    def mutate(p: dict) -> None:
        del p["Ordinal"]

    assert_refused(default_codec, mutated(ordinal_example(), mutate), 1, "b")
