"""The committed migration graph must be a single, connected head."""
from __future__ import annotations

from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR / "scripts"))

from check_migrations import check_graph, load_script  # noqa: E402


def test_revision_graph_is_single_connected_head():
    script = load_script()
    assert check_graph(script) == []
    assert len(script.get_heads()) == 1


def test_auth_token_delivery_migration_is_present_and_matches_its_parent():
    script = load_script()
    revision = script.get_revision("0016_auth_token_delivery")
    assert revision is not None
    assert revision.down_revision == "0015_facility_locality"
    assert script.get_heads() == ["0016_auth_token_delivery"]
