"""The Python runtime's wire bytes for each sample, which the Rust gate must reproduce.

Run with the staged Python snapshot importable at ``--import-root``. For each sample it
records the bytes of decode-at-own-version -> ``to_bytes``, and for a superseded version the
bytes after upgrading to the latest, or that the upgrade needs context.
"""

from __future__ import annotations

import argparse
import json
from importlib import import_module
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--import-root", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    codec_module = import_module(f"{args.import_root}.codec")
    base_module = import_module(f"{args.import_root}.base")
    codec = codec_module.SemaCodec()
    reference: dict[str, dict] = {}
    for path in sorted(args.samples.glob("*.json")):
        data = json.loads(path.read_text())
        entry: dict = {
            "own": codec.from_dict(data, auto_upgrade=False).to_bytes().decode()
        }
        current = codec.registry.get(data.get("TypeName"))
        if current is not None and data.get("Version") != current.version_value():
            try:
                entry["upgraded"] = (
                    codec.from_dict(data, auto_upgrade=True).to_bytes().decode()
                )
            except base_module.UpgradeRequiresContext:
                entry["upgrade_requires_context"] = True
        reference[path.name] = entry
    args.out.write_text(json.dumps(reference, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
