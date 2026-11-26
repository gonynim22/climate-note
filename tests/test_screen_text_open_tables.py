"""열린 통계표: ㄱ자로 열린 칸 나누기, 공백 낀 숫자 줄, 쌓인 행의 병합 칸과 칸 안 하위 열(2026-11-26).

모델 없이 표 선 격자(table_lines)와 표 조립(layout) 규칙만 검사한다.
"""
from collections import Counter

import numpy as np
import pytest

from screen_text.layout import (
    SUB_COLUMN_SHARE, Grid, GridCell, RecognizedBoxes, Table, TextBox, _is_number_line, _is_single_number, build_blocks, to_html,
)
from screen_text.table_lines import OPEN_SHAPE_SHARE, _merged_cells, _open_spread_cells, _rectangles, find_grids

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)


def open_maps(labels):
    """칸마다 묶음 이름을 쓴 행 목록에서 (right_open, down_open). 같은 이름의 이웃 칸 사이만 열려 있다."""
    rows, columns = len(labels), len(labels[0])
    right_open = [[labels[r][c] == labels[r][c + 1] for c in range(columns - 1)] for r in range(rows)]
    down_open = [[labels[r][c] == labels[r + 1][c] for c in range(columns)] for r in range(rows - 1)]
    return right_open, down_open


def members_of(labels, name):
    return [(r, c) for r, row in enumerate(labels) for c, value in enumerate(row) if value == name]


def assert_partition(members, pieces, right_open, down_open):
    """조각이 묶음을 겹치지 않고 빈틈 없이 덮고, 조각 안의 경계가 모두 열려 있다."""
    covered = []
    for top, left, height, width in pieces:
        assert height >= 1 and width >= 1
        cells = [(r, c) for r in range(top, top + height) for c in range(left, left + width)]
        covered.extend(cells)
        assert all(right_open[r][c] for r in range(top, top + height) for c in range(left, left + width - 1))
        assert all(down_open[r][c] for r in range(top, top + height - 1) for c in range(left, left + width))
    assert len(covered) == len(set(covered))
    assert sorted(covered) == sorted(members)


@pytest.mark.parametrize("labels, expected", [
    (["AAA", "xyA"], [(0, 0, 1, 3), (1, 2, 1, 1)]),                       # ㄱ자
    (["Axy", "AAA"], [(0, 0, 1, 1), (1, 0, 1, 3)]),                       # ㄴ자
    (["Axy", "AAz", "wAA"], [(0, 0, 1, 1), (1, 0, 1, 2), (2, 1, 1, 2)]),  # 계단
    (["Axy", "Azw", "AAv"], [(0, 0, 2, 1), (2, 0, 1, 2)]),                # 위아래로 같은 폭이면 한 조각으로 잇는다
    (["xAAAA", "xAyzw"], [(0, 1, 1, 4), (1, 1, 1, 1)]),                   # 통계표 머리글: '2023년' 아래 '계'만 터졌다
])
def test_open_shapes_split_into_rectangles(labels, expected):
    right_open, down_open = open_maps(labels)
    members = members_of(labels, "A")
    pieces = _rectangles(members, right_open, down_open)
    assert sorted(pieces) == sorted(expected)
    assert_partition(members, pieces, right_open, down_open)


def test_closed_boundary_inside_an_open_shape_splits_the_row():
    """한 행에 나란한 두 칸이 같은 묶음이어도 그 사이에 선이 있으면 다른 조각이다."""
    members = [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0)]
    right_open = [[False], [True], [False]]
    down_open = [[True, True], [True, False]]
    pieces = _rectangles(members, right_open, down_open)
    assert sorted(pieces) == [(0, 0, 1, 1), (0, 1, 1, 1), (1, 0, 1, 2), (2, 0, 1, 1)]
    assert_partition(members, pieces, right_open, down_open)


def test_rectangular_merges_are_unchanged():
    labels = ["ABB", "ACD", "EFG"]
    assert sorted(_merged_cells(3, 3, *open_maps(labels))) == [
        (0, 0, 2, 1, -1), (0, 1, 1, 2, -1), (1, 1, 1, 1, -1), (1, 2, 1, 1, -1), (2, 0, 1, 1, -1), (2, 1, 1, 1, -1), (2, 2, 1, 1, -1)]
    assert sorted(_merged_cells(2, 2, *open_maps(["ab", "cd"]))) == [(0, 0, 1, 1, -1), (0, 1, 1, 1, -1), (1, 0, 1, 1, -1), (1, 1, 1, 1, -1)]


def test_statistics_header_with_total_on_the_left_is_split():
    """통계표 머리글 꼴: 맨 윗행에 넷 열에 걸친 '2023년', 그 아래 왼쪽 끝 '계'만 터졌다. 조각 둘이 같은 묶음 번호를 단다."""
    labels = ["ABBBB", "ABCDE", "FGHIJ", "KLMNO"]
    assert 5 / 20 <= OPEN_SHAPE_SHARE
    assert sorted(_merged_cells(4, 5, *open_maps(labels))) == sorted(
        [(0, 0, 2, 1, -1), (0, 1, 1, 4, 0), (1, 1, 1, 1, 0), (1, 2, 1, 1, -1), (1, 3, 1, 1, -1), (1, 4, 1, 1, -1)]
        + [(r, c, 1, 1, -1) for r in (2, 3) for c in range(5)])


def test_statistics_header_with_total_on_the_right_is_split():
    cells = _merged_cells(4, 5, *open_maps(["ABBBB", "ACDEB", "FGHIJ", "KLMNO"]))
    assert sorted(cell for cell in cells if cell[4] >= 0) == [(0, 1, 1, 4, 0), (1, 4, 1, 1, 0)]


def test_each_header_group_gets_its_own_piece_number():
    """머리글 꼴 묶음이 둘이면 둘 다 받고 번호가 다르다."""
    labels = ["AAABBB", "AcdefB", "ghijkl", "mnopqr", "stuvwx"]
    assert 8 / 30 <= OPEN_SHAPE_SHARE
    cells = _merged_cells(5, 6, *open_maps(labels))
    pieces = {name: {cell[4] for cell in cells if (cell[0], cell[1]) in members_of(labels, name)} for name in "AB"}
    assert len(pieces["A"]) == len(pieces["B"]) == 1 and pieces["A"] != pieces["B"] and min(pieces["A"] | pieces["B"]) >= 0
    assert sum(cell[4] >= 0 for cell in cells) == 4


@pytest.mark.parametrize("labels", [
    ["abcde", "fAAAg", "hAijk", "lmnop"],         # 머리글 꼴이어도 표 중간에 있다
    ["AAAA", "AbcA", "defg", "hijk", "lmno"],     # 조각이 셋이다(제목 아래 양쪽 끝이 다 터졌다)
    ["AAbc", "Adef", "ghij", "klmn"],             # 제목이 두 열뿐이다
    ["AAAb", "cAde", "fghi", "jklm"],             # 터진 칸이 제목의 가운데 아래에 있다
    ["AAAb", "Acde", "Afgh", "ijkl", "mnop"],     # 터진 칸이 두 행에 걸친다
    ["AAAbc", "Adefg", "hijkl"],                  # 격자가 세 행뿐이다
])
def test_open_cells_other_than_the_statistics_header_drop_the_grid(labels):
    """흐린 스캔·엑셀 띠 그림에서 글자 획이 만든 표 중간의 ㄱ자 묶음을 받으면 표 모양이 틀렸다. 예전처럼 격자를 버린다.
    모두 ㄱ자 칸이 OPEN_SHAPE_SHARE 안이라 꼴 판정만으로 버린다."""
    rows, columns = len(labels), len(labels[0])
    assert len(members_of(labels, "A")) <= OPEN_SHAPE_SHARE * rows * columns
    assert _merged_cells(rows, columns, *open_maps(labels)) is None


def test_open_cells_over_the_share_are_still_a_graph():
    """ㄱ자 칸이 격자의 큰 부분이면 그래프·그림의 선이라 예전처럼 격자를 버린다."""
    assert 4 / 9 > OPEN_SHAPE_SHARE
    assert _merged_cells(3, 3, *open_maps(["AAA", "BCA", "DEF"])) is None


def test_open_share_at_the_limit_still_splits():
    """ㄱ자 칸이 격자의 정확히 OPEN_SHAPE_SHARE면 나누고(넘을 때만 버린다), 머리글 꼴 묶음 둘의 합이 넘으면 버린다."""
    assert 6 / 20 == OPEN_SHAPE_SHARE
    assert _merged_cells(4, 5, *open_maps(["AAAAA", "Abcde", "fghij", "klmno"])) is not None
    assert 8 / 24 > OPEN_SHAPE_SHARE
    assert _merged_cells(4, 6, *open_maps(["AAABBB", "AcdefB", "ghijkl", "mnopqr"])) is None


def test_statistics_header_with_open_total_cell_keeps_its_grid():
    """'2023년' 아래 가로선이 '남 여' 위에만 있고 '계'는 터진 머리글. 예전에는 이 칸 하나로 격자를 버렸다."""
    image = np.empty((180, 320, 3), dtype=np.uint8)
    image[:] = WHITE
    for y in (20, 80, 110, 140):
        image[y, 20:281] = BLACK
    image[50, 160:281] = BLACK           # '계' 위는 열려 있다
    for x in (20, 100, 280):
        image[20:141, x] = BLACK
    for x in (160, 220):
        image[50:141, x] = BLACK         # '2023년'은 세 열에 걸친다
    boxes = [(30, 40, 90, 60), (150, 26, 230, 44), (110, 56, 150, 74), (170, 56, 210, 74), (230, 56, 270, 74)]
    boxes += [(x0 + 8, y0 + 7, x1 - 8, y1 - 7) for y0, y1 in ((80, 110), (110, 140)) for x0, x1 in ((20, 100), (100, 160), (160, 220), (220, 280))]
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(4, 4)]
    spans = {(cell.row, cell.column): (cell.row_span, cell.column_span) for cell in grids[0].cells}
    assert spans[0, 0] == (2, 1)      # 구분
    assert spans[0, 1] == (1, 3)      # 2023년
    assert spans[1, 1] == (1, 1)      # 계
    assert len(grids[0].cells) == 1 + 1 + 3 + 8
    pieces = {(cell.row, cell.column): cell.piece for cell in grids[0].cells}
    assert pieces[0, 1] == pieces[1, 1] == 0 and sum(piece >= 0 for piece in pieces.values()) == 2


def box(x, y, text, w=20, h=16):
    return TextBox(x, y, w, h, text, .99)


@pytest.mark.parametrize("texts", [["1 234", "5.6", "-"], ["22,168"], ["(△9.6)", "12.3%"], ["1", "2", "3"]])
def test_number_line_allows_spaces_between_numbers(texts):
    assert _is_number_line([box(10 + 30 * k, 0, text) for k, text in enumerate(texts)])


@pytest.mark.parametrize("texts", [[], [""], [" "], ["12", "명"], ["합계 12"], ["-", "-"], ["2023년"]])
def test_number_line_rejects_letters_and_empty_lines(texts):
    assert not _is_number_line([box(10 + 30 * k, 0, text) for k, text in enumerate(texts)])


HEADER = [box(10, 2, "구분", w=40), box(110, 2, "2023", w=40), box(170, 2, "2024", w=40), box(230, 2, "2025", w=40)]
LABELS = ("가", "나", "다")


def body(lines, xs=(115, 175, 235), widths=None):
    """왼쪽 칸에 이름, 오른쪽에 숫자를 20px 간격 줄로 놓는다."""
    items = []
    for k, numbers in enumerate(lines):
        y = 24 + 20 * k
        items.append(box(10, y, LABELS[k]))
        items.extend(box(x, y, text, w=(widths or {}).get(text, 20)) for x, text in zip(xs, numbers))
    return items


def table_of(items, grid):
    blocks = build_blocks(RecognizedBoxes(items, [grid]))
    assert len(blocks) == 1 and isinstance(blocks[0], Table)
    return blocks[0]


def texts_of(table):
    return [[cell.text for cell in row] for row in table.rows]


def header_only_columns():
    """세로선이 머리글에만 있는 표: 본문은 이름 칸과 세 열에 걸친 병합 칸 하나이고 행 사이 가로선이 없다."""
    cells = (GridCell(0, 0, 1, 1, 0, 0, 100, 20), GridCell(0, 1, 1, 1, 100, 0, 160, 20), GridCell(0, 2, 1, 1, 160, 0, 220, 20),
             GridCell(0, 3, 1, 1, 220, 0, 280, 20), GridCell(1, 0, 1, 1, 0, 20, 100, 90), GridCell(1, 1, 1, 3, 100, 20, 280, 90))
    return Grid(2, 4, cells, 0, 0, 280, 90)


def test_stacked_rows_of_a_merged_cell_go_to_their_columns():
    table = table_of(HEADER + body([("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9")]), header_only_columns())
    assert texts_of(table) == [["구분", "2023", "2024", "2025"], ["가", "1", "2", "3"], ["나", "4", "5", "6"], ["다", "7", "8", "9"]]
    assert all(not cell.covered and cell.column_span == 1 for row in table.rows for cell in row)


def test_text_outside_the_column_edges_goes_to_the_first_and_last_column():
    """한 칸짜리 칸들의 열 구간이 병합 칸보다 좁아도 그 밖의 글자를 버리지 않고 병합 칸의 첫 열·끝 열이 받는다."""
    cells = (GridCell(0, 0, 1, 1, 0, 0, 100, 20), GridCell(0, 1, 1, 1, 120, 0, 160, 20), GridCell(0, 2, 1, 1, 160, 0, 200, 20),
             GridCell(1, 0, 1, 1, 0, 20, 100, 90), GridCell(1, 1, 1, 2, 100, 20, 240, 90))
    items = [box(10, 2, "구분", w=40), box(125, 2, "24", w=30), box(165, 2, "25", w=30)]
    items += body([("1", "2"), ("3", "4"), ("5", "6")], xs=(96, 212))   # 가운데 x 106은 첫 열(110~) 왼쪽, 222는 끝 열(~200) 오른쪽
    table = table_of(items, Grid(2, 3, cells, 0, 0, 240, 90))
    assert texts_of(table)[1:] == [["가", "1", "2"], ["나", "3", "4"], ["다", "5", "6"]]


def test_one_body_line_keeps_the_merged_cell():
    """쌓인 행이 아니면 병합 칸은 예전처럼 글자를 이은 한 칸이다."""
    table = table_of(HEADER + body([("1", "2", "3")]), header_only_columns())
    assert texts_of(table) == [["구분", "2023", "2024", "2025"], ["가", "1 2 3", "", ""]]
    assert table.rows[1][1].column_span == 3 and table.rows[1][2].covered and table.rows[1][3].covered


def test_merged_cell_without_column_edges_keeps_its_span_on_each_stacked_row():
    """병합 칸이 걸친 열을 한 칸짜리 칸이 정하지 않으면 열을 나눌 근거가 없어 줄마다 병합 칸으로 둔다."""
    cells = (GridCell(0, 0, 1, 1, 0, 0, 100, 20), GridCell(0, 1, 1, 2, 100, 0, 280, 20),
             GridCell(1, 0, 1, 1, 0, 20, 100, 90), GridCell(1, 1, 1, 2, 100, 20, 280, 90))
    items = [box(10, 2, "구분", w=40), box(170, 2, "2023년", w=60)] + body([("1", "2"), ("3", "4"), ("5", "6")], xs=(115, 235))
    table = table_of(items, Grid(2, 3, cells, 0, 0, 280, 90))
    assert texts_of(table) == [["구분", "2023년", ""], ["가", "1 2", ""], ["나", "3 4", ""], ["다", "5 6", ""]]
    assert all(row[1].column_span == 2 and row[2].covered for row in table.rows)


def sub_column_grid():
    """굵은 묶음 선 사이에 선 없이 하위 열 셋이 놓인 표: '2023년' 칸 하나에 숫자 세 열이 든다."""
    cells = (GridCell(0, 0, 1, 1, 0, 0, 100, 20), GridCell(0, 1, 1, 1, 100, 0, 280, 20),
             GridCell(1, 0, 1, 1, 0, 20, 100, 90), GridCell(1, 1, 1, 1, 100, 20, 280, 90))
    return Grid(2, 2, cells, 0, 0, 280, 90)


SUB_HEADER = [box(10, 2, "구분", w=40), box(115, 2, "7월"), box(175, 2, "8월"), box(235, 2, "9월")]   # 띠마다 하나씩 놓인 하위 열 머리글


def test_number_columns_inside_one_cell_become_table_columns():
    """칸 안의 하위 열을 표의 열로 늘리고, 한 줄짜리 하위 열 머리글도 띠대로 나눈다."""
    items = SUB_HEADER + body([("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9")])
    table = table_of(items, sub_column_grid())
    assert texts_of(table) == [["구분", "7월", "8월", "9월"], ["가", "1", "2", "3"], ["나", "4", "5", "6"], ["다", "7", "8", "9"]]
    assert all(not cell.covered and cell.column_span == 1 for row in table.rows for cell in row)
    assert "<td>7월</td><td>8월</td><td>9월</td>" in to_html([table])


def test_multi_line_cell_in_a_sub_column_keeps_its_span():
    """쌓이지 않은 여러 줄 칸은 줄마다 띠에 맞아도 나누지 않는다(나누면 행이 다른 값이 한 칸에 모였다)."""
    cells = (GridCell(0, 0, 1, 1, 0, 0, 100, 20), GridCell(0, 1, 1, 1, 100, 0, 280, 20), GridCell(1, 0, 1, 1, 0, 20, 100, 90),
             GridCell(1, 1, 1, 1, 100, 20, 280, 90), GridCell(2, 0, 1, 1, 0, 90, 100, 140), GridCell(2, 1, 1, 1, 100, 90, 280, 140))
    items = SUB_HEADER + body([("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9")])
    items += [box(10, 94, "계", w=20)] + [box(x, y, text) for y, line in ((94, ("10", "11", "12")), (114, ("13", "14", "15")))
                                         for x, text in zip((115, 175, 235), line)]
    table = table_of(items, Grid(3, 2, cells, 0, 0, 280, 140))
    assert texts_of(table)[-1] == ["계", "10 11 12 13 14 15", "", ""] and table.rows[-1][1].column_span == 3
    assert_well_formed(table, items)


def test_number_columns_without_a_sub_header_stay_in_one_cell():
    """하위 열 머리글이 없으면(머리글이 '2023년' 한 상자) 칸 안의 숫자 자리가 맞아도 열로 쪼개지 않는다."""
    items = [box(10, 2, "구분", w=40), box(160, 2, "2023년", w=60)] + body([("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9")])
    assert texts_of(table_of(items, sub_column_grid())) == [["구분", "2023년"], ["가", "1 2 3"], ["나", "4 5 6"], ["다", "7 8 9"]]


def test_sub_header_of_a_neighbour_column_with_as_many_bands_counts():
    """한 열의 머리글 줄에서 값 하나가 빠졌어도, 띠 수가 같은 이웃 열에 하위 열 머리글이 있으면 같은 표의 하위 열로 나눈다."""
    cells = (GridCell(0, 0, 1, 1, 0, 0, 100, 20), GridCell(0, 1, 1, 1, 100, 0, 280, 20), GridCell(0, 2, 1, 1, 280, 0, 460, 20),
             GridCell(1, 0, 1, 1, 0, 20, 100, 90), GridCell(1, 1, 1, 1, 100, 20, 280, 90), GridCell(1, 2, 1, 1, 280, 20, 460, 90))
    items = SUB_HEADER + [box(295, 2, "7월"), box(355, 2, "8월")]   # 오른쪽 열 머리글은 '9월'이 빠졌다
    items += body([("1", "2", "3", "4", "5", "6"), ("7", "8", "9", "10", "11", "12"), ("13", "14", "15", "16", "17", "18")],
                  xs=(115, 175, 235, 295, 355, 415))
    table = table_of(items, Grid(2, 3, cells, 0, 0, 460, 90))
    assert texts_of(table)[1:] == [["가", "1", "2", "3", "4", "5", "6"], ["나", "7", "8", "9", "10", "11", "12"], ["다", "13", "14", "15", "16", "17", "18"]]


def test_boxes_that_do_not_line_up_keep_the_cell_whole():
    """한 줄의 상자 둘이 한 띠에 들면(위치 찾기가 수 둘을 한 상자로 묶은 줄) 하위 열로 나누지 않는다."""
    items = [box(10, 2, "구분", w=40), box(160, 2, "2023년", w=60)]
    items += body([("1", "2", "3"), ("45 6",), ("7", "8", "9")], xs=(115, 175, 235), widths={"45 6": 80})
    table = table_of(items, sub_column_grid())
    assert texts_of(table) == [["구분", "2023년"], ["가", "1 2 3"], ["나", "45 6"], ["다", "7 8 9"]]


def test_text_lines_inside_one_cell_are_not_sub_columns():
    """쌓인 행이어도 숫자 줄이 아니면 칸 안 글자가 같은 자리에 놓여도 하위 열이 아니다(행은 오른쪽 숫자 열이 나눈다)."""
    cells = (GridCell(0, 0, 1, 1, 0, 0, 100, 20), GridCell(0, 1, 1, 1, 100, 0, 280, 20), GridCell(0, 2, 1, 1, 280, 0, 340, 20),
             GridCell(1, 0, 1, 1, 0, 20, 100, 90), GridCell(1, 1, 1, 1, 100, 20, 280, 90), GridCell(1, 2, 1, 1, 280, 20, 340, 90))
    items = [box(10, 2, "구분", w=40), box(170, 2, "내용", w=40), box(290, 2, "합계", w=40)]
    items += body([("상", "중", "하", "12"), ("갑", "을", "병", "34"), ("정", "무", "기", "56")], xs=(115, 175, 235, 295))
    table = table_of(items, Grid(2, 3, cells, 0, 0, 340, 90))
    assert texts_of(table) == [["구분", "내용", "합계"], ["가", "상 중 하", "12"], ["나", "갑 을 병", "34"], ["다", "정 무 기", "56"]]


def test_merged_value_cell_with_one_box_per_line_stays_merged():
    """쌓인 행의 병합 칸이라도 줄마다 상자가 하나뿐이면 나눌 글자가 없는 진짜 병합 칸이다(공시 표의 두 열에 걸친 금액)."""
    cells = (GridCell(0, 0, 1, 1, 0, 0, 100, 20), GridCell(0, 1, 1, 1, 100, 0, 190, 20), GridCell(0, 2, 1, 1, 190, 0, 280, 20),
             GridCell(1, 0, 1, 1, 0, 20, 100, 90), GridCell(1, 1, 1, 2, 100, 20, 280, 90))
    items = [box(10, 2, "구분", w=40), box(120, 2, "주주", w=40), box(210, 2, "비율", w=40)]
    items += body([("1,144,232",), ("(2,025,461)",), ("966,462",)], xs=(200,), widths={"1,144,232": 70, "(2,025,461)": 80, "966,462": 56})
    table = table_of(items, Grid(2, 3, cells, 0, 0, 280, 90))
    assert texts_of(table) == [["구분", "주주", "비율"], ["가", "1,144,232", ""], ["나", "(2,025,461)", ""], ["다", "966,462", ""]]
    assert all(row[1].column_span == 2 and row[2].covered for row in table.rows[1:])


HEADER4 = [box(10, 2, "구분", w=40), box(80, 2, "2023", w=40), box(150, 2, "2024", w=40), box(220, 2, "2025", w=40)]


def band_grid(columns, split, height=90, top=20):
    """머리글 한 행 아래 본문 행 묶음. split {열: 그 열을 나눈 y 목록}의 열만 여러 행으로 나뉘고 나머지 열은 묶음 높이의 한 칸이다."""
    parts = max((len(ys) for ys in split.values()), default=0) + 1
    cells = [GridCell(0, c, 1, 1, 70 * c, 0, 70 * (c + 1), top) for c in range(columns)]
    for c in range(columns):
        edges = [top] + list(split.get(c, ())) + [height]
        if len(edges) == 2:
            cells.append(GridCell(1, c, parts, 1, 70 * c, top, 70 * (c + 1), height))
        else:
            cells += [GridCell(1 + k, c, 1, 1, 70 * c, y0, 70 * (c + 1), y1) for k, (y0, y1) in enumerate(zip(edges, edges[1:]))]
    return Grid(1 + parts, columns, tuple(sorted(cells, key=lambda cell: (cell.row, cell.column))), 0, 0, 70 * columns, height)


def lines_at(rows, ys=(24, 44, 64)):
    """[(열마다 글자)]를 ys 줄에 놓는다. 빈 글자는 상자를 만들지 않는다."""
    return [box(10 + 70 * c, y, text) for y, row in zip(ys, rows) for c, text in enumerate(row) if text]


def test_rows_split_in_one_column_only_are_read_as_one_band():
    """한 열에만 선 가로 경계(줄인 화면에서 숫자 '5'의 윗변이 선분이 됐다)가 본문을 여러 행에 걸친 병합 칸으로 가두지 않는다."""
    items = HEADER4 + lines_at([("가", "1", "2", "3"), ("나", "4", "5", "6"), ("다", "7", "8", "9")])
    table = table_of(items, band_grid(4, {2: (46,)}))
    assert texts_of(table) == [["구분", "2023", "2024", "2025"], ["가", "1", "2", "3"], ["나", "4", "5", "6"], ["다", "7", "8", "9"]]


def test_real_sub_rows_beside_merged_cells_stay():
    """오른쪽 몇 열에만 진짜 아래 행(합계·국비·도비)이 있고 왼쪽 칸은 한 줄씩이면 행 묶음을 그대로 둔다."""
    header = HEADER4 + [box(290, 2, "예산", w=40)]
    items = header + lines_at([("사업", "가구", "260", "합계", "2,731"), ("", "", "", "국비", "619.9"), ("", "", "", "도비", "2,621")])
    table = table_of(items, band_grid(5, {3: (40, 60), 4: (40, 60)}))
    assert len(table.rows) == 4 and table.rows[1][0].row_span == 3 and table.rows[1][2].text == "260"
    assert [row[3].text for row in table.rows[1:]] == ["합계", "국비", "도비"]


def test_numbers_wrapped_in_narrow_cells_do_not_merge_rows():
    """좁은 칸에 두 줄로 감긴 수('45,10' / '0')는 쌓인 행이 아니다(실제 공문서 표)."""
    header = HEADER4 + [box(290, 2, "예산", w=40)]
    items = header + lines_at([("버스", "45,10", "45,10", "합계", "993"), ("", "0", "0", "국비", ""), ("", "", "", "도비", "")])
    table = table_of(items, band_grid(5, {3: (40, 60), 4: (40, 60)}))
    assert len(table.rows) == 4 and table.rows[1][1].row_span == 3 and table.rows[1][1].text == "45,10 0"


def test_rows_split_in_most_columns_keep_their_merged_label():
    """대부분의 열이 나뉜 행 묶음은 진짜 행이다. 왼쪽 이름 칸만 두 행에 걸친다."""
    items = HEADER4 + lines_at([("서울", "1", "2", "3"), ("", "4", "5", "6")], ys=(30, 60))
    table = table_of(items, band_grid(4, {1: (50,), 2: (50,), 3: (50,)}))
    assert texts_of(table) == [["구분", "2023", "2024", "2025"], ["서울", "1", "2", "3"], ["", "4", "5", "6"]]
    assert table.rows[1][0].row_span == 2


def assert_well_formed(table, items):
    """병합 칸이 겹치거나 빈 자리를 남기지 않고, 모든 상자의 글자가 표에 정확히 한 번 나온다."""
    width = len(table.rows[0])
    assert all(len(row) == width for row in table.rows)
    owner = {}
    for r, row in enumerate(table.rows):
        for c, cell in enumerate(row):
            if cell.covered:
                continue
            for spot in ((rr, cc) for rr in range(r, r + cell.row_span) for cc in range(c, c + cell.column_span)):
                assert spot not in owner
                owner[spot] = (r, c)
    assert len(owner) == len(table.rows) * width
    assert all(table.rows[r][c].covered == (owner[r, c] != (r, c)) for r, c in owner)
    written = "".join(cell.text for row in table.rows for cell in row if not cell.covered)
    assert Counter(written.replace(" ", "")) == Counter("".join(item.text for item in items).replace(" ", ""))


def two_bands_grid():
    """본문 묶음 둘(각각 한 열만 가짜 경계로 나뉨) 사이와 끝에 보통 행이 있는 격자."""
    def row(r, top, bottom):
        return [GridCell(r, c, 1, 1, 70 * c, top, 70 * (c + 1), bottom) for c in range(4)]

    def band(r, top, bottom, split_column, split_at):
        cells = [GridCell(r, c, 2, 1, 70 * c, top, 70 * (c + 1), bottom) for c in range(4) if c != split_column]
        x0, x1 = 70 * split_column, 70 * (split_column + 1)
        return cells + [GridCell(r, split_column, 1, 1, x0, top, x1, split_at), GridCell(r + 1, split_column, 1, 1, x0, split_at, x1, bottom)]

    cells = row(0, 0, 20) + band(1, 20, 90, 2, 46) + row(3, 90, 110) + band(4, 110, 180, 1, 136) + row(6, 180, 200)
    return Grid(7, 4, tuple(sorted(cells, key=lambda cell: (cell.row, cell.column))), 0, 0, 280, 200)


def test_two_split_bands_with_rows_between_and_after():
    """합친 묶음 뒤의 행 번호가 밀려도(여러 묶음) 행과 칸이 제자리에 남는다."""
    items = HEADER4 + lines_at([("가", "1", "2", "3"), ("나", "4", "5", "6"), ("다", "7", "8", "9")])
    items += lines_at([("소계", "10", "11", "12")], ys=(92,))
    items += lines_at([("라", "13", "14", "15"), ("마", "16", "17", "18"), ("바", "19", "20", "21")], ys=(114, 134, 154))
    items += lines_at([("합계", "22", "23", "24")], ys=(182,))
    table = table_of(items, two_bands_grid())
    assert texts_of(table) == [["구분", "2023", "2024", "2025"], ["가", "1", "2", "3"], ["나", "4", "5", "6"], ["다", "7", "8", "9"],
                               ["소계", "10", "11", "12"], ["라", "13", "14", "15"], ["마", "16", "17", "18"], ["바", "19", "20", "21"],
                               ["합계", "22", "23", "24"]]
    assert_well_formed(table, items)


def sub_column_lines(lines):
    """하위 열 머리글 '7월 8월 9월' 아래 칸 하나에 놓인 숫자 줄. lines는 줄마다 [(x, 글자)]이다."""
    items = list(SUB_HEADER)
    for k, line in enumerate(lines):
        items.append(box(10, 24 + 20 * k, LABELS[k]))
        items.extend(box(x, 24 + 20 * k, text) for x, text in line)
    return items


def test_sub_columns_need_most_lines_full():
    """띠 수만큼 숫자가 찬 줄이 SUB_COLUMN_SHARE에 못 미치면(세 줄 중 한 줄) 하위 열로 나누지 않고, 넘으면(두 줄) 나눈다."""
    sparse = sub_column_lines([[(115, "1"), (175, "2"), (235, "3")], [(115, "4"), (175, "5")], [(175, "8"), (235, "9")]])
    assert 1 / 3 < SUB_COLUMN_SHARE <= 2 / 3
    table = table_of(sparse, sub_column_grid())
    assert texts_of(table) == [["구분", "7월 8월 9월"], ["가", "1 2 3"], ["나", "4 5"], ["다", "8 9"]]
    assert_well_formed(table, sparse)
    dense = sub_column_lines([[(115, "1"), (175, "2"), (235, "3")], [(115, "4"), (175, "5"), (235, "6")], [(175, "8"), (235, "9")]])
    table = table_of(dense, sub_column_grid())
    assert texts_of(table) == [["구분", "7월", "8월", "9월"], ["가", "1", "2", "3"], ["나", "4", "5", "6"], ["다", "", "8", "9"]]
    assert_well_formed(table, dense)


@pytest.mark.parametrize("make", [
    lambda: (HEADER + body([("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9")]), header_only_columns()),
    lambda: (HEADER + body([("1", "2", "3")]), header_only_columns()),
    lambda: (SUB_HEADER + body([("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9")]), sub_column_grid()),
    lambda: (HEADER4 + lines_at([("가", "1", "2", "3"), ("나", "4", "5", "6"), ("다", "7", "8", "9")]), band_grid(4, {2: (46,)})),
    lambda: (HEADER4 + [box(290, 2, "예산", w=40)] + lines_at([("사업", "가구", "260", "합계", "2,731"), ("", "", "", "국비", "619.9"),
                                                             ("", "", "", "도비", "2,621")]), band_grid(5, {3: (40, 60), 4: (40, 60)})),
])
def test_tables_are_well_formed(make):
    items, grid = make()
    assert_well_formed(table_of(items, grid), items)


def statistics_header():
    """'2023년' 아래 가로선이 '남 여' 위에만 있고 '계'는 터진 머리글의 그림과 위치 찾기 상자."""
    image = np.empty((180, 320, 3), dtype=np.uint8)
    image[:] = WHITE
    for y in (20, 80, 110, 140):
        image[y, 20:281] = BLACK
    image[50, 160:281] = BLACK
    for x in (20, 100, 280):
        image[20:141, x] = BLACK
    for x in (160, 220):
        image[50:141, x] = BLACK
    texts = ["구분", "2023년", "계", "남", "여", "가", "1", "2", "3", "나", "4", "5", "6"]
    boxes = [(30, 40, 90, 60), (150, 26, 230, 44), (110, 56, 150, 74), (170, 56, 210, 74), (230, 56, 270, 74)]
    boxes += [(x0 + 8, y0 + 7, x1 - 8, y1 - 7) for y0, y1 in ((80, 110), (110, 140)) for x0, x1 in ((20, 100), (100, 160), (160, 220), (220, 280))]
    return image, boxes, [TextBox(x0, y0, x1 - x0, y1 - y0, text, .99) for (x0, y0, x1, y1), text in zip(boxes, texts)]


def test_statistics_header_reaches_html_with_its_spans():
    image, boxes, items = statistics_header()
    table = table_of(items, find_grids(image, boxes)[0])
    assert_well_formed(table, items)
    assert to_html([table]) == ('<html><body><table border="1" cellspacing="0" cellpadding="2">'
                                '<tr><td rowspan="2">구분</td><td colspan="3">2023년</td></tr><tr><td>계</td><td>남</td><td>여</td></tr>'
                                '<tr><td>가</td><td>1</td><td>2</td><td>3</td></tr><tr><td>나</td><td>4</td><td>5</td><td>6</td></tr>'
                                '</table></body></html>')


def open_label_table(line_under_label=False):
    """0열 두 행 병합 '구분'(가운데 y=50에 걸친 상자)과, 1행에서만 0·1열 사이가 열린 ㄴ자 묶음의 표 그림과 상자.

    line_under_label이면 '구분' 아래에도 가로선을 그어 묶음이 생기지 않는다(진짜 표 선 경계)."""
    image = np.full((180, 320, 3), 255, dtype=np.uint8)
    for y in (20, 80, 110, 140):
        image[y, 20:281] = 0
    image[50, 20 if line_under_label else 100:281] = 0
    for x in (20, 160, 220, 280):
        image[20:141, x] = 0
    image[20:51, 100] = 0
    image[80:141, 100] = 0
    boxes = [(30, 40, 90, 60)]
    for cx0, cx1 in ((100, 160), (160, 220), (220, 280)):
        boxes += [(cx0 + 12, cy0 + 8, cx1 - 12, cy1 - 8) for cy0, cy1 in ((20, 50), (50, 80), (80, 110), (110, 140))]
    boxes += [(32, cy0 + 8, 88, cy1 - 8) for cy0, cy1 in ((80, 110), (110, 140))]
    for x in range(32, 88, 6):
        image[42:58, x:x + 2] = 0       # '구분'의 글자 획: 가운데 y=50을 가로지른다
    for bx0, by0, bx1, by1 in boxes[1:]:
        image[by0 + 2:by1 - 2, bx0 + 4:bx0 + 6] = 0
    return image, boxes


def test_open_cells_that_are_not_a_header_drop_the_grid_from_an_image():
    """두 행 병합 '구분' 옆이 한 행에서만 터진 ㄴ자 묶음은 머리글 꼴이 아니라 예전처럼 격자를 버린다. 같은 자리에 선을 그으면
    직사각형 칸만 남아 격자가 생기고 묶음 번호는 모두 -1이다."""
    image, boxes = open_label_table()
    assert find_grids(image, boxes) == []
    image, boxes = open_label_table(line_under_label=True)
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(4, 4)] and all(cell.piece == -1 for cell in grids[0].cells)


def header_grid(piece):
    """ㄱ자 머리글 조각(piece가 0 이상)이 든 격자와 그렇지 않은 격자."""
    cells = (GridCell(0, 0, 1, 2, 0, 0, 40, 10, piece), GridCell(1, 0, 1, 1, 0, 10, 20, 20, piece), GridCell(1, 1, 1, 1, 20, 10, 40, 20))
    return Grid(2, 2, cells, 0, 0, 40, 20)


def test_reading_grids_leave_out_grids_with_header_pieces():
    from screen_text import engine
    plain, header = header_grid(-1), header_grid(0)
    assert engine._reading_grids([header, plain, header]) == [plain]
    assert engine._reading_grids([]) == []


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


def ruled_page():
    """옅은 표 선으로 격자가 잡히는 3열 4행 표(위치 모델 대역은 선을 글자로 보지 않는다)."""
    image = np.full((260, 640, 3), 250, np.uint8)
    xs, ys = [20, 180, 360, 620], [30, 80, 130, 180, 230]
    for y in ys:
        image[y, xs[0]:xs[-1] + 1] = 160
    for x in xs:
        image[ys[0]:ys[-1] + 1, x] = 160
    for r in range(len(ys) - 1):
        for c in range(len(xs) - 1):
            x0 = xs[c] + 10
            image[ys[r] + 16:ys[r] + 30, x0:x0 + 40 + 30 * ((r + c) % 3):3] = 20 * ((r * 3 + c) % 3)
    return image


def test_header_piece_grids_reach_the_result_but_not_the_reading(monkeypatch):
    """ㄱ자 머리글 격자는 반환 격자에는 남지만 글자 읽기에는 쓰지 않는다. 읽기는 그 격자가 없을 때와 비트 단위로 같다."""
    from dataclasses import replace
    from screen_text import engine
    reader = object.__new__(engine.OcrEngine)
    reader._charset = engine.load_charset(engine.model_dir() / "dict.txt")
    reader._det, reader._rec = InkDetector(), InkReader(len(reader._charset) + 1)
    image = ruled_page()
    real = engine.find_grids
    plain = reader.recognize(image)
    assert plain.grids and all(cell.piece == -1 for grid in plain.grids for cell in grid.cells)
    monkeypatch.setattr(engine, "find_grids", lambda *args: [replace(grid, cells=tuple(replace(cell, piece=0) for cell in grid.cells))
                                                             for grid in real(*args)])
    marked = reader.recognize(image)
    monkeypatch.setattr(engine, "find_grids", lambda *args: [])
    bare = reader.recognize(image)

    def flat(boxes):
        return [(b.x, b.y, b.w, b.h, b.text, b.score, b.unsure_prefix, b.unsure_chars) for b in boxes]

    assert flat(marked) == flat(bare) and not bare.grids
    assert [[replace(cell, piece=-1) for cell in grid.cells] for grid in marked.grids] == [list(grid.cells) for grid in plain.grids]
    assert all(cell.piece == 0 for grid in marked.grids for cell in grid.cells)


def test_moved_scaled_and_spread_grids_keep_the_piece():
    from screen_text import engine
    grid = Grid(1, 2, (GridCell(0, 0, 1, 1, 0, 0, 10, 10, 3), GridCell(0, 1, 1, 1, 10, 0, 20, 10)), 0, 0, 20, 10)
    moved, scaled = engine._moved_grid(grid, 2, 3), engine._scaled_grid(grid, 2, 5)
    assert [cell.piece for cell in moved.cells] == [cell.piece for cell in scaled.cells] == [3, -1]
    assert (moved.cells[0].left, moved.cells[0].top, scaled.cells[0].right, scaled.cells[0].bottom) == (2, 3, 15, 15)
    spread = Grid(2, 3, (GridCell(0, 0, 1, 3, 0, 0, 90, 20, 1),) + tuple(GridCell(1, c, 1, 1, 30 * c, 20, 30 * (c + 1), 40) for c in range(3)), 0, 0, 90, 40)
    cells = _open_spread_cells(spread, [(5, 5, 25, 15), (35, 5, 55, 15), (65, 5, 85, 15)]).cells
    assert [(cell.row, cell.column, cell.column_span, cell.piece) for cell in cells if cell.row == 0] == [(0, 0, 1, 1), (0, 1, 1, 1), (0, 2, 1, 1)]


def test_old_and_new_grid_cell_records_both_load():
    """랩 도구는 칸을 dataclasses.astuple로 저장하고 GridCell(*값)으로 되살린다. 묶음 번호가 없는 옛 8칸 기록도 읽힌다."""
    from dataclasses import astuple
    cell = GridCell(1, 2, 1, 1, 3.0, 4.0, 5.0, 6.0, 0)
    assert GridCell(*astuple(cell)) == cell
    assert GridCell(*astuple(cell)[:8]).piece == -1


# ---------- 선이 다 있는 보통 표에서 예전 결과가 유지되는 꼴(2026-11-26 Codex 검토, 직접 재현) ----------

def grid_of(rows, columns, cells):
    """(행, 열, 행 수, 열 수, 왼, 위, 오, 아래) 목록으로 격자를 만든다."""
    made = tuple(GridCell(*cell) for cell in sorted(cells))
    return Grid(rows, columns, made, min(c.left for c in made), min(c.top for c in made), max(c.right for c in made), max(c.bottom for c in made))


def spans_of(table):
    return [[cell.text + (f"<{cell.row_span}x{cell.column_span}>" if cell.row_span > 1 or cell.column_span > 1 else "") for cell in row if not cell.covered]
            for row in table.rows]


def test_dates_wrapped_in_two_lines_stay_one_row():
    """사방에 선이 있는 한 행에서 공사명과 기간이 두 줄로 감겼다. 날짜 한 줄은 공백 든 상자 하나다."""
    cells = [(0, c, 1, 1, x0, 0, x1, 20) for c, (x0, x1) in enumerate(((0, 100), (100, 220), (220, 340)))]
    cells += [(1, c, 1, 1, x0, 20, x1, 64) for c, (x0, x1) in enumerate(((0, 100), (100, 220), (220, 340)))]
    items = [box(10, 2, "공사명", w=40), box(110, 2, "당초", w=40), box(230, 2, "변경", w=40),
             box(10, 24, "우수관로", w=60), box(105, 24, "2026. 01. 01.", w=100), box(225, 24, "2026. 02. 01.", w=100),
             box(10, 44, "정비공사", w=60), box(105, 44, "- 2026. 06. 30.", w=110), box(225, 44, "- 2026. 07. 31.", w=110)]
    table = table_of(items, grid_of(2, 3, cells))
    assert texts_of(table) == [["공사명", "당초", "변경"], ["우수관로 정비공사", "2026. 01. 01. - 2026. 06. 30.", "2026. 02. 01. - 2026. 07. 31."]]


def test_two_line_cells_count_numbers_box_by_box():
    """두 줄만 쌓인 칸은 상자마다 공백 없는 숫자여야 숫자 줄이다. 세 줄 이상 쌓인 칸은 공백으로 나뉜 토막마다 본다
    (위치 찾기가 이웃 수를 한 상자로 묶는다)."""
    assert not _is_single_number([box(0, 0, "2026. 01. 01.", w=100)])
    assert not _is_single_number([box(0, 0, "9,494 1,390", w=80)])
    assert _is_single_number([box(0, 0, "5,025", w=40), box(50, 0, "4,454", w=40)])
    assert _is_single_number([box(0, 0, "(24.4)")])
    assert _is_number_line([box(0, 0, "9,494 1,390", w=80)]) and _is_number_line([box(0, 0, "2026. 01. 01.", w=100)])


def test_two_data_rows_in_one_grid_row_are_split():
    """한 격자 행에 선 없이 든 두 지역 행(숫자 상자가 줄마다 여럿)은 두 행으로 나눈다."""
    cells = [(0, c, 1, 1, x0, 0, x1, 20) for c, (x0, x1) in enumerate(((0, 100), (100, 260), (260, 420)))]
    cells += [(1, c, 1, 1, x0, 20, x1, 64) for c, (x0, x1) in enumerate(((0, 100), (100, 260), (260, 420)))]
    items = [box(10, 2, "구분", w=40), box(150, 2, "2019년", w=50), box(310, 2, "2020년", w=50)]
    items += [box(10, 24, "서울", w=30), box(105, 24, "5,025", w=40), box(155, 24, "4,454", w=40), box(205, 24, "369", w=30),
              box(265, 24, "4,022", w=40), box(315, 24, "3,502", w=40), box(365, 24, "7,749", w=40)]
    items += [box(10, 44, "부산", w=30), box(105, 44, "6,933", w=40), box(155, 44, "1,594", w=40), box(205, 44, "7,933", w=40),
              box(265, 44, "4,633", w=40), box(315, 44, "2,147", w=40), box(365, 44, "9,613", w=40)]
    assert texts_of(table_of(items, grid_of(2, 3, cells)))[1:] == [["서울", "5,025 4,454 369", "4,022 3,502 7,749"],
                                                                    ["부산", "6,933 1,594 7,933", "4,633 2,147 9,613"]]


def budget_band(columns, merged, texts):
    """재원·금액 두 열에만 국비/도비 진짜 가로선이 있고 나머지 merged열은 두 행에 걸친 예산표."""
    cells = [(0, c, 1, 1, 70 * c, 0, 70 * c + 70, 20) for c in range(columns)]
    cells += [(1, c, 2, 1, 70 * c, 20, 70 * c + 70, 90) for c in range(merged)]
    cells += [(r, c, 1, 1, 70 * c, top, 70 * c + 70, bottom) for r, (top, bottom) in ((1, (20, 55)), (2, (55, 90))) for c in range(merged, columns)]
    items = [box(70 * c + 5, 2, text, w=40) for c, text in enumerate(texts)]
    return grid_of(3, columns, cells), items


def test_years_in_one_merged_cell_keep_the_budget_rows():
    """병합 칸 하나에 대상 연도 세 줄이 있어도 국비·도비 두 행을 연도 행으로 바꾸지 않는다(총사업비가 한 연도에 붙었다)."""
    grid, items = budget_band(5, 3, ["사업명", "연도", "총액", "재원", "금액"])
    items += [box(5, 30, "하천", w=30), box(5, 50, "정비", w=30), box(75, 24, "2024", w=30), box(75, 44, "2025", w=30), box(75, 64, "2026", w=30),
              box(145, 44, "1,000", w=40), box(215, 30, "국비", w=30), box(285, 30, "600", w=30), box(215, 64, "도비", w=30), box(285, 64, "400", w=30)]
    assert spans_of(table_of(items, grid)) == [["사업명", "연도", "총액", "재원", "금액"],
                                                 ["하천 정비<2x1>", "2024 2025 2026<2x1>", "1,000<2x1>", "국비", "600"], ["도비", "400"]]


def test_number_wrapped_in_three_lines_keeps_the_budget_rows():
    """좁은 칸에 세 줄로 감긴 국비·도비 공통 수량(123,456,789)은 한 칸뿐이라 행 묶음을 합치지 않는다."""
    grid, items = budget_band(5, 3, ["사업", "수량", "단위", "재원", "금액"])
    items += [box(5, 24, "도로", w=40), box(5, 64, "포장", w=40), box(75, 24, "123,", w=30), box(75, 44, "456,", w=30), box(75, 64, "789", w=30),
              box(145, 44, "식"), box(215, 30, "국비", w=30), box(285, 30, "600", w=30), box(215, 64, "도비", w=30), box(285, 64, "400", w=30)]
    assert spans_of(table_of(items, grid)) == [["사업", "수량", "단위", "재원", "금액"],
                                                 ["도로 포장<2x1>", "123, 456, 789<2x1>", "식<2x1>", "국비", "600"], ["도비", "400"]]


def test_one_line_across_the_column_edge_does_not_spread_the_merged_cell():
    """두 열 병합 '재원 미구분' 칸에서 첫 줄 '1,234 (잠정)'만 열 경계 양쪽에 걸리면 줄마다 병합 칸으로 둔다(다음 줄 금액이 한 열로 갔다)."""
    cells = [(0, 0, 1, 1, 0, 0, 100, 20), (0, 1, 1, 1, 100, 0, 180, 20), (0, 2, 1, 1, 180, 0, 260, 20), (0, 3, 1, 1, 260, 0, 330, 20),
             (1, 0, 1, 1, 0, 20, 100, 90), (1, 1, 1, 2, 100, 20, 260, 90), (1, 3, 1, 1, 260, 20, 330, 90)]
    items = [box(10, 2, "구분", w=40), box(120, 2, "국비", w=40), box(200, 2, "도비", w=40), box(270, 2, "합계", w=40),
             box(10, 24, "총액", w=40), box(130, 24, "1,234", w=40), box(185, 24, "(잠정)", w=50), box(270, 24, "1,234", w=40),
             box(10, 44, "집행", w=40), box(200, 44, "800", w=30), box(270, 44, "800", w=30),
             box(10, 64, "잔액", w=40), box(200, 64, "434", w=30), box(270, 64, "434", w=30)]
    table = table_of(items, grid_of(2, 4, cells))
    assert spans_of(table) == [["구분", "국비", "도비", "합계"], ["총액", "1,234 (잠정)<1x2>", "1,234"], ["집행", "800<1x2>", "800"], ["잔액", "434<1x2>", "434"]]
    assert_well_formed(table, items)


def adverse_events_row(offset):
    """의약품 허가 표의 한 행: 왼쪽 칸은 분류 한 줄과 항목 세 줄, 숫자 두 칸은 세 줄이 세로 가운데 맞춤이라 항목 줄과 어긋난다.
    offset은 숫자 줄이 항목 줄(둘째 줄부터)보다 위에 놓인 화소 수다(글자 높이 16)."""
    cells = [(0, c, 1, 1, x0, 0, x1, 20) for c, (x0, x1) in enumerate(((0, 120), (120, 220), (220, 320)))]
    cells += [(1, c, 1, 1, x0, 20, x1, 110) for c, (x0, x1) in enumerate(((0, 120), (120, 220), (220, 320)))]
    items = [box(10, 2, "이상반응", w=60), box(130, 2, "투여군", w=50), box(230, 2, "대조군", w=50)]
    items += [box(10, 24 + 20 * k, text, w=80) for k, text in enumerate(("호흡기", "기침", "코피", "호흡곤란"))]
    for k, (left, right) in enumerate((("13 (13.1%)", "11 (11.2%)"), ("11 (11.1%)", "6 (6.1%)"), ("10 (10.1%)", "11 (11.2%)"))):
        y = 44 + 20 * k - offset
        items += [box(125, y, left, w=80), box(225, y, right, w=80)]
    return items, grid_of(2, 3, cells)


@pytest.mark.parametrize("offset", [10, 6])
def test_numbers_half_a_line_off_their_items_stay_one_row(offset):
    """숫자 줄이 항목 줄 사이(반 줄)나 항목 줄과 0.4줄쯤 어긋나면 어느 숫자 줄에도 높이가 맞는 글자가 없다. 행으로 나누면 숫자가
    위 항목과 짝지어졌으므로(벤치 v2 drug_label, 2026-11-26) 예전처럼 칸 글자를 이은 한 행으로 둔다."""
    items, grid = adverse_events_row(offset)
    assert texts_of(table_of(items, grid)) == [["이상반응", "투여군", "대조군"],
                                               ["호흡기 기침 코피 호흡곤란", "13 (13.1%) 11 (11.1%) 10 (10.1%)", "11 (11.2%) 6 (6.1%) 11 (11.2%)"]]


def test_year_rows_beside_a_vertical_group_name_still_split():
    """행 이름이 연도(숫자)이고 글자는 한 자씩 세로로 쓴 묶음 이름('중/위')뿐인 통계표는 세로 글자가 숫자 줄 사이에 놓여도
    쌓인 행으로 나눈다. 세로쓰기 칸은 행 이름이 아니라 높이 맞춤 판단에서 뺀다(벤치 v2 kostat_wide, 2026-11-26)."""
    cells = [(0, c, 1, 1, x0, 0, x1, 20) for c, (x0, x1) in enumerate(((0, 40), (40, 100), (100, 160), (160, 220)))]
    cells += [(1, c, 1, 1, x0, 20, x1, 90) for c, (x0, x1) in enumerate(((0, 40), (40, 100), (100, 160), (160, 220)))]
    items = [box(5, 2, "구분", w=30), box(50, 2, "연도", w=40), box(110, 2, "서울", w=40), box(170, 2, "부산", w=40),
             box(12, 34, "중", w=16), box(12, 54, "위", w=16)]
    for k, (year, left, right) in enumerate((("2020", "0.84", "0.64"), ("2035", "1.18", "0.94"), ("2050", "1.21", "0.98"))):
        y = 24 + 20 * k
        items += [box(50, y, year, w=40), box(110, y, left, w=30), box(170, y, right, w=30)]
    rows = texts_of(table_of(items, grid_of(2, 4, cells)))
    assert [row[1:] for row in rows if row[1].isdigit()] == [["2020", "0.84", "0.64"], ["2035", "1.18", "0.94"], ["2050", "1.21", "0.98"]]


def test_number_only_lines_between_aligned_names_still_split():
    """예산표처럼 괄호 금액만 있는 줄이 끼어도 사업명이 숫자와 같은 높이에 놓인 줄이 있으면 쌓인 행으로 나눈다."""
    cells = [(0, c, 1, 1, x0, 0, x1, 20) for c, (x0, x1) in enumerate(((0, 120), (120, 200), (200, 280)))]
    cells += [(1, c, 1, 1, x0, 20, x1, 90) for c, (x0, x1) in enumerate(((0, 120), (120, 200), (200, 280)))]
    items = [box(10, 2, "사업명", w=50), box(130, 2, "2023", w=40), box(210, 2, "2024", w=40),
             box(10, 24, "사업A", w=50), box(125, 24, "1,060.8", w=50), box(205, 24, "1,276.6", w=50),
             box(125, 44, "(1,134.9)", w=60), box(205, 44, "(1,286.6)", w=60),
             box(10, 64, "사업B", w=50), box(125, 64, "8.6", w=30), box(205, 64, "8.6", w=30)]
    assert texts_of(table_of(items, grid_of(2, 3, cells))) == [["사업명", "2023", "2024"], ["사업A", "1,060.8", "1,276.6"],
                                                               ["", "(1,134.9)", "(1,286.6)"], ["사업B", "8.6", "8.6"]]


@pytest.mark.parametrize("parts", [
    [["1,234", "(5.6%)"], ["2,345", "(7.8%)"], ["3,456", "(9.0%)"]],
    [["2026.", "11.", "24."], ["2026.", "11.", "25."], ["2026.", "12.", "01."]],
    [["042-", "123-", "4567"], ["042-", "234-", "5678"], ["042-", "345-", "6789"]],
])
def test_pieces_of_one_field_are_not_sub_columns(parts):
    """하위 열 머리글이 없는 칸에서 한 필드의 조각(금액·비율, 날짜, 전화번호)이 같은 자리에 되풀이돼도 열로 쪼개지 않는다.
    숫자 상자가 여럿인 줄이 세 줄 쌓였으므로 행은 나눈다."""
    cells = [(0, 0, 1, 1, 0, 0, 80, 20), (0, 1, 1, 1, 80, 0, 240, 20), (0, 2, 1, 1, 240, 0, 320, 20),
             (1, 0, 1, 1, 0, 20, 80, 90), (1, 1, 1, 1, 80, 20, 240, 90), (1, 2, 1, 1, 240, 20, 320, 90)]
    items = [box(10, 2, "구분", w=40), box(120, 2, "값", w=40), box(250, 2, "상태", w=40)]
    for k, line in enumerate(parts):
        items.append(box(10, 24 + 20 * k, LABELS[k], w=30))
        x = 90
        for part in line:
            items.append(box(x, 24 + 20 * k, part, w=8 * len(part)))
            x += 8 * len(part) + 6
        items.append(box(250, 24 + 20 * k, "완료", w=30))
    table = table_of(items, grid_of(2, 3, cells))
    assert texts_of(table) == [["구분", "값", "상태"]] + [[LABELS[k], " ".join(line), "완료"] for k, line in enumerate(parts)]
