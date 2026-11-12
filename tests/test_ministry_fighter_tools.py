"""「정부대전」 개발 도구: 시트 굽기."""
import json
from pathlib import Path
import shutil

from tools import dev_ministry_fighter_bake as bake

ROOT = Path(__file__).resolve().parent.parent
SPRITES = ROOT / "ministry_fighter" / "data" / "2026" / "sprites"


def test_committed_sheet_is_what_the_art_sources_bake(qapp, capsys):
    assert bake.main(["--check"]) == 0, capsys.readouterr().out


def test_check_reports_a_stale_sheet(qapp, tmp_path, capsys):
    folder = tmp_path / "sprites"
    shutil.copytree(SPRITES, folder)
    manifest = json.loads((folder / "climate.json").read_text(encoding="utf-8"))
    manifest["animations"]["idle"] = manifest["animations"]["idle"][:-1]
    (folder / "climate.json").write_text(json.dumps(manifest), encoding="utf-8")
    assert bake.main(["--check", "--out", str(folder)]) == 1
    assert "climate" in capsys.readouterr().out


def test_bake_writes_png_and_manifest(qapp, tmp_path):
    folder = tmp_path / "sprites"
    assert bake.main(["--out", str(folder)]) == 0
    manifest = json.loads((folder / "climate.json").read_text(encoding="utf-8"))
    assert manifest["cell"] and manifest["origin"] and manifest["animations"]["idle"]
    assert (folder / "climate.png").is_file()
    assert bake.main(["--check", "--out", str(folder)]) == 0
