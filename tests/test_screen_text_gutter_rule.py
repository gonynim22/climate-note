"""단 사이 세로선을 2단의 증거로(2026-11-28): 격자 밖 긴 세로선 찾기, engine → RecognizedBoxes.rules 통로, 조립 규칙과 반례.

시험지 수학 쪽은 상자가 수식·선지 조각뿐이라 빈 띠 판정(_gutter)이 2단으로 보지 않아 두 단의 줄이 한 줄로 섞여 읽혔다. 두 단 사이에 그은
세로선이 있으면 그 선을 증거로 쓴다. 세로선이 없거나 넘겨받지 못한 호출은 예전과 같다. 모델 세션 없이 돈다.
"""
from dataclasses import replace

import numpy as np
import pytest

from screen_text import engine
from screen_text.layout import RecognizedBoxes, Table, TextBox, build_blocks, to_plain
from screen_text.table_lines import find_grids, free_rules, grid_lines

PAPER, RULE, INK = (250, 250, 250), (160, 160, 160), (15, 15, 15)


def lines_of(blocks):
    return to_plain(blocks).split("\n")


# ---------- 조립 규칙(layout._rule_gutter) ----------

WIDTHS = [120, 60, 90, 200, 50, 70, 100, 80]   # 수식·선지 조각. 단 폭(약 290)의 55%를 넘는 줄이 단마다 둘뿐이다
GUTTER = (305, 30, 290)                        # 두 단 사이 세로선 (x, 위, 아래)


def math_page(left_x=10, right_x=320, shift=15, rows=8):
    """두 단 사이에 세로선을 그은 시험지 수학 쪽: 단마다 조각 rows줄, 오른쪽 단은 shift 화소 아래다(그림·수식으로 줄 높이가 어긋난다)."""
    left = [TextBox(left_x, 40 + 30 * k, width, 16, f"왼쪽 {k}", .99) for k, width in enumerate(WIDTHS[:rows])]
    right = [TextBox(right_x, 40 + shift + 30 * k, width, 16, f"오른쪽 {k}", .99) for k, width in enumerate(WIDTHS[:rows])]
    return left, right


def test_math_page_without_a_rule_is_not_two_columns():
    """세로선을 넘겨받지 못하면 예전처럼 두 단의 줄이 높이 차례로 섞인다(빈 띠 판정은 단을 채우지 못했다고 본다)."""
    left, right = math_page()
    assert lines_of(build_blocks(left + right)) == [b.text for pair in zip(left, right) for b in pair]


def test_rule_between_fragment_columns_reads_left_column_first():
    left, right = math_page()
    want = [b.text for b in left + right]
    assert lines_of(build_blocks(RecognizedBoxes(left + right, (), [GUTTER]))) == want
    assert lines_of(build_blocks(left + right, rules=[GUTTER])) == want


def test_rule_between_columns_of_few_lines_reads_left_column_first():
    """수식 조각뿐인 수학 쪽은 한 단이 2~5줄이다. 단마다 RULE_ROWS줄부터 줄 짝을 재므로(빈 띠 판정의 COLUMN_ROWS 6줄 미만) 2단으로 읽는다."""
    left, right = math_page(rows=5)
    assert lines_of(build_blocks(left + right)) == [b.text for pair in zip(left, right) for b in pair]
    assert lines_of(build_blocks(RecognizedBoxes(left + right, (), [GUTTER]))) == [b.text for b in left + right]


def test_no_rules_and_empty_rules_are_the_old_reading():
    """세로선이 없거나 넘겨받지 못한 호출(옛 호출자의 목록·격자만 든 RecognizedBoxes)은 같은 블록을 낸다."""
    left, right = math_page()
    old = build_blocks(left + right)
    assert RecognizedBoxes(left + right).rules == ()
    assert build_blocks(RecognizedBoxes(left + right)) == old
    assert build_blocks(RecognizedBoxes(left + right, (), ())) == old
    assert build_blocks(RecognizedBoxes(left + right, (), [GUTTER]), rules=()) == old


def test_title_above_the_rule_is_read_first():
    """세로선 위쪽의 전폭 제목은 선 범위 밖이라 그 자리에서 읽는다."""
    left, right = math_page()
    title = TextBox(10, 5, 510, 16, "두 단 위의 제목", .99)
    assert lines_of(build_blocks(RecognizedBoxes([title] + left + right, (), [GUTTER]))) == [title.text] + [b.text for b in left + right]


def test_title_crossing_the_rule_keeps_the_old_reading():
    """선의 세로 범위 안에서 선을 가로지른 상자가 있으면 그 선은 단 사이 선이 아니다(그림 속 선, 표 제목이 걸친 선)."""
    left, right = math_page()
    title = TextBox(10, 160, 510, 16, "선을 가로지른 제목", .99)
    boxes = [title] + left + right
    assert build_blocks(RecognizedBoxes(boxes, (), [GUTTER])) == build_blocks(boxes)


def test_double_rule_counts_as_one_line():
    """RULE_SAME 안의 이중선은 한 선이다."""
    left, right = math_page()
    rules = [(303, 30, 290), (307, 30, 290)]
    assert lines_of(build_blocks(RecognizedBoxes(left + right, (), rules))) == [b.text for b in left + right]


def test_border_line_with_text_on_one_side_does_not_count():
    """한쪽에만 글이 있는 선(영역 왼쪽 테두리)은 세지 않는다. 단 사이 선 하나로 2단이다."""
    left, right = math_page()
    rules = [(5, 30, 290), GUTTER]
    assert lines_of(build_blocks(RecognizedBoxes(left + right, (), rules))) == [b.text for b in left + right]


def test_short_rule_keeps_the_old_reading():
    """글 세로 범위(40~281)의 절반(RULE_SHARE)에 못 미치는 세로선은 단을 가르지 않는다. 그 선 범위 안에는 단마다 조각이 4줄씩 있다."""
    left, right = math_page()
    assert build_blocks(RecognizedBoxes(left + right, (), [(305, 30, 155)])) == build_blocks(left + right)


def test_rule_far_from_the_middle_keeps_the_old_reading():
    """영역 가운데쯤(COLUMN_MIDDLE)이 아닌 세로선은 단 사이 선이 아니다. 선 범위 안의 두 단은 폭이 같아도, 선 아래의 넓은 줄까지 친 영역에서
    선이 왼쪽 끝 가까이 있다(넓은 쪽의 왼편 한 구석에 그은 선)."""
    left, right = math_page()
    footer = TextBox(10, 300, 1090, 16, "선 아래 넓은 줄", .99)
    boxes = left + right + [footer]
    assert build_blocks(RecognizedBoxes(boxes, (), [GUTTER])) == build_blocks(boxes)


@pytest.mark.parametrize("xs", [(150, 305, 460), (305, 460)])
def test_several_free_rules_are_table_columns(xs):
    """양쪽에 글이 있는 긴 세로선이 여럿이면 표의 열 선이다(가로선이 없어 격자가 안 된 표). 가운데 선 하나였다면 2단이다."""
    columns = [(10, 0), (160, 0), (320, 15), (470, 15)]   # (x, 아래로 민 화소)
    boxes = [TextBox(x, 40 + shift + 30 * k, 100 if k % 2 else 40, 16, f"{x}열 {k}", .99) for x, shift in columns for k in range(8)]
    middle = [(305, 30, 290)]
    assert build_blocks(RecognizedBoxes(boxes, (), middle)) != build_blocks(boxes)   # 보호를 시험하는 꼴이 맞다
    assert build_blocks(RecognizedBoxes(boxes, (), [(x, 30, 290) for x in xs])) == build_blocks(boxes)


@pytest.mark.parametrize("rows", [5, 12])
def test_item_value_list_with_one_middle_rule_keeps_its_rows(rows):
    """가운데 세로선 하나만 있는 '항목 | 값' 목록은 두 단의 줄이 같은 높이에 짝이 있어(COLUMN_ROW_PAIRED) 행을 유지한다. 단마다 6줄이
    안 되어도(RULE_ROWS부터) 짝을 잰다. 값이 짧아 두 단 폭이 비슷해도(RULE_BALANCE를 넘어도) 짝으로 막는다."""
    items = [TextBox(10, 40 + 30 * k, 60 + 10 * (k % 4), 16, f"항목 {k}", .99) for k in range(rows)]
    values = [TextBox(200, 40 + 30 * k, 80 + 15 * (k % 3), 16, f"값 {k}", .99) for k in range(rows)]
    boxes = items + values
    old = build_blocks(boxes)
    assert build_blocks(RecognizedBoxes(boxes, (), [(185, 30, 40 + 30 * rows)])) == old
    assert all(f"항목 {k}" in line and f"값 {k}" in line for k, line in enumerate(lines_of(old)))


def test_two_panes_with_rows_at_the_same_height_keep_their_rows():
    """세로선으로 나뉜 두 창(왼쪽 나무 | 오른쪽 목록)에서 두 창의 줄이 같은 높이로 늘어서면 2단으로 가르지 않는다."""
    tree = [TextBox(10 + 16 * (k % 3), 40 + 22 * k, 70 + 8 * (k % 5), 16, f"폴더 {k}", .99) for k in range(14)]
    files = [TextBox(320, 40 + 22 * k, 150 + 20 * (k % 4), 16, f"파일 {k}", .99) for k in range(14)]
    boxes = tree + files
    assert build_blocks(RecognizedBoxes(boxes, (), [(305, 30, 360)])) == build_blocks(boxes)


def test_page_already_two_columns_is_not_touched_by_rules():
    """빈 띠로 이미 2단인 쪽은 세로선을 보지 않는다(엉뚱한 자리의 선이 있어도 같다)."""
    left = [TextBox(10, 40 + 24 * k, 280, 16, f"왼쪽 단 {k}번 줄", .99) for k in range(6)]
    right = [TextBox(320, 40 + 24 * k, 280, 16, f"오른쪽 단 {k}번 줄", .99) for k in range(6)]
    boxes = left + right
    assert build_blocks(RecognizedBoxes(boxes, (), [(150, 30, 200)])) == build_blocks(boxes)
    assert lines_of(build_blocks(boxes)) == [b.text for b in left + right]


def label_value_page(counts, label_x=40, value_x=216, pitch=28, gap=20, label_height=24, value_height=20):
    """세로선 왼쪽에 짧은 라벨, 오른쪽에 counts줄씩 감긴 값. 라벨은 값 묶음의 가운데 높이에 놓인다(Edge로 그린 반례 자료의 '항목 | 값'
    목록·서식 꼴, 실제 상자 크기를 본떴다). 돌려주는 것은 (상자, 세로선)."""
    boxes, y = [], 30
    for k, count in enumerate(counts):
        for j in range(count):
            boxes.append(TextBox(value_x, y + pitch * j, 330 - 70 * (j % 2) + 10 * (k % 3), value_height, f"값 {k}-{j}", .99))
        middle = y + (pitch * (count - 1) + value_height) / 2
        boxes.append(TextBox(label_x, round(middle - label_height / 2), 44 + 10 * (k % 5), label_height, f"항목 {k}", .99))
        y += pitch * count + gap
    return boxes, (value_x - 15, 25, y)


@pytest.mark.parametrize("counts", [
    [1, 2, 2, 1, 2, 2, 1, 2, 2],   # 값이 한두 줄로 감긴 '항목 | 값' 목록(라벨을 가운데 높이에 둠)
    [2, 2, 3, 2, 2, 2, 2],         # 값이 모두 두세 줄
    [3, 4, 3, 4, 3],               # 서식: 라벨 하나 | 값 여러 줄
])
def test_label_column_with_wrapped_values_keeps_the_old_reading(counts):
    """짧은 라벨이 감긴 값 묶음의 가운데 높이에 놓이면 줄 짝(같은 높이의 줄)이 낮아 짝 목록 보호로는 막히지 않는다. 라벨 열이 값 열보다 훨씬
    좁으므로(RULE_BALANCE) 2단이 아니다. 2단으로 읽으면 라벨을 다 읽은 뒤 값을 읽어 짝이 떨어졌다(반례 자료 13장)."""
    boxes, rule = label_value_page(counts)
    assert build_blocks(RecognizedBoxes(boxes, (), [rule])) == build_blocks(boxes)


def test_columns_of_somewhat_different_width_are_still_two_columns():
    """오른쪽 단 글이 왼쪽 단의 0.7배 폭이어도(짧은 선지·수식 조각) 두 단 폭이 비슷하면 2단이다."""
    left, right = math_page()
    right = [replace(b, w=round(b.w * 0.7)) for b in right]
    assert lines_of(build_blocks(RecognizedBoxes(left + right, (), [GUTTER]))) == [b.text for b in left + right]


# ---------- 격자 밖 긴 세로선 찾기(table_lines.free_rules) ----------

def ruled_page():
    """왼쪽 단 위에 작은 표(2×2 칸), 두 단 사이 세로선(x=300), 짧은 세로선, 큰 글자 상자 안의 세로획을 그린 쪽과 글자 상자."""
    image = np.empty((400, 640, 3), np.uint8)
    image[:] = PAPER
    xs, ys = [20, 120, 220], [40, 80, 120]
    for y in ys:
        image[y, xs[0]:xs[-1] + 1] = RULE
    for x in xs:
        image[ys[0]:ys[-1] + 1, x] = RULE
    image[10:391, 300] = RULE          # 두 단 사이 세로선
    image[300:331, 560] = RULE         # 짧은 세로선(글자 상자 높이의 2.5배 = 40화소에 못 미친다)
    image[205:285, 470] = INK          # 큰 글자 상자 안의 세로획
    for top in range(10, 390, 8):      # 밝기가 고르지 않은 긴 세로선(그림·그래프의 선)
        image[top:top + 4, 620], image[top + 4:top + 8, 620] = (110, 110, 110), (200, 200, 200)
    cells = [(x0 + 8, y0 + 12, x1 - 8, y1 - 12) for x0, x1 in zip(xs, xs[1:]) for y0, y1 in zip(ys, ys[1:])]
    text = [(20, 150 + 24 * k, 260, 166 + 24 * k) for k in range(8)] + [(330, 40 + 24 * k, 600, 56 + 24 * k) for k in range(6)]
    return image, cells + text + [(440, 200, 500, 290)]


def test_free_rules_keep_only_the_long_even_rule_outside_tables():
    image, boxes = ruled_page()
    grids = find_grids(image, boxes)
    assert [(g.rows, g.columns) for g in grids] == [(2, 2)]
    assert free_rules(image, boxes, grids) == [(300.0, 10, 391)]   # 위·아래는 반열림(그린 행 10~390)
    assert free_rules(image, boxes, grids, 0, None) == free_rules(image, boxes, grids, 0, grid_lines(image))


@pytest.mark.parametrize("line,kept", [
    ((170, 60, 201), False),   # 격자 폭 안에서 제 길이의 43%가 격자 높이와 겹친다: 표의 선이다(RULE_GRID_SHARE 0.3)
    ((170, 90, 260), True),    # 표에 18%만 걸친 선은 표 밖의 선이다
    ((226, 40, 121), False),   # 격자 오른쪽 선 옆 6화소의 겹선: 격자 폭 ±CLUSTER_GAP 안이라 표의 선이다
])
def test_free_rules_leave_lines_of_the_table_to_the_table(line, kept):
    image, boxes = ruled_page()
    x, top, bottom = line
    image[top:bottom, x] = RULE
    grids = find_grids(image, boxes)
    assert [(g.rows, g.columns, g.left, g.right) for g in grids] == [(2, 2, 20, 220)]
    assert free_rules(image, boxes, grids) == ([(float(x), top, bottom)] if kept else []) + [(300.0, 10, 391)]


def test_free_rules_are_clipped_to_the_selected_area_and_need_boxes():
    image, boxes = ruled_page()
    grids = find_grids(image, boxes, 8)
    assert free_rules(image, boxes, grids, 8) == [(300.0, 10, 391)]
    assert free_rules(image, boxes, grids, 20) == [(300.0, 20, 380)]   # 여백 안쪽 끝까지
    assert free_rules(image, [], grids) == []
    assert free_rules(image[:6], boxes, grids) == []                   # 선을 찾을 수 없는 크기


# ---------- engine → RecognizedBoxes.rules 통로 ----------

class InkDetector:
    """정규화한 입력에서 어두운 화소가 든 줄 묶음을 글자 확률로 내는 위치 모델 대역(test_screen_text_edge_fringe와 같다)."""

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
    """입력 열의 밝기로 글자를 정하는 인식 모델 대역(test_screen_text_edge_fringe와 같다)."""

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


def exam_page(height=14, rule=True, reach=False):
    """두 단 사이 세로선(x=300)을 그은 조각 글 쪽. 단마다 조각 8줄이고 오른쪽 단은 줄 사이 빈 행만큼 아래다(위치 모델 대역이 두 단의
    줄을 한 줄로 묶지 않게). height가 22화소 미만이면 엔진이 2배로 다시 찾는다. reach면 세로선이 영역 위아래 끝까지 닿는다."""
    pitch = 3 * height
    image = np.empty((80 + 8 * pitch + 2 * height, 600, 3), np.uint8)
    image[:] = PAPER
    widths = [120, 60, 90, 200, 50, 70, 100, 80]
    for k, width in enumerate(widths):
        top = 40 + pitch * k
        image[top:top + height, 20:20 + width:3] = INK
        image[top + height + height // 2:top + 2 * height + height // 2, 320:320 + width:3] = INK
    if rule:
        image[0 if reach else 10:image.shape[0] if reach else image.shape[0] - 10, 300] = RULE
    return image


def framed(image, color, sides):
    left, top, right, bottom = sides
    height, width = image.shape[:2]
    out = np.empty((height + top + bottom, width + left + right, 3), np.uint8)
    out[:] = color
    out[top:top + height, left:left + width] = image
    return out


@pytest.mark.parametrize("height", [14, 26])   # 2배로 읽는 작은 글씨와 그대로 읽는 글씨
def test_recognize_hands_over_the_rule_in_source_coordinates(reader, height):
    image = exam_page(height)
    got = reader.recognize(image)
    assert got.rules == ((300.0, 10.0, image.shape[0] - 10.0),)   # 그린 행 10 ~ 끝에서 11번째, 아래는 반열림
    assert reader.recognize(exam_page(height, rule=False)).rules == ()


def test_rule_reaching_the_area_edges_stays_inside_the_area(reader):
    """영역 끝까지 닿은 세로선은 여백까지 이어 그려지지만 넘기는 범위는 고른 영역 안이다."""
    image = exam_page(reach=True)
    (x, top, bottom), = reader.recognize(image).rules
    assert x == 300.0 and 0 <= top <= 1 and image.shape[0] - 1 <= bottom <= image.shape[0]


def test_trimmed_fringe_moves_the_rule_back(reader):
    """영역 끝 띠를 잘라 읽어도 세로선은 상자·격자처럼 원래 그림 좌표로 되돌린다."""
    inner = exam_page()
    want = reader.recognize(inner)
    fringed = framed(inner, (0, 120, 215), (2, 1, 1, 2))
    assert engine.fringe_trim(fringed) == (2, 1, 1, 2)
    got = reader.recognize(fringed)
    assert got.rules == tuple((x + 2, top + 1, bottom + 1) for x, top, bottom in want.rules)


def test_handing_over_rules_does_not_change_boxes_or_grids(reader, monkeypatch):
    """세로선은 더해 넘길 뿐이다. 찾기를 끈 엔진과 상자·글자·점수·확인 표시·격자가 같다."""
    image = exam_page()
    got = reader.recognize(image)
    monkeypatch.setattr(engine, "free_rules", lambda *args: [])
    want = reader.recognize(image)
    flat = [(b.x, b.y, b.w, b.h, b.text, b.score, b.unsure_prefix, b.unsure_chars) for b in got]
    assert flat == [(b.x, b.y, b.w, b.h, b.text, b.score, b.unsure_prefix, b.unsure_chars) for b in want]
    assert got.grids == want.grids and got.rules and want.rules == ()


def test_recognized_exam_page_reads_left_column_first(reader):
    """엔진이 넘긴 세로선으로 조각 글 쪽을 왼쪽 단부터 읽는다. 세로선이 없는 같은 쪽은 예전처럼 줄이 섞인다."""
    got = reader.recognize(exam_page())
    middle = got.rules[0][0]
    order = [b.text for b in sorted(got, key=lambda b: (b.x > middle, b.y))]
    assert len(got) == 16 and lines_of(build_blocks(got)) == order
    plain = reader.recognize(exam_page(rule=False))
    assert lines_of(build_blocks(plain)) == [b.text for b in sorted(plain, key=lambda b: b.y)]
    assert not any(isinstance(block, Table) for block in build_blocks(got))
