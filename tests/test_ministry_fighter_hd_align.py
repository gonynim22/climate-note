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
from tools.ministry_fighter_art import hd_align, torso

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


def test_a_character_without_an_override_needs_its_idle():
    with pytest.raises(ValueError, match="대기 자세"):
        hd_align.torso_x(_cell(20, 20), "defense")


def _all_cells(px: np.ndarray, manifest: dict):
    for cells in manifest["animations"].values():
        for index in cells:
            yield hd_align.cell_pixels(px, manifest, index)


def test_sampled_colors_agree_with_the_climate_jacket_rule():
    """대기 자세에서 뽑은 색 규칙이 기후부 겉옷 규칙과 거의 같은 몸통을 잰다(옛 도트·새 그림 모두)."""
    for folder in (DATA / "sprites", DATA / "sprites_hd"):
        image, manifest = _sheet_image(folder, "climate")
        px = _rgba(image)
        idle = hd_align.cell_pixels(px, manifest, manifest["animations"]["idle"][0])
        colors = torso.sample_colors(idle)
        pairs = [(hd_align.torso_x(cell, "climate"), torso.torso_x(cell, colors)) for cell in _all_cells(px, manifest)]
        known = [(a, b) for a, b in pairs if a is not None and b is not None]
        assert len(known) >= 0.8 * len(pairs), folder
        assert sum(abs(a - b) <= 1 for a, b in known) >= 0.9 * len(known), folder


def test_a_character_without_an_override_uses_colors_from_its_own_idle():
    image, manifest = _sheet_image(DATA / "sprites", "defense")
    px = _rgba(image)
    idle = hd_align.cell_pixels(px, manifest, manifest["animations"]["idle"][0])
    rule = hd_align.torso_rule("defense", idle)
    assert rule(idle) is not None
    assert hd_align.torso_x(idle, "defense", idle=idle) == rule(idle)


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


def test_aligned_moves_art_backward_too():
    _old, _om, new, new_manifest = _old_and_new()
    moved = _rgba(hd_align.aligned(new, new_manifest, {"idle": [-20, 0]}))
    before = _rgba(new)
    assert np.array_equal(moved[:, 0:40], before[:, 20:60])          # 첫 칸은 왼쪽(뒤)으로 20화소
    assert not moved[:, 40:60].any()


def test_aligned_refuses_to_push_art_out_of_its_cell():
    _old, _om, new, new_manifest = _old_and_new()
    with pytest.raises(ValueError, match="칸 밖"):
        hd_align.aligned(new, new_manifest, {"idle": [0, 20]})       # 둘째 칸 40~44열 + 20 → 60 넘음
    with pytest.raises(ValueError, match="칸 밖"):
        hd_align.aligned(new, new_manifest, {"idle": [0, -41]})      # 40 − 41 → 칸 왼쪽 밖


@pytest.mark.parametrize("value, nearest", [(0.5, 0), (-0.5, 0), (1.5, 1), (-1.5, -1), (2.5, 2), (-2.5, -2),
                                            (0.6, 1), (-0.6, -1), (0.0, 0)])
def test_nearest_rounds_exact_halves_toward_zero(value, nearest):
    """맞춘 뒤 남는 차이가 ±0.5 안이므로, 딱 .5를 0 쪽으로 보내야 다시 맞춰도 옮기지 않는다."""
    assert hd_align._nearest(value) == nearest


def test_a_held_pose_moves_once_so_its_feet_do_not_slide():
    """같은 그림이 이어지는 장(막기·앉기처럼 멈춘 자세)은 옛 도트 몸통이 1칸 흔들려도 한 양으로 옮긴다."""
    pose = _cell(60, 60, (JACKET, 25, 10, 30, 20))                                   # 몸통 27 → 뒤 3화소
    old = _image([_cell(20, 20, (JACKET, 11, 5, 14, 11)),                            # 몸통 +2칸
                  _cell(20, 20, (JACKET, 10, 5, 13, 11)),                            # +1칸(몸만 젖힘)
                  _cell(20, 20, (JACKET, 11, 5, 14, 11))], 3)
    new = _image([pose, pose, pose], 3)
    old_manifest = {"cell": [20, 20], "origin": [10, 19], "columns": 3, "animations": {"block_stand": [0, 1, 2]}}
    new_manifest = {"cell": [60, 60], "origin": [30, 57], "columns": 3, "animations": {"block_stand": [0, 1, 2]}}
    assert hd_align.shifts(old, old_manifest, new, new_manifest, "climate", 3) == {"block_stand": [9, 9, 9]}


def test_a_pose_used_again_later_moves_on_its_own():
    """떨어져 다시 쓰인 같은 그림은 그 장의 옛 몸통을 따른다(옛 도트가 그 사이 몸을 옮겼다)."""
    p = _cell(60, 60, (JACKET, 25, 10, 30, 20))                                      # 몸통 27
    q = _cell(60, 60, (JACKET, 31, 10, 36, 20))                                      # 몸통 33
    old = _image([_cell(20, 20, (JACKET, 11, 5, 14, 11)), _cell(20, 20, (JACKET, 10, 5, 13, 11)),
                  _cell(20, 20, (JACKET, 9, 5, 12, 11))], 3)                         # +2, +1, 0칸
    new = _image([p, q, p], 3)
    old_manifest = {"cell": [20, 20], "origin": [10, 19], "columns": 3, "animations": {"special_spin": [0, 1, 2]}}
    new_manifest = {"cell": [60, 60], "origin": [30, 57], "columns": 3, "animations": {"special_spin": [0, 1, 2]}}
    assert hd_align.shifts(old, old_manifest, new, new_manifest, "climate", 3) == {"special_spin": [9, 0, 3]}


def _one_cell_sheet(cell: np.ndarray, origin, scale) -> tuple[np.ndarray, content.Sheet]:
    h, w = cell.shape[:2]
    return cell, content.Sheet(path=Path("합성.png"), cell=(w, h), origin=origin, columns=1,
                               animations={"a": (0,)}, dot_scale=scale)


def test_front_is_the_far_edge_of_the_art_inside_the_box_band():
    # 옛 도트: 기준 (5, 9), 발 바로 위 줄(8)이 높이 0~1칸. 5~12열 → 앞 가장자리 13 → 8칸. 위 줄의 18열은 띠 밖.
    pixels, sheet = _one_cell_sheet(_cell(20, 10, (JACKET, 5, 8, 13, 9), (JACKET, 18, 2, 19, 3)), (5, 9), 1)
    assert hd_align.front(pixels, sheet, "a", 0, 0, 1) == 8.0
    # 새 그림(3화소 = 1칸): 기준 (15, 27), 24~26줄이 높이 0~1칸. 15~38열 → 가장자리 39 → 8칸.
    pixels, sheet = _one_cell_sheet(_cell(60, 30, (JACKET, 15, 24, 39, 27), (JACKET, 50, 23, 51, 24)), (15, 27), 3)
    assert hd_align.front(pixels, sheet, "a", 0, 0, 1) == 8.0
    assert hd_align.front(pixels, sheet, "a", 0, 0, 2) == 12.0                       # 23줄(1~2칸)의 50열까지


def test_overflow_measures_pixel_edges_on_both_walls():
    # 새 그림: 21~44열, 기준 x 30 → 뒤 가장자리 −3칸, 앞 가장자리 +5칸.
    pixels, sheet = _one_cell_sheet(_cell(60, 30, (JACKET, 21, 20, 45, 27)), (30, 27), 3)
    assert hd_align.overflow(pixels, sheet, "a", 0, 2, 1) == 1.0                     # 왼쪽 벽: 2 − 3 = −1
    assert hd_align.overflow(pixels, sheet, "a", 0, 221, 1) == 2.0                   # 오른쪽: 221 + 5 = 226 > 224
    # 왼쪽을 보면 render.HdAtlas처럼 칸을 뒤집는다(기준 x는 cell_w − 3 − x, 0.67칸 고침). 21열이 앞이 되어 30 − 21 + 3 = 12화소.
    assert hd_align.overflow(pixels, sheet, "a", 0, 221, -1) == 1.0                  # 221 + 12/3 = 225
    assert hd_align.overflow(pixels, sheet, "a", 0, 2, -1) == 2.0                    # 2 + (30 − 44 + 2)/3 = −2
    # 옛 도트(1화소 = 1칸): 2~12열, 기준 5.
    pixels, sheet = _one_cell_sheet(_cell(20, 10, (JACKET, 2, 5, 13, 9)), (5, 9), 1)
    assert hd_align.overflow(pixels, sheet, "a", 0, 1, 1) == 2.0
    assert hd_align.overflow(pixels, sheet, "a", 0, 216, 1) == 0.0                   # 216 + 8 = 224, 딱 끝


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
    """장마다(같은 그림이 이어지는 구간은 구간마다 가운데값으로) 새 몸통이 옛 도트 몸통에 반 화소 안으로 온다."""
    old, old_manifest = _sheet_image(DATA / "sprites", "climate")
    new, new_manifest = _sheet_image(DATA / "sprites_hd", "climate")
    scale = new_manifest["dot_scale"]
    old_px, new_px = _rgba(old), _rgba(new)
    far, slid = [], []
    for anim, cells in old_manifest["animations"].items():
        arts = [_crop(hd_align.cell_pixels(new_px, new_manifest, b)) for b in new_manifest["animations"][anim]]
        runs = [[0]]
        for index in range(1, len(arts)):
            (a, ax, ay), (b, bx, by) = arts[index - 1], arts[index]
            same = a.shape == b.shape and ay == by and np.array_equal(a, b)
            if same and ax != bx:
                slid.append((anim, index))                                           # 같은 그림이 옆으로만 움직였다
            if same and ax == bx:
                runs[-1].append(index)
            else:
                runs.append([index])
        for run in runs:
            gaps = []
            for index in run:
                o = hd_align.torso_x(hd_align.cell_pixels(old_px, old_manifest, cells[index]), "climate")
                n = hd_align.torso_x(hd_align.cell_pixels(new_px, new_manifest,
                                                          new_manifest["animations"][anim][index]), "climate")
                if o is not None and n is not None:
                    gaps.append((n - new_manifest["origin"][0]) / scale - (o - old_manifest["origin"][0]))
            if gaps and abs(float(np.median(gaps))) > 0.5 / scale + 0.01:
                far.append((anim, run[0], round(float(np.median(gaps)), 2)))
    assert far == [] and slid == []


def _crop(cell: np.ndarray) -> tuple[np.ndarray, int, int]:
    ys, xs = np.nonzero(cell[:, :, 3])
    if not xs.size:
        return cell[:0, :0], 0, 0
    return cell[ys.min():ys.max() + 1, xs.min():xs.max() + 1], int(xs.min()), int(ys.min())


@pytest.fixture(scope="module")
def baked_climate(tmp_path_factory):
    """저장소 sprites_hd의 기후부를 한 번 다시 구운 폴더와 보고. 굽기 한 번이 약 13초라 읽기만 하는 시험이 나눠 쓴다
    (2026-11-29 full 줄이기). 이 폴더를 고치는 시험은 쓰지 않는다."""
    import hashlib
    import shutil

    def digests():
        return {path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in sorted(folder.rglob("*")) if path.is_file()}

    folder = tmp_path_factory.mktemp("hd-climate")
    report = hd_align.bake(DATA / "sprites_hd", "climate", folder, 3)
    before = digests()
    yield folder, report
    assert digests() == before, "나눠 쓰는 구운 폴더를 어떤 시험이 고쳤다(그 시험은 따로 구워 써야 한다)"
    shutil.rmtree(folder, ignore_errors=True)            # --basetemp를 주는 실행에서는 pytest가 지우지 않는다


def test_baking_the_shipped_fine_sheet_again_changes_nothing(baked_climate):
    """맞춘 시트를 다시 맞춰도 그대로다(저장소의 sprites_hd가 이 도구로 구운 결과다)."""
    tmp_path, report = baked_climate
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


def test_reach_reads_the_frame_shown_on_the_first_active_tick(climate):
    rows = hd_align.reach(climate)
    assert {row["frame"] for row in rows} != {0}
    for row in rows:
        move = climate.moves[row["move"]]
        assert row["frame"] == move.frame_at(move.hits[row["hit"] - 1].active[0])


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


def test_report_has_the_reach_and_wall_tables_and_names_the_measured_sheet(climate):
    text = hd_align.report(climate)
    assert text.startswith("# 기후부 128 판정 대조표")
    assert "| 기술 | 타 |" in text and "## 벽에서" in text
    assert f"잰 시트: `{climate.sheet_hd.path}`" in text


def test_worse_hits_are_those_further_from_the_box_than_the_dots_by_more_than_a_dot():
    rows = [{"box": 25, "dot": 19.0, "fine": 20.0},          # 옛 도트도 6칸 짧았다 → 나빠지지 않음
            {"box": 14, "dot": 13.0, "fine": 20.0},          # 옛 1칸, 새 6칸 → 나빠짐
            {"box": 20, "dot": 17.0, "fine": 16.0},          # 옛 3칸, 새 4칸 → 1칸만 더(괜찮음)
            {"box": 20, "dot": 19.0, "fine": 22.0},          # 3칸 안 → 괜찮음
            {"box": 20, "dot": 19.0, "fine": None}]          # 띠 안에 그림이 없음 → 나빠짐
    assert hd_align.worse_hits(rows) == [rows[1], rows[4]]


def test_report_lists_hits_worse_than_the_dots_and_walls_without_the_idle(climate):
    text = hd_align.report(climate)
    assert f"## 옛 도트보다 {hd_align.WORSE_SLACK}칸 넘게 나빠진 타격: " in text
    assert "대기(idle) 자세가 아닌 장: " in text
    row = hd_align.summary_row(climate, None)
    assert {"worse", "walls_posed"} <= set(row)


def test_report_refuses_pose_names_that_do_not_fit_the_sheet(climate):
    poses = {anim: ["x"] * len(cells) for anim, cells in climate.sheet_hd.animations.items()}
    poses["idle"] = ["x"]
    with pytest.raises(ValueError, match="자세 이름"):
        hd_align.report(climate, poses)


def test_fine_sheet_reads_a_baked_folder(baked_climate):
    tmp_path, _report = baked_climate
    sheet = hd_align.fine_sheet(tmp_path, "climate")
    assert sheet.path == tmp_path / "climate.png" and sheet.dot_scale == 3
    assert sheet.animations["idle"] == tuple(range(16)) and sheet.cell == (256, 208)


def test_save_sheet_writes_an_indexed_png_with_the_same_pixels(tmp_path):
    from PIL import Image
    px = _cell(30, 20, (JACKET, 2, 2, 10, 10), (SKIN, 12, 2, 20, 8), ((10, 10, 10, 255), 22, 5, 28, 18))
    assert hd_align.save_sheet(px, tmp_path / "a.png") == "indexed"
    assert Image.open(tmp_path / "a.png").mode == "P"
    assert np.array_equal(_rgba(QImage(str(tmp_path / "a.png"))), px)


def test_save_sheet_keeps_rgba_past_256_colors(tmp_path):
    px = np.zeros((20, 20, 4), np.uint8)
    px[:, :, 0] = np.arange(400).reshape(20, 20) % 256
    px[:, :, 1] = np.arange(400).reshape(20, 20) // 256
    px[:, :, 3] = 255
    assert hd_align.save_sheet(px, tmp_path / "b.png") == "rgba"
    assert np.array_equal(_rgba(QImage(str(tmp_path / "b.png"))), px)


def test_save_sheet_clears_the_colour_of_transparent_pixels(tmp_path):
    px = _cell(10, 10, (JACKET, 2, 2, 6, 6))
    px[0, 0] = (90, 90, 90, 0)                                                       # 보이지 않는 색
    hd_align.save_sheet(px, tmp_path / "c.png")
    assert tuple(_rgba(QImage(str(tmp_path / "c.png")))[0, 0]) == (0, 0, 0, 0)


def test_the_shipped_climate_sheet_is_indexed():
    from PIL import Image
    assert Image.open(DATA / "sprites_hd" / "climate.png").mode == "P"


def test_the_tool_bakes_every_character_under_a_source_root(tmp_path):
    import shutil
    source = tmp_path / "src" / "climate"
    source.mkdir(parents=True)
    for name in ("climate.png", "climate.json"):
        shutil.copyfile(DATA / "sprites_hd" / name, source / name)
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_hd.py"),
                           "--character", "all", "--source-root", str(tmp_path / "src"),
                           "--out", str(tmp_path / "out"), "--report-dir", str(tmp_path / "rep")],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300,
                          env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8",
                               "QT_QPA_PLATFORM": "offscreen"})
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "out" / "climate.png").is_file()
    assert (tmp_path / "rep" / "climate.md").read_text(encoding="utf-8").startswith("# 기후부 128 판정 대조표")
    summary = (tmp_path / "rep" / "summary.md").read_text(encoding="utf-8")
    assert "| 기후부 | climate | 0 |" in summary                                       # 옮긴 장 0
    assert (tmp_path / "rep" / "climate-torso.png").is_file()                          # 몸통 확인 그림(I2)


def test_the_tool_reports_an_evolved_boss_too(tmp_path):
    """진화 보스는 명단(characters) 밖(bosses)에 있다. 대조표는 둘 다(fighters)에서 찾는다."""
    import shutil
    for name in ("boss_budget.png", "boss_budget.json"):
        shutil.copyfile(DATA / "sprites" / name, tmp_path / name)                    # 옛 도트를 새 시트 자리에(배율 1)
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "dev_ministry_fighter_hd.py"),
                           "--character", "boss_budget", "--out", str(tmp_path), "--report", str(tmp_path / "r.md")],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300,
                          env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8",
                               "QT_QPA_PLATFORM": "offscreen"})
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "r.md").read_text(encoding="utf-8").startswith("# ")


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
    text = (tmp_path / "reach.md").read_text(encoding="utf-8")
    assert text.startswith("# 기후부 128 판정 대조표")
    assert f"잰 시트: `{out / 'climate.png'}`" in text                                # --out에 구운 시트를 잰다
    assert "옮긴 장 0" in done.stdout


# ── 최종 검토 C1·I1·I2·I3(2026-11-18) ──
def _idles(folder: Path):
    for listing in sorted(folder.glob("*.json")):
        if listing.stem == "effects":
            continue
        image, manifest = _sheet_image(folder, listing.stem)
        yield listing.stem, hd_align.cell_pixels(_rgba(image), manifest, manifest["animations"]["idle"][0])


@pytest.mark.parametrize("folder", ["sprites", "sprites_hd"])
def test_every_idle_finds_a_face_except_the_spirit(folder):
    """22명 옛 도트·새 그림 대기 장: 사람은 얼굴을 찾고, 피부색 얼굴이 없는 성평등부 정령은 None."""
    found = {ident: torso.face_box(idle) for ident, idle in _idles(DATA / folder)}
    assert len(found) == 22
    assert found["family"] is None
    assert [ident for ident, box in found.items() if box is None and ident != "family"] == []


def _hue(color) -> float:
    import colorsys
    return colorsys.rgb_to_hsv(*(c / 255 for c in color))[0]


def test_torso_colours_are_the_chest_not_the_trousers():
    """C1에서 바지 색을 뽑던 노동부(형광 조끼)·교육부(초록 겉옷)는 가슴 색을 뽑는다. 대기를 다시 그린 캐릭터
    (2026-11-20)는 새 그림 시트가 옛 대기에서 뽑아 얼려 둔 색(torso.FINE_COLORS)을 쓰므로 그 색을 본다."""
    idles = dict(_idles(DATA / "sprites_hd"))

    def chest(character):
        frozen = torso.FINE_COLORS.get(character)
        return np.array(frozen[0], np.uint8) if frozen else torso.sample_colors(idles[character])[0]

    vest, jacket = chest("labor"), chest("education")
    assert 0.12 <= _hue(vest) <= 0.30                                                # 노랑~연두
    assert 0.25 <= _hue(jacket) <= 0.50                                              # 초록


def test_every_fine_sheet_keeps_its_art_inside_its_cells():
    """22장 모두, 쓰는 칸마다 그림이 칸 가장자리에 닿지 않는다(보스의 큰 칸 포함, Review Focus 4)."""
    touching = []
    for listing in sorted((DATA / "sprites_hd").glob("*.json")):
        image, manifest = _sheet_image(DATA / "sprites_hd", listing.stem)
        px = _rgba(image)
        w, h = manifest["cell"]
        for cell in {c for cells in manifest["animations"].values() for c in cells}:
            ys, xs = np.nonzero(hd_align.cell_pixels(px, manifest, cell)[:, :, 3])
            if xs.size and (xs.min() == 0 or ys.min() == 0 or xs.max() == w - 1 or ys.max() == h - 1):
                touching.append((listing.stem, cell))
    assert touching == []


def test_unknown_torso_frames_are_counted_and_reported(climate):
    rows = hd_align.unknown_rows(climate)
    assert all(set(row) == {"anim", "frame", "which"} and row["which"] in ("옛 도트", "새 그림") for row in rows)
    assert "## 몸통을 못 잰 장(옮기지 않음): " in hd_align.report(climate)
    assert hd_align.summary_row(climate, None)["unknown"] == len(rows)


def test_torso_check_draws_both_idles_with_the_face_and_torso_marks(climate):
    board = hd_align.torso_check(climate)
    assert board.ndim == 3 and board.shape[2] == 4
    assert (np.all(board[:, :, :3] == hd_align.CHECK_FACE, axis=2)).any()             # 얼굴 상자
    assert (np.all(board[:, :, :3] == hd_align.CHECK_TORSO, axis=2)).any()            # 몸통 색 칠


def test_ocean_torso_is_the_cream_sweater_not_the_white_beard():
    """해수부는 흰 수염이 가슴 줄을 덮어 수염 색을 몸통으로 뽑았다(머리를 따라 움직인다). 크림 스웨터 규칙을 쓴다."""
    for folder in ("sprites", "sprites_hd"):
        idle = dict(_idles(DATA / folder))["ocean"]
        rule = hd_align.TORSO["ocean"]
        r, g, b, a = (idle[:, :, i].astype(np.int16) for i in range(4))
        picked = idle[(a >= 200) & rule(r, g, b)][:, :3]
        assert len(picked) > 20, folder
        saturation = (picked.max(axis=1).astype(int) - picked.min(axis=1)) / np.maximum(picked.max(axis=1), 1)
        assert saturation.min() >= 0.1, folder                                       # 무채색(수염·흰 테두리) 없음
        assert hd_align.torso_x(idle, "ocean") is not None


def _build(px: np.ndarray) -> tuple[int, int]:
    """(얼굴 폭, 두 다리 합 굵기): 얼굴은 가장 큰 살색 덩어리, 다리는 겉옷 아래~운동화 위 행마다 불투명 화소 수의 중앙값."""
    solid = px[:, :, 3] >= torso.OPAQUE
    face = torso.largest_skin_box(px)
    r, g, b = (px[:, :, c].astype(int) for c in range(3))
    hip = int(np.nonzero(torso.climate_jacket(r, g, b) & solid)[0].max())
    foot = int(np.nonzero(solid)[0].max())
    legs = [int(row.sum()) for row in solid[hip + 2:foot - 8] if row.any()]
    return face[2] - face[0], int(np.median(legs))


def test_climate_idle_has_the_build_of_the_walk():
    """사용자 의견 2026-11-20 '대기는 통통한데 걷거나 기술을 쓰면 홀쭉해진다': 대기 그림을 걷기 몸으로 다시 그렸다(E1).
    같은 키에서 대기 얼굴 폭이 걷기 얼굴 폭 중앙값의 1.08배를 넘지 않고, 두 다리 합 굵기가 걷기 범위 안에 든다."""
    sheet, manifest = _sheet_image(DATA / "sprites_hd", "climate")
    px = _rgba(sheet)
    idle_face, idle_legs = _build(hd_align.cell_pixels(px, manifest, manifest["animations"]["idle"][0]))
    walk = [_build(hd_align.cell_pixels(px, manifest, i)) for i in manifest["animations"]["walk_f"]]
    walk_face = float(np.median([face for face, _ in walk]))
    assert idle_face / walk_face <= 1.08, (idle_face, walk_face)
    assert min(legs for _, legs in walk) <= idle_legs <= max(legs for _, legs in walk), (idle_legs, walk)


def _generic_build(px: np.ndarray, character: str) -> tuple[int | None, float]:
    """(얼굴 폭, 다리 합 굵기): 얼굴은 캐릭터 얼굴 규칙, 다리는 키의 62~90% 줄에서 행마다 불투명 화소 수의 중앙값."""
    solid = px[:, :, 3] >= torso.OPAQUE
    ys = np.nonzero(solid)[0]
    height = ys.max() - ys.min() + 1
    rows = solid[ys.min() + int(height * 0.62): ys.min() + int(height * 0.90)]
    face = torso.FACE_RULES.get(character, torso.face_box)(px)
    return (face[2] - face[0]) if face else None, float(np.median([r.sum() for r in rows if r.any()]))


# 대기를 걷기 몸으로 다시 그린 캐릭터(2026-11-20 '다른 캐릭터도', idle-redo-20261120 묶음마다 더한다)
REDRAWN_IDLE = ("science", "justice", "defense", "sme", "veterans", "finance", "agriculture",           # 1묶음
                "foreign", "welfare", "labor", "industry", "budget", "land", "ocean",                     # 2묶음
                "culture", "education", "interior", "unification", "family", "boss_budget", "boss_finance")  # 3묶음
# 다리 띠(키의 62~90%)에 소품·리본이 겹쳐 다리 굵기를 잴 수 없는 캐릭터: 국토 표지판, 해수 그물, 보스 예산 리본, 보스 재경 주판
LEG_PROPS = {"land", "ocean", "boss_budget", "boss_finance"}


@pytest.mark.parametrize("character", REDRAWN_IDLE)
def test_redrawn_idle_has_the_build_of_the_walk(character):
    """같은 키에서 대기 얼굴 폭이 걷기 중앙값의 1.13배를 넘지 않고(옆얼굴 얼굴 재기가 1~2화소 흔들린다),
    다리 합 굵기가 걷기 중앙값의 0.85~1.15배 안이다. 옛 대기는 과기 1.24·법무 1.21·국방 1.20배였다.
    얼굴(피부색)이 없는 성평등부 정령은 얼굴을, LEG_PROPS는 다리를 보지 않는다."""
    sheet, manifest = _sheet_image(DATA / "sprites_hd", character)
    px = _rgba(sheet)
    idle_face, idle_legs = _generic_build(hd_align.cell_pixels(px, manifest, manifest["animations"]["idle"][0]), character)
    walk = [_generic_build(hd_align.cell_pixels(px, manifest, i), character) for i in manifest["animations"]["walk_f"]]
    walk_faces = [face for face, _ in walk if face]
    if walk_faces:
        assert idle_face is not None and idle_face / float(np.median(walk_faces)) <= 1.13, (idle_face, walk_faces)
    if character not in LEG_PROPS:
        walk_legs = float(np.median([legs for _, legs in walk]))
        assert 0.85 <= idle_legs / walk_legs <= 1.15, (idle_legs, walk_legs)


def test_fine_rule_uses_the_torso_colors_frozen_from_the_old_idle(monkeypatch):
    """대기를 다시 그린 캐릭터(2026-11-20)는 새 그림 시트의 몸통 색을 옛 대기에서 뽑아 둔 색으로 잰다.
    새 대기에서 다시 뽑으면 가슴 색이 바뀌어 모든 자세의 자리가 최대 8칸 움직였다(과기·국방·중기·보훈·재경·농식품)."""
    frozen, sampled = (200, 40, 40, 255), (60, 120, 230, 255)                 # 둘 다 테두리로 볼 만큼 어둡지 않다
    monkeypatch.setattr(torso, "FINE_COLORS", {"defense": [[200, 40, 40]]})
    idle = _cell(40, 40, (sampled, 5, 5, 35, 35))                   # 새 대기: 뽑으면 파랑
    cell = _cell(40, 40, (frozen, 20, 10, 24, 30), (sampled, 2, 10, 6, 30))
    assert hd_align.fine_torso_rule("defense", idle)(cell) == 21.5            # 얼려 둔 빨강 몸통
    assert hd_align.torso_rule("defense", idle)(cell) == 3.5                  # 옛 규칙은 새 대기에서 뽑은 파랑


def test_fine_rule_without_frozen_colors_is_the_old_rule(monkeypatch):
    monkeypatch.setattr(torso, "FINE_COLORS", {})
    idle = _cell(40, 40, (JACKET, 5, 5, 35, 35))
    cell = _cell(40, 40, (JACKET, 20, 10, 24, 30))
    assert hd_align.fine_torso_rule("defense", idle)(cell) == hd_align.torso_rule("defense", idle)(cell)


def test_frozen_torso_colors_are_rgb_triples_for_characters_without_a_hand_rule():
    assert torso.FINE_COLORS, "몸통 색을 얼려 둔 캐릭터가 없다"
    for character, colors in torso.FINE_COLORS.items():
        assert character not in torso.COLOR_RULES, character
        assert colors and all(len(c) == 3 and all(0 <= v <= 255 for v in c) for c in colors), character
    assert set(REDRAWN_IDLE) <= set(torso.FINE_COLORS) | set(torso.COLOR_RULES)
