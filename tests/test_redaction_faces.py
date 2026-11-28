"""개인정보 가림: 얼굴 찾기(YuNet) 디코딩·조각 보기·겹침 정리. 모델 없이 계산만 본다(실제 사진 측정은 작업 기록)."""
import math

import numpy as np
import pytest

from redaction import faces


def _empty_outputs():
    outputs = {}
    for stride in (8, 16, 32):
        cells = (faces.SIZE // stride) ** 2
        outputs[f"cls_{stride}"] = np.zeros((1, cells, 1), np.float32)
        outputs[f"obj_{stride}"] = np.zeros((1, cells, 1), np.float32)
        outputs[f"bbox_{stride}"] = np.zeros((1, cells, 4), np.float32)
    return outputs


def test_decode_one_face_from_synthetic_output():
    outputs = _empty_outputs()
    index = 10 * 80 + 12                       # stride 8의 (행 10, 열 12) 칸
    outputs["cls_8"][0, index, 0] = outputs["obj_8"][0, index, 0] = 0.9
    outputs["bbox_8"][0, index] = (0.5, 0.5, math.log(4), math.log(4))
    (hit,) = faces.decode(outputs)
    assert hit[:4] == pytest.approx((84.0, 68.0, 32.0, 32.0), abs=1e-3)       # 가운데 (100, 84), 크기 32 → 왼쪽 위 (84, 68)
    assert abs(hit[4] - 0.9) < 1e-6


def test_decode_scales_and_offsets_into_page_coordinates():
    outputs = _empty_outputs()
    outputs["cls_16"][0, 0, 0] = outputs["obj_16"][0, 0, 0] = 1.0
    outputs["bbox_16"][0, 0] = (1.0, 1.0, 0.0, 0.0)             # 가운데 (16, 16), 크기 16
    (hit,) = faces.decode(outputs, scale=0.5, offset=(100, 200))
    assert hit[:4] == pytest.approx((116.0, 216.0, 32.0, 32.0), abs=1e-3)   # 0.5배로 줄여 본 것 → 2배로 되돌리고 조각 자리만큼 옮김


def test_decode_drops_weak_cells():
    outputs = _empty_outputs()
    outputs["cls_8"][0, 5, 0] = outputs["obj_8"][0, 5, 0] = 0.2
    assert faces.decode(outputs) == []


def test_tiles_cover_wide_image():
    covered = np.zeros((900, 1600), bool)
    origins = faces.tile_origins(1600, 900)
    for x0, y0 in origins:
        covered[y0:y0 + faces.SIZE, x0:x0 + faces.SIZE] = True
    assert covered.all()
    assert all(b - a == faces.SIZE - faces.OVERLAP for a, b in zip(sorted({x for x, _ in origins}), sorted({x for x, _ in origins})[1:]))


def test_small_image_needs_no_tiles():
    assert faces.tile_origins(600, 400) == []


def test_overlapping_tile_hits_merge():
    hits = [(100, 100, 50, 50, 0.95), (104, 102, 50, 50, 0.80), (400, 100, 40, 40, 0.70), (10, 10, 30, 30, 0.50)]
    kept = faces.merge_hits(hits)
    assert kept == [(100, 100, 150, 150), (400, 100, 440, 140)]   # 겹친 둘은 점수 높은 하나, 문턱 0.6 아래는 버림
