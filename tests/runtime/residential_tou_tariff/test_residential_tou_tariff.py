"""residential.tou.tariff 000: the Versant A-1 example, and every axiom proved by mutation."""

from sema.runtime.codec import default_codec
from sema.runtime.types.residential_tou_tariff import ResidentialTouTariff
from tests.runtime.refusal import assert_refused, axioms, example, mutated

EXAMPLE = example("residential.tou.tariff", "000")


def schedule(p: dict, period: str) -> dict:
    return next(s for s in p["Periods"] if s["Period"] == period)


def season(p: dict, name: str) -> dict:
    return next(s for s in p["Seasons"] if s["Name"] == name)


def window(start: str, end: str, days: list[str]) -> dict:
    return {
        "Start": start,
        "End": end,
        "Days": days,
        "TypeName": "gw.tou.window",
        "Version": "000",
    }


def test_every_axiom_has_a_mutation() -> None:
    assert axioms("residential.tou.tariff", "000") == {
        1: [],
        2: [],
        3: [],
        4: ["a", "b"],
        5: ["a", "b"],
        6: [],
        7: [],
    }


def test_versant_a1_round_trips() -> None:
    tariff = ResidentialTouTariff.model_validate(EXAMPLE)
    assert tariff.to_dict() == EXAMPLE
    assert len(tariff.holidays) == 10
    assert len(tariff.delivery_prices) == 6


def test_axiom_1_refuses_a_shoulder_window_over_the_peak() -> None:
    def mutate(p: dict) -> None:
        schedule(p, "Shoulder")["Windows"].append(window("11:00", "13:00", ["Monday"]))

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 1)


def test_axiom_2_refuses_an_off_peak_window() -> None:
    def mutate(p: dict) -> None:
        schedule(p, "OffPeak")["Windows"].append(window("20:00", "23:00", ["Monday"]))

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 2)


def test_axiom_3_refuses_two_entries_for_one_rung() -> None:
    def mutate(p: dict) -> None:
        p["Periods"].append(dict(schedule(p, "OffPeak"), UtilityLabel="Off-Peak Too"))

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 3)


def test_axiom_4_a_refuses_a_gap_at_the_end_of_february() -> None:
    def mutate(p: dict) -> None:
        season(p, "Winter")["End"] = "02-27"

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 4, "a")


def test_axiom_4_b_refuses_seasons_that_overlap() -> None:
    def mutate(p: dict) -> None:
        season(p, "Non-Winter")["Start"] = "02-28"

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 4, "b")


def test_axiom_5_a_refuses_a_missing_price() -> None:
    def mutate(p: dict) -> None:
        p["DeliveryPrices"].pop()

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 5, "a")


def test_axiom_5_a_refuses_a_duplicate_price() -> None:
    def mutate(p: dict) -> None:
        p["DeliveryPrices"].append(dict(p["DeliveryPrices"][0]))

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 5, "a")


def test_axiom_5_b_refuses_a_price_for_a_season_the_tariff_lacks() -> None:
    def mutate(p: dict) -> None:
        p["DeliveryPrices"].append(dict(p["DeliveryPrices"][0], Season="Spring"))

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 5, "b")


def test_axiom_6_refuses_a_fixed_date_that_meets_thanksgiving_some_years() -> None:
    def mutate(p: dict) -> None:
        p["Holidays"].append(
            {
                "Name": "Day of the Moose",
                "MonthDay": "11-26",
                "TypeName": "gregorian.holiday",
                "Version": "000",
            }
        )

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 6)


def test_axiom_7_refuses_an_alias_naming_another_utility() -> None:
    def mutate(p: dict) -> None:
        p["Alias"] = "bhe.a1.home.eco.bonus"

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 7)
