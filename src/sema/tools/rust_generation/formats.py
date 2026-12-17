"""``property_format.rs``: the formats a snapshot holds, each a validating newtype.

Each format's validation is hand-written under ``templates/formats/<format_name>.rs``,
mirroring the Python runtime's validator for it; a format without one fails the build.
"""

from __future__ import annotations

from pathlib import Path

from sema.tools.runtime_generation.helpers import sema_name_to_template_identifier
from sema.tools.rust_generation.naming import RustMappingError

TEMPLATE_ROOT = Path(__file__).parent / "templates"


def generate_formats(target_root: Path, dag) -> None:
    names = sorted(node[1] for node in dag.topo_sort() if node[0] == "format")
    parts = [(TEMPLATE_ROOT / "property_format_header.rs").read_text().rstrip()]
    for name in names:
        template = (
            TEMPLATE_ROOT / "formats" / f"{sema_name_to_template_identifier(name)}.rs"
        )
        if not template.exists():
            raise RustMappingError(f"format {name} has no Rust template at {template}")
        parts.append(template.read_text().rstrip())
    (target_root / "property_format.rs").write_text("\n\n".join(parts) + "\n")
