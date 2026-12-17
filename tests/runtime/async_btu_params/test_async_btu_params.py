import json
from pathlib import Path

import pytest

from sema.runtime.base import UpgradeRequiresContext
from sema.runtime.codec import default_codec
from sema.runtime.enums.pico_board_variant import PicoBoardVariant
from sema.runtime.types.async_btu_params import AsyncBtuParams
from sema.runtime.types.old_versions.async_btu_params_000 import AsyncBtuParams000
from sema.runtime.types.old_versions.async_btu_params_100 import AsyncBtuParams100
from sema.runtime.types.old_versions.async_btu_params_110 import AsyncBtuParams110
from tests.runtime.refusal import assert_refused, axioms, example, mutated

EXAMPLE_000 = example("async.btu.params", "000")
EXAMPLE_100 = example("async.btu.params", "100")
EXAMPLE_110 = example("async.btu.params", "110")
EXAMPLE_120 = example("async.btu.params", "120")

FLOW_KEYS_120 = (
    "FlowChannelName",
    "SendHz",
    "GallonsPerPulse",
    "AsyncCaptureDeltaGpmX100",
)
TEMP_KEYS_120 = (
    "HotChannelName",
    "ColdChannelName",
    "ThermistorBeta",
    "AsyncCaptureDeltaCelsiusX100",
)
CT_KEYS_120 = (
    "CtFundamentalChannelName",
    "CtPlainChannelName",
    "CtDeviceType",
    "MainsHz",
    "CtRatio",
    "CtPrimaryTurns",
    "CtBurdenOhms",
    "CtGainX1000",
    "AsyncCaptureDeltaCtMicroAmps",
)


def _load_fixture(name: str, version_dir: str) -> dict:
    fixture = Path(__file__).parent / "fixtures" / version_dir / name
    return json.loads(fixture.read_text())


def test_async_btu_params_latest_version_is_120() -> None:
    assert AsyncBtuParams.version_value() == "120"


def test_v000_wire_shape_decodes() -> None:
    """The shipped 000 wire shape, null CtChannelName and float CaptureOffsetS included."""
    decoded = default_codec.from_dict(
        _load_fixture("default.json", "v000"), auto_upgrade=False
    )

    assert isinstance(decoded, AsyncBtuParams000)
    assert decoded.ct_channel_name is None
    assert decoded.capture_offset_s == 41.5


def test_v000_does_not_upgrade_without_context() -> None:
    """A 000 message cannot know its board; the upgrade refuses rather than guesses."""
    decoded = default_codec.from_dict(
        _load_fixture("default.json", "v000"), auto_upgrade=False
    )
    assert isinstance(decoded, AsyncBtuParams000)

    with pytest.raises(UpgradeRequiresContext):
        decoded.upgrade()

    with pytest.raises(UpgradeRequiresContext):
        default_codec.from_dict(_load_fixture("default.json", "v000"))


def test_v100_wire_shape_decodes() -> None:
    """The 100 wire shape, board and MicroPython release included."""
    decoded = default_codec.from_dict(
        _load_fixture("default.json", "v100"), auto_upgrade=False
    )

    assert isinstance(decoded, AsyncBtuParams100)
    assert decoded.pico_board_variant == PicoBoardVariant.PicoRaspberryWifi2040
    assert decoded.micropython_version == "1.24.1"


def test_v100_does_not_upgrade_without_context() -> None:
    """A 100 message cannot know its firmware commit; the upgrade refuses rather than guesses."""
    decoded = default_codec.from_dict(
        _load_fixture("default.json", "v100"), auto_upgrade=False
    )
    assert isinstance(decoded, AsyncBtuParams100)

    with pytest.raises(UpgradeRequiresContext):
        decoded.upgrade()

    with pytest.raises(UpgradeRequiresContext):
        default_codec.from_dict(_load_fixture("default.json", "v100"))


def test_v110_default_loads() -> None:
    decoded = default_codec.from_dict(
        _load_fixture("default.json", "v110"), auto_upgrade=False
    )

    assert isinstance(decoded, AsyncBtuParams110)
    assert decoded.pico_board_variant == PicoBoardVariant.PicoRaspberryWifi2040
    assert decoded.micropython_version == "1.24.1"
    assert decoded.firmware_commit == "9f4c1d2e7a8b0c3d5e6f70819a2b3c4d5e6f7081"
    assert decoded.capture_offset_s is None


def test_v110_unknown_board_coerces_to_unknown() -> None:
    """An out-of-vocabulary board value lands on Unknown, never on a real board."""
    raw = _load_fixture("default.json", "v110")
    raw["PicoBoardVariant"] = "Esp32Something"
    decoded = default_codec.from_dict(raw, auto_upgrade=False)

    assert isinstance(decoded, AsyncBtuParams110)
    assert decoded.pico_board_variant == PicoBoardVariant.Unknown


def test_v000_every_axiom_has_a_mutation() -> None:
    assert axioms("async.btu.params", "000") == {1: []}


def test_v000_axiom_1_refuses_read_ct_voltage_without_ct_channel_name() -> None:
    def mutate(p: dict) -> None:
        p["ReadCtVoltage"] = True

    assert_refused(default_codec, mutated(EXAMPLE_000, mutate), 1)


def test_v100_every_axiom_has_a_mutation() -> None:
    assert axioms("async.btu.params", "100") == {1: []}


def test_v100_axiom_1_refuses_read_ct_voltage_without_ct_channel_name() -> None:
    def mutate(p: dict) -> None:
        p["ReadCtVoltage"] = True

    assert_refused(default_codec, mutated(EXAMPLE_100, mutate), 1)


def test_v110_every_axiom_has_a_mutation() -> None:
    assert axioms("async.btu.params", "110") == {1: [], 2: []}


def test_v110_axiom_2_refuses_read_temps_false_with_temperature_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadTemps"] = False

    assert_refused(default_codec, mutated(EXAMPLE_110, mutate), 2)


def test_v110_axiom_2_refuses_read_temps_true_without_thermistor_beta() -> None:
    def mutate(p: dict) -> None:
        del p["ThermistorBeta"]

    assert_refused(default_codec, mutated(EXAMPLE_110, mutate), 2)


def test_v110_flow_only_omits_the_temperature_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadTemps"] = False
        for k in (
            "HotChannelName",
            "ColdChannelName",
            "ThermistorBeta",
            "AsyncCaptureDeltaCelsiusX100",
        ):
            del p[k]

    decoded = default_codec.from_dict(mutated(EXAMPLE_110, mutate), auto_upgrade=False)
    assert isinstance(decoded, AsyncBtuParams110)
    assert decoded.hot_channel_name is None


def test_v110_axiom_1_refuses_read_ct_voltage_without_ct_channel_name() -> None:
    def mutate(p: dict) -> None:
        p["ReadCtVoltage"] = True

    assert_refused(default_codec, mutated(EXAMPLE_110, mutate), 1)


def test_v110_without_ct_upgrades_to_v120() -> None:
    """A 110 pico that does not read its CT upgrades: the CT-volts fields drop and ReadCt is false."""
    decoded = default_codec.from_dict(_load_fixture("default.json", "v110"))

    assert isinstance(decoded, AsyncBtuParams)
    assert decoded.read_ct is False
    assert decoded.ct_fundamental_channel_name is None
    assert decoded.hot_channel_name == "hp-lwt"


def test_v110_reading_ct_volts_does_not_upgrade_without_context() -> None:
    """The CT settings 120 needs exist only in the layout; the upgrade refuses rather than guesses."""

    def mutate(p: dict) -> None:
        p["ReadCtVoltage"] = True
        p["CtChannelName"] = "primary-pump-volts"

    decoded = default_codec.from_dict(mutated(EXAMPLE_110, mutate), auto_upgrade=False)
    assert isinstance(decoded, AsyncBtuParams110)

    with pytest.raises(UpgradeRequiresContext):
        decoded.upgrade()


def test_v120_example_reads_the_ct() -> None:
    decoded = default_codec.from_dict(EXAMPLE_120)

    assert isinstance(decoded, AsyncBtuParams)
    assert decoded.read_ct is True
    assert decoded.mains_hz == 60
    assert decoded.ct_ratio == 2000


def test_v120_every_axiom_has_a_mutation() -> None:
    assert axioms("async.btu.params", "120") == {1: [], 2: [], 3: [], 4: []}


def test_v120_axiom_1_refuses_read_ct_true_without_a_ct_field() -> None:
    def mutate(p: dict) -> None:
        del p["CtBurdenOhms"]

    assert_refused(default_codec, mutated(EXAMPLE_120, mutate), 1)


def test_v120_axiom_1_refuses_read_ct_false_with_ct_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadCt"] = False

    assert_refused(default_codec, mutated(EXAMPLE_120, mutate), 1)


def test_v120_axiom_2_refuses_mains_hz_other_than_50_or_60() -> None:
    def mutate(p: dict) -> None:
        p["MainsHz"] = 55

    assert_refused(default_codec, mutated(EXAMPLE_120, mutate), 2)


def test_v120_axiom_3_refuses_read_temps_false_with_temperature_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadTemps"] = False

    assert_refused(default_codec, mutated(EXAMPLE_120, mutate), 3)


def test_v120_axiom_1_refuses_a_ct_without_its_device_type() -> None:
    def mutate(p: dict) -> None:
        del p["CtDeviceType"]

    assert_refused(default_codec, mutated(EXAMPLE_120, mutate), 1)


def test_v120_axiom_4_refuses_read_flow_false_with_flow_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadFlow"] = False

    assert_refused(default_codec, mutated(EXAMPLE_120, mutate), 4)


def test_v120_axiom_4_refuses_read_flow_without_a_flow_channel_name() -> None:
    def mutate(p: dict) -> None:
        del p["FlowChannelName"]

    assert_refused(default_codec, mutated(EXAMPLE_120, mutate), 4)


def test_v120_a_fresh_pico_posts_every_group_off() -> None:
    """At boot a pico knows nothing yet; the scada's answer turns the groups on."""

    def mutate(p: dict) -> None:
        p["ReadFlow"] = False
        p["ReadTemps"] = False
        p["ReadCt"] = False
        for k in FLOW_KEYS_120 + TEMP_KEYS_120 + CT_KEYS_120:
            del p[k]

    decoded = default_codec.from_dict(mutated(EXAMPLE_120, mutate))
    assert isinstance(decoded, AsyncBtuParams)
    assert decoded.flow_channel_name is None


def test_v120_a_remote_ct_reads_neither_flow_nor_temps() -> None:
    def mutate(p: dict) -> None:
        p["ReadFlow"] = False
        p["ReadTemps"] = False
        for k in FLOW_KEYS_120 + TEMP_KEYS_120:
            del p[k]

    decoded = default_codec.from_dict(mutated(EXAMPLE_120, mutate))
    assert isinstance(decoded, AsyncBtuParams)
    assert decoded.read_ct is True
    assert decoded.ct_device_type == "YhdcSct013100"
    assert decoded.flow_channel_name is None and decoded.gallons_per_pulse is None


def test_v120_ct_off_omits_the_ct_fields() -> None:
    def mutate(p: dict) -> None:
        p["ReadCt"] = False
        for k in (
            "CtFundamentalChannelName",
            "CtPlainChannelName",
            "CtDeviceType",
            "MainsHz",
            "CtRatio",
            "CtPrimaryTurns",
            "CtBurdenOhms",
            "CtGainX1000",
            "AsyncCaptureDeltaCtMicroAmps",
        ):
            del p[k]

    decoded = default_codec.from_dict(mutated(EXAMPLE_120, mutate))
    assert isinstance(decoded, AsyncBtuParams)
    assert decoded.mains_hz is None
