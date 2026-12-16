import json
from pathlib import Path

from sema.runtime.codec import default_codec
from sema.runtime.types.pico_btu_meter_component_gt import PicoBtuMeterComponentGt
from tests.runtime.refusal import assert_refused, axioms, example, mutated

EXAMPLE = example("pico.btu.meter.component.gt", "000")


def _load_fixture(name: str) -> dict:
    fixture = Path(__file__).parent / "fixtures" / "v000" / name
    return json.loads(fixture.read_text())


def test_default_loads() -> None:
    decoded = default_codec.from_dict(_load_fixture("default.json"))

    assert isinstance(decoded, PicoBtuMeterComponentGt)
    assert decoded.read_ct is False


def test_ct_on_loads() -> None:
    decoded = default_codec.from_dict(_load_fixture("ct_on.json"))

    assert isinstance(decoded, PicoBtuMeterComponentGt)
    assert decoded.read_ct is True
    assert decoded.ct_burden_ohms == 470


def test_every_axiom_has_a_mutation() -> None:
    assert axioms("pico.btu.meter.component.gt", "000") == {1: [], 2: [], 3: []}


def test_axiom_1_refuses_read_ct_without_ct_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadCt"] = True

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 1)


def test_axiom_2_refuses_mains_hz_other_than_50_or_60() -> None:
    fixture = _load_fixture("ct_on.json")
    fixture["MainsHz"] = 400

    assert_refused(default_codec, fixture, 2)


def test_axiom_3_refuses_read_temps_without_a_temperature_field() -> None:
    def mutate(p: dict) -> None:
        del p["ThermistorBeta"]

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 3)


def test_axiom_3_refuses_read_temps_false_with_temperature_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadTemps"] = False

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 3)


def test_a_flow_only_meter_names_no_thermistors() -> None:
    def mutate(p: dict) -> None:
        p["ReadTemps"] = False
        for k in (
            "HotChannelName",
            "ColdChannelName",
            "TempCalcMethod",
            "ThermistorBeta",
            "AsyncCaptureDeltaCelsiusX100",
        ):
            del p[k]

    decoded = default_codec.from_dict(mutated(EXAMPLE, mutate))
    assert isinstance(decoded, PicoBtuMeterComponentGt)
    assert decoded.hot_channel_name is None
