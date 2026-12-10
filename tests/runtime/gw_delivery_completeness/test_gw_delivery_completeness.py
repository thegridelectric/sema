"""gw.delivery.completeness 000: the example validates and each axiom clause refuses.

The 12-07 journal hole is the word's own example: six houses, three reports
lost each. Each rejecting test mutates a copy so that exactly one clause fires.
"""

import json
from pathlib import Path
from typing import Any, Callable

import pytest
import yaml
from pydantic import ValidationError

from sema.runtime.types.gw_delivery_completeness import GwDeliveryCompleteness

SCHEMA = (
    Path(__file__).resolve().parents[3]
    / "definitions"
    / "types"
    / "gw.delivery.completeness"
    / "000.yaml"
)


@pytest.fixture(scope="module")
def vanilla() -> dict[str, Any]:
    return json.loads(yaml.safe_load(SCHEMA.read_text())["examples"][0])


def mutated(
    vanilla: dict[str, Any], mutate: Callable[[dict[str, Any]], None]
) -> dict[str, Any]:
    d = json.loads(json.dumps(vanilla))
    mutate(d)
    return d


def test_vanilla_is_the_12_07_hole(vanilla: dict[str, Any]) -> None:
    c = GwDeliveryCompleteness.model_validate(vanilla)
    assert c.published_count - c.delivered_count == 18
    assert c.missing_asset_count == c.asset_count == 6
    assert c.sink == "hw1.isone.journal"


def test_complete_window_validates(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["DeliveredCount"] = d["PublishedCount"]
        d["MissingAssetCount"] = 0

    c = GwDeliveryCompleteness.model_validate(mutated(vanilla, mutate))
    assert c.missing_asset_count == 0


def test_empty_window_validates(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["PublishedCount"] = 0
        d["DeliveredCount"] = 0
        d["AssetCount"] = 0
        d["MissingAssetCount"] = 0
        d["MaxDeliveryLagS"] = 0

    GwDeliveryCompleteness.model_validate(mutated(vanilla, mutate))


def test_axiom_1_window_order(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["WindowEndUnixMs"] = d["WindowStartUnixMs"]

    with pytest.raises(ValidationError, match="Axiom 1"):
        GwDeliveryCompleteness.model_validate(mutated(vanilla, mutate))


def test_axiom_2a_delivered_exceeds_published(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["DeliveredCount"] = d["PublishedCount"] + 1

    with pytest.raises(ValidationError, match="Axiom 2a"):
        GwDeliveryCompleteness.model_validate(mutated(vanilla, mutate))


def test_axiom_2b_missing_assets_exceed_assets(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["MissingAssetCount"] = d["AssetCount"] + 1

    with pytest.raises(ValidationError, match="Axiom 2b"):
        GwDeliveryCompleteness.model_validate(mutated(vanilla, mutate))


def test_axiom_2c_miss_without_missing_asset(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["MissingAssetCount"] = 0

    with pytest.raises(ValidationError, match="Axiom 2c"):
        GwDeliveryCompleteness.model_validate(mutated(vanilla, mutate))


def test_axiom_2c_missing_asset_without_miss(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["DeliveredCount"] = d["PublishedCount"]

    with pytest.raises(ValidationError, match="Axiom 2c"):
        GwDeliveryCompleteness.model_validate(mutated(vanilla, mutate))


def test_axiom_3_negative_lag(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["MaxDeliveryLagS"] = -0.5

    with pytest.raises(ValidationError, match="Axiom 3"):
        GwDeliveryCompleteness.model_validate(mutated(vanilla, mutate))


def test_axiom_4_source_equals_sink(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["Sink"] = d["Source"]

    with pytest.raises(ValidationError, match="Axiom 4"):
        GwDeliveryCompleteness.model_validate(mutated(vanilla, mutate))
