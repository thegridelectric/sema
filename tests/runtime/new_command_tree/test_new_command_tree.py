import json
from pathlib import Path

from sema.runtime.codec import default_codec
from sema.runtime.types.new_command_tree import NewCommandTree


def test_new_command_tree_latest_version_is_004() -> None:
    assert NewCommandTree.version_value() == "004"


def test_real_maple_v000_upgrades_to_latest() -> None:
    fixture = Path(__file__).parent / "fixtures" / "v000" / "real_maple.json"
    payload = json.loads(fixture.read_text())

    decoded = default_codec.from_dict(payload)

    assert isinstance(decoded, NewCommandTree)
    assert decoded.type_name == "new.command.tree"
    assert decoded.version == "004"
    assert all(node.version == "304" for node in decoded.sh_nodes)
