"""Rust source for each enum version: a string enum that serializes as its value and decodes
an unknown value to the enum's default (enums spec "default"); a value of another JSON type
is refused (principle 2a)."""

from __future__ import annotations

from pathlib import Path

from sema.tools.runtime_generation.helpers import (
    class_name_for_node,
    load_schema_for_node,
    string_enum_member_name,
)
from sema.tools.rust_generation.naming import (
    Node,
    RustMappingError,
    file_path_for_node,
    root_prefix_for_node,
    rust_ident,
)
from sema.tools.rust_generation.types import write_module_tree


def generate_enums(target_root: Path, dag, dag_max, seed, local_names) -> None:
    nodes = [node for node in dag.topo_sort() if node[0] == "enum"]
    for node in nodes:
        schema = load_schema_for_node(node, seed)
        path = file_path_for_node(node, dag_max, target_root, local_names)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_enum(node, schema, dag_max, local_names))
    write_module_tree(target_root / "enums", nodes, dag_max, local_names)


def render_enum(node: Node, schema: dict, dag_max, local_names) -> str:
    if schema.get("type", "string") != "string":
        raise RustMappingError(
            f"{schema['$id']}: integer enums are not mapped to Rust yet"
        )
    class_name = class_name_for_node(node, dag_max, local_names)
    values: list[str] = list(schema["enum"])
    members = [string_enum_member_name(v) for v in values]
    for member in members:
        if rust_ident(member) != member:
            raise RustMappingError(
                f"{schema['$id']}: enum value {member!r} is a Rust keyword"
            )
    default = schema.get("default")
    root = root_prefix_for_node(node, dag_max)
    version = (
        node[2] if node[2] is not None else schema.get("x-gridworks", {}).get("version")
    )
    unknown_arm = (
        f"_ => Ok({class_name}::{string_enum_member_name(default)}),"
        if default is not None
        else f"_ => Err(SemaError::invalid(format!(\"'{{value}}' is not valid {class_name}\"))),"
    )
    lines = [
        f"//! Sema: {schema['$id']}",
        "",
        "use std::fmt;",
        "",
        "use serde::{Deserialize, Deserializer, Serialize, Serializer};",
        "",
        f"use {root}::base::SemaError;",
        "",
        "#[allow(non_camel_case_types)]",
        "#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord"
        + (", Default)]" if default is not None else ")]"),
        f"pub enum {class_name} {{",
        *(
            f"    #[default]\n    {m},"
            if default is not None and m == string_enum_member_name(default)
            else f"    {m},"
            for m in members
        ),
        "}",
        "",
        f"impl {class_name} {{",
        f'    pub const ENUM_NAME: &\'static str = "{schema["title"]}";',
        "    pub const ENUM_VERSION: Option<&'static str> = "
        + (f'Some("{version}");' if version is not None else "None;"),
        "    pub const VALUES: &'static [&'static str] = &["
        + ", ".join(f'"{v}"' for v in values)
        + "];",
        "",
        "    pub fn value(self) -> &'static str {",
        "        match self {",
        *(
            f'            {class_name}::{m} => "{v}",'
            for m, v in zip(members, values, strict=True)
        ),
        "        }",
        "    }",
        "",
        "    /// The member with this value; a value this version does not know decodes to the",
        "    /// default, when the enum has one.",
        "    pub fn from_value(value: &str) -> Result<Self, SemaError> {",
        "        match value {",
        *(
            f'            "{v}" => Ok({class_name}::{m}),'
            for m, v in zip(members, values, strict=True)
        ),
        f"            {unknown_arm}",
        "        }",
        "    }",
        "}",
        "",
    ]
    lines += [
        f"impl fmt::Display for {class_name} {{",
        "    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {",
        "        f.write_str(self.value())",
        "    }",
        "}",
        "",
        f"impl Serialize for {class_name} {{",
        "    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {",
        "        serializer.serialize_str(self.value())",
        "    }",
        "}",
        "",
        f"impl<'de> Deserialize<'de> for {class_name} {{",
        "    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {",
        "        let value = String::deserialize(deserializer)?;",
        f"        {class_name}::from_value(&value).map_err(serde::de::Error::custom)",
        "    }",
        "}",
        "",
    ]
    return "\n".join(lines)
