import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


from blackwall_theme.emit import obsidian
from blackwall_theme.palette import load
from blackwall_theme.tokens import build


def test_every_vault_gets_it_and_a_switched_off_one_stays_off(tmp_path):
    vault = tmp_path / "My Vault"
    (vault / ".obsidian").mkdir(parents=True)
    look = vault / ".obsidian/appearance.json"
    look.write_text('{"cssTheme": "Aurora Glass"}')
    source = tmp_path / "blackwall.css"
    source.write_text(obsidian.css(build(load())))
    (tmp_path / "obsidian.json").write_text(json.dumps({"vaults": {
        "a": {"path": str(vault)}, "gone": {"path": str(tmp_path / "gone")}}}))
    assert obsidian.place(source) == [vault]
    now = json.loads(look.read_text())
    assert now["cssTheme"] == "Aurora Glass" and now["enabledCssSnippets"] == ["blackwall"]
    assert "--background-primary: #" in (vault / ".obsidian/snippets/blackwall.css").read_text()
    look.write_text('{"enabledCssSnippets": []}')
    obsidian.place(source)
    assert json.loads(look.read_text())["enabledCssSnippets"] == []
