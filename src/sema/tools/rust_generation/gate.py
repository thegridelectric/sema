"""The Rust snapshot's build gates: clippy over the generated tree, then its round-trip and a
byte-for-byte comparison with the Python runtime's wire output for every sample.

The gate builds the staged tree as a throwaway crate (``sema_gate``) that depends on what a
consumer must: serde with derive, serde_json with float_roundtrip and preserve_order.
Compiled artifacts are cached under ``$XDG_CACHE_HOME/sema/rust-gate-target``.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).parent / "templates"

GATE_CARGO_TOML = """[package]
name = "sema_gate"
version = "0.0.0"
edition = "2021"
publish = false

[dependencies]
serde = { version = "1", features = ["derive"] }
serde_json = { version = "1", features = ["float_roundtrip", "preserve_order"] }
"""


def _target_dir() -> Path:
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return cache / "sema" / "rust-gate-target"


def _cargo(args: list[str], crate: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ, CARGO_TARGET_DIR=str(_target_dir()))
    return subprocess.run(
        ["cargo", *args],
        cwd=crate,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def run_rust_gate(
    rust_root: Path, samples_dir: Path, reference: Path, *, strict_lint: bool
) -> None:
    """Raise when the generated Rust does not build, or does not round-trip byte-equal to
    Python; report clippy findings, fatal under ``strict_lint``."""
    with tempfile.TemporaryDirectory() as tmp:
        crate = Path(tmp)
        (crate / "src" / "bin").mkdir(parents=True)
        (crate / "Cargo.toml").write_text(GATE_CARGO_TOML)
        (crate / "src" / "lib.rs").write_text("pub mod sema;\n")
        shutil.copytree(
            rust_root,
            crate / "src" / "sema",
            ignore=shutil.ignore_patterns("*.json", "*.md", "*.py", "*.yaml"),
        )
        shutil.copyfile(
            TEMPLATE_ROOT / "gate_main.rs", crate / "src" / "bin" / "gate.rs"
        )

        lint = _cargo(
            ["clippy", "--quiet", "--all-targets", "--", "-D", "warnings"], crate
        )
        if lint.returncode != 0:
            report = lint.stdout + lint.stderr
            if "error[E" in report or strict_lint:
                raise RuntimeError(
                    "Generated Rust failed to build or lint (snapshot left unchanged):\n"
                    + report
                )
            for line in report.splitlines():
                print(f"[lint] {line}")

        result = _cargo(
            [
                "run",
                "--quiet",
                "--bin",
                "gate",
                "--",
                str(samples_dir.resolve()),
                str(reference.resolve()),
            ],
            crate,
        )
        if result.stdout:
            print(result.stdout, end="")
        if result.returncode != 0:
            raise RuntimeError(
                "Rust snapshot round-trip gate failed (snapshot left unchanged):\n"
                + result.stdout
                + result.stderr
            )
