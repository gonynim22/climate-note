"""올려치기 전용 그림 도구(tools/ministry_fighter_art/launch_art.py)와 넣은 그림(설계 2026-11-23).

올려치기는 솟구치는 기술 등의 장을 빌려 썼다. Codex가 그린 다섯 장을 새 그림 시트 끝 칸에 덧붙이고(기존 칸 그대로),
도트 시트는 빌린 장을 끝 칸에 베껴 두 시트의 동작·장 수를 맞춘다.
"""
import json
from pathlib import Path
import re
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

def test_launch_from_covers_every_fighter(edition):
    """LAUNCH_FROM은 전용 그림 전 자료가 빌려 쓰던 장이다. 22명 모두 전용 그림을 넣은 지금은 도트 대체 그림(새 그림을 못
    읽을 때)의 근원으로만 쓰인다. 아직 전용 그림을 넣지 않은 캐릭터가 있으면 그 자료와 같아야 한다."""
    assert set(sheet.LAUNCH_FROM) == set(edition.fighters)
    for ident, (anim, picks) in sheet.LAUNCH_FROM.items():
        if ident not in sheet.LAUNCH_DRAWN:
            move = edition.fighters[ident].moves[content.LAUNCH]
            assert (move.anim, move.frames) == (anim, picks), ident


OLD_TICKS = dict.fromkeys(("budget", "defense", "family", "labor", "ocean", "veterans"), (4, 3, 7, 8, 8))  # 전용 그림 전 틱


@pytest.mark.parametrize("character", sorted(sheet.LAUNCH_FROM))
def test_dot_launch_shows_the_old_frame_while_it_hits(edition, character):
    """도트 대체 그림의 올려치기는 판정 틱마다 전용 그림 전과 같은 장을 보인다. 틱을 [4, 3, 7, 8, 8]에서 바꾼 6명도
    판정 7~10틱에 예전 판정 장(고른 장의 셋째)이 보인다(마지막 전체 검토 사소 1, 2026-11-23)."""
    move = edition.fighters[character].moves[content.LAUNCH]
    borrowed, picks = sheet.LAUNCH_FROM[character]
    old = content.Move("old", borrowed, OLD_TICKS.get(character, launch_art.TICKS), frames=picks)
    manifest, px = _listing(DATA / "sprites", character), _png(DATA / "sprites" / f"{character}.png")
    cells = manifest["animations"]
    for hit in move.hits:
        for tick in range(hit.active[0], hit.active[1] + 1):
            now = _cell(px, manifest, cells[sheet.LAUNCH_ANIM][move.frame_at(tick)])
            assert np.array_equal(now, _cell(px, manifest, cells[borrowed][old.frame_at(tick)])), tick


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

def _without_launch(folder: Path) -> Path:
    """저장소 기후부 새 그림 시트에서 launch를 뺀 사본(이미 전용 그림을 넣었어도 '처음 넣기'를 시험한다)."""
    folder.mkdir(parents=True)
    shutil.copyfile(DATA / "sprites_hd" / "climate.png", folder / "climate.png")
    listing = _listing(DATA / "sprites_hd", "climate")
    listing["animations"].pop("launch", None)
    (folder / "climate.json").write_text(json.dumps(listing, ensure_ascii=False), encoding="utf-8")
    return folder


def test_add_launch_appends_five_cells_and_keeps_every_old_cell(qapp, tmp_path):
    source = _without_launch(tmp_path / "source")
    added = launch_art.add_launch("climate", _strip(tmp_path / "cand"), source=source, out=tmp_path / "out")
    old, new = _listing(source, "climate"), _listing(tmp_path / "out", "climate")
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


def test_add_launch_replaces_an_existing_launch_in_place(qapp, tmp_path, monkeypatch):
    """이미 넣은 시트에 다시 넣어도 같은 시트다: 옮김은 갓 붙인 장에만 한 번 준다(사소 4). 대기를 베낀 합성 재료는
    옮김이 0이라 옮김 계산을 0이 아닌 값으로 고정한다."""
    monkeypatch.setattr(launch_art.hd_align, "shifts", lambda *args, **kwargs: {launch_art.LAUNCH: [3, -3, 6, 0, 3]})
    strip = _strip(tmp_path / "cand")
    first = launch_art.add_launch("climate", strip, out=tmp_path / "one")
    again = launch_art.add_launch("climate", strip, source=tmp_path / "one", out=tmp_path / "two")
    assert again.cells == first.cells and again.moves == first.moves and any(first.moves)   # 옮김이 있는 재료
    assert np.array_equal(_png(tmp_path / "two" / "climate.png"), _png(tmp_path / "one" / "climate.png"))  # 두 번 옮기지 않는다
    assert _listing(tmp_path / "two", "climate") == _listing(tmp_path / "one", "climate")


def test_measure_reads_the_launch_strike_frame(qapp, tmp_path, edition):
    launch_art.add_launch("climate", _strip(tmp_path / "cand"), out=tmp_path / "out")
    measured = launch_art.measure("climate", tmp_path / "out", edition=edition)
    assert len(measured.faces) == 5 and all(face is None or face > 0 for face in measured.faces)
    assert len(measured.heights) == 5 and abs(measured.heights[4] - 1) <= 0.02     # 대기를 그대로 넣었다
    assert measured.reach["box"] == 24 and measured.reach["frame"] == 1 and measured.reach["move"] == "launch"
    assert isinstance(measured.worse, bool) and isinstance(measured.walls, int)


# ── 자료·준비물·비교판 ──

def _borrowed_data(character: str, path: Path) -> Path:
    """저장소 캐릭터 자료의 launch 줄을 빌린 그림 꼴로 되돌린 사본(이미 전용 그림을 넣었어도 '줄 바꾸기'를 시험한다)."""
    borrowed, picks = sheet.LAUNCH_FROM[character]
    text = (DATA / "characters" / f"{character}.json").read_text(encoding="utf-8")
    text = re.sub(r'("launch": \{)"anim": "launch", "ticks": \[[0-9, ]+\],',
                  lambda match: f'{match.group(1)}"anim": "{borrowed}", "frames": [{", ".join(map(str, picks))}], '
                                f'"ticks": [4, 3, 7, 8, 8],', text)
    path.write_text(text, encoding="utf-8")
    return path


def test_retarget_data_rewrites_only_the_launch_line(tmp_path):
    path = _borrowed_data("budget", tmp_path / "budget.json")
    before = path.read_text(encoding="utf-8").splitlines()
    old = json.loads(path.read_text(encoding="utf-8"))
    assert old["moves"]["launch"]["anim"] == "crouch_sub_heavy"                # 시험 재료가 빌린 그림 꼴이다
    launch_art.retarget_data(Path(path))
    after = Path(path).read_text(encoding="utf-8").splitlines()
    changed = [index for index, (a, b) in enumerate(zip(before, after)) if a != b]
    assert len(before) == len(after) and len(changed) == 1
    new = json.loads(Path(path).read_text(encoding="utf-8"))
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


def test_board_names_the_current_column_by_what_the_data_uses(tmp_path):
    """비교판 '지금' 칸: 자료가 빌린 장을 쓰면 '지금(빌린 장)', 전용 그림을 쓰면 '지금(전용 그림)'(사소 7)."""
    assert launch_art.current_label("budget") == "지금(전용 그림)"
    borrowed = _borrowed_data("budget", tmp_path / "budget.json")
    assert launch_art.current_label("budget", data=tmp_path) == "지금(빌린 장)"
    assert borrowed.is_file()


def test_adopt_lists_the_steps_left_for_characters_not_yet_in_the_sheet_list(monkeypatch):
    """--adopt는 새 그림 시트와 자료만 바꾼다. LAUNCH_DRAWN에 없는 캐릭터는 도트 시트를 굽기 전까지 연도판이 읽히지
    않으므로 남은 단계를 알린다(사소 5)."""
    assert launch_art.steps_left(["climate", "budget"]) == []
    monkeypatch.setattr(sheet, "LAUNCH_DRAWN", ("climate",))
    lines = launch_art.steps_left(["climate", "budget"])
    assert lines and "budget" in lines[0] and "climate" not in lines[0]
    assert any("dev_ministry_fighter_bake.py" in line for line in lines)
    assert any("--menu --check" in line for line in lines)


def test_cli_prepares_both_candidates_from_a_plain_python_run(tmp_path):
    """`python tools/dev_ministry_fighter_launch_art.py`로 바로 돌려도 게임 자료(app_paths)를 찾는다."""
    import subprocess
    import sys

    done = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / "dev_ministry_fighter_launch_art.py"),
                           "--prepare", "climate", "--out", str(tmp_path)], capture_output=True, text=True,
                          encoding="utf-8", timeout=300, cwd=tmp_path)
    assert done.returncode == 0, done.stderr[-800:]
    assert all((tmp_path / "climate" / cand / "codex_prompt.md").is_file() for cand in ("a", "b"))


# ── 넣은 그림(설계 '확인'): 묶음마다 DRAWN에 더한다 ──

DRAWN = ("climate", "defense", "budget", "finance", "foreign", "culture", "science", "education",
         "veterans", "labor", "unification", "land", "industry", "interior", "family",
         "sme", "ocean", "justice", "agriculture", "welfare", "boss_finance", "boss_budget")  # 전용 올려치기 그림을 넣은 캐릭터


def test_drawn_list_is_the_sheet_list():
    assert set(sheet.LAUNCH_DRAWN) == set(DRAWN) and len(sheet.LAUNCH_DRAWN) == len(DRAWN)


def test_every_fighter_has_its_own_launch_art():
    """22명(명단 20 + 진화 보스 둘) 모두 전용 올려치기 그림을 넣었다: 빌린 장 표의 모두가 넣은 목록에 있다."""
    assert set(sheet.LAUNCH_DRAWN) == set(sheet.LAUNCH_FROM) and len(sheet.LAUNCH_DRAWN) == 22


@pytest.mark.parametrize("character", DRAWN)
def test_drawn_launch_uses_its_own_five_frames(edition, character):
    """수치는 그대로(30틱, 판정 7~10틱, 띄우기 56)이고 판정 틱이 늘 둘째 장(5~12틱)에 든다."""
    fighter = edition.fighters[character]
    move = fighter.moves[content.LAUNCH]
    assert (move.anim, move.frames, move.ticks) == ("launch", None, launch_art.TICKS)
    assert move.total == 30 and move.hits[0].active == (7, 10) and move.hits[0].launch == 56
    assert move.frame_at(7) == move.frame_at(10) == 1
    assert len(fighter.sheet.animations["launch"]) == len(fighter.sheet_hd.animations["launch"]) == 5


@pytest.mark.parametrize("character", DRAWN)
def test_launch_art_has_the_build_of_the_walk(edition, character):
    """그림 크기가 대기·걷기와 같다: 마지막 장(서기 직전)의 키가 대기 키의 0.93~1.07배이고, 장비를 들지 않은
    장(0·3·4번)의 얼굴 폭이 걷기 얼굴 폭 중앙값의 0.75~1.2배다. 얼굴 폭은 머리카락이 덮는 정도로 그림마다
    흔들리고(1묶음 외교부 후보 0.79·1.13, 머리 크기는 같음), 장비를 머리 위로 든 장(1·2번)은 손이 얼굴을 가려
    작게 재지므로(재경부 0.36) 위 한계 1.2만 본다(머리만 커진 그림, 마지막 전체 검토 사소 3)."""
    measured = launch_art.measure(character, DATA / "sprites_hd", edition=edition)
    assert 0.93 <= measured.heights[4] <= 1.07, measured.heights
    found = [measured.faces[index] for index in (0, 3, 4) if measured.faces[index] is not None]
    if character != "family":                # 얼굴(피부색)이 없는 정령
        assert len(found) >= 2 and all(0.75 <= face <= 1.2 for face in found), measured.faces
    assert all(face is None or face <= 1.2 for face in measured.faces), measured.faces


@pytest.mark.parametrize("character", DRAWN)
def test_launch_art_reaches_like_the_dots(edition, character):
    """판정 장의 앞끝이 상자에서 빌린 도트 장보다 더 벗어나지 않고, 벽에서 화면 밖으로 더 나가지 않는다."""
    measured = launch_art.measure(character, DATA / "sprites_hd", edition=edition)
    assert not measured.worse and measured.walls == 0, (measured.reach, measured.walls)
