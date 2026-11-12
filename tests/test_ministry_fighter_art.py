"""「정부대전」 그림 방식(도형 → 도트)이 승인된 시안(character-motion.html)과 같은지 본다.

기준 그림 `tests/data/ministry_fighter/reference_36.png`는 시안을 Chrome으로 열어 `__scene(36, t)` 48장을
가로로 이은 것이다(작업 기록 docs/work/2026-11-13-ministry-fighter.md).
"""
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QImage

from tools.ministry_fighter_art import raster, reference_reel, rig
from tools.ministry_fighter_art.looks import climate

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = ROOT / "tests" / "data" / "ministry_fighter" / "reference_36.png"
CELL_W, CELL_H, FRAMES = 62, 48, 48
MAX_DIFFERENT = 0.015           # 장마다 다른 칸의 비율(Chrome과 Qt의 가장자리 판정 차이, 실제 최대 0.9%)


def _rgba(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format_RGBA8888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4).copy()


def _hex(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _scene(frame) -> np.ndarray:
    """시안의 scene(): 하늘·바닥·그림자 위에 캐릭터 한 장을 얹는다."""
    art = _rgba(frame.image)
    height, width = art.shape[0] + 6, art.shape[1]
    canvas = np.zeros((height, width, 3), np.uint8)
    canvas[:] = _hex("#dff1fb")
    canvas[22:] = _hex("#eef8fd")                      # round(48 × 0.45)
    canvas[frame.feet_y] = _hex(climate.PAL["line"])
    canvas[frame.feet_y + 1:] = _hex("#d2c9bb")
    left = frame.origin_x + frame.shadow_x - 11
    canvas[frame.feet_y + 2:frame.feet_y + 4, left:left + 22] = _hex("#aea392")
    solid = art[:, :, 3] == 255
    canvas[:art.shape[0]][solid] = art[:, :, :3][solid]
    return canvas


@pytest.fixture(scope="module")
def frames(qapp):
    return reference_reel.frames(36)


@pytest.fixture(scope="module")
def reference(qapp):
    image = QImage(str(REFERENCE))
    assert (image.width(), image.height()) == (CELL_W * FRAMES, CELL_H)
    return _rgba(image)[:, :, :3]


def test_reel_has_48_frames_of_the_reference_size(frames):
    assert len(frames) == FRAMES
    assert {(f.image.width(), f.image.height()) for f in frames} == {(CELL_W, CELL_H - 6)}


@pytest.mark.parametrize("index", range(FRAMES))
def test_qt_port_matches_the_approved_mockup(frames, reference, index):
    ours = _scene(frames[index])
    theirs = reference[:, index * CELL_W:(index + 1) * CELL_W]
    different = np.any(ours != theirs, axis=2).mean()
    assert different <= MAX_DIFFERENT, f"{index}번 장: 다른 칸 {different:.1%}"


def test_every_dot_is_a_palette_color_and_fully_opaque_or_empty(frames):
    palette = {_hex(color) for color in climate.PAL.values()}
    for frame in frames:
        art = _rgba(frame.image)
        assert set(np.unique(art[:, :, 3])) <= {0, 255}
        used = {tuple(color) for color in art[art[:, :, 3] == 255][:, :3]}
        assert used <= palette, used - palette


def test_both_eyes_keep_the_same_width_in_every_frame(frames):
    eye = np.array(_hex(climate.PAL["eye"]))
    for index, frame in enumerate(frames):
        head = _rgba(frame.image)[:frame.feet_y - 18]        # 어깨 위(다리의 어두운 칸이 눈 색으로 맞춰질 수 있다)
        columns = np.flatnonzero(np.all(head[:, :, :3] == eye, axis=2).any(axis=0))
        groups = np.split(columns, np.flatnonzero(np.diff(columns) > 1) + 1)
        assert [len(group) for group in groups] == [2, 2], f"{index}번 장: 눈 칸 {columns.tolist()}"


def test_upper_body_moves_in_whole_dots():
    for skeleton in reference_reel.skeletons(36):
        for value in (skeleton.ux, skeleton.uy):
            assert abs(value * 0.36 - round(value * 0.36)) < 1e-9


def test_knees_and_elbows_keep_their_bone_lengths():
    hip, ankle = (0.0, 70.0), (10.0, 93.0)
    knee = rig.ik(hip, ankle, 16, 12.5, lambda a, b: a[0] >= b[0])
    assert np.hypot(knee[0] - hip[0], knee[1] - hip[1]) == pytest.approx(16)
    assert np.hypot(knee[0] - ankle[0], knee[1] - ankle[1]) == pytest.approx(12.5)


def test_render_is_repeatable(qapp):
    skeleton = reference_reel.skeletons(36)[19]
    look = reference_reel.LOOK
    first, second = raster.render(look, skeleton, 36), raster.render(look, skeleton, 36)
    assert np.array_equal(_rgba(first.image), _rgba(second.image))
