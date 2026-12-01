import json
from pathlib import Path

import pytest

from sema.runtime.base import UpgradeRequiresContext
from sema.runtime.codec import default_codec
from sema.runtime.types.layout_lite import LayoutLite
from tests.runtime.refusal import example


def test_layout_lite_latest_version_is_015() -> None:
    assert LayoutLite.version_value() == "015"


def test_real_beech_v011_to_latest_requires_context() -> None:
    # 012 -> 013 migrates the embedded components cac_id -> DeviceType (and the
    # SystemMode -> ActuationAuthority x ServiceMode split), a context-dependent
    # upgrade, so a standalone old projection cannot climb to latest without the
    # source layout. The scada instead emits a fresh latest version on boot.
    fixture = Path(__file__).parent / "fixtures" / "v011" / "real_beech.json"
    payload = json.loads(fixture.read_text())
    with pytest.raises(UpgradeRequiresContext):
        default_codec.from_dict(payload)


def test_real_spruce_v012_to_latest_requires_context() -> None:
    fixture = Path(__file__).parent / "fixtures" / "v012" / "real_spruce.json"
    payload = json.loads(fixture.read_text())
    with pytest.raises(UpgradeRequiresContext):
        default_codec.from_dict(payload)


def test_a_014_projection_requires_context_to_reach_015() -> None:
    # 014 states the tariff as gw.tou.tariff, on-peak windows alone; the
    # seasons, prices, holidays and sheet of a residential.tou.tariff are the
    # scada's to state, so a standalone 014 cannot climb.
    with pytest.raises(UpgradeRequiresContext):
        default_codec.from_dict(example("layout.lite", "014"))
