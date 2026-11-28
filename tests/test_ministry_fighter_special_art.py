"""특수기 그림 다시 그리기 도구(tools/ministry_fighter_art/special_art.py, 2026-11-27).

↓↘→·↓↙← 두 기술이 거의 같아 보이던 캐릭터의 한 기술을 Codex 그림으로 같은 칸에 덮어쓴다. 장 수·칸 번호·자료는
그대로라 도트 시트와 캐릭터 자료는 바뀌지 않는다.
"""
import json
from pathlib import Path
import shutil

import numpy as np
import pytest
from PIL import Image

from ministry_fighter import content
from tools.ministry_fighter_art import hd_pilot, special_art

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


def _strip(character: str, folder: Path, tall: int | None = None) -> Path:
    """새 그림 대기 첫 장을 ×2로 키워 4×2 칸(384×512) 가운데 여덟 번 놓은 Codex 결과 흉내. tall이면 그 칸만 칸 높이 끝까지 세로로 늘인다(게임 칸 밖으로 나간다)."""
    manifest, px = _listing(DATA / "sprites_hd", character), _png(DATA / "sprites_hd" / f"{character}.png")
    idle = _cell(px, manifest, manifest["animations"]["idle"][0])
    ys, xs = np.nonzero(idle[:, :, 3])
    art = Image.fromarray(np.ascontiguousarray(idle[ys.min():ys.max() + 1, xs.min():xs.max() + 1]), "RGBA")
    art = art.resize((art.width * 2, art.height * 2), Image.Resampling.NEAREST)
    canvas = Image.new("RGBA", (1536, 1024), (0, 0, 0, 0))
    for index in range(8):
        piece = art.resize((art.width, 495), Image.Resampling.NEAREST) if index == tall else art
        x0, y0 = (index % 4) * 384, (index // 4) * 512
        canvas.alpha_composite(piece, (x0 + (384 - piece.width) // 2, y0 + 505 - piece.height))
    path = folder / "generated" / special_art.STRIP
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path)
    return path


@pytest.mark.parametrize("key", sorted(special_art.REDRAWS))
def test_redraw_plan_matches_the_sheet(key):
    """동작안의 장 수가 새 그림·도트 시트의 그 동작 장 수와 같고(그래서 자료·도트 시트를 바꾸지 않는다), 그 칸을 다른
    동작이 같이 쓰지 않는다. 다시 그릴 일의 키는 캐릭터와 다를 수 있다(외교부 넘기기 foreign_toss)."""
    redraw, character = special_art.REDRAWS[key], special_art.who(key)
    fine, dot = _listing(DATA / "sprites_hd", character), _listing(DATA / "sprites", character)
    assert len(redraw.poses) == len(fine["animations"][redraw.anim]) == len(dot["animations"][redraw.anim])
    assert special_art._check_count(key, fine) == fine["animations"][redraw.anim]
    assert len({pose for pose, _text in redraw.poses}) == len(redraw.poses)


def test_replace_overwrites_only_the_move_cells(qapp, tmp_path):
    done = special_art.replace_special("culture", _strip("culture", tmp_path / "cand"), out=tmp_path / "out")
    old, new = _listing(DATA / "sprites_hd", "culture"), _listing(tmp_path / "out", "culture")
    assert new == old                                                      # 목록 그대로
    assert done.cells == tuple(old["animations"]["special_back_kick"]) and len(done.moves) == 6
    before, after = _png(DATA / "sprites_hd" / "culture.png"), _png(tmp_path / "out" / "culture.png")
    assert before.shape == after.shape
    total = max(c for cells in old["animations"].values() for c in cells) + 1
    for index in range(total):
        if index not in done.cells:
            assert np.array_equal(_cell(before, old, index), _cell(after, new, index)), index
    colors = {tuple(c) for c in before[before[:, :, 3] > 0][:, :3].tolist()}
    idle_height = _solid_height(_cell(before, old, old["animations"]["idle"][0]))
    for index in done.cells:
        art = _cell(after, new, index)
        assert set(np.unique(art[:, :, 3]).tolist()) == {0, 255}, index
        assert {tuple(c) for c in art[art[:, :, 3] > 0][:, :3].tolist()} <= colors, index
        assert abs(_solid_height(art) - idle_height) <= 2, index


def test_replace_refuses_art_that_leaves_the_cell(qapp, tmp_path):
    with pytest.raises(hd_pilot.PilotError, match="밖으로"):
        special_art.replace_special("culture", _strip("culture", tmp_path / "cand", tall=3), out=tmp_path / "out")


def test_replace_needs_the_generated_folder(qapp, tmp_path):
    strip = _strip("culture", tmp_path / "cand")
    moved = shutil.copyfile(strip, tmp_path / special_art.STRIP)
    with pytest.raises(ValueError, match="generated"):
        special_art.replace_special("culture", Path(moved), out=tmp_path / "out")


def test_measure_reads_every_version_of_the_move(qapp, tmp_path, edition):
    special_art.replace_special("foreign", _strip("foreign", tmp_path / "cand"), out=tmp_path / "out")
    measured = special_art.measure("foreign", tmp_path / "out", edition=edition)
    assert len(measured.faces) == len(measured.heights) == 6
    assert abs(measured.heights[-1] - 1) <= 0.02                           # 대기를 그대로 넣었다
    assert {row["move"] for row in measured.reach} == {"special_palm_light", "special_palm_heavy", "special_palm_ex"}
    assert {row["hit"] for row in measured.reach} == {1, 2}                # 두 손바닥 밀기 2타
    assert isinstance(measured.walls, int) and isinstance(measured.worse, tuple)


@pytest.mark.parametrize("key", sorted(special_art.REDRAWS))
def test_request_lists_every_pose_then_idle_fillers(key):
    redraw = special_art.REDRAWS[key]
    text = special_art.request(key, 4)
    assert "{" not in text and "}" not in text
    assert "Keep each fighter exactly as in the attached reference illustration" in text
    numbered = [line for line in text.splitlines() if line[:2].rstrip(".").isdigit() and ". " in line[:4]]
    assert len(numbered) == 8 and numbered[0].startswith("1. idle_reference")
    for index, (pose, _text) in enumerate(redraw.poses, 2):
        assert numbered[index - 1].startswith(f"{index}. {pose}:")
    assert all("idle_again" in line for line in numbered[len(redraw.poses) + 1:])
    assert ("She is a woman" in text) == redraw.woman
    assert special_art.STRIP in text


def test_prepare_writes_the_codex_inputs(qapp, tmp_path, edition):
    folder = special_art.prepare("interior", tmp_path / "a", edition=edition)
    assert (folder / "generated").is_dir()
    canon = ROOT / "tools" / "ministry_fighter_art" / "reference" / "interior.png"
    assert (folder / "canon.png").read_bytes() == canon.read_bytes()
    for name in ("idle.png", "walk.png", "guide.png"):
        with Image.open(folder / name) as image:
            assert (image.size, image.mode) == ((1536, 1024), "RGBA"), name
    guide = _png(folder / "guide.png")
    assert np.all(guide[:, :, :3] == special_art.GUIDE_COLOR, axis=2).any()   # 소리 탄 나오는 자리
    assert "ev_kneel" in (folder / "codex_prompt.md").read_text(encoding="utf-8")


def test_foreign_toss_is_its_own_job_on_the_foreign_sheet():
    redraw = special_art.REDRAWS["foreign_toss"]
    assert special_art.who("foreign_toss") == "foreign" and special_art.who("culture") == "culture"
    assert redraw.anim == "special_handshake_toss" and redraw.woman and len(redraw.poses) == 5


def test_prepare_draws_no_box_for_a_move_without_hits(qapp, tmp_path, edition):
    folder = special_art.prepare("foreign_toss", tmp_path / "a", edition=edition)
    guide = _png(folder / "guide.png")
    assert not np.all(guide[:, :, :3] == special_art.GUIDE_COLOR, axis=2).any()   # 판정 상자 없음
    canon = ROOT / "tools" / "ministry_fighter_art" / "reference" / "foreign.png"
    assert (folder / "canon.png").read_bytes() == canon.read_bytes()
    assert "ht_swing" in (folder / "codex_prompt.md").read_text(encoding="utf-8")


def test_replace_and_measure_a_toss_job(qapp, tmp_path, edition):
    done = special_art.replace_special("foreign_toss", _strip("foreign", tmp_path / "cand"), out=tmp_path / "out")
    assert done.cells == tuple(_listing(DATA / "sprites_hd", "foreign")["animations"]["special_handshake_toss"])
    measured = special_art.measure("foreign_toss", tmp_path / "out", edition=edition)
    assert measured.reach == () and len(measured.heights) == 5


def test_board_draws_one_block_per_character(qapp, tmp_path, edition):
    columns = [("지금", DATA / "sprites_hd", None, ""), ("A", None, None, "칸 밖으로 나감")]
    special_art.board([("culture", columns)], tmp_path / "one.png", edition=edition)
    special_art.board([("culture", columns), ("interior", columns)], tmp_path / "two.png", edition=edition)
    with Image.open(tmp_path / "one.png") as one, Image.open(tmp_path / "two.png") as two:
        assert two.height > one.height and two.width >= one.width


def test_cli_prepares_both_candidates_from_a_plain_python_run(tmp_path):
    """`python tools/dev_ministry_fighter_special_art.py`로 바로 돌려도 게임 자료(app_paths)를 찾는다."""
    import subprocess
    import sys

    done = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / "dev_ministry_fighter_special_art.py"),
                           "--prepare", "foreign", "--out", str(tmp_path)], capture_output=True, text=True,
                          encoding="utf-8", timeout=300, cwd=tmp_path)
    assert done.returncode == 0, done.stderr[-800:]
    assert all((tmp_path / "foreign" / cand / "codex_prompt.md").is_file() for cand in ("a", "b"))


# ── 넣은 그림(2026-11-27 사용자 "추천대로(셋 다 A)", 외교부 넘기기는 2026-11-28 사용자 "A로") ──

REDRAWN = ("culture", "interior", "foreign", "foreign_toss")   # 다시 그린 그림을 넣은 일


PENDING = ()                                        # 동작안은 있으나 아직 고르지 않은 일(넣으면 REDRAWN으로 옮긴다)


def test_redrawn_list_is_the_plan():
    assert set(REDRAWN) | set(PENDING) == set(special_art.REDRAWS) and not set(REDRAWN) & set(PENDING)


@pytest.mark.parametrize("character", REDRAWN)
def test_redrawn_art_keeps_the_build(edition, character):
    """마지막 장(서기 직전)의 키가 대기 키의 0.93~1.07배이고, 얼굴이 커지지 않았다(1.2배 이하). 문체부의 등 돌린 장은
    뒷머리만 보여 얼굴이 작게 잰다."""
    measured = special_art.measure(character, DATA / "sprites_hd", edition=edition)
    assert 0.93 <= measured.heights[-1] <= 1.07, measured.heights
    assert all(face is None or face <= 1.2 for face in measured.faces), measured.faces


@pytest.mark.parametrize("character", REDRAWN)
def test_redrawn_art_reaches_like_the_dots(edition, character):
    """판정 장의 앞끝이 상자에서 옛 도트보다 더 벗어나지 않고, 벽에서 화면 밖으로 더 나가지 않는다."""
    measured = special_art.measure(character, DATA / "sprites_hd", edition=edition)
    assert not measured.worse and measured.walls == 0, (measured.worse, measured.walls)
