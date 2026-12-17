"""Where each generated Rust item lives and what it is called.

Class and module names are the Python runtime's (``runtime_generation.helpers``), so a
word has one name in both languages. Paths are relative (``super::``), so a consumer may
mount the snapshot module anywhere in its crate.
"""

from __future__ import annotations

from pathlib import Path

from sema.tools.runtime_generation.helpers import (
    LeftRightDot,
    class_name_for_node,
    format_class_name,
    module_name_for_node,
)

Node = tuple[str, str, str | None]

RUST_KEYWORDS = frozenset(
    """as async await break const continue crate dyn else enum extern false fn for if impl in
    let loop match mod move mut pub ref return self Self static struct super trait true type
    unsafe use where while abstract become box do final macro override priv typeof unsized
    virtual yield try gen""".split()
)


class RustMappingError(ValueError):
    """A schema construct the Rust generator does not map; raised instead of degrading."""


def is_old_version(node: Node, dag_max) -> bool:
    kind, sema_name, version = node
    return version is not None and dag_max[(kind, sema_name)] != version


def rust_ident(name: str) -> str:
    """A field or module name as a Rust identifier, raw where it is a keyword."""
    if name in {"self", "Self", "super", "crate"}:
        raise RustMappingError(f"{name!r} cannot be a Rust identifier")
    return f"r#{name}" if name in RUST_KEYWORDS else name


def file_path_for_node(node: Node, dag_max, target_root: Path, local_names) -> Path:
    kind, _, _ = node
    module = module_name_for_node(node, dag_max, local_names)
    if is_old_version(node, dag_max):
        return target_root / f"{kind}s" / "old_versions" / f"{module}.rs"
    return target_root / f"{kind}s" / f"{module}.rs"


def root_prefix_for_node(node: Node, dag_max) -> str:
    """The path from a node's file back to the snapshot root module."""
    return "super::super::super" if is_old_version(node, dag_max) else "super::super"


def use_path_for_node(
    node: Node, dag_max, local_names: dict[LeftRightDot, LeftRightDot] | None, root: str
) -> str:
    """``<root>::…::Symbol`` for a format, enum or type."""
    kind, _, _ = node
    if kind == "format":
        return f"{root}::property_format::{format_class_name(node[1])}"
    symbol = class_name_for_node(node, dag_max, local_names)
    module = module_name_for_node(node, dag_max, local_names)
    if is_old_version(node, dag_max):
        return f"{root}::{kind}s::old_versions::{module}::{symbol}"
    return f"{root}::{kind}s::{module}::{symbol}"


def snake_to_pascal(word: str) -> str:
    """The Python runtime's alias generator: the wire name of a field."""
    return "".join(x.capitalize() or "_" for x in word.split("_"))
