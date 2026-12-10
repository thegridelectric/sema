"""heating.curve 000: the example validates and the delta-T axiom refuses.

The word's own example is the vanilla curve. Each rejecting test mutates a
copy so that exactly one rule fires.
"""

import json
from pathlib import Path
from typing import Any, Callable

import pytest
import yaml
from pydantic import ValidationError

from sema.runtime.types.heating_curve import HeatingCurve

SCHEMA = (
    Path(__file__).resolve().parents[3]
    / "definitions"
    / "types"
    / "heating.curve"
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


def test_vanilla_is_a_heating_curve(vanilla: dict[str, Any]) -> None:
    c = HeatingCurve.model_validate(vanilla)
    assert c.chc_delta_t_swt_coeff > 0
    assert c.chc_mass_flow_kg_h > 0
    assert c.rho_times100 > 0


def test_negative_intercept_passes(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["ChcDeltaTInterceptF"] = -40.0

    HeatingCurve.model_validate(mutated(vanilla, mutate))


@pytest.mark.parametrize("coeff", [0.0, -0.1])
def test_axiom_1_delta_t_must_rise_with_swt(
    vanilla: dict[str, Any], coeff: float
) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["ChcDeltaTSwtCoeff"] = coeff

    with pytest.raises(ValidationError, match="(?i)axiom 1"):
        HeatingCurve.model_validate(mutated(vanilla, mutate))


def test_mass_flow_must_be_positive(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["ChcMassFlowKgH"] = 0

    with pytest.raises(ValidationError):
        HeatingCurve.model_validate(mutated(vanilla, mutate))


def test_rho_must_be_positive(vanilla: dict[str, Any]) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["RhoTimes100"] = 0

    with pytest.raises(ValidationError):
        HeatingCurve.model_validate(mutated(vanilla, mutate))
