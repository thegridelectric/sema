"""``codec.rs``: decode any word of the snapshot by its ``TypeName`` and ``Version``, as the
Python runtime's ``SemaCodec`` does, into one ``SemaWord`` enum over every type version."""

from __future__ import annotations

from pathlib import Path

from sema.tools.runtime_generation.helpers import class_name_for_node
from sema.tools.rust_generation.naming import Node, is_old_version, use_path_for_node


def generate_codec(
    target_root: Path, type_nodes: list[Node], dag, dag_max, local_names
) -> None:
    nodes = sorted(type_nodes, key=lambda n: (n[1], n[2] or ""))
    classes = {n: class_name_for_node(n, dag_max, local_names) for n in nodes}
    uses = sorted(use_path_for_node(n, dag_max, local_names, "super") for n in nodes)
    latest = [n for n in nodes if not is_old_version(n, dag_max)]

    def version_literal(node: Node) -> str:
        return f'Some("{node[2]}")' if node[2] is not None else "None"

    lines = [
        "//! Decode any word of this snapshot by its `TypeName` and `Version`.",
        "",
        "use serde_json::{Map, Value};",
        "",
        "use super::base::{pascal_to_snake, recursively_pascal, SemaError, SemaType};",
        *(f"use {u};" for u in uses),
        "",
        "/// A decoded word: one variant per type version in the snapshot.",
        "#[derive(Clone, Debug, PartialEq)]",
        "pub enum SemaWord {",
        *(f"    {classes[n]}(Box<{classes[n]}>)," for n in nodes),
        "}",
        "",
        "impl SemaWord {",
        "    pub fn type_name(&self) -> &'static str {",
        "        match self {",
        *(
            f"            SemaWord::{classes[n]}(_) => {classes[n]}::TYPE_NAME,"
            for n in nodes
        ),
        "        }",
        "    }",
        "",
        "    pub fn version(&self) -> Option<&'static str> {",
        "        match self {",
        *(
            f"            SemaWord::{classes[n]}(_) => {classes[n]}::VERSION,"
            for n in nodes
        ),
        "        }",
        "    }",
        "",
        "    pub fn to_bytes(&self) -> Vec<u8> {",
        "        match self {",
        *(
            f"            SemaWord::{classes[n]}(word) => word.to_bytes(),"
            for n in nodes
        ),
        "        }",
        "    }",
        "",
        "    pub fn to_dict(&self) -> Map<String, Value> {",
        "        match self {",
        *(
            f"            SemaWord::{classes[n]}(word) => word.to_dict(),"
            for n in nodes
        ),
        "        }",
        "    }",
        "",
        "    /// This word upgraded to its type's latest version in the snapshot.",
        "    pub fn to_latest(self) -> Result<SemaWord, SemaError> {",
        "        match self {",
    ]
    for n in nodes:
        if not is_old_version(n, dag_max):
            lines.append(
                f"            SemaWord::{classes[n]}(word) => Ok(SemaWord::{classes[n]}(word)),"
            )
        elif n in dag.upgrades:
            lines.append(
                f"            SemaWord::{classes[n]}(word) => Ok(word.to_latest()?.into()),"
            )
        else:
            lines.append(
                f"            SemaWord::{classes[n]}(_) => Err(SemaError::invalid("
                f'"{classes[n]} does not implement upgrade()")),'
            )
    lines += [
        "        }",
        "    }",
        "",
        "    /// The word a dict names, at its own version; `None` when the snapshot has no such",
        "    /// type version.",
        "    fn decode_at(type_name: &str, version: Option<&str>, data: &Value) -> Option<Result<SemaWord, SemaError>> {",
        "        match (type_name, version) {",
        *(
            f'            ("{n[1]}", {version_literal(n)}) => Some({classes[n]}::from_dict(data).map(SemaWord::from)),'
            for n in nodes
        ),
        "            _ => None,",
        "        }",
        "    }",
        "}",
        "",
    ]
    for n in nodes:
        c = classes[n]
        lines += [
            f"impl From<{c}> for SemaWord {{",
            f"    fn from(word: {c}) -> Self {{",
            f"        SemaWord::{c}(Box::new(word))",
            "    }",
            "}",
            "",
            f"impl TryFrom<SemaWord> for {c} {{",
            "    type Error = SemaError;",
            "    fn try_from(word: SemaWord) -> Result<Self, SemaError> {",
            "        match word {",
            f"            SemaWord::{c}(word) => Ok(*word),",
            "            other => Err(SemaError::invalid(format!(",
            f'                "decoded {{}}, expected {c}",',
            "                other.variant_name()",
            "            ))),",
            "        }",
            "    }",
            "}",
            "",
        ]
    lines += [
        "impl SemaWord {",
        "    fn variant_name(&self) -> &'static str {",
        "        match self {",
        *(f'            SemaWord::{classes[n]}(_) => "{classes[n]}",' for n in nodes),
        "        }",
        "    }",
        "}",
        "",
        "/// The latest version of each type in the snapshot, by `TypeName`; `None` when the type",
        "/// is not in the snapshot.",
        "pub fn current_version(type_name: &str) -> Option<Option<&'static str>> {",
        "    match type_name {",
        *(f'        "{n[1]}" => Some({version_literal(n)}),' for n in latest),
        "        _ => None,",
        "    }",
        "}",
        "",
        "/// The latest version's wire and Python field names, by `TypeName`.",
        "fn current_field_names(type_name: &str) -> (&'static [&'static str], &'static [&'static str]) {",
        "    match type_name {",
        *(
            f'        "{n[1]}" => ({classes[n]}::FIELD_NAMES, {classes[n]}::FIELD_SNAKE_NAMES),'
            for n in latest
        ),
        "        _ => (&[], &[]),",
        "    }",
        "}",
        "",
        (Path(__file__).parent / "templates" / "codec_body.rs").read_text().rstrip(),
        "",
    ]
    (target_root / "codec.rs").write_text("\n".join(lines))
