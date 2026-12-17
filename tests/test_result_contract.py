import json
from pathlib import Path
import law_server as srv

ROOT = Path(__file__).resolve().parents[1]

def test_contract_lists_every_tool_but_the_setup_tool():
    casa = json.loads((ROOT / "plugins/law/.claude-plugin/plugin.json").read_text())["casa"]
    assert set(casa["resultContract"]["tools"]) == set(srv.TOOLS) - {casa["setupTool"]}
    assert set(casa["provides_tools"]) == {f"mcp__plugin_law_law__{n}" for n in srv.TOOLS}
