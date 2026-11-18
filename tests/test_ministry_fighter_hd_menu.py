"""메뉴·오프닝·엔딩용 작은 새 그림 시트와 얼굴 모음(tools/ministry_fighter_art/hd_menu.py, sprites_hd/menu).

대전 시트(sprites_hd)에서 메뉴가 쓰는 장만 모으고(2026-11-18 오프닝·선택 화면의 옛 도트를 새 그림으로), 얼굴 칸은
얼굴 가운데를 기준점으로 한 얼굴 모음 한 장에서 꺼낸다. 화소는 대전 시트와 같아야 한다(대전 시트를 다시 구우면
--menu로 다시 만든다).
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from ministry_fighter import content
from tools.ministry_fighter_art import hd_menu

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "ministry_fighter" / "data" / "2026"


def test_shipped_menu_sheets_match_the_fine_sheets():
    """저장소의 sprites_hd/menu가 지금 대전 시트로 만든 것과 목록·화소까지 같다(다시 굽고 --menu를 잊지 않았다)."""
    assert hd_menu.stale() == []


def test_menu_sheet_keeps_the_dot_grid_and_the_frames(tmp_path):
    pixels, manifest = hd_menu.read_sheet(DATA / "sprites_hd", "climate")
    sheet, listing = hd_menu.menu_sheet(pixels, manifest)
    scale = manifest["dot_scale"]
    assert listing["dot_scale"] == scale
    assert all(value % scale == 0 for value in (*listing["cell"], *listing["origin"]))   # 가장자리가 도트 격자 위
    assert list(listing["animations"]) == list(content.MENU_ANIMATIONS)
    (w, h), (ox, oy) = listing["cell"], listing["origin"]
    fx, fy = manifest["origin"]
    assert 0 <= fx - ox and fx - ox + w <= manifest["cell"][0] and 0 <= fy - oy and fy - oy + h <= manifest["cell"][1]
    for anim in content.MENU_ANIMATIONS:
        for small_index, big_index in zip(listing["animations"][anim], manifest["animations"][anim]):
            small = hd_menu.cell(sheet, listing, small_index)
            big = hd_menu.cell(pixels, manifest, big_index)
            assert np.array_equal(small, big[fy - oy:fy - oy + h, fx - ox:fx - ox + w]), (anim, big_index)
            assert big[:, :, 3].sum() == small[:, :, 3].sum(), (anim, big_index)          # 잘라 낸 곳에 그림이 없다


def test_portraits_put_the_face_centre_on_the_origin():
    sheets = {ident: hd_menu.read_sheet(DATA / "sprites_hd", ident) for ident in ("climate", "family", "ocean")}
    atlas, listing = hd_menu.portraits(sheets)
    reach = hd_menu.PORTRAIT_REACH * 3
    assert listing["cell"] == [2 * reach, 2 * reach] and listing["origin"] == [reach, reach]
    assert list(listing["animations"]) == ["climate", "family", "ocean"]
    pixels, manifest = sheets["climate"]
    idle = hd_menu.cell(pixels, manifest, manifest["animations"]["idle"][0])
    x, y = hd_menu.face_center(idle, "climate")
    face = hd_menu.cell(atlas, listing, listing["animations"]["climate"][0])
    assert np.array_equal(face, idle[y - reach:y + reach, x - reach:x + reach])


def test_face_center_uses_the_nudges_and_a_silhouette_row_without_skin():
    pixels, manifest = hd_menu.read_sheet(DATA / "sprites_hd", "family")
    idle = hd_menu.cell(pixels, manifest, manifest["animations"]["idle"][0])
    rows = np.flatnonzero((idle[:, :, 3] > 0).any(axis=1))
    plain = int(rows[0] + hd_menu.NO_FACE_ROW * (rows[-1] + 1 - rows[0]))
    assert hd_menu.face_center(idle, "family")[1] == plain + hd_menu.FACE_NUDGE["family"][1]


def test_stale_finds_changed_pixels_and_missing_sheets(tmp_path):
    fine, out = tmp_path / "fine", tmp_path / "menu"
    fine.mkdir()
    for ident in ("climate", "defense"):
        for suffix in (".png", ".json"):
            shutil.copyfile(DATA / "sprites_hd" / f"{ident}{suffix}", fine / f"{ident}{suffix}")
    hd_menu.build(fine, out)
    assert hd_menu.stale(fine, out) == []
    from PIL import Image
    with Image.open(out / "defense.png") as opened:
        changed = np.array(opened.convert("RGBA"))
    spot = np.argwhere(changed[:, :, 3] > 0)[0]
    changed[spot[0], spot[1]] = (1, 2, 3, 255)
    Image.fromarray(changed, "RGBA").save(out / "defense.png")
    (out / "climate.json").unlink()
    assert hd_menu.stale(fine, out) == ["climate: 메뉴 시트가 없습니다", "defense: 화소가 다릅니다"]


def test_menu_command_checks_the_shipped_sheets():
    done = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / "dev_ministry_fighter_hd.py"),
                           "--menu", "--check"], capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "맞습니다" in done.stdout


def test_check_needs_menu():
    done = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / "dev_ministry_fighter_hd.py"),
                           "--check"], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 2 and "--menu" in done.stderr


@pytest.mark.parametrize("name", ["climate", "portraits"])
def test_menu_listing_is_what_the_game_reads(name):
    with open(DATA / "sprites_hd" / "menu" / f"{name}.json", encoding="utf-8") as handle:
        listing = json.load(handle)
    assert set(listing) == {"cell", "origin", "columns", "dot_scale", "animations"}
