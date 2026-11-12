"""「정부대전」 개발 도구: 시트 굽기, 동작 모음."""
import json
from pathlib import Path
import shutil

from tools import dev_ministry_fighter_bake as bake
from tools import dev_ministry_fighter_reel as reel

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


def test_bake_also_writes_the_effects_sheet(qapp, tmp_path):
    folder = tmp_path / "sprites"
    assert bake.main(["--out", str(folder)]) == 0
    assert (folder / "effects.png").is_file()
    assert json.loads((folder / "effects.json").read_text(encoding="utf-8"))["animations"]["hit_star"]


def test_reel_sheet_writes_a_labelled_overview_and_frames_without_ffmpeg(qapp, tmp_path):
    assert reel.main(["--sheet", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "moves.png").is_file()
    frames = sorted((tmp_path / "moves_frames").glob("*.png"))
    assert len(frames) > 100                                  # 동작마다 두 번씩
    assert not list(tmp_path.glob("*.mp4"))                   # ffmpeg를 주지 않으면 장만 남긴다


def test_reel_reports_a_missing_ffmpeg(qapp, tmp_path, capsys):
    assert reel.main(["--sheet", "--out", str(tmp_path), "--ffmpeg", str(tmp_path / "none.exe")]) == 1
    assert "ffmpeg" in capsys.readouterr().out
