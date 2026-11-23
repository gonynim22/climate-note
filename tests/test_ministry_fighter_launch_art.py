"""올려치기 전용 그림 도구(tools/ministry_fighter_art/launch_art.py)와 넣은 그림(설계 2026-11-23).

올려치기는 솟구치는 기술 등의 장을 빌려 썼다. Codex가 그린 다섯 장을 새 그림 시트 끝 칸에 덧붙이고(기존 칸 그대로),
도트 시트는 빌린 장을 끝 칸에 베껴 두 시트의 동작·장 수를 맞춘다.
"""
import json
from pathlib import Path
import shutil

import numpy as np
import pytest
from PIL import Image

from ministry_fighter import content
from tools.ministry_fighter_art import hd_pilot, launch_art, sheet

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "ministry_fighter" / "data" / "2026"


@pytest.fixture(scope="module")
def edition():
    return content.load_edition(content.data_folder())


def _png(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGBA")).copy()


def _cell(px: np.ndarray, manifest: dict, index: int) -> np.ndarray:
    (w, h), columns = manifest["cell"], manifest["columns"]
    return px[(index // columns) * h:(index // columns + 1) * h, (index % columns) * w:(index % columns + 1) * w]


def _listing(folder: Path, name: str) -> dict:
    return json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))


def _solid_height(cell: np.ndarray) -> int:
    ys = np.flatnonzero((cell[:, :, 3] >= 200).any(axis=1))
    return int(ys[-1] + 1 - ys[0])


def _strip(folder: Path, tall: int | None = None) -> Path:
    """기후부 새 그림 대기 첫 장을 ×2로 키워 3×2 칸(512×512) 가운데 여섯 번 놓은 Codex 결과 흉내.
    tall이면 그 칸 그림만 세로 1.6배."""
    manifest, px = _listing(DATA / "sprites_hd", "climate"), _png(DATA / "sprites_hd" / "climate.png")
    idle = _cell(px, manifest, manifest["animations"]["idle"][0])
    ys, xs = np.nonzero(idle[:, :, 3])
    art = Image.fromarray(np.ascontiguousarray(idle[ys.min():ys.max() + 1, xs.min():xs.max() + 1]), "RGBA")
    art = art.resize((art.width * 2, art.height * 2), Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", (1536, 1024), (0, 0, 0, 0))
    for index in range(6):
        piece = art.resize((art.width, int(art.height * 1.6)), Image.Resampling.NEAREST) if index == tall else art
        x0, y0 = (index % 3) * 512, (index // 3) * 512
        canvas.alpha_composite(piece, (x0 + (512 - piece.width) // 2, y0 + 500 - piece.height))
    path = folder / "generated" / "launch.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)
    return path


# ── 도트 시트: 빌린 장을 끝 칸에 베낀다 ──

def test_launch_from_matches_the_borrowed_frames_in_the_data(edition):
    assert set(sheet.LAUNCH_FROM) == set(edition.fighters)
    for ident, (anim, picks) in sheet.LAUNCH_FROM.items():
        if ident not in sheet.LAUNCH_DRAWN:
            move = edition.fighters[ident].moves[content.LAUNCH]
            assert (move.anim, move.frames) == (anim, picks), ident


def test_dot_sheet_copies_the_borrowed_frames_for_drawn_characters(qapp, monkeypatch):
    monkeypatch.setattr(sheet, "LAUNCH_DRAWN", ())
    plain = sheet.build("climate")
    monkeypatch.setattr(sheet, "LAUNCH_DRAWN", ("climate",))
    drawn = sheet.build("climate")
    before = plain.manifest["animations"]
    cells = drawn.manifest["animations"][sheet.LAUNCH_ANIM]
    total = sum(len(c) for c in before.values())
    assert sheet.LAUNCH_ANIM not in before and cells == list(range(total, total + 5))
    assert {k: v for k, v in drawn.manifest["animations"].items() if k != sheet.LAUNCH_ANIM} == before
    anim, picks = sheet.LAUNCH_FROM["climate"]
    px = sheet.pixels(drawn.image)
    for cell, pick in zip(cells, picks):
        assert np.array_equal(_cell(px, drawn.manifest, cell), _cell(px, drawn.manifest, before[anim][pick]))


# ── 새 그림 시트: 다섯 장을 덧붙인다 ──

def test_add_launch_appends_five_cells_and_keeps_every_old_cell(qapp, tmp_path):
    added = launch_art.add_launch("climate", _strip(tmp_path / "cand"), out=tmp_path / "out")
    old, new = _listing(DATA / "sprites_hd", "climate"), _listing(tmp_path / "out", "climate")
    assert added.cells == tuple(range(192, 197)) and len(added.moves) == 5
    assert new["animations"]["launch"] == list(range(192, 197)) and new["dot_scale"] == 3
    assert {k: v for k, v in new["animations"].items() if k != "launch"} == old["animations"]
    assert (new["cell"], new["origin"], new["columns"]) == (old["cell"], old["origin"], old["columns"])
    before, after = _png(DATA / "sprites_hd" / "climate.png"), _png(tmp_path / "out" / "climate.png")
    for index in range(192):
        assert np.array_equal(_cell(before, old, index), _cell(after, new, index)), index
    colors = {tuple(c) for c in before[before[:, :, 3] > 0][:, :3].tolist()}
    idle_height = _solid_height(_cell(before, old, old["animations"]["idle"][0]))
    for index in added.cells:
        art = _cell(after, new, index)
        assert set(np.unique(art[:, :, 3]).tolist()) == {0, 255}, index
        assert {tuple(c) for c in art[art[:, :, 3] > 0][:, :3].tolist()} <= colors, index
        assert abs(_solid_height(art) - idle_height) <= 2, index


def test_add_launch_refuses_art_that_leaves_the_cell(qapp, tmp_path):
    with pytest.raises(hd_pilot.PilotError, match="밖으로"):
        launch_art.add_launch("climate", _strip(tmp_path / "cand", tall=2), out=tmp_path / "out")


def test_add_launch_needs_the_generated_folder(qapp, tmp_path):
    strip = _strip(tmp_path / "cand")
    moved = shutil.copyfile(strip, tmp_path / "launch.png")
    with pytest.raises(ValueError, match="generated"):
        launch_art.add_launch("climate", Path(moved), out=tmp_path / "out")


def test_add_launch_replaces_an_existing_launch_in_place(qapp, tmp_path):
    strip = _strip(tmp_path / "cand")
    first = launch_art.add_launch("climate", strip, out=tmp_path / "one")
    again = launch_art.add_launch("climate", strip, source=tmp_path / "one", out=tmp_path / "two")
    assert again.cells == first.cells
    assert _png(tmp_path / "two" / "climate.png").shape == _png(tmp_path / "one" / "climate.png").shape
    assert _listing(tmp_path / "two", "climate") == _listing(tmp_path / "one", "climate")


def test_measure_reads_the_launch_strike_frame(qapp, tmp_path, edition):
    launch_art.add_launch("climate", _strip(tmp_path / "cand"), out=tmp_path / "out")
    measured = launch_art.measure("climate", tmp_path / "out", edition=edition)
    assert len(measured.faces) == 5 and all(face is None or face > 0 for face in measured.faces)
    assert measured.reach["box"] == 24 and measured.reach["frame"] == 1 and measured.reach["move"] == "launch"
    assert isinstance(measured.worse, bool) and isinstance(measured.walls, int)


# ── 자료·준비물·비교판 ──

def test_retarget_data_rewrites_only_the_launch_line(tmp_path):
    path = shutil.copyfile(DATA / "characters" / "budget.json", tmp_path / "budget.json")
    before = Path(path).read_text(encoding="utf-8").splitlines()
    launch_art.retarget_data(Path(path))
    after = Path(path).read_text(encoding="utf-8").splitlines()
    changed = [index for index, (a, b) in enumerate(zip(before, after)) if a != b]
    assert len(before) == len(after) and len(changed) == 1
    old, new = (json.loads((DATA / "characters" / "budget.json").read_text(encoding="utf-8")),
                json.loads(Path(path).read_text(encoding="utf-8")))
    assert new["moves"]["launch"]["anim"] == "launch" and "frames" not in new["moves"]["launch"]
    assert new["moves"]["launch"]["ticks"] == [5, 8, 5, 6, 6]
    rest = {k: v for k, v in old["moves"]["launch"].items() if k not in ("anim", "frames", "ticks")}
    assert {k: v for k, v in new["moves"]["launch"].items() if k not in ("anim", "ticks")} == rest
    assert {k: v for k, v in new["moves"].items() if k != "launch"} == {k: v for k, v in old["moves"].items()
                                                                          if k != "launch"}
    with pytest.raises(ValueError):
        launch_art.retarget_data(Path(path))


def test_prepare_writes_the_codex_inputs(qapp, tmp_path):
    folder = launch_art.prepare("climate", tmp_path / "a")
    assert folder == tmp_path / "a" and (folder / "generated").is_dir()
    canon = ROOT / "tools" / "ministry_fighter_art" / "reference" / "climate.png"
    assert (folder / "canon.png").read_bytes() == canon.read_bytes()                # 기준 그림 그대로
    for name in ("idle.png", "walk.png", "guide.png"):
        with Image.open(folder / name) as image:
            assert (image.size, image.mode) == ((1536, 1024), "RGBA"), name
    guide = _png(folder / "guide.png")
    assert np.all(guide[:, :, :3] == launch_art.GUIDE_COLOR, axis=2).any()
    prompt = (folder / "codex_prompt.md").read_text(encoding="utf-8")
    assert "{" not in prompt and "}" not in prompt
    assert "Keep each fighter exactly as in the attached reference illustration" in prompt
    assert launch_art.ACTIONS["climate"].strike in prompt and "She is a woman" in prompt


def test_board_draws_one_row_per_character(qapp, tmp_path):
    columns = [("지금", DATA / "sprites_hd", None, ""), ("A", None, None, "칸 밖으로 나감")]
    launch_art.board([("climate", columns)], tmp_path / "one.png")
    launch_art.board([("climate", columns), ("defense", columns)], tmp_path / "two.png")
    with Image.open(tmp_path / "one.png") as one, Image.open(tmp_path / "two.png") as two:
        assert one.width == two.width and two.height > one.height
