"""ScenarioName on the stream words: present when the source is a scenario,
absent when it is the world, and an older message upgrades without one.
gw.weather.station.gt 001 gains Method and SourceLocator the same way."""

import pytest

from sema.runtime.base import SemaType
from sema.runtime.codec import default_codec
from sema.runtime.types.gw_price_forecast import GwPriceForecast
from sema.runtime.types.gw_weather_forecast import GwWeatherForecast
from sema.runtime.types.gw_weather_observation import GwWeatherObservation
from sema.runtime.types.gw_weather_station_gt import GwWeatherStationGt
from sema.runtime.types.latest_price import LatestPrice
from tests.runtime.refusal import assert_refused, axioms, example, mutated

SCENARIO_WORDS = [
    ("gw.weather.forecast", "002", GwWeatherForecast),
    ("gw.weather.observation", "001", GwWeatherObservation),
    ("gw.price.forecast", "000", GwPriceForecast),
]


def decoded_as[T: SemaType](payload: dict, cls: type[T], *, upgrade: bool) -> T:
    decoded = default_codec.from_dict(payload, auto_upgrade=upgrade)
    assert isinstance(decoded, cls)
    return decoded


@pytest.mark.parametrize("type_name,previous,cls", SCENARIO_WORDS)
def test_the_example_names_its_scenario_and_round_trips(
    type_name: str, previous: str, cls: type[SemaType]
) -> None:
    latest = cls.version_value()
    decoded = decoded_as(example(type_name, latest), cls, upgrade=False)
    assert getattr(decoded, "scenario_name") == "keene.thanksgiving.2026"
    assert decoded_as(decoded.to_dict(), cls, upgrade=False) == decoded


@pytest.mark.parametrize("type_name,previous,cls", SCENARIO_WORDS)
def test_a_message_from_the_world_has_no_scenario(
    type_name: str, previous: str, cls: type[SemaType]
) -> None:
    def mutate(p: dict) -> None:
        del p["ScenarioName"]

    payload = mutated(example(type_name, cls.version_value()), mutate)
    decoded = decoded_as(payload, cls, upgrade=False)
    assert getattr(decoded, "scenario_name") is None
    assert "ScenarioName" not in decoded.to_dict()


@pytest.mark.parametrize("type_name,previous,cls", SCENARIO_WORDS)
def test_the_previous_version_upgrades_without_a_scenario(
    type_name: str, previous: str, cls: type[SemaType]
) -> None:
    upgraded = decoded_as(example(type_name, previous), cls, upgrade=True)
    assert getattr(upgraded, "scenario_name") is None


def test_latest_price_names_its_scenario() -> None:
    decoded = decoded_as(example("latest.price", "002"), LatestPrice, upgrade=False)
    assert decoded.scenario_name == "keene.thanksgiving.2026"


def test_a_station_minted_before_001_upgrades_with_no_method() -> None:
    upgraded = decoded_as(
        example("gw.weather.station.gt", "000"), GwWeatherStationGt, upgrade=True
    )
    assert upgraded.method is None
    assert upgraded.source_locator is None
    current = decoded_as(
        example("gw.weather.station.gt", "001"), GwWeatherStationGt, upgrade=False
    )
    assert current.method == "api.weather.gov.station.latest"
    assert current.source_locator == "KMLT"


def test_gw_price_forecast_001_axioms_each_have_a_mutation() -> None:
    assert axioms("gw.price.forecast", "001") == {1: ["a", "b", "c"], 2: [], 3: []}


@pytest.mark.parametrize(
    "type_name,version,axiom",
    [("gw.price.forecast", "001", 3), ("latest.price", "002", 4)],
)
def test_a_message_from_the_w_universe_may_not_name_a_scenario(
    type_name: str, version: str, axiom: int
) -> None:
    def to_world(p: dict) -> None:
        p["FromGNodeAlias"] = (
            "w" + p["FromGNodeAlias"][p["FromGNodeAlias"].index(".") :]
        )

    assert_refused(default_codec, mutated(example(type_name, version), to_world), axiom)

    def to_world_without_scenario(p: dict) -> None:
        to_world(p)
        del p["ScenarioName"]

    default_codec.from_dict(
        mutated(example(type_name, version), to_world_without_scenario),
        auto_upgrade=False,
    )
