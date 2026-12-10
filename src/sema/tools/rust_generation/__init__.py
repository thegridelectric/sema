"""Rust runtime generation for Sema snapshots.

Emits the same vocabulary as ``runtime_generation`` (formats, enums, types, codec and
round-trip) as Rust source over serde, for a consumer crate to vendor. Axioms and upgrades
are hand-written per type version under ``templates/axioms`` and ``templates/upgrades``,
as the Python ones are; a type version without its Rust template fails the build.
"""
