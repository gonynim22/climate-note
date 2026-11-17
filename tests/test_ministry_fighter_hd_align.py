"""128 새 그림을 옛 도트의 몸통 자리에 맞춰 굽는 도구(tools/ministry_fighter_art/hd_align.py)와 판정 대조표.

옛 도트는 판정 상자에 맞춰 그렸고, 공격할 때 몸이 앞으로 나간다. Codex 시험판은 모든 자세의 몸통을 기준점에
두었으므로, 장마다 새 그림의 몸통(겉옷)을 옛 도트의 몸통 자리로 옮긴다(작업 기록 '기후부 128 판정 맞추기').
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QImage

from ministry_fighter import content
from tools.ministry_fighter_art import hd_align

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "ministry_fighter" / "data" / "2026"
SKIN = (240, 190, 150, 255)              # 기후부 얼굴 피부색
JACKET = (40, 150, 140, 255)             # 기후부 청록 겉옷


def _cell(w: int, h: int, *blocks) -> np.ndarray:
    """(색, x0, y0, x1, y1) 덩어리를 칠한 투명 칸(RGBA 배열, 끝은 포함하지 않는다)."""
    cell = np.zeros((h, w, 4), np.uint8)
    for color, x0, y0, x1, y1 in blocks:
        cell[y0:y1, x0:x1] = color
    return cell


def _image(cells: list[np.ndarray], columns: int) -> QImage:
    h, w = cells[0].shape[:2]
    rows = (len(cells) + columns - 1) // columns
    sheet = np.zeros((rows * h, columns * w, 4), np.uint8)
    for index, cell in enumerate(cells):
        x, y = (index % columns) * w, (index // columns) * h
        sheet[y:y + h, x:x + w] = cell
    image = QImage(sheet.data, sheet.shape[1], sheet.shape[0], sheet.shape[1] * 4, QImage.Format_RGBA8888)
    return image.copy()


def _rgba(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4).copy()


def test_torso_is_the_middle_jacket_column_below_the_face():
    cell = _cell(40, 40,
                 (SKIN, 10, 4, 17, 10),             # 얼굴(가장 큰 피부색 덩어리) 4~9줄
                 (JACKET, 20, 10, 31, 21),          # 겉옷 20~30열 → 가운데 25
                 (JACKET, 0, 0, 3, 4),              # 얼굴 가운데보다 위(새싹·바람개비)는 보지 않는다
                 (JACKET, 0, 30, 4, 36))            # 얼굴 아래 얼굴 키 두 배보다 밑(바지 쪽)도 보지 않는다
    assert hd_align.torso_x(cell, "climate") == 25.0


def test_torso_is_unknown_with_too_few_jacket_pixels():
    assert hd_align.torso_x(_cell(20, 20, (JACKET, 5, 5, 8, 6)), "climate") is None


def test_a_character_without_a_torso_rule_is_refused():
    with pytest.raises(ValueError, match="몸통 색 규칙"):
        hd_align.torso_x(_cell(20, 20), "defense")


def _old_and_new():
    """옛 도트(1화소 = 1칸, 기준 x 10)와 새 그림(3화소 = 1칸, 기준 x 30), 동작 idle 두 장."""
    old = _image([_cell(20, 20, (JACKET, 11, 5, 14, 11)), _cell(20, 20)], 2)          # 몸통 12 → 앞 2칸, 둘째 장 모름
    new = _image([_cell(60, 60, (JACKET, 25, 10, 30, 20)), _cell(60, 60, (JACKET, 40, 10, 45, 20))], 2)  # 몸통 27 → 뒤 3화소
    old_manifest = {"cell": [20, 20], "origin": [10, 19], "columns": 2, "animations": {"idle": [0, 1]}}
    new_manifest = {"cell": [60, 60], "origin": [30, 57], "columns": 2, "animations": {"idle": [0, 1]}}
    return old, old_manifest, new, new_manifest


def test_shifts_put_the_new_torso_on_the_old_torso():
    old, old_manifest, new, new_manifest = _old_and_new()
    # 옛 몸통 앞 2칸 = 새 그림 6화소, 새 몸통 뒤 3화소 → 앞으로 9화소. 옛 몸통을 모르는 장은 그대로 둔다.
    assert hd_align.shifts(old, old_manifest, new, new_manifest, "climate", 3) == {"idle": [9, 0]}


def test_aligned_moves_each_cell_by_its_own_shift():
    _old, _om, new, new_manifest = _old_and_new()
    moved = _rgba(hd_align.aligned(new, new_manifest, {"idle": [9, 0]}))
    before = _rgba(new)
    assert np.array_equal(moved[:, 9:60], before[:, 0:51])           # 첫 칸은 오른쪽으로 9화소
    assert not moved[:, 0:9].any()
    assert np.array_equal(moved[:, 60:120], before[:, 60:120])       # 둘째 칸은 그대로


def test_aligned_refuses_to_push_art_out_of_its_cell():
    _old, _om, new, new_manifest = _old_and_new()
    with pytest.raises(ValueError, match="칸 밖"):
        hd_align.aligned(new, new_manifest, {"idle": [0, 20]})       # 둘째 칸 40~44열 + 20 → 60 넘음


def test_aligned_refuses_one_cell_with_two_different_shifts():
    _old, _om, new, new_manifest = _old_and_new()
    shared = {**new_manifest, "animations": {"idle": [0, 1], "walk_f": [0]}}
    with pytest.raises(ValueError, match="같은 칸"):
        hd_align.aligned(new, shared, {"idle": [3, 0], "walk_f": [6]})


def test_fine_manifest_drops_the_pilot_note_and_records_the_dot_scale():
    source = {"cell": [256, 208], "origin": [128, 184], "columns": 16, "animations": {"idle": [0]},
              "note": "Art review pilot only."}
    assert hd_align.fine_manifest(source, 3) == {"cell": [256, 208], "origin": [128, 184], "columns": 16,
                                                 "dot_scale": 3, "animations": {"idle": [0]}}
    assert list(hd_align.fine_manifest(source, 3)) == ["cell", "origin", "columns", "dot_scale", "animations"]


def _sheet_image(folder: Path, name: str) -> tuple[QImage, dict]:
    with open(folder / f"{name}.json", encoding="utf-8") as handle:
        return QImage(str(folder / f"{name}.png")), json.load(handle)


def test_the_shipped_fine_sheet_puts_every_torso_on_the_dot_torso():
    old, old_manifest = _sheet_image(DATA / "sprites", "climate")
    new, new_manifest = _sheet_image(DATA / "sprites_hd", "climate")
    scale = new_manifest["dot_scale"]
    old_px, new_px = _rgba(old), _rgba(new)
    far = []
    for anim, cells in old_manifest["animations"].items():
        for index, (a, b) in enumerate(zip(cells, new_manifest["animations"][anim])):
            o = hd_align.torso_x(hd_align.cell_pixels(old_px, old_manifest, a), "climate")
            n = hd_align.torso_x(hd_align.cell_pixels(new_px, new_manifest, b), "climate")
            if o is None or n is None:
                continue
            gap = (n - new_manifest["origin"][0]) / scale - (o - old_manifest["origin"][0])
            if abs(gap) > 0.2:
                far.append((anim, index, round(gap, 2)))
    assert far == []


def test_baking_the_shipped_fine_sheet_again_changes_nothing(tmp_path):
    """맞춘 시트를 다시 맞춰도 그대로다(저장소의 sprites_hd가 이 도구로 구운 결과다)."""
    report = hd_align.bake(DATA / "sprites_hd", "climate", tmp_path, 3)
    assert report.moved == 0
    with open(tmp_path / "climate.json", encoding="utf-8") as a, open(DATA / "sprites_hd" / "climate.json",
                                                                      encoding="utf-8") as b:
        assert json.load(a) == json.load(b)
    assert np.array_equal(_rgba(QImage(str(tmp_path / "climate.png"))),
                          _rgba(QImage(str(DATA / "sprites_hd" / "climate.png"))))


@pytest.fixture(scope="module")
def climate():
    return content.load_edition(content.data_folder()).characters["climate"]


def test_reach_has_one_row_for_every_hit_of_every_move(climate):
    rows = hd_align.reach(climate)
    assert len(rows) == sum(len(move.hits) for move in climate.moves.values())
    first = rows[0]
    assert set(first) == {"move", "anim", "hit", "frame", "box", "dot", "fine"}


def test_reach_names_the_pose_when_the_pilot_poses_are_given(climate):
    poses = {anim: [f"{anim}-{i}" for i in range(len(cells))] for anim, cells in climate.sheet.animations.items()}
    row = hd_align.reach(climate, poses)[0]
    assert row["pose"] == f"{row['anim']}-{row['frame']}"


def test_pilot_poses_reads_the_pose_names_of_the_codex_pilot(tmp_path):
    (tmp_path / "animations.json").write_text(json.dumps(
        {"fps": 60, "animations": [{"id": "idle", "poses": ["idle", "idle"], "cells": [0, 1]},
                                   {"id": "run", "poses": ["run_contact_a", "run_flight_a"], "cells": [2, 3]}]}),
        encoding="utf-8")
    assert hd_align.pilot_poses(tmp_path) == {"idle": ["idle", "idle"], "run": ["run_contact_a", "run_flight_a"]}
    assert hd_align.pilot_poses(tmp_path / "없는 폴더") is None


def test_walls_list_only_frames_that_leave_the_screen_further_than_the_dots_did(climate):
    rows = hd_align.walls(climate)
    assert rows == sorted(rows, key=lambda row: -row["fine"])
    for row in rows:
        assert row["fine"] > max(hd_align.WALL_SLACK, row["dot"])
        assert row["side"] in ("왼쪽 벽", "오른쪽 벽")


def test_report_has_the_reach_and_wall_tables(climate):
    text = hd_align.report(climate)
    assert text.startswith("# 기후부 128 판정 대조표")
    assert "| 기술 | 타 |" in text and "## 벽에서" in text


def test_the_tool_bakes_into_a_folder_and_writes_the_report(tmp_path):
    out = tmp_path / "sprites_hd"
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_hd.py"),
                           "--source", str(DATA / "sprites_hd"), "--out", str(out),
                           "--report", str(tmp_path / "reach.md")],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300,
                          env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8",
                               "QT_QPA_PLATFORM": "offscreen"})
    assert done.returncode == 0, done.stderr
    assert (out / "climate.png").is_file() and (out / "climate.json").is_file()
    assert (tmp_path / "reach.md").read_text(encoding="utf-8").startswith("# 기후부 128 판정 대조표")
    assert "옮긴 장 0" in done.stdout
