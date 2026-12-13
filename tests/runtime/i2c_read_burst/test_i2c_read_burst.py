"""i2c.read.burst axioms, proved by mutation of the word's example."""

from sema.runtime.codec import default_codec
from tests.runtime.refusal import assert_refused, axioms, example, mutated

EXAMPLE = example("i2c.read.burst", "000")


def test_every_axiom_has_a_mutation() -> None:
    assert axioms("i2c.read.burst", "000") == {1: [], 2: [], 3: []}


def test_axiom_1_refuses_num_bytes_out_of_range() -> None:
    def mutate(p: dict) -> None:
        p["NumBytes"] = 3

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 1)


def test_axiom_2_refuses_mux_name_without_mux_channel() -> None:
    def mutate(p: dict) -> None:
        p["MuxName"] = "DacMux"

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 2)


def test_axiom_3_refuses_a_burst_over_a_quarter_second() -> None:
    def mutate(p: dict) -> None:
        p["Count"] = 215

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 3)
