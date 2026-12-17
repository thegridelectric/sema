import json
from pathlib import Path

import pytest

from sema.runtime.base import UpgradeRequiresContext
from sema.runtime.codec import default_codec
from sema.runtime.types.old_versions.pico_btu_meter_component_gt_000 import (
    PicoBtuMeterComponentGt000,
)
from sema.runtime.types.pico_btu_meter_component_gt import PicoBtuMeterComponentGt
from tests.runtime.refusal import assert_refused, axioms, example, mutated

EXAMPLE = example("pico.btu.meter.component.gt", "000")


def _load_fixture(name: str) -> dict:
    fixture = Path(__file__).parent / "fixtures" / "v000" / name
    return json.loads(fixture.read_text())


def test_default_loads() -> None:
    decoded = default_codec.from_dict(_load_fixture("default.json"), auto_upgrade=False)

    assert isinstance(decoded, PicoBtuMeterComponentGt000)
    assert decoded.read_ct_voltage is False


def test_ct_on_loads() -> None:
    decoded = default_codec.from_dict(_load_fixture("ct_on.json"), auto_upgrade=False)

    assert isinstance(decoded, PicoBtuMeterComponentGt000)
    assert decoded.read_ct_voltage is True


def test_every_axiom_has_a_mutation() -> None:
    assert axioms("pico.btu.meter.component.gt", "000") == {1: [], 2: []}


def test_axiom_1_refuses_read_ct_voltage_without_ct_volts_delta() -> None:
    def mutate(p: dict) -> None:
        p["ReadCtVoltage"] = True
        p["CtChannelName"] = "hp-ct-volts"

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 1)


def test_axiom_2_refuses_read_ct_voltage_without_ct_channel_name() -> None:
    def mutate(p: dict) -> None:
        p["ReadCtVoltage"] = True
        p["AsyncCaptureDeltaCtVoltsX100"] = 50

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 2)


# --- 001: three independent sensor groups --------------------------------

EXAMPLE_001 = example("pico.btu.meter.component.gt", "001")

FLOW_KEYS = (
    "FlowChannelName",
    "SendHz",
    "FlowMeterType",
    "HzCalcMethod",
    "GpmFromHzMethod",
    "GallonsPerPulse",
    "AsyncCaptureDeltaGpmX100",
)
TEMP_KEYS = (
    "HotChannelName",
    "ColdChannelName",
    "TempCalcMethod",
    "ThermistorBeta",
    "AsyncCaptureDeltaCelsiusX100",
)


def _load_fixture_001(name: str) -> dict:
    fixture = Path(__file__).parent / "fixtures" / "v001" / name
    return json.loads(fixture.read_text())


def test_v001_default_loads() -> None:
    decoded = default_codec.from_dict(_load_fixture_001("default.json"))

    assert isinstance(decoded, PicoBtuMeterComponentGt)
    assert decoded.read_flow is True and decoded.read_temps is True
    assert decoded.read_ct is False


def test_v001_ct_on_names_the_ct() -> None:
    decoded = default_codec.from_dict(_load_fixture_001("ct_on.json"))

    assert isinstance(decoded, PicoBtuMeterComponentGt)
    assert decoded.read_ct is True
    assert decoded.ct_device_type == "YhdcSct006"
    assert decoded.ct_ratio == 800


def test_v001_a_remote_ct_reads_neither_flow_nor_temps() -> None:
    decoded = default_codec.from_dict(_load_fixture_001("remote_ct_only.json"))

    assert isinstance(decoded, PicoBtuMeterComponentGt)
    assert decoded.read_flow is False and decoded.read_temps is False
    assert decoded.flow_channel_name is None and decoded.hot_channel_name is None


def test_v001_every_axiom_has_a_mutation() -> None:
    assert axioms("pico.btu.meter.component.gt", "001") == {
        1: [],
        2: [],
        3: [],
        4: [],
        5: [],
    }


def test_v001_axiom_1_refuses_read_ct_without_ct_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadCt"] = True

    assert_refused(default_codec, mutated(EXAMPLE_001, mutate), 1)


def test_v001_axiom_1_refuses_a_ct_without_its_device_type() -> None:
    fixture = _load_fixture_001("ct_on.json")
    del fixture["CtDeviceType"]

    assert_refused(default_codec, fixture, 1)


def test_v001_axiom_2_refuses_mains_hz_other_than_50_or_60() -> None:
    fixture = _load_fixture_001("ct_on.json")
    fixture["MainsHz"] = 400

    assert_refused(default_codec, fixture, 2)


def test_v001_axiom_3_refuses_read_temps_false_with_temperature_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadTemps"] = False

    assert_refused(default_codec, mutated(EXAMPLE_001, mutate), 3)


def test_v001_axiom_4_refuses_read_flow_false_with_flow_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadFlow"] = False

    assert_refused(default_codec, mutated(EXAMPLE_001, mutate), 4)


def test_v001_axiom_4_refuses_read_flow_without_gallons_per_pulse() -> None:
    def mutate(p: dict) -> None:
        del p["GallonsPerPulse"]

    assert_refused(default_codec, mutated(EXAMPLE_001, mutate), 4)


def test_v001_axiom_5_refuses_a_pico_that_reads_nothing() -> None:
    def mutate(p: dict) -> None:
        p["ReadFlow"] = False
        p["ReadTemps"] = False
        for k in FLOW_KEYS + TEMP_KEYS:
            del p[k]

    assert_refused(default_codec, mutated(EXAMPLE_001, mutate), 5)


def test_v000_without_ct_upgrades_to_v001() -> None:
    """A 000 component upgrades: flow and temps on, the CT off and its volts fields gone."""
    decoded = default_codec.from_dict(_load_fixture("default.json"))

    assert isinstance(decoded, PicoBtuMeterComponentGt)
    assert decoded.version == "001"
    assert decoded.read_flow is True and decoded.read_temps is True
    assert decoded.read_ct is False


def test_v000_reading_ct_volts_does_not_upgrade_without_context() -> None:
    decoded = default_codec.from_dict(_load_fixture("ct_on.json"), auto_upgrade=False)
    assert isinstance(decoded, PicoBtuMeterComponentGt000)

    with pytest.raises(UpgradeRequiresContext):
        decoded.upgrade()
