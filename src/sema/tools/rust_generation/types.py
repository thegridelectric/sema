"""Rust source for each type version: a serde struct, its literal fields, its unions, its
axioms and its upgrade.

The mapping follows ``runtime_generation.types`` field for field: ``TypeName`` and
``Version`` first, then the schema's properties in order, each under the Python runtime's
wire alias. JSON primitives are strict, as Sema's principle 2a requires: an integer is an
``i64``, a number an ``f64`` (which takes an integer), a boolean only ``true``/``false``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from jinja2 import Environment, StrictUndefined

from sema.tools.build_seed_dag import normalize_ref, resolve_ref_to_node
from sema.tools.runtime_generation.helpers import (
    class_name_for_node,
    load_schema_for_node,
    module_name_for_node,
    pascal_to_snake,
    sema_name_to_template_identifier,
)
from sema.tools.runtime_generation.types import _logic_template_context
from sema.tools.rust_generation.naming import (
    Node,
    RustMappingError,
    file_path_for_node,
    is_old_version,
    root_prefix_for_node,
    rust_ident,
    snake_to_pascal,
    use_path_for_node,
)

TEMPLATE_ROOT = Path(__file__).parent / "templates"
TEMPLATE_VARIABLE_RE = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}")


@dataclass
class RustType:
    """A field's Rust type, and how to validate the sema words it holds."""

    text: str
    # Statements validating a value bound to `{v}`; empty when nothing inside has axioms.
    validate: list[str] = field(default_factory=list)


@dataclass
class TypeContext:
    node: Node
    class_name: str
    root: str
    dag_max: dict
    type_registry: dict
    enum_registry: dict
    local_names: dict | None
    label: str
    uses: set[str] = field(default_factory=set)
    unions: list[str] = field(default_factory=list)
    literals: list[str] = field(default_factory=list)


def generate_types(
    target_root: Path, dag, dag_max, seed, registry, local_names
) -> list[Node]:
    """Write every type file and the ``types`` module tree; return the type nodes."""
    nodes = [node for node in dag.topo_sort() if node[0] == "type"]
    for node in nodes:
        schema = load_schema_for_node(node, seed)
        path = file_path_for_node(node, dag_max, target_root, local_names)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_type(node, schema, dag, dag_max, registry, local_names))
    write_module_tree(target_root / "types", nodes, dag_max, local_names)
    return nodes


def write_module_tree(kind_root: Path, nodes: list[Node], dag_max, local_names) -> None:
    """``mod.rs`` for a kind and its ``old_versions``, each module re-exported."""
    latest = sorted(
        module_name_for_node(n, dag_max, local_names)
        for n in nodes
        if not is_old_version(n, dag_max)
    )
    old = sorted(
        module_name_for_node(n, dag_max, local_names)
        for n in nodes
        if is_old_version(n, dag_max)
    )
    kind_root.mkdir(parents=True, exist_ok=True)
    lines = []
    if old:
        lines.append("pub mod old_versions;")
    for module in latest:
        lines.append(f"pub mod {rust_ident(module)};")
    lines.append("")
    for module in latest:
        lines.append(f"pub use {rust_ident(module)}::*;")
    (kind_root / "mod.rs").write_text("\n".join(lines).strip() + "\n")
    if old:
        old_lines = [f"pub mod {rust_ident(m)};" for m in old]
        (kind_root / "old_versions").mkdir(parents=True, exist_ok=True)
        (kind_root / "old_versions" / "mod.rs").write_text("\n".join(old_lines) + "\n")


def render_type(
    node: Node, schema: dict, dag, dag_max, registry: dict, local_names
) -> str:
    class_name = class_name_for_node(node, dag_max, local_names)
    ctx = TypeContext(
        node=node,
        class_name=class_name,
        root=root_prefix_for_node(node, dag_max),
        dag_max=dag_max,
        type_registry=registry["types"],
        enum_registry=registry["enums"],
        local_names=local_names,
        label=schema["$id"],
    )
    _reject_unsupported(schema, ctx)

    properties: dict = schema.get("properties", {})
    required = set(schema.get("required", []))
    type_name = node[1]
    version = node[2]

    fields: list[str] = []
    validations: list[str] = []
    field_names: list[str] = []
    snake_names: list[str] = []

    # TypeName and Version are the base class's fields, so they come first on the wire.
    literal_type = f"{class_name}TypeName"
    ctx.literals.append(f'sema_literal!({literal_type}, "{type_name}");')
    fields.append(_field_line("TypeName", "type_name", literal_type, default=True))
    field_names.append("TypeName")
    snake_names.append("type_name")
    if version is not None:
        literal_version = f"{class_name}Version"
        ctx.literals.append(f'sema_literal!({literal_version}, "{version}");')
        fields.append(_field_line("Version", "version", literal_version, default=True))
        field_names.append("Version")
        snake_names.append("version")

    for prop_name, prop_schema in properties.items():
        if prop_name in {"TypeName", "Version"}:
            continue
        snake = pascal_to_snake(prop_name)
        alias = snake_to_pascal(snake)
        field_names.append(alias)
        snake_names.append(snake)
        ident = rust_ident(snake)
        if "const" in prop_schema:
            const = prop_schema["const"]
            if not isinstance(const, str):
                raise RustMappingError(
                    f"{ctx.label}: {prop_name}: only string consts are mapped"
                )
            literal = f"{class_name}{alias}"
            ctx.literals.append(f'sema_literal!({literal}, "{const}");')
            fields.append(_field_line(alias, ident, literal, default=True))
            continue
        if "default" in prop_schema:
            raise RustMappingError(
                f"{ctx.label}: {prop_name}: property defaults are not mapped to Rust yet"
            )
        rust = _rust_type(prop_schema, ctx, [alias])
        if prop_name in required:
            fields.append(_field_line(alias, ident, rust.text))
            validations.extend(s.format(v=f"self.{ident}") for s in rust.validate)
        else:
            fields.append(
                _field_line(alias, ident, f"Option<{rust.text}>", optional=True)
            )
            if rust.validate:
                validations.append(f"if let Some(value) = &self.{ident} {{")
                validations.extend("    " + s.format(v="value") for s in rust.validate)
                validations.append("}")

    axiom_count = len(schema.get("x-gridworks", {}).get("axioms", []))
    impl_items: list[str] = []
    if axiom_count:
        impl_items.append(_render_logic(_axiom_template_path(node), ctx, registry))
        validations.extend(
            f"self.check_axiom_{i}()?;" for i in range(1, axiom_count + 1)
        )
    impl_items.extend(_render_upgrade(node, dag, dag_max, registry, ctx))

    ctx.uses.add(f"{ctx.root}::base::{{sema_literal, SemaError, SemaType}}")
    version_const = f'Some("{version}")' if version is not None else "None"
    sections = [
        f"//! Sema: {ctx.label}",
        "use serde::{Deserialize, Serialize};\n\n"
        + "\n".join(f"use {u};" for u in sorted(ctx.uses)),
        "\n".join(ctx.literals),
        *ctx.unions,
        "\n".join(
            [
                "#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]",
                "#[serde(deny_unknown_fields)]",
                f"pub struct {class_name} {{",
                *fields,
                "}",
            ]
        ),
    ]
    if impl_items:
        sections.append(f"impl {class_name} {{\n" + "\n\n".join(impl_items) + "\n}")
    sections.append(
        "\n".join(
            [
                f"impl SemaType for {class_name} {{",
                f'    const TYPE_NAME: &\'static str = "{type_name}";',
                f"    const VERSION: Option<&'static str> = {version_const};",
                "    const FIELD_NAMES: &'static [&'static str] = &["
                + ", ".join(f'"{n}"' for n in field_names)
                + "];",
                "",
                "    fn validate(&self) -> Result<(), SemaError> {",
                *("        " + v for v in validations),
                "        Ok(())",
                "    }",
                "}",
            ]
        )
    )
    sections.append(
        "\n".join(
            [
                f"impl {class_name} {{",
                "    /// The field names as the Python runtime spells them.",
                "    pub const FIELD_SNAKE_NAMES: &'static [&'static str] = &["
                + ", ".join(f'"{n}"' for n in snake_names)
                + "];",
                "}",
            ]
        )
    )
    return "\n\n".join(s for s in sections if s) + "\n"


def _field_line(
    alias: str,
    ident: str,
    rust_type: str,
    *,
    default: bool = False,
    optional: bool = False,
) -> str:
    attrs = [f'rename = "{alias}"']
    if default:
        attrs.append("default")
    if optional:
        attrs.extend(["default", 'skip_serializing_if = "Option::is_none"'])
    return f"    #[serde({', '.join(attrs)})]\n    pub {ident}: {rust_type},"


def _reject_unsupported(schema: dict, ctx: TypeContext) -> None:
    gridworks = schema.get("x-gridworks", {})
    if gridworks.get("projections"):
        raise RustMappingError(f"{ctx.label}: projections are not mapped to Rust yet")
    if schema.get("additionalProperties") is True:
        raise RustMappingError(
            f"{ctx.label}: additionalProperties: true is not mapped to Rust yet"
        )


def _rust_type(prop_schema: dict, ctx: TypeContext, path: list[str]) -> RustType:
    where = f"{ctx.label}: property {'.'.join(path)}"
    if "$ref" in prop_schema:
        node = resolve_ref_to_node(
            normalize_ref(prop_schema["$ref"]), ctx.type_registry, ctx.enum_registry
        )
        if node is None:
            raise RustMappingError(
                f"{where}: $ref {prop_schema['$ref']!r} does not resolve"
            )
        use_path = use_path_for_node(node, ctx.dag_max, ctx.local_names, ctx.root)
        ctx.uses.add(use_path)
        symbol = use_path.rsplit("::", 1)[1]
        if node[0] == "type":
            return RustType(symbol, ["{v}.validate()?;"])
        return RustType(symbol)

    if "oneOf" in prop_schema:
        members = prop_schema["oneOf"]
        if len(members) == 1:
            return _rust_type(members[0], ctx, path)
        return _union(members, ctx, path)

    schema_type = prop_schema.get("type")
    if isinstance(schema_type, list):
        non_null = [t for t in schema_type if t != "null"]
        if len(non_null) == 1 and len(non_null) != len(schema_type):
            inner = _rust_type({**prop_schema, "type": non_null[0]}, ctx, path)
            validate = (
                ["if let Some(value) = &{v} {{"]
                + ["    " + s.replace("{v}", "value") for s in inner.validate]
                + ["}}"]
                if inner.validate
                else []
            )
            return RustType(f"Option<{inner.text}>", validate)
        raise RustMappingError(f"{where}: cannot map type list {schema_type!r}")
    if schema_type == "string":
        return RustType("String")
    if schema_type == "integer":
        return RustType("i64")
    if schema_type == "number":
        return RustType("f64")
    if schema_type == "boolean":
        return RustType("bool")
    if schema_type == "array":
        inner = _rust_type(prop_schema.get("items", {}), ctx, [*path, "Item"])
        validate = (
            ["for item in {v}.iter() {{"]
            + ["    " + s.replace("{v}", "item") for s in inner.validate]
            + ["}}"]
            if inner.validate
            else []
        )
        return RustType(f"Vec<{inner.text}>", validate)
    if schema_type == "object":
        if "properties" in prop_schema:
            raise RustMappingError(
                f"{where}: inline objects are not mapped to Rust yet"
            )
        if isinstance(prop_schema.get("additionalProperties"), dict):
            raise RustMappingError(f"{where}: typed maps are not mapped to Rust yet")
        ctx.uses.add("serde_json::Map")
        ctx.uses.add("serde_json::Value")
        return RustType("Map<String, Value>")
    raise RustMappingError(
        f"{where}: cannot map schema construct with keys {sorted(prop_schema)!r}"
    )


def _union(members: list[dict], ctx: TypeContext, path: list[str]) -> RustType:
    """A `oneOf` of types: an untagged enum, tried member by member like a pydantic union."""
    name = ctx.class_name + "".join(path)
    variants: list[str] = []
    validate_arms: list[str] = []
    for member in members:
        if "$ref" not in member:
            raise RustMappingError(
                f"{ctx.label}: {'.'.join(path)}: only unions of $ref types are mapped"
            )
        rust = _rust_type(member, ctx, path)
        if not rust.validate:
            raise RustMappingError(
                f"{ctx.label}: {'.'.join(path)}: only unions of types are mapped"
            )
        variants.append(f"    {rust.text}(Box<{rust.text}>),")
        validate_arms.append(
            f"            {name}::{rust.text}(word) => word.validate(),"
        )
    ctx.unions.append(
        "\n".join(
            [
                "#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]",
                "#[serde(untagged)]",
                f"pub enum {name} {{",
                *variants,
                "}",
                "",
                f"impl {name} {{",
                "    pub fn validate(&self) -> Result<(), SemaError> {",
                "        match self {",
                *validate_arms,
                "        }",
                "    }",
                "}",
            ]
        )
    )
    return RustType(name, ["{v}.validate()?;"])


def _axiom_template_path(node: Node) -> Path:
    _, sema_name, version = node
    return (
        TEMPLATE_ROOT
        / "axioms"
        / f"{sema_name_to_template_identifier(sema_name)}_{version}.rs.jinja2"
    )


def _upgrade_template_path(node: Node, next_node: Node) -> Path:
    _, sema_name, version = node
    return (
        TEMPLATE_ROOT
        / "upgrades"
        / f"{sema_name_to_template_identifier(sema_name)}_{version}_to_{next_node[2]}.rs.jinja2"
    )


def _render_upgrade(node: Node, dag, dag_max, registry, ctx: TypeContext) -> list[str]:
    """`upgrade` to the next version and `to_latest`, for a version with a successor;
    `to_latest` alone, as itself, for the latest."""
    if node not in dag.upgrades:
        return [
            "    /// This word at its latest version: itself.\n"
            "    pub fn to_latest(&self) -> Result<Self, SemaError> {\n"
            "        Ok(self.clone())\n"
            "    }"
        ]
    next_node = dag.upgrades[node]
    template_path = _upgrade_template_path(node, next_node)
    if not template_path.exists():
        raise RustMappingError(
            f"{node[1]}:{node[2]} requires an upgrade to {next_node[2]} but is missing Rust upgrade "
            f"template {template_path}"
        )
    latest = node
    while latest in dag.upgrades:
        latest = dag.upgrades[latest]
    latest_path = use_path_for_node(latest, dag_max, ctx.local_names, ctx.root)
    ctx.uses.add(latest_path)
    latest_class = latest_path.rsplit("::", 1)[1]
    return [
        _render_logic(template_path, ctx, registry),
        f"    /// This word upgraded step by step to {latest[1]} {latest[2]}.\n"
        f"    pub fn to_latest(&self) -> Result<{latest_class}, SemaError> {{\n"
        "        self.upgrade()?.to_latest()\n"
        "    }",
    ]


def _render_logic(template_path: Path, ctx: TypeContext, registry: dict) -> str:
    """An axiom or upgrade template, with every class it names brought into scope."""
    if not template_path.exists():
        _, sema_name, version = ctx.node
        raise RustMappingError(
            f"{sema_name}:{version} declares x-gridworks.axioms but is missing Rust axiom template {template_path}"
        )
    text = template_path.read_text()
    context = _logic_template_context(registry, ctx.dag_max, ctx.local_names)
    variables = set(TEMPLATE_VARIABLE_RE.findall(text))
    missing = sorted(v for v in variables if v not in context)
    if missing:
        raise RustMappingError(
            f"{template_path} uses unknown template variables: {', '.join(missing)}"
        )
    for variable in variables:
        node = context[variable + "__node"]
        if node != ctx.node:
            ctx.uses.add(
                use_path_for_node(node, ctx.dag_max, ctx.local_names, ctx.root)
            )
    for name in ("Map", "Value"):
        if re.search(rf"\b{name}\b", text):
            ctx.uses.add(f"serde_json::{name}")
    for helper in ("float_repr", "float_list_repr"):
        if re.search(rf"\b{helper}\b", text):
            ctx.uses.add(f"{ctx.root}::base::{helper}")
    env = Environment(undefined=StrictUndefined, keep_trailing_newline=True)
    return env.from_string(text).render(context).rstrip()
