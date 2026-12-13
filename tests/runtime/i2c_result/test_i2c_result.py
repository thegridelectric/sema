"""i2c.result axioms, proved by mutation of the word's example."""

from sema.runtime.codec import default_codec
from tests.runtime.refusal import assert_refused, axioms, example, mutated

EXAMPLE = example("i2c.result", "000")


def test_every_axiom_has_a_mutation() -> None:
    assert axioms("i2c.result", "000") == {1: []}


def test_axiom_1_refuses_failure_without_error() -> None:
    def mutate(p: dict) -> None:
        p["Success"] = False

    assert_refused(default_codec, mutated(EXAMPLE, mutate), 1)


def _burst(p: dict) -> None:
    p["Operation"] = "ReadBurst"
    p.pop("Value", None)
    p["StartUnixMs"] = 1700000000000
    p["OffsetsUs"] = [0, 1170, 2331]
    p["Values"] = [32767, 32700, 32640]


EXAMPLE_002 = mutated(example("i2c.result", "002"), _burst)


def test_every_axiom_of_002_has_a_mutation() -> None:
    assert axioms("i2c.result", "002") == {1: [], 2: ["a", "b"]}


def test_002_axiom_1_refuses_failure_without_error() -> None:
    def mutate(p: dict) -> None:
        p["Success"] = False

    assert_refused(default_codec, mutated(EXAMPLE_002, mutate), 1)


def test_002_axiom_2a_refuses_burst_fields_on_a_register_read() -> None:
    def mutate(p: dict) -> None:
        p["Operation"] = "ReadReg"

    assert_refused(default_codec, mutated(EXAMPLE_002, mutate), 2, "a")


def test_002_axiom_2b_refuses_unequal_lists() -> None:
    def mutate(p: dict) -> None:
        p["Values"] = p["Values"][:-1]

    assert_refused(default_codec, mutated(EXAMPLE_002, mutate), 2, "b")
