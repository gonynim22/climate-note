"""몸통 재기(tools/ministry_fighter_art/torso.py): 그 시트의 대기 자세에서 몸통 색을 뽑아 장마다 몸통 x를 잰다.

기후부는 청록 겉옷 색을 손으로 적었지만(hd_align.TORSO), 나머지 21명은 대기 자세의 얼굴 아래 가운데 열에서
가장 많은 색을 뽑는다(계획 2026-11-18-ministry-fighter-hd-roster 과제 1).
"""
import numpy as np

from tools.ministry_fighter_art import torso

SKIN = (240, 190, 150, 255)
JACKET = (40, 150, 140, 255)
PROP = (200, 60, 60, 255)
FLAME = (230, 80, 40, 255)
SPIRIT = (250, 250, 250, 255)


def _figure(w: int, h: int, *blocks) -> np.ndarray:
    """(색, x0, y0, x1, y1) 덩어리를 칠한 투명 그림(RGBA, 끝은 포함하지 않는다)."""
    px = np.zeros((h, w, 4), np.uint8)
    for color, x0, y0, x1, y1 in blocks:
        px[y0:y1, x0:x1] = color
    return px


def _rgb(color) -> list[int]:
    return list(color[:3])


def test_sampled_colors_are_the_jacket_not_a_prop_held_to_the_side():
    figure = _figure(40, 40,
                     (SKIN, 14, 4, 22, 12),          # 얼굴 14~21열, 4~11줄
                     (JACKET, 12, 12, 24, 28),       # 얼굴 아래 겉옷
                     (PROP, 30, 6, 33, 30))          # 얼굴 가로 범위 밖에 든 소품(봉)
    colors = torso.sample_colors(figure).tolist()
    assert _rgb(JACKET) in colors
    assert _rgb(PROP) not in colors


def test_torso_without_a_face_uses_the_middle_rows():
    spirit = _figure(40, 60,
                     (FLAME, 0, 0, 40, 20),          # 위쪽 넓은 불꽃(피부색 없음)
                     (SPIRIT, 15, 20, 25, 60))       # 가운데 몸 15~24열
    assert torso.face_box(spirit) is None
    assert abs(torso.torso_x(spirit, torso.sample_colors(spirit)) - 19.5) <= 1


def test_too_few_body_pixels_is_unknown():
    tiny = _figure(20, 20, (SKIN, 5, 2, 10, 6), (JACKET, 6, 6, 9, 7))
    assert torso.torso_x(tiny, np.array([_rgb(JACKET)], np.uint8)) is None


def test_sampled_colors_cover_most_of_the_middle_body_with_few_colors():
    stripes = _figure(40, 40, (SKIN, 14, 4, 22, 12), (JACKET, 12, 12, 24, 28), (PROP, 12, 20, 24, 21))
    colors = torso.sample_colors(stripes)
    assert 1 <= len(colors) <= torso.MAX_COLORS
    assert _rgb(JACKET) == colors.tolist()[0]       # 가장 많은 색부터


# ── 최종 검토 C1(2026-11-18): 새 그림에서 베이지 바지·맨팔·작은 점을 얼굴로 잡던 것 ──
TROUSERS = (225, 185, 140, 255)           # 피부색 규칙을 통과하는 베이지 바지


def test_face_is_the_head_not_bigger_skin_coloured_trousers():
    figure = _figure(40, 60,
                     (SKIN, 14, 4, 22, 12),          # 얼굴 8×8(위)
                     (JACKET, 12, 12, 24, 28),
                     (TROUSERS, 13, 28, 23, 58))     # 바지 10×30(더 크다)
    assert torso.face_box(figure) == (14, 4, 22, 12)


def test_a_bare_arm_beside_the_body_is_not_the_face():
    figure = _figure(40, 60,
                     (SKIN, 16, 4, 24, 12),          # 얼굴 8×8
                     (JACKET, 14, 12, 26, 30),
                     (SKIN, 4, 14, 12, 30))          # 뒤쪽 맨팔 8×16(더 크고 아래)
    assert torso.face_box(figure) == (16, 4, 24, 12)


def test_a_tiny_skin_speck_is_not_a_face_in_a_big_figure():
    spirit = _figure(60, 120, (FLAME, 0, 0, 60, 40), (SPIRIT, 20, 40, 40, 120), (SKIN, 30, 60, 33, 63))
    assert torso.face_box(spirit) is None
