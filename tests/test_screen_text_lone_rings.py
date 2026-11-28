"""혼자 놓인 원문자에 상자 만들기(2026-11-28)와 근호 아래 숫자(√3 → √③) 결함.

위치 찾기 모델은 글과 떨어진 원문자 하나(시험지 선지 '①   6')에 상자를 내지 않아 판독에서 사라졌다. 상자 밖 글자 픽셀 가운데 고리이고
안에 글자 픽셀이 든 덩어리에 상자를 만들어 따로 읽고, 원문자로 읽힌 것만 더한다. 고리가 없거나 모두 버린 화면은 예전과 같다.
모델 세션 없이 돈다.
"""
from concurrent.futures import ThreadPoolExecutor
import math

import numpy as np
import pytest

from screen_text import engine
from screen_text.engine import _page_maps, add_margin, label_components
from screen_text.deskew import ink_pixels
from screen_text.leading_symbols import ink_mask
from screen_text.marks import (LONE_RING_COVERED, LONE_RING_FILL, LONE_RING_HEIGHT, LONE_RING_INNER, LONE_RING_MAX_PAIRS, LONE_RING_MAX_RUNS,
                               LONE_RING_PAD, RING_ASPECT, _closed,
                               _corners, _dotted_i, _inner, _inner_height, _near, _ring_inside, lone_ring_boxes, restore_circled_digits)


# ---------- 글자 픽셀 마스크로 그린 쪽 ----------

def ring_mask(size, thickness=2):
    yy, xx = np.ogrid[:size, :size]
    distance = np.hypot(yy - (size - 1) / 2, xx - (size - 1) / 2)
    return (distance <= size / 2) & (distance >= size / 2 - thickness)


def put_ring(ink, x, y, size=18, digit=True):
    """고리(와 그 안의 숫자 획). 숫자는 고리와 떨어진 다른 덩어리다(18화소는 test_screen_text_marks의 ring과 같은 꼴). 숫자 높이는 고리의
    5/18~13/18(아래 끝은 올림)이라 어느 크기에서나 속 비가 LONE_RING_INNER 이상이다(원문자 글리프는 숫자가 고리에 꽉 찬다)."""
    ink[y:y + size, x:x + size] |= ring_mask(size)
    if digit:
        ink[y + size * 5 // 18:y - (-size * 13 // 18), x + size * 8 // 18:x + size * 10 // 18 + 1] = True


def put_text(ink, x, y, width, height=18):
    """띄엄띄엄한 세로획 글자 줄과 그 위치 찾기 상자(위아래 3화소 여유)."""
    ink[y:y + height, x:x + width:3] = True
    return (x - 3, y - 3, x + width + 3, y + height + 3)


def page():
    """글 줄 셋(상자 있음). 고리는 시험마다 더한다."""
    ink = np.zeros((140, 400), bool)
    boxes = [put_text(ink, 60, 20, 300), put_text(ink, 60, 60, 300), put_text(ink, 60, 100, 300)]
    return ink, boxes


def find(ink, boxes):
    return lone_ring_boxes(ink, boxes, label_components)


def test_lone_ring_beside_a_line_gets_a_box():
    ink, boxes = page()
    put_ring(ink, 20, 60)
    assert find(ink, boxes) == [(20 - LONE_RING_PAD, 60 - LONE_RING_PAD, 38 + LONE_RING_PAD, 78 + LONE_RING_PAD)]


def test_no_boxes_or_no_rings_give_nothing():
    ink, boxes = page()
    assert find(ink, boxes) == []
    put_ring(ink, 20, 60)
    assert find(ink, []) == []


def test_ring_the_detector_already_boxed_is_left_to_that_box():
    ink, boxes = page()
    put_ring(ink, 20, 60)
    assert find(ink, boxes + [(16, 56, 42, 82)]) == []          # 고리를 통째로 덮은 상자
    assert find(ink, boxes + [(26, 56, 70, 82)]) == []          # 고리 넓이의 반 넘게 덮은 상자


def test_ring_partly_under_a_neighbour_box_still_gets_a_box():
    """옆 글자 상자가 고리 오른쪽 끝을 조금 덮어도(위치 찾기 상자는 넓혀져 있다) 고리 상자를 만든다."""
    ink, boxes = page()
    put_ring(ink, 20, 60)
    assert find(ink, boxes + [(33, 57, 120, 81)]) == [(18, 58, 40, 80)]


def test_ring_covered_only_by_several_boxes_is_left_to_them():
    """상자 밖 픽셀이 하나도 없는 고리는 상자들이 읽는다(어느 상자도 반을 덮지 않아도). 곁의 작은 점이 그 둘레를 묶게 해도 같다."""
    ink, boxes = page()
    put_ring(ink, 20, 60)
    ink[66:68, 8:10] = True                                   # 상자 밖 작은 점
    covering = [(19, 59, 26, 80), (26, 59, 32, 80), (32, 59, 40, 80)]
    assert find(ink, boxes + covering) == []
    assert find(ink, boxes + covering[:2]) == [(18, 58, 40, 80)]


def test_ring_joined_to_a_long_line_outside_the_searched_area_is_not_a_ring():
    """작은 점 둘레만 묶으면 고리 밑에 붙은 긴 세로선이 잘려 고리처럼 보인다. 둘레 끝에 닿은 덩어리는 더 큰 덩어리라 버린다.
    (고리 안 숫자는 작은 상자가 덮어 둘레를 넓히지 않는다. 고리와 선은 한 조각이라 고리보다 커서 둘레를 만들지 않는다.)"""
    ink, boxes = page()
    put_ring(ink, 20, 60)
    ink[64:74, 28:31] = True                                  # 숫자를 10줄로(선 한 줄이 붙어 19줄이 된 덩어리도 속 비 0.43을 넘는다)
    boxes.append((26, 64, 33, 74))                            # 고리 안 숫자만 덮은 상자(고리 넓이의 22%)
    ink[38, 28] = True                                        # 둘레가 고리 바로 밑에서 끝나게 하는 점
    assert find(ink, boxes) == [(18, 58, 40, 80)]
    ink[78:140, 28] = True                                    # 고리 아래에 붙어 쪽 끝까지 가는 선
    assert find(ink, boxes) == whole_screen(ink, boxes) == []


def segment(glyph, start, end, thickness):
    (r0, c0), (r1, c1) = start, end
    for t in np.linspace(0, 1, 4 * max(glyph.shape)):
        r, c = round(r0 + (r1 - r0) * t), round(c0 + (c1 - c0) * t)
        glyph[r:r + thickness, c:c + thickness] = True


def radical(height=30, width=36):
    """근호와 그 위 가로줄(√)의 덩어리(수능 수학 '2√5'의 꼴: 왼쪽 아래 V, 가는 오름획, 숫자를 덮는 가로줄). 아래가 트였다."""
    glyph = np.zeros((height, width), bool)
    segment(glyph, (height * 11 // 20, 0), (height * 6 // 10, width // 10), 2)
    segment(glyph, (height * 6 // 10, width // 10), (height - 2, width * 2 // 9), 2)
    segment(glyph, (height - 1, width * 2 // 9), (0, width // 2), 1)
    glyph[:2, width // 2:] = True
    return glyph


def radical_digit(ink, x, y, height=30, width=36):
    """근호(x, y)와 그 안의 숫자 획."""
    ink[y:y + height, x:x + width] |= radical(height, width)
    ink[y + height // 3:y + height * 4 // 5, x + width * 5 // 8:x + width * 5 // 8 + 2] = True


def put_glyph(ink, glyph, x, y):
    ink[y:y + glyph.shape[0], x:x + glyph.shape[1]] |= glyph


def filled_badge(size=18):
    """색 배지: 속이 찬 원에 숫자 자리만 바탕색(글자 픽셀이 아니다)."""
    yy, xx = np.ogrid[:size, :size]
    glyph = np.hypot(yy - (size - 1) / 2, xx - (size - 1) / 2) <= size / 2
    glyph[5:13, 8:11] = False
    return glyph


def square_with_digit(size=18):
    glyph = np.zeros((size, size), bool)
    glyph[:2], glyph[-2:], glyph[:, :2], glyph[:, -2:] = True, True, True, True
    glyph[5:13, 8:11] = True
    return glyph


@pytest.mark.parametrize("draw", [
    lambda ink: put_ring(ink, 20, 60, digit=False),                              # 빈 고리: 영문 O·○·라디오 단추(빈 것)
    lambda ink: put_glyph(ink, filled_badge(), 20, 60),                           # 알림 배지(색 원 안의 흰 숫자)
    lambda ink: put_glyph(ink, square_with_digit(), 20, 60),                      # 네모 안 숫자
    lambda ink: radical_digit(ink, 10, 54, 24, 28),                               # √3
    lambda ink: (put_ring(ink, 20, 60), ink.__setitem__((slice(68, 70), slice(0, 22)), True)),               # 선에 붙은 고리
    lambda ink: put_ring(ink, 2, 52, size=40),                                    # 글자보다 훨씬 큰 원(달력 날짜 동그라미 크기)
    lambda ink: put_ring(ink, 20, 64, size=10),                                   # 글자보다 훨씬 작은 고리
    lambda ink: (put_ring(ink, 14, 54, size=30, digit=False), ink.__setitem__((slice(65, 74), slice(28, 30)), True)),  # 큰 원 안 보통 글자
], ids=["빈 고리", "배지", "네모", "근호", "선에 붙음", "큰 원", "작은 고리", "달력 동그라미"])
def test_shapes_that_are_not_lone_circled_digits(draw):
    ink, boxes = page()
    draw(ink)
    assert find(ink, boxes) == []


def ring_around_digit(size, digit_rows):
    """줄 높이(가운데 69)에 놓인 size 화소 고리와 그 안 가운데의 digit_rows 줄 숫자 획."""
    ink, boxes = page()
    top = 69 - size // 2
    put_ring(ink, 14, top, size=size, digit=False)
    ink[69 - digit_rows // 2:69 - digit_rows // 2 + digit_rows, 14 + size // 2 - 1:14 + size // 2 + 1] = True
    return ink, boxes


@pytest.mark.parametrize("size,digit_rows,found", [(37, 16, True), (35, 15, False), (30, 13, True), (30, 12, False), (30, 9, False)])
def test_digit_must_fill_the_ring_past_the_inner_bound(size, digit_rows, found):
    """원문자의 숫자는 고리에 꽉 찬다. 고리 안 글자 높이가 고리 높이의 LONE_RING_INNER(0.43) 이상이어야 받는다: 16/37(0.432)·13/30(0.433)은
    받고 15/35(0.429)·12/30(0.400)·9/30(0.300)은 버린다."""
    assert (digit_rows / size >= LONE_RING_INNER) is found
    ink, boxes = ring_around_digit(size, digit_rows)
    assert bool(find(ink, boxes)) is found


def test_today_circle_around_a_date_is_not_a_lone_ring():
    """달력의 오늘·선택 날짜 동그라미는 두 자리 날짜가 들 만큼 헐렁해 한 자리 날짜의 속 비가 0.42(11/26)다. 원문자로 내지 않는다
    (icons2 'today' 6장에서 0.385일 때 ③~⑥ 16개가 나왔다). 같은 고리에 숫자가 꽉 차면(12/26, 0.46) 받는다."""
    ink, boxes = ring_around_digit(26, 11)
    assert find(ink, boxes) == []
    ink, boxes = ring_around_digit(26, 12)
    assert len(find(ink, boxes)) == 1


def test_inner_height_counts_only_the_inside_of_the_ring():
    """고리 밖 모서리의 글자 픽셀은 속 높이에 세지 않는다."""
    glyph = ring_mask(30)
    ink = glyph.copy()
    ink[9:21, 14:16] = True
    ink[0:3, 0:3] = True                                  # 고리 밖 모서리의 글자 픽셀은 세지 않는다
    assert _inner_height(_inner(ink, glyph)) == 12


def ring_with(ink, pieces, x=20, y=60, size=18):
    """고리 안에 (행 시작, 행 끝, 열 시작, 열 끝) 획들을 그린다(고리 왼쪽 위 기준)."""
    put_ring(ink, x, y, size, digit=False)
    for r0, r1, c0, c1 in pieces:
        ink[y + r0:y + r1, x + c0:x + c1] = True


def test_information_icon_i_is_not_a_lone_ring():
    """정보 아이콘 ⓘ: 고리 안이 위의 작은 점과 아래의 세로 획이다. 모델이 i를 1로 읽어 ①이 됐다(Segoe UI Symbol 20px 어두운 테마)."""
    ink, boxes = page()
    ring_with(ink, [(4, 6, 8, 10), (7, 14, 8, 10)])
    assert find(ink, boxes) == []


@pytest.mark.parametrize("pieces", [
    [(4, 14, 8, 10)],                                   # 1
    [(4, 13, 6, 12), (6, 9, 7, 9)],                     # 큰 획 높이 안에 든 작은 조각(벤치 ② 2곳의 꼴)
    [(4, 11, 8, 10), (12, 14, 8, 10)],                  # 위가 큰 두 덩어리('!' 꼴)
    [(5, 7, 6, 13), (9, 13, 8, 10)],                    # 위가 넓은 가로획(7의 끊긴 윗줄): 아래보다 작지 않다
])
def test_other_insides_keep_the_lone_ring(pieces):
    ink, boxes = page()
    ring_with(ink, pieces)
    assert find(ink, boxes) == [(18, 58, 40, 80)]


def test_dotted_i_needs_two_stacked_overlapping_parts_with_the_smaller_on_top():
    def part(x0, y0, x1, y1):
        return (x0, y0, x1, y1, [(y, x0, x1) for y in range(y0, y1 + 1)])
    assert _dotted_i([part(7, 2, 8, 3), part(7, 5, 8, 12)])
    assert not _dotted_i([part(7, 2, 8, 3)])                                   # 하나
    assert not _dotted_i([part(7, 2, 8, 3), part(7, 5, 8, 12), part(1, 1, 1, 1)])  # 셋
    assert not _dotted_i([part(2, 2, 3, 3), part(7, 5, 8, 12)])               # 가로로 안 겹침
    assert not _dotted_i([part(7, 2, 8, 6), part(7, 5, 8, 12)])               # 세로로 겹침
    assert not _dotted_i([part(7, 2, 8, 10), part(7, 12, 8, 13)])             # 위가 큼
    assert not _dotted_i([part(7, 2, 7, 2), part(4, 5, 12, 7)])               # 아래가 가로로 넓음(세로 획 아님)


def test_oval_is_not_a_ring():
    ink, boxes = page()
    yy, xx = np.ogrid[:16, :30]
    distance = np.hypot((yy - 7.5) / 8, (xx - 14.5) / 15)
    ink[60:76, 10:40] |= (distance <= 1) & (distance >= 0.8)
    ink[64:72, 24:26] = True
    assert find(ink, boxes) == []


@pytest.mark.parametrize("dx,dy", [(24, 0), (29, 0), (0, 63)])
def test_ring_cut_by_the_selection_edge_is_not_a_ring(dx, dy):
    """영역 끝에 잘려 한쪽이 트인 고리는 원문자로 읽을 수 없다(왼쪽 넉 열·아홉 열, 위 세 줄을 자름. 넉 열을 잘라도 폭 비는 고리와 같다)."""
    ink, boxes = page()
    put_ring(ink, 20, 60)
    assert find(ink[dy:, dx:], [(x0 - dx, y0 - dy, x1 - dx, y1 - dy) for x0, y0, x1, y1 in boxes]) == []


def test_ring_open_at_one_side_is_not_a_lone_ring():
    """오른쪽 가운데가 트인 고리(C 꼴 안의 숫자)는 원문자 고리가 아니다."""
    ink, boxes = page()
    put_ring(ink, 20, 60)
    ink[66:73, 32:38] = False
    assert find(ink, boxes) == []


def test_very_thick_ring_is_not_a_lone_ring():
    """채움이 반을 넘는 굵은 고리(속이 빈 가운데에 숫자가 있어도)는 원문자 획이 아니다."""
    ink, boxes = page()
    yy, xx = np.ogrid[:24, :24]
    distance = np.hypot(yy - 11.5, xx - 11.5)
    ink[57:81, 16:40] |= (distance <= 12) & (distance >= 6.9)
    ink[63:75, 27:29] = True                                  # 숫자 12줄(속 비 0.5): 채움만으로 버린다
    assert find(ink, boxes) == []


# ---------- 좁혀 묶어도 화면 전체를 묶은 것과 같다 ----------

def whole_screen(ink, boxes):
    """화면 전체를 덩어리로 묶는 진단 시안(k28x1)의 판정에 '상자 밖 픽셀이 있는 덩어리' 조건을 더한 것."""
    if not boxes:
        return []
    table = np.asarray(boxes, dtype=np.int64).reshape(-1, 4)
    line = float(np.median(table[:, 3] - table[:, 1]))
    covered = np.zeros(ink.shape, bool)
    for x0, y0, x1, y1 in boxes:
        covered[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = True
    found = []
    for x0, y0, x1, y1, runs in label_components(ink):
        height, width = y1 - y0 + 1, x1 - x0 + 1
        if not LONE_RING_HEIGHT[0] * line <= height <= LONE_RING_HEIGHT[1] * line or not RING_ASPECT[0] <= width / height <= RING_ASPECT[1]:
            continue
        if all(covered[y, a:b + 1].all() for y, a, b in runs):
            continue
        overlap = (np.maximum(0, np.minimum(table[:, 2], x1 + 1) - np.maximum(table[:, 0], x0))
                   * np.maximum(0, np.minimum(table[:, 3], y1 + 1) - np.maximum(table[:, 1], y0)))
        if overlap.max() >= LONE_RING_COVERED * height * width:
            continue
        glyph = np.zeros((height, width), bool)
        for y, a, b in runs:
            glyph[y - y0, a - x0:b - x0 + 1] = True
        if (glyph.mean() <= LONE_RING_FILL and _closed(glyph) and _ring_inside(ink, glyph, y0, x0, height)
                and _corners(glyph) < 3 and _inner_height(_inner(ink[y0:y1 + 1, x0:x1 + 1], glyph)) >= LONE_RING_INNER * height
                and not _dotted_i(label_components(_inner(ink[y0:y1 + 1, x0:x1 + 1], glyph)))):
            found.append((max(0, x0 - LONE_RING_PAD), max(0, y0 - LONE_RING_PAD),
                          min(ink.shape[1], x1 + 1 + LONE_RING_PAD), min(ink.shape[0], y1 + 1 + LONE_RING_PAD)))
    return found


def test_ring_seen_only_by_its_top_arc_is_still_found_whole():
    """두 상자가 고리의 위쪽 몇 줄만 남기고 덮어도(어느 상자도 반을 덮지 않는다) 그 몇 줄의 둘레에 고리가 통째로 든다."""
    ink, boxes = page()
    ink[100:140] = False
    boxes = boxes[:2]
    put_ring(ink, 20, 96, size=36)
    covering = [(10, 101, 60, 116), (10, 116, 60, 140)]
    assert find(ink, boxes + covering) == whole_screen(ink, boxes + covering) == [(18, 94, 58, 134)]


@pytest.mark.parametrize("seed", range(12))
def test_narrowed_search_matches_whole_screen_labelling(seed):
    """상자 밖 조각 둘레만 묶어도 화면 전체를 묶은 것과 같은 고리를 낸다(글 줄·표 선·그림 얼룩·여러 크기의 고리·상자에 걸친 고리)."""
    rng = np.random.default_rng(seed)
    ink = np.zeros((300, 420), bool)
    boxes = []
    for top in range(10, 280, 30):
        left = int(rng.integers(0, 120))
        boxes.append(put_text(ink, left, top, int(rng.integers(60, 280)), 14))
    for _ in range(int(rng.integers(4, 14))):
        size = int(rng.integers(8, 34))
        x, y = int(rng.integers(0, 420 - size)), int(rng.integers(0, 300 - size))
        put_ring(ink, x, y, size, digit=bool(rng.integers(0, 4)))
    for _ in range(int(rng.integers(0, 3))):              # 표 선
        x = int(rng.integers(0, 420))
        ink[int(rng.integers(0, 100)):int(rng.integers(150, 300)), x] = True
    for _ in range(int(rng.integers(0, 3))):              # 그림 얼룩
        x, y = int(rng.integers(0, 380)), int(rng.integers(0, 260))
        ink[y:y + 40, x:x + 40] |= rng.random((40, 40))[:min(40, 300 - y), :min(40, 420 - x)] < 0.3
    for _ in range(int(rng.integers(0, 5))):              # 고리에 걸친 상자
        x, y = int(rng.integers(0, 400)), int(rng.integers(0, 280))
        boxes.append((x, y, x + int(rng.integers(5, 40)), y + int(rng.integers(10, 25))))
    assert find(ink, boxes) == whole_screen(ink, boxes)


# ---------- 근호 아래 숫자(restore_circled_digits) ----------

def run(pieces, image):
    return [char for char, _ in restore_circled_digits([(char, float(x)) for char, x in pieces], image, image.shape[1], image.shape[1])]


def blank(width=60, height=26):
    return np.full((height, width, 3), 255, np.uint8)


def test_digit_under_a_radical_stays_a_digit():
    """'√3'의 근호와 가로줄은 숫자를 위·왼쪽에서 두르지만 아래가 트였다. 원문자가 아니다(수능 수학 '2√5' → '2 √⑤' 25곳).
    이 그림은 가운데 열 검사가 없던 판정에서 '√③'이 됐다."""
    image = blank(56, 38)
    ink = np.zeros(image.shape[:2], bool)
    radical_digit(ink, 4, 4)
    image[ink] = 0
    assert run([("√", 11), ("3", 27)], image) == ["√", "3"]


def test_ring_cut_by_the_box_edge_is_still_circled():
    """상자가 고리 왼쪽(과 위)을 잘라 '3)'만 든 crop도 예전처럼 ③이다. 잘린 쪽은 crop 끝에 닿아 트여도 받는다(수능 9곳,
    math_p19 '3)'은 위·왼쪽이 잘린 21×19 덩어리)."""
    image = blank(40)
    image[3:21, 0:14][ring_mask(18)[:, 4:]] = 0   # 왼쪽 네 열이 잘린 고리
    image[8:16, 4:6] = 0                          # 고리 안의 숫자 획
    assert run([("3", 5)], image) == ["③"]
    image = blank(40, 21)
    image[0:21, 0:19][ring_mask(26)[5:, 7:]] = 0  # 위 다섯 줄·왼쪽 일곱 열이 잘린 고리
    image[3:13, 6:8] = 0
    assert run([("3", 7)], image) == ["③"]
    image = blank(40, 15)
    image[0:15, 4:22][ring_mask(18)[:15]] = 0     # 아래 세 줄이 잘린 고리
    image[4:12, 12:14] = 0
    assert run([("3", 13)], image) == ["③"]


@pytest.mark.parametrize("side", ["right", "bottom"])
def test_open_side_at_the_crop_edge_counts_as_cut(side):
    """트인 쪽이 crop 끝에 닿으면 상자가 잘랐을 수 있어 트였다고 보지 않는다(오른쪽이 잘리고 아래 가운데가 빔, C 꼴인데 아래가 잘림)."""
    ring = ring_mask(18)
    if side == "right":
        ring[12:, 4:14] = False                    # 아래 가운데가 빔
        image = blank(17, 26)
        image[3:21, 4:17][ring[:, :13]] = 0        # 오른쪽 다섯 열은 상자 밖
    else:
        ring[5:13, 13:] = False                    # 오른쪽 획이 떨어짐
        image = blank(40, 18)
        image[3:18, 4:22][ring[:15]] = 0           # 아래 세 줄은 상자 밖
    image[7:15, 11:13] = 0
    assert run([("3", 12)], image) == ["③"]


def test_ring_missing_its_upper_left_is_still_circled():
    """상자가 고리 왼쪽을 자르고 왼쪽 위 획도 옅어 빠진 덩어리(⊃ 꼴, e5 PDF 100% p185 '② 디지털')도 아래가 닫혀 있으면 ②이다."""
    image = blank(40)
    ring = ring_mask(19)
    ring[:9, :13] = False                          # 왼쪽 위 획이 가운데 너머까지 빠짐
    image[3:22, 0:15][ring[:, 4:]] = 0             # 왼쪽 네 열은 상자 밖
    image[8:17, 6:8] = 0
    assert run([("2", 7)], image) == ["②"]


def test_ring_broken_on_the_side_is_still_circled():
    """ClearType으로 그린 작은 고리는 오른쪽 획이 옅어 떨어지고 왼쪽 반(C 꼴)만 한 덩어리다. 위·아래가 닫혀 있으면 예전처럼 ③이다
    (반례 자료 gutter-20261128 pos-exam-13 '③ 기온이', 고리 덩어리 14×12)."""
    image = blank(40)
    ring = ring_mask(18)
    ring[5:13, 13:] = False                        # 오른쪽 가운데 획이 떨어져 나감
    image[3:21, 4:22][ring] = 0
    image[8:16, 12:14] = 0
    assert run([("3", 13)], image) == ["③"]


def test_faint_ring_with_only_its_upper_right_arc_is_still_circled():
    """흐린 스캔·JPEG·축소에서 옅은 왼쪽·아래 획이 글자 픽셀 문턱 아래로 빠지고 오른쪽 위 호(⌝ 꼴)만 남은 고리도 예전처럼 ④이다
    (cond gunsan p019 jpeg50·scan20, p018 75%). 오른쪽이 닫혀 있어 근호(오른쪽·아래가 함께 트임)와 다르다."""
    image = blank(40)
    ring = ring_mask(18)
    ring[:, :5] = False
    ring[11:, :] = False                           # 왼쪽·아래 획이 빠짐
    image[3:21, 4:22][ring] = 0
    image[7:15, 11:13] = 0
    assert run([("4", 12)], image) == ["④"]


def test_thin_ring_with_a_one_pixel_gap_is_still_circled():
    """가는 고리가 한가운데에서 1화소 끊겨도 고리다(e6 PDF 100% 'p189'의 ③은 맨 위 가운데 한 칸이 비었다). 여기서는 오른쪽 획이
    떨어진 C 꼴이라 아래를 보는데 그 아래 가운데가 한 칸 비었다."""
    image = blank(40)
    ring = ring_mask(19, thickness=1)
    ring[5:14, 14:] = False
    ring[18, 9] = False
    image[3:22, 4:23][ring] = 0
    image[8:17, 12:14] = 0
    assert run([("3", 13)], image) == ["③"]


def test_closed_ring_check_skips_only_the_cut_sides():
    ring = ring_mask(18)
    assert _closed(ring)
    half = ring.copy()
    half[:, :9] = False
    assert not _closed(half) and _closed(half, (False, False, True, False)) and not _closed(half, (True, True, False, True))
    corner = ring_mask(26)[5:, 7:]
    assert not _closed(corner) and _closed(corner, (True, False, True, False))
    assert not _closed(radical()) and not _closed(radical(), (True, False, True, False))   # 근호는 아래·오른쪽이 트였다


# ---------- 엔진 통로(모델 대역) ----------

PAPER, TEXT, RING = (255, 255, 255), (0, 0, 0), (0, 0, 120)   # 위치 모델 대역은 검은 화소만 글자로 본다. 고리는 놓친다


class TextOnlyDetector:
    """B 채널이 어두운(검은) 화소가 든 줄 묶음만 글자 확률로 내는 위치 모델 대역. 파란 고리는 보지 않는다."""

    def run(self, _, feed):
        tensor = feed["x"]
        dark = tensor[0, 0] < (46 / 255 - engine.DET_MEAN[0]) / engine.DET_STD[0]
        probability = np.zeros((1, 1) + tensor.shape[2:], np.float32)
        rows = np.flatnonzero(dark.any(axis=1))
        for band in (np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1) if rows.size else []):
            columns = np.flatnonzero(dark[band].any(axis=0))
            for part in np.split(columns, np.flatnonzero(np.diff(columns) > 8) + 1):
                probability[0, 0, band[0]:band[-1] + 1, part[0]:part[-1] + 1] = .9
        return [probability]


class RingReader:
    """인식 모델 대역. 폭이 높이의 0.7배 이하인 crop(고리 안 숫자만 찾은 상자)은 digit, 1.5배 이하인 crop(고리 상자)은 ring 한 글자로,
    넓은 crop은 네 단계마다 '가'로 읽는다. 넓은 crop의 점수는 묶음 크기에 따라 조금 다르다."""

    def __init__(self, charset, ring, unsure=False, digit="1", digit_score=.9, ring_score=.9):
        self.classes, self.ring, self.letter = len(charset) + 1, charset.index(ring) + 1, charset.index("가") + 1
        self.digit = charset.index(digit) + 1
        self.crops, self.unsure, self.digit_score, self.ring_score = 0, unsure, digit_score, ring_score

    def run(self, _, feed):
        x = feed["x"]
        count, _, height, width = x.shape
        steps = -(-width // 4)
        probs = np.full((count, steps, self.classes), 1e-4, np.float32)
        probs[:, :, 0] = .9
        for item in range(count):
            filled = np.flatnonzero((x[item] != 0).any(axis=(0, 1)))   # 묶음 패딩(0)을 뺀 폭
            own = -(-(int(filled[-1]) + 1) // 4)
            if filled[-1] + 1 <= 0.7 * height:
                probs[item, own // 2, 0], probs[item, own // 2, self.digit] = 1e-4, self.digit_score
                continue
            if filled[-1] + 1 <= 1.5 * height:
                self.crops += 1
                probs[item, own // 2, 0], probs[item, own // 2, self.ring] = 1e-4, self.ring_score
                continue
            # 묶음의 crop 수에 따라 점수 비트가 달라진다(실제 모델도 묶음 구성이 바뀌면 그렇다). 고리 상자를 다른 상자와 묶어 읽으면 드러난다
            probs[item, 1:own:4, 0], probs[item, 1:own:4, self.letter] = 1e-4, .9 - 1e-3 * count
            if self.unsure:   # 둘째 글자는 확신이 낮다(확인 필요 표시가 붙는다)
                probs[item, 5, self.letter] = .5
        return [probs]


@pytest.fixture
def charset():
    return engine.load_charset(engine.model_dir() / "dict.txt")


def make_reader(charset, ring="1", unsure=False, digit="1", **scores):
    instance = object.__new__(engine.OcrEngine)
    instance._charset = charset
    instance._det, instance._rec = TextOnlyDetector(), RingReader(charset, ring, unsure, digit, **scores)
    return instance


def with_glyph(image, x, line, height=10, rows=8):
    """줄(번호)의 가운데 높이에 검은 2화소 획 하나(위치 모델 대역이 따로 상자를 낸다)를 그린다."""
    top = (30, 80, 130)[line] + height // 2 - rows // 2
    image[top:top + rows, x:x + 2] = TEXT
    return image


def choice_page(height=10, size=22, rings=((24, 1),), digit=RING):
    """글 줄 셋과 줄 앞에 떨어져 놓인 고리(번호 몇째 줄, 줄 번호). 고리 안 숫자 획은 digit 색이다(검으면 위치 모델 대역이 숫자만 찾는다)."""
    tops = (30, 80, 130)
    image = np.full((180, 380, 3), 255, np.uint8)
    for top in tops:
        image[top:top + height, 80:300:4] = TEXT
        image[top:top + height, 81:300:4] = TEXT      # 2화소 획(2배로 키워도 가운데가 검다)
    for x, line in rings:
        y = tops[line] + height // 2 - size // 2
        mask = np.zeros((size, size), bool)
        put_ring(mask, 0, 0, size, digit=False)
        image[y:y + size, x:x + size][mask] = RING
        inner = np.zeros((size, size), bool)
        put_ring(inner, 0, 0, size)
        image[y:y + size, x:x + size][inner & ~mask] = digit
    return image


def flat(boxes):
    return [(b.x, b.y, b.w, b.h, b.text, b.score, b.unsure_prefix, b.unsure_chars) for b in boxes]


def without_rings(reader, image, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(engine, "lone_ring_boxes", lambda *args: [])
        return reader.recognize(image)


@pytest.mark.parametrize("height,size", [(10, 22), (6, 14)])   # 그대로 읽는 글씨와 2배로 읽는 작은 글씨
def test_lone_ring_read_as_a_digit_becomes_a_circled_digit_box(charset, monkeypatch, height, size):
    reader = make_reader(charset)
    image = choice_page(height, size)
    got, want = reader.recognize(image), without_rings(reader, image, monkeypatch)
    ring = [b for b in got if b.text == "①"]
    assert len(ring) == 1 and len(got) == len(want) + 1
    y = 80 + height // 2 - size // 2
    assert abs(ring[0].x - (24 - LONE_RING_PAD)) <= 1 and abs(ring[0].y - (y - LONE_RING_PAD)) <= 1
    assert abs(ring[0].w - (size + 2 * LONE_RING_PAD)) <= 2 and abs(ring[0].h - (size + 2 * LONE_RING_PAD)) <= 2
    assert flat(b for b in got if b.text != "①") == flat(want)
    assert got.grids == want.grids and got.rules == want.rules


@pytest.mark.parametrize("unsure", [False, True])
def test_box_of_the_digit_inside_an_added_ring_is_dropped(charset, monkeypatch, unsure):
    """위치 찾기가 고리 안 숫자만 상자로 냈던 자리(예전 판독 '1 …')에 고리 상자를 더하면 그 숫자 상자는 내지 않는다('① 1 …' 막기).
    목록에서 지우지 않고 빼므로 뒤 상자의 확인 필요 표시·점수·글자가 고리 찾기를 끈 엔진과 같다."""
    reader = make_reader(charset, unsure=unsure)
    image = choice_page(digit=TEXT, rings=((24, 1), (24, 0)))
    got, want = reader.recognize(image), without_rings(reader, image, monkeypatch)
    digits = [b for b in want if b.text == "1"]
    assert len(digits) == 2 and [b.text for b in got].count("①") == 2
    assert flat(b for b in got if b.text != "①") == flat(b for b in want if b.text != "1")
    assert any(b.unsure_chars for b in got) is unsure and got.grids == want.grids


def test_only_the_digit_of_the_added_ring_is_dropped(charset, monkeypatch):
    """고리 상자가 품은 상자라도 글이 그 원문자의 숫자 하나가 아니면 둔다. 고리를 더하지 않으면 숫자 상자도 그대로다."""
    image = choice_page(digit=TEXT)
    got = make_reader(charset, digit="7").recognize(image)        # 고리는 ①, 안의 숫자 상자는 7로 읽힘
    assert [b.text for b in got].count("①") == 1 and [b.text for b in got].count("7") == 1
    reader = make_reader(charset, ring="O")                       # 고리를 버림
    got, want = reader.recognize(image), without_rings(reader, image, monkeypatch)
    assert flat(got) == flat(want) and [b.text for b in got].count("1") == 1


@pytest.mark.parametrize("ring", ["O", "0", "가"])
def test_ring_not_read_as_a_circled_digit_changes_nothing(charset, monkeypatch, ring):
    """고리 상자가 원문자로 읽히지 않으면(아이콘·영문 O·◎) 버린다. 다른 상자의 글자·점수·확인 표시·격자가 고리 찾기를 끈 엔진과 같다."""
    reader = make_reader(charset, ring)
    image = choice_page()
    got, want = reader.recognize(image), without_rings(reader, image, monkeypatch)
    assert reader._rec.crops >= 1
    assert flat(got) == flat(want) and got.grids == want.grids and got.rules == want.rules


def test_page_without_rings_reads_once_as_before(charset, monkeypatch):
    reader = make_reader(charset)
    image = choice_page(rings=())
    calls = []
    original = engine.OcrEngine._read
    monkeypatch.setattr(engine.OcrEngine, "_read", lambda self, *args: calls.append(len(args[1])) or original(self, *args))
    got = reader.recognize(image)
    assert len(calls) == 1 and reader._rec.crops == 0
    want = without_rings(reader, image, monkeypatch)
    assert flat(got) == flat(want) and got.grids == want.grids


def test_rings_do_not_push_past_the_box_limit(charset, monkeypatch):
    """읽을 상자 수 상한 안에 고리 상자가 다 들지 않으면 하나도 더하지 않는다(일부만 내지 않는다). 상한 때문에 오류를 내지도 않는다."""
    reader = make_reader(charset)
    image = choice_page(rings=((24, 0), (24, 1), (24, 2)))
    assert sum(b.text == "①" for b in reader.recognize(image)) == 3
    monkeypatch.setattr(engine, "MAX_REC_BOXES", 6)       # 글 줄 상자 셋 + 고리 셋: 다 든다
    assert sum(b.text == "①" for b in reader.recognize(image)) == 3
    monkeypatch.setattr(engine, "MAX_REC_BOXES", 5)       # 고리 하나가 넘친다
    got = reader.recognize(image)
    assert sum(b.text == "①" for b in got) == 0
    want = without_rings(reader, image, monkeypatch)
    assert flat(got) == flat(want)


def test_mask_from_the_first_detection_is_the_same_as_measuring_again():
    """첫 위치 찾기 동안 만든 마스크(비트로 묶음)는 여백 안쪽 그림을 다시 잰 마스크와 같고, 기울기용 좌표도 예전 그대로다."""
    plain = choice_page()
    sharp = add_margin(plain, engine.DET_MARGIN)
    pixels, _, packed = _page_maps(plain, sharp)
    mask = np.unpackbits(packed, axis=1, count=plain.shape[1]).view(bool)
    inner = sharp[engine.DET_MARGIN:-engine.DET_MARGIN, engine.DET_MARGIN:-engine.DET_MARGIN]
    assert np.array_equal(mask, ink_mask(plain)) and np.array_equal(mask, ink_mask(inner))
    assert all(np.array_equal(a, b) for a, b in zip(pixels, ink_pixels(plain)))


def test_threads_reuse_the_early_mask_and_read_the_same(charset, monkeypatch):
    image = choice_page(rings=((24, 0), (24, 2)))
    alone = make_reader(charset).recognize(image)
    reader = make_reader(charset)
    seen = []
    original = engine._ring_boxes
    monkeypatch.setattr(engine, "_ring_boxes", lambda sharp, ink, *rest: seen.append(ink is not None) or original(sharp, ink, *rest))
    with ThreadPoolExecutor(2) as pool:
        reader._pool = pool
        got = reader.recognize(image)
    assert seen == [True]
    assert flat(got) == flat(alone) and sum(b.text == "①" for b in got) == 2


def test_value_digit_outside_the_ring_stays(charset, monkeypatch):
    """'① 1 ② 2'처럼 고리 밖에 놓인 값 숫자는 그 원문자의 숫자여도 빼지 않는다(고리 상자 안에 넓이 80% 이상 든 상자만 뺀다)."""
    image = with_glyph(choice_page(), 52, 1)                     # 고리(24~46) 바로 오른쪽의 값 '1'
    reader = make_reader(charset)
    got, want = reader.recognize(image), without_rings(reader, image, monkeypatch)
    assert [b.text for b in got].count("①") == 1 and [b.text for b in want].count("1") == 1
    assert flat(b for b in got if b.text != "①") == flat(want)


def test_tall_ring_does_not_cut_its_short_neighbour_as_a_fragment(charset, monkeypatch):
    """더한 고리(높이 26·점수 0.96)는 옆의 낮은 점수 짧은 상자('6', 0.5)의 조각 판정 이웃이 되지 않는다. 잘린 줄·조각 판정은 고리를
    더하기 전의 상자만으로 한다(검토에서 높이 24·0.96 ①의 오른쪽 1화소 '6'(높이 12·0.65)이 지워졌다)."""
    image = with_glyph(choice_page(), 50, 1)
    reader = make_reader(charset, digit="6", digit_score=.5, ring_score=.96)
    got, want = reader.recognize(image), without_rings(reader, image, monkeypatch)
    assert [b.text for b in want].count("6") == 1
    assert [b.text for b in got].count("①") == 1 and flat(b for b in got if b.text != "①") == flat(want)


def test_tall_rings_do_not_change_the_cut_line_judgment(charset, monkeypatch):
    """영역 맨 위에 걸친 이웃 줄(보이는 높이 17, 줄 높이 25의 0.68배)은 그대로 둔다. 잘린 줄 판정의 줄 높이(다른 상자 높이 중앙값)에
    더한 고리(높이 40 셋)를 넣지 않는다(넣으면 중앙값이 32.5가 되어 0.52배로 잘린 줄이 된다)."""
    image = choice_page(size=36, rings=((20, 0), (20, 1), (20, 2)))
    image[0:10, 80:300:4] = TEXT
    image[0:10, 81:300:4] = TEXT
    reader = make_reader(charset, ring_score=.96)
    got, want = reader.recognize(image), without_rings(reader, image, monkeypatch)
    assert [b.y for b in want].count(0) == 1
    assert [b.text for b in got].count("①") == 3 and flat(b for b in got if b.text != "①") == flat(want)


def test_unsure_mark_of_a_ring_box_is_carried_over(charset):
    """고리 상자를 모델이 원문자로 바로 읽되 확신이 낮으면 그 글자에 확인 필요 표시가 붙는다(따로 읽은 표시를 옮긴다)."""
    got = make_reader(charset, ring="①", ring_score=.5).recognize(choice_page())
    ring = [b for b in got if b.text == "①"]
    assert len(ring) == 1 and ring[0].unsure_chars == (0,)
    sure = [b for b in make_reader(charset, ring="①").recognize(choice_page()) if b.text == "①"]
    assert sure[0].unsure_chars == ()


def test_ring_lower_than_the_line_height_bound_is_not_a_lone_ring():
    """줄 글자 상자 높이 중앙값(24)의 0.6배(14.4)보다 낮은 고리(13화소)는 혼자 놓인 원문자로 보지 않는다(줄 사이 작은 기호)."""
    ink, boxes = page()
    ring_with(ink, [(4, 10, 6, 7)], x=20, y=64, size=13)
    assert find(ink, boxes) == []
    ink, boxes = page()
    ring_with(ink, [(5, 12, 8, 9)], x=20, y=62, size=16)          # 16화소는 받는다
    assert len(find(ink, boxes)) == 1


def test_boxes_reaching_past_the_left_edge_still_cover_the_ring():
    """여백 쪽으로 넘친 상자(왼쪽 x < 0)도 그 안의 고리 픽셀을 덮는다. 세 상자가 고리를 나눠 덮으면(어느 것도 반을 넘지 않는다) 상자가 읽는다."""
    ink, boxes = page()
    put_ring(ink, 2, 60)
    covering = [(-10, 55, 9, 85), (9, 55, 15, 85), (15, 55, 25, 85)]
    assert find(ink, boxes + covering) == []
    assert len(find(ink, boxes + covering[1:])) == 1               # 왼쪽 상자가 없으면 고리 왼쪽이 상자 밖이다


def rounded_square(size=18, radius=4, thickness=2):
    yy, xx = np.mgrid[:size, :size]

    def inside(margin):
        r = max(0, radius - margin)
        lo, hi = margin + r, size - 1 - margin - r
        dy = np.maximum(np.maximum(lo - yy, yy - hi), 0)
        dx = np.maximum(np.maximum(lo - xx, xx - hi), 0)
        return (yy >= margin) & (yy <= size - 1 - margin) & (xx >= margin) & (xx <= size - 1 - margin) & (np.hypot(dy, dx) <= r)
    return inside(0) & ~inside(thickness)


@pytest.mark.parametrize("size", [14, 18, 26])
def test_key_cap_rounded_square_is_not_a_ring(size):
    """키보드 키 표시(둥근 네모 반지름 4/18 안의 숫자 '[1]')는 네 모서리가 차서 원문자 고리가 아니다. 원은 모서리가 빈다."""
    ink, boxes = page()
    glyph = rounded_square(size, round(size * 4 / 18))
    ink[60:60 + size, 20:20 + size] |= glyph
    ink[60 + size * 5 // 18:60 + size * 13 // 18, 20 + size // 2 - 1:20 + size // 2 + 1] = True
    assert _corners(glyph) == 4 and find(ink, boxes) == []
    assert _corners(ring_mask(size)) == 0


def test_known_limit_radical_touching_the_crop_bottom_and_right_is_still_circled():
    """남은 한계(현재 동작): 상자가 근호의 아래·오른쪽 끝에 딱 붙어 잘리면 트인 쪽이 crop 끝이라 고리로 보고 '√③'이 된다
    (수능 math_p01·p21 '√③', p25 '14 √③', p19·p39 '3 √②' 5곳)."""
    image = blank(40, 30)
    ink = np.zeros(image.shape[:2], bool)
    radical_digit(ink, 4, 0, 30, 36)
    image[ink] = 0
    assert run([("√", 11), ("3", 27)], image) == ["√", "③"]


def test_known_limit_ring_faint_on_the_right_and_bottom_reads_a_digit():
    """남은 한계(현재 동작): 오른쪽 가운데와 아래 가운데가 함께 옅어 끊긴 고리는 근호와 같은 꼴이라 원문자로 되돌리지 않는다('3')."""
    image = blank(40)
    ring = ring_mask(18)
    ring[7:12, 13:] = False                     # 오른쪽 가운데(세 줄 띠 전체)
    ring[13:, 7:12] = False                     # 아래 가운데(세 열 띠 전체)
    image[3:21, 4:22][ring] = 0
    image[8:16, 12:14] = 0
    assert run([("3", 13)], image) == ["3"]


def work_of(mask):
    starts = mask.copy()
    starts[:, 1:] &= ~mask[:, :-1]
    runs = np.count_nonzero(starts, axis=1)
    return int(runs.sum()), int(np.dot(runs[1:], runs[:-1]))


def counting_label(calls):
    def label(mask):
        calls.append(work_of(mask))
        return label_components(mask)
    return label


def texture(name, shape, seed=0):
    rng = np.random.default_rng(seed)
    ink = np.zeros(shape, bool)
    if name == "줄무늬":
        ink[:, ::3] = True
    elif name == "망점":
        ink[::3, ::3] = True
    elif name == "잡음":
        ink[:] = rng.random(shape) < 0.3
    else:   # 아래 절반 잡음
        ink[shape[0] // 2:] = rng.random((shape[0] - shape[0] // 2, shape[1])) < 0.15
    return ink


@pytest.mark.parametrize("name", ["줄무늬", "망점", "잡음", "아래 절반 잡음"])
def test_texture_on_a_4k_screen_keeps_the_work_bounded(name):
    """상자 밖 무늬(4K 3화소 줄무늬·망점, 잡음 30%, 아래 절반 잡음 15%)는 덩어리 묶기 작업량을 상한 안에 둔다. 묶기 전에 토막을 세어
    무늬 칸을 빼고, 그래도 넘치면 묶지 않는다(전에는 4K 줄무늬 252초)."""
    ink = texture(name, (2160, 3840))
    calls = []
    assert lone_ring_boxes(ink, [(100, 100, 400, 124)], counting_label(calls)) == []
    assert all(runs <= LONE_RING_MAX_RUNS and pairs <= LONE_RING_MAX_PAIRS for runs, pairs in calls)


@pytest.mark.parametrize("name", ["줄무늬", "망점", "잡음"])
def test_ring_beside_a_texture_is_still_found(name):
    """무늬 칸은 빼도 그 옆의 진짜 고리는 찾는다(무늬는 쪽 아래 절반, 고리는 위 절반의 글 줄 옆)."""
    ink = np.zeros((600, 800), bool)
    ink[300:] = texture(name, (300, 800))
    boxes = [put_text(ink, 60, 20, 300), put_text(ink, 60, 60, 300), put_text(ink, 60, 100, 300)]
    put_ring(ink, 20, 60)
    calls = []
    assert lone_ring_boxes(ink, boxes, counting_label(calls)) == [(18, 58, 40, 80)]
    assert all(runs <= LONE_RING_MAX_RUNS and pairs <= LONE_RING_MAX_PAIRS for runs, pairs in calls)


def test_screen_past_the_work_limit_skips_the_ring_search():
    """무늬 칸 기준에 못 미치는 성긴 무늬(4화소 망점)가 화면 전체에 있어 토막이 상한을 넘으면 그 화면은 고리를 찾지 않는다(판독은
    고리 찾기 전과 같다). 묶기는 한 번도 하지 않는다."""
    ink = np.zeros((2160, 3840), bool)
    ink[::4, ::4] = True
    boxes = [put_text(ink, 60, 20, 300)]
    put_ring(ink, 20, 60)
    calls = []
    assert lone_ring_boxes(ink, boxes, counting_label(calls)) == [] and calls == []


@pytest.mark.parametrize("stop_at,labelled", [(1, 1), (2, 2)])
def test_checkpoint_is_called_while_searching(stop_at, labelled):
    """씨앗 조각을 묶은 뒤(후보 덩어리를 묶기 전) 한 번, 그리고 후보마다 checkpoint를 부른다(엔진은 취소됐으면 여기서
    RecognitionCancelled를 낸다). 첫 checkpoint에서 멈추면 묶기는 씨앗 한 번뿐이고, 둘째에서 멈추면 후보 묶기까지 했다."""
    ink, boxes = page()
    put_ring(ink, 20, 60)
    calls, seen = [], []

    class Stop(Exception):
        pass

    def checkpoint():
        seen.append(len(calls))
        if len(seen) == stop_at:
            raise Stop
    with pytest.raises(Stop):
        lone_ring_boxes(ink, boxes, counting_label(calls), checkpoint)
    assert seen[-1] == labelled


def test_cancel_during_the_first_detection_releases_the_waiting_work(charset):
    """첫 위치 찾기 도중 취소로 나가도 미뤄 둔 일(화면 전체 회색 그림·글자 픽셀 마스크를 쥔다)을 엔진이 계속 쥐지 않는다."""
    reader = make_reader(charset)
    calls = []
    detector = reader._det

    class Counting:
        def run(self, names, feed):
            calls.append(1)
            return detector.run(names, feed)
    reader._det = Counting()
    with ThreadPoolExecutor(2) as pool:
        reader._pool = pool
        with pytest.raises(engine.RecognitionCancelled):
            reader.recognize(choice_page(), cancelled=lambda: bool(calls))
    assert calls and reader._waiting == () and reader._components is None


def texture_edge_page(x):
    """쪽 왼쪽 위에 무늬(2화소 줄무늬, 19행)와 글 줄 셋. 줄 높이 24라 무늬 칸 한 변은 77이고 첫 칸은 열 0~76·행 0~76이다. 고리(18)는
    행 24에, 열 x에 놓는다(무늬와 닿지 않는다)."""
    ink = np.zeros((200, 500), bool)
    boxes = [put_text(ink, 200, y, 250) for y in (20, 60, 100)]
    ink[:19, 0:77:2] = True
    put_ring(ink, x, 24)
    return ink, boxes


@pytest.mark.parametrize("x", [77, 78, 90])
def test_ring_one_pixel_past_a_texture_tile_is_found(x):
    """무늬 칸 경계(열 76) 바로 옆의 고리도 찾는다. 무늬 칸은 씨앗과 묶기에서만 빼고, 둘레 검사는 무늬 칸을 빼지 않은 둘레로 한다
    (전에는 x = 77이면 둘레 1화소가 무늬 칸이라 빠졌다)."""
    ink, boxes = texture_edge_page(x)
    assert find(ink, boxes) == [(x - LONE_RING_PAD, 24 - LONE_RING_PAD, x + 18 + LONE_RING_PAD, 42 + LONE_RING_PAD)]


def test_ring_joined_to_a_texture_is_not_found():
    """무늬 칸의 글자 픽셀과 이어진 고리는 묶을 때 무늬 쪽이 잘려 온전한 덩어리가 아니므로 내지 않는다."""
    ink, boxes = texture_edge_page(77)
    ink[32, 76] = True                         # 무늬 칸 안의 픽셀 하나가 고리 왼쪽 가운데에 닿는다
    assert find(ink, boxes) == []


def test_near_paints_the_union_once_when_the_windows_are_large():
    """줄 높이 중앙값이 큰 화면(높이 1,000 상자)의 성긴 점은 점마다 큰 둘레를 칠하면 쓰기 넓이가 그림의 수천 배가 된다. 넓이 합이
    LONE_RING_PAINT배를 넘으면 조각 상자를 칠하고 가로·세로로 한 번씩 넓힌다. 두 방법의 결과는 같다."""
    rng = np.random.default_rng(1)
    shape, reach_y, reach_x = (300, 500), 120, 160
    spots = []
    for _ in range(80):
        y0, x0 = int(rng.integers(0, shape[0])), int(rng.integers(0, shape[1]))
        spots.append((y0, min(shape[0] - 1, y0 + int(rng.integers(0, 4))), x0, min(shape[1] - 1, x0 + int(rng.integers(0, 4)))))
    want = np.zeros(shape, bool)
    for y0, y1, x0, x1 in spots:
        want[max(0, y0 - reach_y):y1 + reach_y + 1, max(0, x0 - reach_x):x1 + reach_x + 1] = True
    assert np.array_equal(_near(shape, spots, reach_y, reach_x), want)        # 넓이 합이 커서 한 번에 칠한다
    small = np.zeros(shape, bool)
    small[max(0, spots[0][0] - 2):spots[0][1] + 3, max(0, spots[0][2] - 3):spots[0][3] + 4] = True
    assert np.array_equal(_near(shape, spots[:1], 2, 3), small)              # 작으면 사각형마다 칠한다


def test_sparse_dots_under_a_tall_line_height_keep_the_painting_bounded(monkeypatch):
    """4K에 높이 1,000 상자와 성긴 점 2,000개(토막 한도 안, 이웃 행 비교 0): 둘레를 사각형마다 칠하지 않는다. 칠하는 일은 점마다가
    아니라 조각 상자 칠하기와 가로·세로 넓히기 한 번씩이다(전에는 점 1만 개에 67G화소를 써 3초)."""
    from screen_text import marks
    ink = np.zeros((2160, 3840), bool)
    ink[1100:2150:21, 600:3600:75] = True
    calls = []
    spread = marks._spread
    monkeypatch.setattr(marks, "_spread", lambda mask, reach, axis: calls.append((reach, axis)) or spread(mask, reach, axis))
    assert lone_ring_boxes(ink, [(100, 50, 500, 1050)], label_components) == []
    assert calls == [(math.ceil(RING_ASPECT[1] * LONE_RING_HEIGHT[1] * 1000) + 1, 1), (math.ceil(LONE_RING_HEIGHT[1] * 1000) + 1, 0)]


@pytest.mark.parametrize("where", ["lone_ring_boxes", "_ring_boxes"])
def test_cancel_during_the_ring_search_gives_no_result(charset, monkeypatch, where):
    """고리 찾기 도중 취소되면 고리 찾기가 빈 목록을 돌려줘도(묶을 것이 없으면 checkpoint 없이 돌아온다) 결과를 내지 않고
    RecognitionCancelled를 낸다. 고리 찾기 뒤(_ring_boxes)와 고리 길 끝(recognize)에서 본다."""
    flag = []

    def empty(*args):
        flag.append(1)
        return []
    monkeypatch.setattr(engine, where, empty)
    with pytest.raises(engine.RecognitionCancelled):
        make_reader(charset).recognize(choice_page(), cancelled=lambda: bool(flag))
    assert flag


def test_ring_search_raises_when_cancelled_even_without_candidates(monkeypatch):
    """고리 찾기(lone_ring_boxes)가 묶을 것이 없어 checkpoint 없이 빈 목록을 돌려줘도 그 사이 취소됐으면 _ring_boxes가
    RecognitionCancelled를 낸다."""
    monkeypatch.setattr(engine, "lone_ring_boxes", lambda *args: [])
    sharp = add_margin(np.full((40, 60, 3), 255, np.uint8), engine.DET_MARGIN)
    boxes = [(engine.DET_MARGIN, engine.DET_MARGIN, engine.DET_MARGIN + 20, engine.DET_MARGIN + 10)]
    assert engine._ring_boxes(sharp, None, boxes, lambda: False) == []
    with pytest.raises(engine.RecognitionCancelled):
        engine._ring_boxes(sharp, None, boxes, lambda: True)
