"""영역 끝에 낀 1~2화소 다른 색 띠(2026-11-25): 띠 판정, 여백 색 뒤집힘, 같은 색 괘선·글자 획 보호, 자른 뒤 좌표 되돌림.

드래그 끝점이 1~2화소 밖으로 나가면 옆 창·칸 테두리가 영역 끝에 낀다. 오른쪽+아래·네 변의 띠는 둘레의 과반이라 여백 색이 띠 색으로
뒤집혀 줄 맨 앞 기호·진짜 '|'·표 인식을 잃었다. 엔진은 그런 띠만 잘라 읽고 좌표를 원본으로 되돌린다. 모델 세션 없이 돈다.
"""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from screen_text import engine
from screen_text.engine import _moved_grid, _past_glyphs, _thin_lines, fringe_sides, fringe_trim
from screen_text.layout import Grid, GridCell

WHITE, BLACK, INK = (255, 255, 255), (0, 0, 0), (30, 30, 30)
BLUE, NAVY, GRAY = (0, 120, 215), (31, 56, 100), (217, 217, 217)


def paragraph(height=60, width=200, lines=(10, 34)):
    """흰 바탕에 띄엄띄엄한 세로획으로 그린 글자 줄 몇 개(줄 사이가 빈다)."""
    image = np.full((height, width, 3), 255, np.uint8)
    for top in lines:
        image[top:top + 12, 12:width - 12:3] = INK
    return image


def framed(image, color, sides=(1, 1, 1, 1)):
    """image 바깥에 (왼, 위, 오른, 아래) 폭의 color 띠를 붙인다."""
    left, top, right, bottom = sides
    height, width = image.shape[:2]
    out = np.empty((height + top + bottom, width + left + right, 3), np.uint8)
    out[:] = color
    out[top:top + height, left:left + width] = image
    return out


# ---------- 띠 판정 ----------

def test_no_fringe_on_a_plain_selection():
    assert fringe_sides(paragraph()) == (0, 0, 0, 0)
    assert fringe_trim(paragraph()) == (0, 0, 0, 0)


@pytest.mark.parametrize("width", [1, 2])
def test_one_or_two_pixel_fringe_is_found_on_each_side(width):
    image = framed(paragraph(), BLACK, (width, width, width, width))
    assert fringe_sides(image) == (width, width, width, width)
    assert fringe_sides(framed(paragraph(), BLUE, (0, 0, width, width))) == (0, 0, width, width)


def test_thick_band_is_not_a_fringe():
    """3화소 넘는 띠는 머리글 바탕·이웃 칸이다. 그 안에 글자가 있을 수 있어 건드리지 않는다."""
    assert fringe_sides(framed(paragraph(), BLACK, (0, 0, 3, 3))) == (0, 0, 0, 0)


def test_blurred_two_pixel_border_counts_as_two():
    """배율로 번진 2화소 테두리는 줄마다 색이 다르다."""
    image = framed(framed(paragraph(), (128, 128, 128), (0, 0, 0, 1)), BLACK, (0, 0, 0, 1))
    assert fringe_sides(image) == (0, 0, 0, 2)


def test_text_touching_the_edge_is_not_a_fringe():
    """끝 줄의 일부만 다른 줄(끝에 닿은 글자)은 띠가 아니다."""
    image = paragraph(lines=(10, 48))   # 아래 줄 글자가 영역 아래 끝까지 닿는다
    assert fringe_sides(image)[3] == 0


def test_gradient_edge_is_not_a_fringe():
    """그라데이션은 끝 줄이 안쪽 바탕과 달라도 바로 안쪽 줄과 닮았다."""
    image = paragraph()
    for k in range(10):
        image[-10 + k] = np.minimum(image[-10 + k], 255 - 6 * (k + 1))
    assert fringe_sides(image)[3] == 0


def test_tiny_selection_is_left_alone():
    assert fringe_sides(np.zeros((8, 100, 3), np.uint8)) == (0, 0, 0, 0)
    flat = framed(np.full((6, 100, 3), 255, np.uint8), BLACK, (0, 2, 0, 2))   # 띠를 빼면 6줄만 남는다
    assert fringe_sides(flat)[1::2] == (0, 0)


# ---------- 여백 색이 뒤집힐 때만 자른다 ----------

def test_right_and_bottom_fringe_that_flips_the_margin_color_is_trimmed():
    image = framed(paragraph(), BLACK, (0, 0, 1, 1))
    assert tuple(engine._edge_color(image)) != tuple(engine._edge_color(paragraph()))   # 둘레의 과반이 띠다
    assert fringe_trim(image) == (0, 0, 1, 1)


def test_one_side_fringe_that_keeps_the_margin_color_is_left_alone():
    """한쪽 변의 선은 여백 색을 바꾸지 않는다. 기존 자료에서 그런 선(자른 끝에 걸린 괘선)을 자르면 나빠졌다."""
    image = framed(paragraph(), BLACK, (0, 0, 1, 0))
    assert fringe_sides(image) == (0, 0, 1, 0)
    assert fringe_trim(image) == (0, 0, 0, 0)


# ---------- 같은 색 괘선은 그 표의 것이다 ----------

def table(rule=BLACK, header=None):
    """끝에서 끝까지 지나는 표 선(세로 2·가로 3)과 칸 글자. header면 맨 위 20행을 그 색으로 채운다(채운 머리글)."""
    image = np.full((118, 198, 3), 255, np.uint8)
    if header is not None:
        image[:20] = header
    for top in (30, 60, 90):
        image[top + 8:top + 18, 10:50:3] = INK
        image[top + 8:top + 18, 70:110:3] = INK
    image[:, [59, 119]] = rule
    image[[29, 59, 89]] = rule
    return image


def test_outer_border_with_the_color_of_the_inner_rules_is_kept():
    """표를 바깥 테두리에 딱 맞춰 고르면 테두리가 네 변의 띠처럼 보인다. 안쪽 괘선과 같은 색이면 그 표의 테두리다."""
    assert fringe_trim(framed(table(), BLACK)) == (0, 0, 0, 0)


def test_rule_color_comes_from_thin_lines_not_from_a_filled_header():
    """채운 머리글도 끝에서 끝까지 지나 표 선 색에 섞이면 그 바탕색이 되어, 같은 색 테두리를 남의 띠로 보고 잘랐다(반례 +16자)."""
    assert fringe_trim(framed(table(header=NAVY), BLACK)) == (0, 0, 0, 0)


def test_without_thin_lines_the_whole_crossing_band_gives_the_rule_color():
    image = np.full((118, 198, 3), 255, np.uint8)
    image[:20] = NAVY
    image[40:50, 10:180:3] = INK
    image[70:80, 10:120:3] = INK
    assert fringe_trim(framed(image, NAVY)) == (0, 0, 0, 0)


def test_fringe_of_another_color_around_a_table_is_trimmed():
    """이웃 창의 파란 테두리는 표의 검은 괘선과 색이 달라 잘라 낸다."""
    assert fringe_trim(framed(table(header=NAVY), BLUE)) == (1, 1, 1, 1)


def test_thin_lines_keep_only_narrow_runs():
    mask = np.array([1, 1, 0, 1, 1, 1, 1, 0, 0, 1, 0, 1, 1, 1], bool)
    assert _thin_lines(mask).astype(int).tolist() == [1, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1, 1, 1]
    assert not _thin_lines(np.zeros(5, bool)).any()


# ---------- 글자 획일 수 있는 변은 자르지 않는다 ----------

@pytest.mark.parametrize("inner_bars", [False, True])
def test_last_column_stroke_of_a_tight_line_is_kept(inner_bars):
    """바짝 고른 한 줄의 맨 끝 열은 'Total'의 l이나 메뉴 끝의 '|'일 수 있다. 아래에 낀 띠만 잘라 낸다."""
    image = np.full((20, 100, 3), 255, np.uint8)
    image[3:17, 8:90:3] = INK            # 글자(영역 높이의 70%)
    if inner_bars:
        image[:, [30, 60]] = BLACK       # 줄 안의 진짜 '|'(영역 끝에서 끝까지 닿는다)
    image[:, -1] = BLACK                 # 맨 끝 열의 세로획
    image = framed(image, BLUE, (0, 0, 0, 1))
    assert fringe_sides(image) == (0, 0, 1, 1)
    assert fringe_trim(image) == (0, 0, 0, 1)


def test_line_far_longer_than_the_text_is_a_fringe():
    """글자 줄이 여럿이면(빈 줄로 나뉨) 영역 높이를 다 달리는 끝 열은 글자 획이 아니다."""
    image = paragraph()
    image[:, -1] = BLACK
    assert fringe_trim(framed(image, BLUE, (0, 0, 0, 1))) == (0, 0, 1, 1)


def test_past_glyphs():
    assert not _past_glyphs(np.zeros(12, bool))                       # 안쪽에 글자가 없으면 그 줄이 내용 전부일 수 있다
    assert not _past_glyphs(np.r_[np.zeros(1), np.ones(10), np.zeros(1)].astype(bool))   # 한 덩어리 글자 줄과 비슷한 길이
    assert _past_glyphs(np.r_[np.zeros(15), np.ones(10), np.zeros(15)].astype(bool))     # 1.6배+2보다 길다
    assert _past_glyphs(np.r_[np.ones(4), np.zeros(2), np.ones(4)].astype(bool))         # 빈 줄로 나뉜 여러 줄


# ---------- 자른 뒤 좌표와 띠 없는 그림의 경로 ----------

def test_moved_grid_shifts_cells_and_frame():
    grid = Grid(1, 2, (GridCell(0, 0, 1, 1, 10, 10, 20, 20), GridCell(0, 1, 1, 1, 20, 10, 30, 20)), 10, 10, 30, 20)
    moved = _moved_grid(grid, 2, 1)
    assert (moved.left, moved.top, moved.right, moved.bottom) == (12, 11, 32, 21)
    assert [(c.left, c.top, c.right, c.bottom) for c in moved.cells] == [(12, 11, 22, 21), (22, 11, 32, 21)]


class InkDetector:
    """정규화한 입력에서 어두운 화소가 든 줄 묶음을 글자 확률로 내는 위치 모델 대역(같은 입력이면 같은 출력)."""

    def run(self, _, feed):
        tensor = feed["x"]
        dark = tensor[0].mean(axis=0) < 0.0
        probability = np.zeros((1, 1) + tensor.shape[2:], np.float32)
        rows = np.flatnonzero(dark.any(axis=1))
        for band in (np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1) if rows.size else []):
            columns = np.flatnonzero(dark[band].any(axis=0))
            for part in np.split(columns, np.flatnonzero(np.diff(columns) > 8) + 1):
                probability[0, 0, band[0]:band[-1] + 1, part[0]:part[-1] + 1] = .9
        return [probability]


class InkReader:
    """입력 열의 밝기로 글자를 정하는 인식 모델 대역(같은 입력이면 같은 출력)."""

    def __init__(self, classes):
        self.classes = classes

    def run(self, _, feed):
        x = feed["x"]
        count, _, _, width = x.shape
        steps = -(-width // 8)
        columns = np.pad(x.mean(axis=(1, 2)), ((0, 0), (0, steps * 8 - width)), constant_values=1.0).reshape(count, steps, 8).mean(axis=2)
        index = np.where(columns < 0.7, 1 + (np.arange(steps) * 7 + (columns * 50).astype(int)) % 300, 0)
        probs = np.full((count, steps, self.classes), 1e-4, np.float32)
        probs[np.arange(count)[:, None], np.arange(steps)[None, :], index] = 0.6 + 0.3 * (columns < 0.3)
        probs[:, :, -1] = 0.05 + 0.4 * (columns > 0.95)
        return [probs]


@pytest.fixture
def reader():
    instance = object.__new__(engine.OcrEngine)
    instance._charset = engine.load_charset(engine.model_dir() / "dict.txt")
    instance._det, instance._rec = InkDetector(), InkReader(len(instance._charset) + 1)
    return instance


def table_page(seed):
    """표 선으로 격자가 잡히는 표와 그 아래 글자 줄(글머리 네모 포함). 표 선은 옅어 위치 모델 대역이 글자로 보지 않는다."""
    rng = np.random.default_rng(seed)
    image = np.full((420, 640, 3), 250, np.uint8)
    xs, ys = [20, 180, 360, 620], [30, 80, 130, 180, 230]
    for y in ys:
        image[y, xs[0]:xs[-1] + 1] = 160
    for x in xs:
        image[ys[0]:ys[-1] + 1, x] = 160
    for r in range(len(ys) - 1):
        for c in range(len(xs) - 1):
            x0 = xs[c] + 10
            image[ys[r] + 16:ys[r] + 30, x0:x0 + int(rng.integers(40, 140)):3] = int(rng.integers(0, 60))
    for line in range(3):
        top = 290 + line * 36
        image[top + 3:top + 11, 30:38] = 20
        image[top:top + 14, 48:int(rng.integers(200, 600)):3] = 15
    return image


def flat(boxes):
    return [(b.x, b.y, b.w, b.h, b.text, b.score, b.unsure_prefix, b.unsure_chars) for b in boxes]


@pytest.mark.parametrize("seed", range(3))
def test_trimmed_selection_reads_like_the_inner_region_in_source_coordinates(reader, seed):
    """네 변의 띠를 잘라 읽은 결과는 띠 안쪽 그림을 읽은 결과를 자른 만큼 옮긴 것과 같다(상자·글자·점수·확인 표시·격자)."""
    inner = table_page(seed)
    fringed = framed(inner, BLUE, (2, 1, 1, 2))
    before = fringed.copy()
    assert fringe_trim(fringed) == (2, 1, 1, 2)
    want, got = reader.recognize(inner), reader.recognize(fringed)
    assert want.grids and want
    assert flat(got) == [(x + 2, y + 1, w, h, *rest) for x, y, w, h, *rest in flat(want)]
    assert got.grids == tuple(_moved_grid(grid, 2, 1) for grid in want.grids)
    assert np.array_equal(fringed, before)   # 고른 그림은 바꾸지 않는다


@pytest.mark.parametrize("seed", range(3))
def test_selection_without_fringe_takes_the_same_path(reader, monkeypatch, seed):
    """띠가 없으면 그림을 복사·변경하지 않고 그대로 여백을 두르며, 판독은 띠 처리를 아예 빼고 읽은 것과 비트 단위로 같다."""
    image = table_page(seed)
    assert fringe_trim(image) == (0, 0, 0, 0)
    seen = []
    original = engine.add_margin
    monkeypatch.setattr(engine, "add_margin", lambda plain, margin: (seen.append(plain), original(plain, margin))[1])
    got = reader.recognize(image)
    assert seen and seen[0] is image
    monkeypatch.setattr(engine, "fringe_trim", lambda _: (0, 0, 0, 0))
    want = reader.recognize(image)
    assert flat(got) == flat(want) and got.grids == want.grids


def test_threads_do_not_change_a_trimmed_reading(reader):
    """띠를 잘라 읽을 때도 스레드로 나눠 계산한 결과가 차례로 읽은 결과와 같다."""
    image = framed(table_page(1), BLACK, (0, 0, 1, 1))
    assert fringe_trim(image) == (0, 0, 1, 1)
    parallel = object.__new__(engine.OcrEngine)
    parallel._charset, parallel._det, parallel._rec = reader._charset, InkDetector(), InkReader(len(reader._charset) + 1)
    parallel._pool, parallel._runner = ThreadPoolExecutor(4), ThreadPoolExecutor(1, thread_name_prefix="screen-text-model")
    try:
        want, got = reader.recognize(image), parallel.recognize(image)
        assert flat(got) == flat(want) and got.grids == want.grids
    finally:
        parallel._pool.shutdown()
        parallel._runner.shutdown()
