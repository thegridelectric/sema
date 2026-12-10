"""Rust snapshots: the generator's hand-written logic mirrors the Python runtime's, a seed
names its language, and a Rust build is gated byte-for-byte against the Python runtime."""

import re
import shutil
from pathlib import Path

import pytest
import yaml

from sema.interfaces.cli import snapshot
from sema.tools.runtime_generation.helpers import sema_name_to_template_identifier
from sema.tools.rust_generation.naming import RustMappingError

ROOT = Path(__file__).resolve().parents[1]
RUST_TEMPLATES = ROOT / "src" / "sema" / "tools" / "rust_generation" / "templates"
PYTHON_TEMPLATES = ROOT / "src" / "sema" / "tools" / "runtime_generation" / "templates"

BRUCE_SEED = """\
package_name: bruce
language: rust
local_names:
  strip_prefixes: [gw1, gw]
initial_targets:
  types:
    flo.params:
      versions: ["005"]
    flo.recommendation:
      versions: ["003"]
    flo.rerun.request:
      versions: ["000", "001", "002", "003"]
"""


def _type_schemas_by_template_id() -> dict[str, Path]:
    schemas: dict[str, Path] = {}
    for path in (ROOT / "definitions" / "types").glob("*/*.yaml"):
        identifier = sema_name_to_template_identifier(path.parent.name)
        schemas[f"{identifier}_{path.stem}"] = path
    return schemas


@pytest.mark.parametrize("kind", ["axioms", "upgrades"])
def test_every_rust_logic_template_has_its_python_twin(kind: str) -> None:
    rust = sorted((RUST_TEMPLATES / kind).glob("*.rs.jinja2"))
    assert rust
    for path in rust:
        twin = PYTHON_TEMPLATES / kind / path.name.replace(".rs.jinja2", ".py.jinja2")
        assert twin.exists(), f"{path.name} has no Python twin"


def test_each_rust_axiom_template_checks_every_axiom_its_schema_declares() -> None:
    schemas = _type_schemas_by_template_id()
    for path in sorted((RUST_TEMPLATES / "axioms").glob("*.rs.jinja2")):
        template_id = path.name.removesuffix(".rs.jinja2")
        schema = yaml.safe_load(schemas[template_id].read_text())
        declared = len(schema["x-gridworks"]["axioms"])
        checks = sorted(
            int(n) for n in re.findall(r"fn check_axiom_(\d+)\(", path.read_text())
        )
        assert checks == list(range(1, declared + 1)), template_id


def test_a_seed_names_its_language_and_python_is_the_default(tmp_path: Path) -> None:
    seed = tmp_path / "seed.yaml"
    assert snapshot.seed_policy({}, seed).language == "python"
    assert snapshot.seed_policy({"language": "rust"}, seed).language == "rust"
    with pytest.raises(ValueError, match="language"):
        snapshot.seed_policy({"language": "go"}, seed)


needs_cargo = pytest.mark.skipif(
    shutil.which("cargo") is None, reason="a Rust build needs cargo"
)


@needs_cargo
def test_a_rust_snapshot_round_trips_byte_equal_to_the_python_runtime(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(snapshot, "OUTPUT_DIR", tmp_path / "output")
    seed_request = tmp_path / "seed.yaml"
    seed_request.write_text(BRUCE_SEED)

    snapshot.prepare_snapshot(seed_request)
    target_root = snapshot.build_snapshot_runtime("bruce", strict_lint=True)

    assert (target_root / "mod.rs").exists()
    assert (target_root / "types" / "old_versions" / "flo_params_004.rs").exists()
    assert not (target_root / "codec.py").exists()
    assert len(list((target_root / "samples").glob("*.json"))) == 18
    assert "mod sema;" in (target_root / "README.md").read_text()


@needs_cargo
def test_a_word_without_its_rust_templates_fails_the_build_and_keeps_the_snapshot(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(snapshot, "OUTPUT_DIR", tmp_path / "output")
    seed_request = tmp_path / "seed.yaml"
    seed_request.write_text("language: rust\ninitial_targets:\n  types:\n    bid: {}\n")

    target_root = snapshot.prepare_snapshot(seed_request)
    before = sorted(p.relative_to(target_root) for p in target_root.rglob("*"))
    with pytest.raises(RustMappingError, match="Rust"):
        snapshot.build_snapshot_runtime("gjk")
    assert sorted(p.relative_to(target_root) for p in target_root.rglob("*")) == before
