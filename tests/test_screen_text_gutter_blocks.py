"""세로선 2단 조립(layout._rule_gutter·_text_blocks)의 검토 지적 반영(2026-11-28): 선 범위 밖 구간, 번갈아 놓인 줄, 조건마다의 경계, 2차 검토 꼴.

가짜 상자와 세로선 (x, 위, 아래)를 build_blocks에 직접 넘긴다. 모델·그림 없이 돈다.
"""
import numpy as np
import pytest

from screen_text import layout
from screen_text.layout import Grid, GridCell, RecognizedBoxes, Table, TextBox, build_blocks, to_plain

FRAGMENTS = [120, 60, 90, 200, 50, 70, 100, 80, 110, 65]   # 수식·선지 조각 폭. 빈 띠 판정(_gutter)이 단을 채웠다고 보지 않는다
RULE_X = 305


def box(x, y, text, w=60, h=16):
    return TextBox(x, y, w, h, text, .99)


def lines_of(blocks):
    return to_plain(blocks).split("\n")


def columns(rows, top=40, pitch=30, shift=15, right_x=320):
    """세로선 양쪽의 조각 단: 단마다 rows줄, 오른쪽 단은 shift 화소 아래다(줄 높이가 어긋난다)."""
    left = [box(10, top + pitch * k, f"왼쪽 {k}", w=FRAGMENTS[k % len(FRAGMENTS)]) for k in range(rows)]
    right = [box(right_x, top + shift + pitch * k, f"오른쪽 {k}", w=FRAGMENTS[k % len(FRAGMENTS)]) for k in range(rows)]
    return left, right


def texts(items):
    return [item.text for item in items]


# ---------- 1. 세로선 2단은 선 범위 안만 ----------

def test_one_column_below_the_rule_is_read_after_both_columns():
    """위 8줄은 세로선 있는 2단, 아래 7줄은 왼쪽에 붙은 한 단이면 2단을 다 읽은 뒤 아래 단을 읽는다. 선 범위로 2단을 정하고 모든 상자를 단으로 나누면
    아래 단이 오른쪽 단 앞에 끼어들었다(2026-11-28 검토)."""
    left, right = columns(8)
    below = [box(10, 300 + 30 * k, f"아래 {k}", w=280) for k in range(7)]
    blocks = build_blocks(RecognizedBoxes(left + right + below, rules=[(RULE_X, 30, 290)]))
    assert lines_of(blocks) == texts(left) + texts(right) + texts(below)


def test_paired_rows_below_the_rule_keep_their_pairs():
    """선 아래가 짝지어진 두 열('항목 | 값')이면 그 구간은 따로 판정해 행마다 짝을 지킨다. 모든 상자를 단으로 나누면 짝이 떨어졌다."""
    left, right = columns(8)
    pairs = [(box(10, 300 + 30 * k, f"항목 {k}", w=80), box(320, 300 + 30 * k, f"값 {k}", w=80)) for k in range(6)]
    blocks = build_blocks(RecognizedBoxes(left + right + [b for pair in pairs for b in pair], rules=[(RULE_X, 30, 290)]))
    assert lines_of(blocks)[:16] == texts(left) + texts(right)
    assert lines_of(blocks)[16:] == [f"항목 {k} 값 {k}" for k in range(6)]


def test_title_and_page_number_outside_the_rule_are_read_before_and_after():
    """선 위의 제목과 선 아래 가운데의 쪽 번호는 2단 앞뒤에 읽는다(쪽 번호가 왼쪽 단 끝에 끼지 않는다)."""
    left, right = columns(8)
    title, number = box(150, 5, "제목", w=40), box(296, 300, "3", w=8)
    blocks = build_blocks(RecognizedBoxes([title] + left + right + [number], rules=[(RULE_X, 30, 290)]))
    assert lines_of(blocks) == ["제목"] + texts(left) + texts(right) + ["3"]


def test_rule_covering_all_text_reads_as_before():
    """글이 모두 선 범위 안이면 예전과 같다(왼쪽 단, 오른쪽 단)."""
    left, right = columns(8)
    assert lines_of(build_blocks(RecognizedBoxes(left + right, rules=[(RULE_X, 30, 290)]))) == texts(left) + texts(right)


# ---------- 2. 번갈아 놓인 줄 ----------

def test_items_alternating_across_the_rule_keep_their_order():
    """가운데 세로선 양쪽에 항목이 번갈아 놓인 연표(2013 왼쪽, 2014 오른쪽, …)는 높이 차례로 읽는다(_alternating, _gutter와 같은 문턱). 왼쪽 것을
    먼저, 오른쪽 것을 나중에 읽었다(2026-11-28 검토)."""
    items = [box(10 if k % 2 == 0 else 320, 40 + 30 * k, f"{2013 + k}년 행사", w=FRAGMENTS[k // 2]) for k in range(16)]
    blocks = build_blocks(RecognizedBoxes(items, rules=[(RULE_X, 30, 530)]))
    assert lines_of(blocks) == texts(items)


def test_half_line_offset_columns_are_not_alternating():
    """반 줄 어긋난 2단(줄이 조금씩 겹친다)은 번갈음이 아니라 예전처럼 2단이다."""
    left, right = columns(8, shift=15)
    assert layout._alternating(layout._physical_lines(left), layout._physical_lines(right)) < layout.COLUMN_ALTERNATE
    assert lines_of(build_blocks(RecognizedBoxes(left + right, rules=[(RULE_X, 30, 290)]))) == texts(left) + texts(right)


# ---------- 4. 조건마다의 경계 ----------

def interleaved(left, right):
    """세로선을 2단으로 받지 않은 판독(세로선을 넘기지 않은 조립과 같다). 2단 판독과는 달라야 시험이 뜻이 있다."""
    plain = lines_of(build_blocks(left + right))
    assert plain != texts(sorted(left, key=lambda b: b.y)) + texts(sorted(right, key=lambda b: b.y))
    return plain


def test_three_lines_on_one_side_are_not_a_column():
    """선 범위 안 한쪽 단의 상자가 COLUMN_MIN_SIDE(4)보다 적으면 2단이 아니다."""
    assert layout.COLUMN_MIN_SIDE == 4
    left, right = columns(8)
    right = right[:3]
    assert lines_of(build_blocks(RecognizedBoxes(left + right, rules=[(RULE_X, 30, 290)]))) == interleaved(left, right)


def test_only_boxes_inside_the_rule_count_as_columns():
    """단의 조건은 선 범위 안 상자로만 잰다. 선 안 오른쪽 단은 셋뿐이고 선 아래 오른쪽에 넷이 더 있어도 2단이 아니다(모든 상자로 재면 넷을 넘었다)."""
    left, right = columns(8)
    right = right[:3]
    below = [box(320, 330 + 30 * k, f"아래 {k}", w=FRAGMENTS[k]) for k in range(4)]
    items = left + right + below
    assert lines_of(build_blocks(RecognizedBoxes(items, rules=[(RULE_X, 30, 290)]))) == interleaved(left, right + below)


def test_columns_that_do_not_share_a_height_band_are_not_two_columns():
    """두 단의 세로 범위가 짧은 쪽의 절반도 겹치지 않으면(_level_sides) 2단이 아니다: 왼쪽 9줄 아래쪽 끝에 오른쪽 4줄이 걸쳐 시작한다."""
    left = [box(10, 40 + 30 * k, f"왼쪽 {k}", w=FRAGMENTS[k]) for k in range(9)]
    right = [box(320, 255 + 30 * k, f"오른쪽 {k}", w=FRAGMENTS[k]) for k in range(4)]
    assert not layout._level_sides((left, right))
    assert lines_of(build_blocks(RecognizedBoxes(left + right, rules=[(RULE_X, 30, 380)]))) == interleaved(left, right)


def test_empty_parts_around_a_table_with_rules_do_not_fail():
    """세로선이 있는 쪽에서 전폭 표 위가 비어도(상자 0개 구간도 2단 판정을 거친다) 조립한다. 표 아래 세로선 2단은 표로 나눈 구간에서도 세로선을 보고 왼쪽 단부터
    읽는다(_around_tables의 다시 판정에 rules를 넘긴다, 관보 p001 꼴)."""
    cells = tuple(GridCell(0, c, 1, 1, x0, 0, x1, 24) for c, (x0, x1) in enumerate(((0, 270), (270, 540))))
    grid = Grid(1, 2, cells, 0, 0, 540, 24)
    left, right = columns(8, top=60)
    items = [box(10, 4, "구분", w=40), box(280, 4, "내용", w=40)] + left + right
    blocks = build_blocks(RecognizedBoxes(items, [grid], rules=[(RULE_X, 50, 310)]))
    assert isinstance(blocks[0], Table) and lines_of(blocks[1:]) == texts(left) + texts(right)
    assert build_blocks(RecognizedBoxes([], [grid], rules=[(RULE_X, 50, 310)])) == []
    assert layout._rule_gutter([], [(RULE_X, 50, 310)]) is None


def test_ruled_columns_below_a_table_are_found_when_the_page_is_not_two_columns():
    """쪽 전체로는 세로선이 글 세로 범위의 절반에 못 미쳐 2단이 아니어도, 전폭 표로 나눈 아래 구간에서 다시 판정해 세로선 2단으로 읽는다(_around_tables의
    다시 판정에 rules를 넘긴다)."""
    above = [box(10, 4 + 20 * k, f"위 문단 {k}", w=520) for k in range(12)]
    cells = tuple(GridCell(0, c, 1, 1, x0, 250, x1, 280) for c, (x0, x1) in enumerate(((0, 270), (270, 540))))
    grid = Grid(1, 2, cells, 0, 250, 540, 280)
    left, right = columns(8, top=300)
    items = above + [box(10, 256, "구분", w=40), box(280, 256, "내용", w=40)] + left + right
    rules = [(RULE_X, 290, 560)]
    assert layout._column_split([b for b in items if not layout._inside(b, grid)], rules) is None
    blocks = build_blocks(RecognizedBoxes(items, [grid], rules=rules))
    assert lines_of(blocks)[:12] == texts(above) and isinstance(blocks[12], Table) and lines_of(blocks[13:]) == texts(left) + texts(right)


def jittered_pairs(rows):
    """세로선 양쪽의 짝지어진 조각 목록: 오른쪽 줄은 ±6화소 흔들린다(글자 높이 16의 LINE_OVERLAP 0.5 안, ROW_ALIGN 0.25 밖)."""
    left = [box(10, 40 + 30 * k, f"항목 {k}", w=FRAGMENTS[k % len(FRAGMENTS)]) for k in range(rows)]
    right = [box(320, 40 + 30 * k + (6 if k % 2 else -6), f"값 {k}", w=FRAGMENTS[k % len(FRAGMENTS)]) for k in range(rows)]
    return left, right


def test_pairs_jittered_within_half_a_line_keep_their_rows():
    """짝은 group_lines가 한 줄로 묶는 폭(LINE_OVERLAP)으로 잰다. ±6화소 흔들린 '항목 | 값'은 짝지어진 행이라 2단이 아니다(쌓인 행의 ROW_ALIGN으로 재면 짝이
    없어 2단으로 갈랐다)."""
    left, right = jittered_pairs(10)
    lines = lines_of(build_blocks(RecognizedBoxes(left + right, rules=[(RULE_X, 30, 340)])))
    assert lines == interleaved(left, right) and lines != texts(left) + texts(right)


def test_nine_pairs_out_of_ten_are_still_paired_rows():
    """열 줄 중 아홉 줄이 짝이면(COLUMN_ROW_PAIRED 0.9 그 값) 짝지어진 행이다(미만일 때만 2단)."""
    assert layout.COLUMN_ROW_PAIRED == 0.9
    left = [box(10, 40 + 30 * k, f"항목 {k}", w=FRAGMENTS[k]) for k in range(10)]
    right = [box(320, 40 + 30 * k + (10 if k == 9 else 0), f"값 {k}", w=FRAGMENTS[k]) for k in range(10)]   # 마지막 줄만 10화소 아래(짝 없음)
    lines = layout._physical_lines(left), layout._physical_lines(right)
    assert layout._row_match(*lines, align=layout.LINE_OVERLAP, least=layout.RULE_ROWS) == 0.9
    assert lines_of(build_blocks(RecognizedBoxes(left + right, rules=[(RULE_X, 30, 340)]))) == interleaved(left, right)


def test_bundle_across_the_rule_is_not_split_into_two_columns():
    """세로선을 가로질러 한 상자로 읽힌 묶인 수('12 34')는 나눈 토막이 세로선 2단 판정을 바꾸면 나누지 않는다(_column_split으로 견준다. 빈 띠 판정만
    견주면 토막이 두 단으로 갈렸다)."""
    left, right = columns(8)
    items = left + right + [box(260, 290, "12 34", w=100), box(265, 330, "5", w=15), box(330, 360, "6", w=15)]
    assert len(layout._unbundle_numbers(items, layout.BUNDLE_REACH)) == len(items) + 1   # 다른 줄의 띠로는 나뉜다
    lines = lines_of(build_blocks(RecognizedBoxes(items, rules=[(RULE_X, 30, 380)])))
    assert "12 34" in lines and lines != texts(left) + texts(right) + ["12 34", "5", "6"]


def test_free_bundles_left_whole_for_the_columns_do_not_use_up_the_grid_budget():
    """격자 밖 묶음을 2단 판정 때문에 나누지 않으면 그 몫(BUNDLE_EXTRA)을 격자가 다 쓴다: 다섯 토막 묶음 256개(1,024개가 는다)가 든 격자도 나눠 하위 열
    다섯이 선다. build_blocks가 나누기 전후를 _column_split으로 견준다(빈 띠 판정만 견주면 격자 밖 토막을 셈해 격자 묶음을 하나도 나누지 않았다)."""
    left, right = columns(8)
    free = left + right + [box(260, 290, "12 34", w=100), box(265, 330, "5", w=15), box(330, 360, "6", w=15)]
    tokens, lines, bundles = 5, 4, 256
    inside = [box(100 + 40 * k, 1002, "가나다라마"[k], w=20) for k in range(tokens)]   # 하위 열 머리글
    for r in range(1, 1 + lines + bundles):
        y = 1000 + 20 * r + 2
        inside += [box(100 + 40 * k, y, str(k), w=20) for k in range(tokens)] if r <= lines else [box(100, y, " ".join(map(str, range(tokens))), w=40 * tokens - 20)]
    rows = 1 + lines + bundles
    cells = tuple(GridCell(r, c, 1, 1, x0, 1000 + 20 * r, x1, 1020 + 20 * r) for r in range(rows) for c, (x0, x1) in enumerate(((0, 90), (90, 310))))
    grid = Grid(rows, 2, cells, 0, 1000, 310, 1000 + 20 * rows)
    assert len(layout._unbundle_numbers(inside, grid=grid)) - len(inside) == layout.BUNDLE_EXTRA
    blocks = build_blocks(RecognizedBoxes(free + inside, [grid], rules=[(RULE_X, 30, 380)]))
    table = next(block for block in blocks if isinstance(block, Table) and len(block.rows) == rows)
    assert len(table.rows[0]) == 1 + tokens and table.rows[-1][1:] == table.rows[1][1:]


def test_page_already_two_columns_by_its_gutter_reads_by_the_gutter():
    """빈 띠로 이미 2단인 쪽은 세로선이 아래 일부만 달려도 빈 띠대로 쪽 전체를 2단으로 읽는다(세로선을 먼저 보면 선 위 구간을 따로 읽어 순서가 바뀌었다)."""
    left = [box(10, 40 + 30 * k, f"왼쪽 문장 {k}", w=260) for k in range(10)]
    right = [box(320, 55 + 30 * k, f"오른쪽 문장 {k}", w=260) for k in range(10)]
    assert layout._gutter(left + right) is not None
    blocks = build_blocks(RecognizedBoxes(left + right, rules=[(RULE_X, 150, 340)]))
    assert lines_of(blocks) == texts(left) + texts(right)


# ---------- 5. 세로선 좌표 ----------

def test_rule_length_is_end_minus_start():
    """세로선 아래 끝은 반열림이다(table_lines.free_rules, 40~160행은 [40, 161)). 길이는 아래 − 위라 글 범위 [40, 281)의 절반 120.5를 120화소 선
    [40, 160)은 넘지 않고 121화소 [40, 161)은 넘는다(1을 더하면 120화소 선도 넘었다, 2026-11-28 Codex 2차 검토)."""
    left, right = columns(8, top=40, shift=15)
    items = left + right
    assert min(b.y for b in items) == 40 and max(b.y + b.h for b in items) == 281
    assert layout._rule_gutter(items, [(RULE_X, 40, 160)]) is None
    assert layout._rule_gutter(items, [(RULE_X, 40, 161)]) == (RULE_X, 40, 161)


def test_boxes_touching_the_rule_range_follow_the_half_open_overlap():
    """선 범위 [위, 아래)와 겹치는 상자는 2단에, 겹치지 않는 상자만 선 위·아래 구간에 든다. 윗변이 선 아래 끝(290)인 상자는 선 아래(두 단 뒤), 아랫변이 선
    위 끝(30)인 상자는 선 위(두 단 앞)이고, 아래 끝에 걸친 왼쪽 상자(가운데 290)는 왼쪽 단 끝이다(가운데에 반 줄 여유, 2026-11-28 2차 검토)."""
    left, right = columns(8)
    before, straddle, after = box(320, 14, "위 끝 밖", w=60), box(10, 282, "아래 끝 걸침", w=60), box(320, 290, "아래 끝 밖", w=60)
    assert before.y + before.h == 30 and straddle.y + straddle.h / 2 == 290 and after.y == 290
    blocks = build_blocks(RecognizedBoxes(left + right + [before, straddle, after], rules=[(RULE_X, 30, 290)]))
    assert lines_of(blocks) == ["위 끝 밖"] + texts(left) + ["아래 끝 걸침"] + texts(right) + ["아래 끝 밖"]


def test_a_box_starting_at_the_rule_end_is_below_the_columns():
    """윗변이 선 아래 끝(290, 반열림이라 범위 밖)인 왼쪽 상자는 선 아래 구간이라 두 단 뒤에 읽는다(범위 안으로 보면 오른쪽 단보다 먼저 나온다)."""
    left, right = columns(8)
    after = box(10, 290, "아래 끝 밖", w=60)
    assert lines_of(build_blocks(RecognizedBoxes(left + right + [after], rules=[(RULE_X, 30, 290)]))) == texts(left) + texts(right) + ["아래 끝 밖"]


@pytest.mark.parametrize("rule", [(RULE_X, 30, 255), (RULE_X, 60, 262), (RULE_X, 30, 270)], ids=["end-3px-short", "both-ends-short", "last-right-uncovered"])
def test_a_rule_a_little_shorter_than_the_columns_keeps_their_lines(rule):
    """세로선이 단의 글보다 몇 화소 짧아 끝 줄의 가운데가 선 밖이어도 그 줄은 단에서 빠지지 않는다(가운데로만 재면 '왼0~6, 오0~6, 왼7, 오7'이었다,
    2026-11-28 2차 검토). 선 범위와 전혀 겹치지 않는 줄(오른쪽 끝 줄 265~281과 선 30~255)은 선 아래 구간이라도 두 단 뒤에 읽혀 차례가 같다."""
    left, right = columns(8)
    assert lines_of(build_blocks(RecognizedBoxes(left + right, rules=[rule]))) == texts(left) + texts(right)


def test_a_box_across_the_rule_at_its_end_does_not_cancel_the_columns():
    """선을 가로지른 상자라도 가운데가 선 아래 끝(반열림 밖)이면 선 범위 안 상자가 아니라 2단을 막지 않고 두 단 뒤에 읽는다."""
    left, right = columns(8)
    across = box(200, 282, "가로지른 줄", w=200)
    assert layout._rule_gutter(left + right + [across], [(RULE_X, 30, 290)]) == (RULE_X, 30, 290)
    assert lines_of(build_blocks(RecognizedBoxes(left + right + [across], rules=[(RULE_X, 30, 290)]))) == texts(left) + texts(right) + ["가로지른 줄"]


def test_rules_given_as_a_numpy_array_are_read_like_tuples():
    """rules를 numpy 2행 배열로 넘겨도 튜플로 넘긴 것과 같다."""
    left, right = columns(8)
    rules = np.array([[RULE_X, 30, 290], [RULE_X + 200, 30, 120]], dtype=float)
    assert lines_of(build_blocks(left + right, rules=rules)) == lines_of(build_blocks(left + right, rules=[tuple(r) for r in rules.tolist()]))


# ---------- 2차 검토(2026-11-28): 선 범위 밖 표, 이중선, 쪽 단위 묶음 보호 ----------

def ruled_with_a_table(top, left_x):
    """세로선 (RULE_X, 30, 290) 양쪽 8줄씩과 선 범위 밖의 1×2 격자 표('표가 | 표나', 위 끝 top, 왼쪽 끝 left_x)."""
    left, right = columns(8)
    cells = tuple(GridCell(0, c, 1, 1, left_x + 60 * c, top, left_x + 60 * (c + 1), top + 24) for c in range(2))
    grid = Grid(1, 2, cells, left_x, top, left_x + 120, top + 24)
    inside = [box(left_x + 5, top + 4, "표가", w=30), box(left_x + 65, top + 4, "표나", w=30)]
    return left, right, RecognizedBoxes(left + right + inside, [grid], rules=[(RULE_X, 30, 290)])


@pytest.mark.parametrize("top, left_x, before", [(300, 10, False), (4, 330, True), (278, 10, False)], ids=["below-left", "above-right", "centred-on-the-end"])
def test_tables_outside_the_rule_are_read_outside_the_columns(top, left_x, before):
    """글 상자는 모두 선 범위 안이고 표만 범위 밖이어도 선 위·아래 구간으로 읽는다: 선 아래 왼쪽 표는 두 단 뒤, 선 위 오른쪽 표는 두 단 앞이다. 상자만 보고
    구간을 나누면 두 표 모두 왼쪽 단과 오른쪽 단 사이에 나왔다(2026-11-28 Codex 2차 검토). 표는 가운데 높이로 재며 가운데가 선 아래 끝(290)인 표(278~302)는
    선 아래다."""
    left, right, items = ruled_with_a_table(top, left_x)
    columns_read = texts(left) + texts(right)
    assert lines_of(build_blocks(items)) == (["표가 표나"] + columns_read if before else columns_read + ["표가 표나"])


def test_double_rule_merges_the_heights_of_its_lines():
    """이중선(RULE_SAME 안의 두 선)은 겹치는 세로 범위를 합쳐 한 선으로 본다: (305, 40, 165)·(306, 40, 281)은 긴 선 하나와 같이 왼쪽 8줄 뒤 오른쪽 8줄이다.
    짧은 왼쪽 선의 범위만 남기면 뒤쪽 네 줄이 좌우로 섞였다(2026-11-28 Codex 2차 검토)."""
    left, right = columns(8)
    single = lines_of(build_blocks(RecognizedBoxes(left + right, rules=[(RULE_X, 40, 281)])))
    assert single == texts(left) + texts(right)
    assert lines_of(build_blocks(RecognizedBoxes(left + right, rules=[(RULE_X, 40, 165), (RULE_X + 1, 40, 281)]))) == single
    assert layout._rule_gutter(left + right, [(RULE_X, 40, 165), (RULE_X + 1, 40, 281)]) == (RULE_X, 40, 281)


def test_a_lone_box_in_a_grid_joins_the_text_before_the_columns_are_judged():
    """세로선도 묶인 수도 없는 쪽에서 격자에 홀로 든 상자(표가 되지 않는다)는 본문에 돌아간 뒤 2단을 판정한다: 좌우 4줄씩에서 오른쪽 첫 상자만 2×2 격자에
    들어도 main처럼 왼쪽 4줄 뒤 오른쪽 4줄이다. 본문에 돌려놓기 전에 잰 판정(상자 7개라 1단)을 다시 쓰던 시안은 'L0 R0 / L1 R1 …' 표로 읽었다
    (2026-11-28 Codex 2차 검토)."""
    left = [box(10, 40 + 30 * k, f"L{k} 왼쪽 문장", w=260) for k in range(4)]
    right = [box(320, 40 + 30 * k, f"R{k} 오른쪽 문장", w=260) for k in range(4)]
    cells = tuple(GridCell(r, c, 1, 1, 312 + 140 * c, 34 + 14 * r, 452 + 140 * c, 48 + 14 * r) for r in range(2) for c in range(2))
    grid = Grid(2, 2, cells, 312, 34, 592, 62)
    assert [layout._inside(item, grid) for item in left + right] == [False] * 4 + [True] + [False] * 3
    blocks = build_blocks(RecognizedBoxes(left + right, [grid]))
    assert not any(isinstance(block, Table) for block in blocks) and lines_of(blocks) == texts(left) + texts(right)


def test_a_full_width_bundle_on_a_two_column_page_is_split_like_main():
    """이미 빈 띠로 2단인 쪽에서 두 단을 가로지른 묶인 수 '1,234 2,345'는 나눠도 쪽의 2단 판정이 같아 나뉘고, 토막은 단마다 읽힌다(main과 같은 한계,
    2026-11-28 Codex 2차 검토. 쪽 단위 보호는 원래 상자가 두 단을 가로질렀는지 보지 않는다)."""
    left = [box(10, 40 + 30 * k, f"L{k} 왼쪽 문장", w=260) for k in range(6)]
    right = [box(320, 40 + 30 * k, f"R{k} 오른쪽 문장", w=260) for k in range(6)]
    evidence = [box(30, 250, "9,999", w=40), box(400, 250, "8,888", w=40)]
    lines = lines_of(build_blocks(left + right + [box(30, 222, "1,234 2,345", w=420)] + evidence))
    assert lines == texts(left) + ["1,234", "9,999"] + texts(right) + ["2,345", "8,888"]


def test_a_crossing_box_in_a_lone_grid_counts_against_two_columns_like_main():
    """반대 방향: 좌우 4줄씩과 두 단에 걸친 제목, 격자에 홀로 든 두 단에 걸친 글이면 가로지른 상자가 2/10으로 COLUMN_MAX_WIDE를 넘어 main처럼 1단이다. 격자의
    상자를 본문에 돌려놓기 전에 잰 판정(가로지른 상자 1/9)을 다시 쓰던 시안은 2단으로 읽었다(2026-11-28 2차 검토 N2)."""
    left = [box(10, 40 + 30 * k, f"왼쪽 문장 {k}", w=260) for k in range(4)]
    right = [box(320, 55 + 30 * k, f"오른쪽 문장 {k}", w=260) for k in range(4)]
    title, framed = box(100, 5, "두 단에 걸친 제목", w=400), box(120, 180, "두 단에 걸친 테두리 안 글", w=380)
    grid = Grid(1, 1, (GridCell(0, 0, 1, 1, 110, 175, 510, 200),), 110, 175, 510, 200)
    lines = lines_of(build_blocks(RecognizedBoxes(left + right + [title, framed], [grid])))
    assert lines == [title.text] + [text for pair in zip(texts(left), texts(right)) for text in pair] + [framed.text]


def test_the_part_above_the_rule_is_judged_again():
    """선 위 구간은 따로 다시 판정한다: 위 구간이 빈 띠 2단(왼쪽 넓은 단 | 오른쪽 좁은 단)이면 그 2단을 읽은 뒤 세로선 2단을 읽는다(줄로만 읽으면 위 구간의
    두 단이 줄마다 섞인다)."""
    up_left = [box(10, 10 + 22 * k, f"위 왼쪽 {k}", w=360) for k in range(5)]
    up_right = [box(430, 10 + 22 * k, f"위 오른쪽 {k}", w=150) for k in range(5)]
    left, right = columns(8, top=140)
    items = up_left + up_right + left + right
    assert layout._gutter(items) is None and layout._gutter(up_left + up_right) is not None
    lines = lines_of(build_blocks(RecognizedBoxes(items, rules=[(RULE_X, 135, 400)])))
    assert lines == texts(up_left) + texts(up_right) + texts(left) + texts(right)
