"""열린 통계표: ㄱ자로 열린 칸 나누기, 공백 낀 숫자 줄, 쌓인 행의 병합 칸과 칸 안 하위 열(2026-11-26, 쌓이지 않은 행·단위 붙은 수 2026-11-27).
두 조각 ㄱ자 묶음 받기와 성긴 격자 버림(2026-11-27, 시안 kg4)도 여기서 본다.

모델 없이 표 선 격자(table_lines)와 표 조립(layout) 규칙만 검사한다.
"""
from collections import Counter
from dataclasses import replace

import numpy as np
import pytest

from screen_text import layout, table_lines
from screen_text.layout import (
    SUB_COLUMN_SHARE, Grid, GridCell, RecognizedBoxes, Table, TextBox, _LIST_NUMBER, _is_number_line, _is_single_number, build_blocks,
    plain_with_spans, to_html,
)
from screen_text.table_lines import OPEN_SHAPE_SHARE, _header_shape, _merged_cells, _open_spread_cells, _rectangles, find_grids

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


@pytest.mark.parametrize("labels, parts", [
    (["abcde", "fAAAg", "hAijk", "lmnop"], [(1, 1, 1, 3), (2, 1, 1, 1)]),       # 머리글 꼴이지만 표 중간에 있다
    (["AAbc", "Adef", "ghij", "klmn"], [(0, 0, 1, 2), (1, 0, 1, 1)]),           # 제목이 두 열뿐이다
    (["AAAb", "cAde", "fghi", "jklm"], [(0, 0, 1, 3), (1, 1, 1, 1)]),           # 터진 칸이 제목의 가운데 아래에 있다
    (["AAAb", "Acde", "Afgh", "ijkl", "mnop"], [(0, 0, 1, 3), (1, 0, 2, 1)]),   # 터진 칸이 두 행에 걸친다(계단 꼴)
])
def test_two_piece_open_cells_other_than_the_statistics_header_are_split(labels, parts):
    """머리글 꼴이 아닌 두 조각 ㄱ자 묶음도 받는다(2026-11-27, 시안 kg4. 2026-11-26에는 꼴 판정만으로 격자를 버렸다).
    기대: 격자를 버리지 않고(None 아님), 묶음은 두 조각으로 나뉘어 같은 묶음 번호 0을 달며, 나머지 칸은 -1이고 칸이 격자를
    빈틈없이 덮는다. 이 격자가 진짜 표인지(성긴지)는 상자가 있어야 알 수 있어 find_grids가 _sparse로 따로 본다."""
    rows, columns = len(labels), len(labels[0])
    assert len(members_of(labels, "A")) <= OPEN_SHAPE_SHARE * rows * columns
    assert not _header_shape(parts)
    cells = _merged_cells(rows, columns, *open_maps(labels))
    assert cells is not None
    assert sorted(cell[:4] for cell in cells if cell[4] >= 0) == parts
    assert {cell[4] for cell in cells if cell[4] >= 0} == {0}
    assert sorted(cell[:4] for cell in cells if cell[4] < 0) == sorted((r, c, 1, 1) for r, row in enumerate(labels) for c, name in enumerate(row) if name != "A")


@pytest.mark.parametrize("labels", [
    ["AAAA", "AbcA", "defg", "hijk", "lmno"],       # 조각이 셋이다(제목 아래 양쪽 끝이 다 터졌다)
    ["Abcde", "AAfgh", "iAAjk", "lmnop", "qrstu"],  # 계단이 두 번 꺾여 조각이 셋이다
    ["AAAbc", "Adefg", "hijkl"],                    # 두 조각이어도 격자가 세 행뿐이다(HEADER_MIN_ROWS)
])
def test_open_cells_in_three_pieces_or_in_a_short_grid_still_drop_the_grid(labels):
    """흐린 스캔·그래프에서 표 모양을 망친 가짜 묶음은 조각이 3~8개였다. 조각이 셋 이상이거나 격자가 HEADER_MIN_ROWS행보다 낮으면
    예전처럼 격자를 버린다(None). 모두 ㄱ자 칸이 OPEN_SHAPE_SHARE 안이라 꼴 판정만으로 버린다."""
    rows, columns = len(labels), len(labels[0])
    assert len(members_of(labels, "A")) <= OPEN_SHAPE_SHARE * rows * columns
    assert _merged_cells(rows, columns, *open_maps(labels)) is None


def test_open_cells_over_the_share_are_still_a_graph():
    """ㄱ자 칸이 격자의 큰 부분이면 그래프·그림의 선이라 예전처럼 격자를 버린다. 두 조각 묶음(맨 윗행 + 맨 왼쪽 열)도 같다."""
    assert 4 / 9 > OPEN_SHAPE_SHARE
    assert _merged_cells(3, 3, *open_maps(["AAA", "BCA", "DEF"])) is None
    assert 7 / 16 > OPEN_SHAPE_SHARE
    assert _merged_cells(4, 4, *open_maps(["AAAA", "Abcd", "Aefg", "Ahij"])) is None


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
    """수 둘을 한 상자로 묶은 줄('45 6')이 있어도 하위 열 머리글이 없으면(머리글이 '2023년' 한 상자) 칸을 쪼개지 않는다. 묶인 상자는 다른 줄의
    띠 자리로 나뉘지만(_unbundle_numbers) 한 칸 안에서 공백으로 다시 이어진다."""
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


def test_open_label_cells_that_are_not_a_header_keep_the_grid_from_an_image():
    """'구분' 칸 아래가 터지고 그 아래 행에서 0·1열 사이도 터진 ㄴ자 묶음은 머리글 꼴이 아니지만 두 조각이라 받는다(2026-11-27.
    예전에는 격자를 버렸다). 칸마다 상자가 하나씩이라 성기지 않다. '구분' 상자는 두 행 가운데(y=50)에 걸쳐 행부터 자른 자리를
    가로지르므로 열부터 자른다(2026-11-28, _cut_along_text). 기대: 4행 4열 격자, '구분'이 두 행 병합 칸(0,0, 2행)이고 1행 1열이
    따로인 두 조각이 같은 묶음 번호 0, 나머지는 -1, 이 격자는 글자 읽기에 넘기지 않는다(engine._reading_grids). 같은 자리에 선을
    그으면 직사각형 칸만 남아 묶음 번호는 모두 -1이고 읽기에도 넘긴다."""
    from screen_text import engine
    image, boxes = open_label_table()
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(4, 4)]
    pieces = {(cell.row, cell.column, cell.row_span, cell.column_span): cell.piece for cell in grids[0].cells}
    assert pieces[0, 0, 2, 1] == pieces[1, 1, 1, 1] == 0 and sum(piece >= 0 for piece in pieces.values()) == 2
    assert engine._reading_grids(grids) == []
    image, boxes = open_label_table(line_under_label=True)
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(4, 4)] and all(cell.piece == -1 for cell in grids[0].cells)
    assert engine._reading_grids(grids) == grids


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


# ---------- 두 조각 ㄱ자 받기와 성긴 격자 버림(2026-11-27, 시안 kg4) ----------

def boxes_and_items(image, cells):
    """[((왼, 오), (위, 아래), 글자)] 칸 안 가운데에 글자 상자를 놓고 상자 왼쪽에 글자 획 하나를 그린다."""
    boxes, items = [], []
    for (x0, x1), (y0, y1), text in cells:
        width = 12 * len(text)
        left = (x0 + x1) // 2 - width // 2
        box = (left, y0 + 8, left + width, y1 - 8)
        boxes.append(box)
        items.append(TextBox(box[0], box[1], box[2] - box[0], box[3] - box[1], text, .99))
        image[box[1] + 2:box[3] - 2, box[0] + 2:box[0] + 4] = 0
    return boxes, items


def step_table():
    """계단 꼴(들여쓴 하위 항목) 5행 4열 표의 그림, 상자, 글자 상자. '합계' 칸(0·1열) 아래로 0열이 비고 하위 항목 둘은 1열에 들여 썼다.

    하위 항목 위 가로선은 1열부터 긋고 0·1열 사이 세로선은 하위 항목 두 행에만 있어 '합계' 칸과 그 아래 빈 0열이 두 조각 ㄱ자
    묶음이 된다(맨 윗행이 아니라 머리글 꼴이 아니다)."""
    image = np.full((200, 340, 3), 255, np.uint8)
    for y in (20, 50, 140, 170):
        image[y, 20:321] = 0
    for y in (80, 110):
        image[y, 60:321] = 0
    for x in (20, 160, 240, 320):
        image[20:171, x] = 0
    image[80:141, 60] = 0
    boxes, items = boxes_and_items(image, [
        ((20, 160), (20, 50), "구분"), ((160, 240), (20, 50), "2023"), ((240, 320), (20, 50), "2024"),
        ((20, 160), (50, 80), "합계"), ((160, 240), (50, 80), "10"), ((240, 320), (50, 80), "20"),
        ((60, 160), (80, 110), "가 사업"), ((160, 240), (80, 110), "4"), ((240, 320), (80, 110), "8"),
        ((60, 160), (110, 140), "나 사업"), ((160, 240), (110, 140), "6"), ((240, 320), (110, 140), "12"),
        ((20, 160), (140, 170), "기타"), ((160, 240), (140, 170), "1"), ((240, 320), (140, 170), "2")])
    return image, boxes, items


def test_step_shaped_sub_items_keep_the_grid():
    """계단 꼴 표는 예전에 ㄱ자 칸 하나로 격자를 버려 글자 위치 규칙이 표를 맡았다. 이제 격자를 받는다.
    기대: 5행 4열 격자, '합계'(1행 0~1열)와 그 아래 빈 0열(2~3행)이 묶음 번호 0의 두 조각이고 나머지는 -1이다.
    HTML은 '합계'가 두 열에 걸치고 빈 0열이 하위 항목 두 행에 걸치며 모든 글자가 정확히 한 번 나온다."""
    image, boxes, items = step_table()
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(5, 4)]
    spans = {(cell.row, cell.column): (cell.row_span, cell.column_span, cell.piece) for cell in grids[0].cells}
    assert spans[1, 0] == (1, 2, 0) and spans[2, 0] == (2, 1, 0)
    assert spans[0, 0] == spans[4, 0] == (1, 2, -1)
    assert sum(piece >= 0 for _, _, piece in spans.values()) == 2
    table = table_of(items, grids[0])
    assert_well_formed(table, items)
    assert to_html([table]) == ('<html><body><table border="1" cellspacing="0" cellpadding="2">'
                                '<tr><td colspan="2">구분</td><td>2023</td><td>2024</td></tr>'
                                '<tr><td colspan="2">합계</td><td>10</td><td>20</td></tr>'
                                '<tr><td rowspan="2"></td><td>가 사업</td><td>4</td><td>8</td></tr><tr><td>나 사업</td><td>6</td><td>12</td></tr>'
                                '<tr><td colspan="2">기타</td><td>1</td><td>2</td></tr></table></body></html>')


def test_new_open_shape_grids_are_left_out_of_the_reading():
    """새로 받은 두 조각 ㄱ자 격자도 머리글 꼴 격자처럼 표 모양에만 쓰고 글자 읽기에는 넘기지 않는다(engine._reading_grids).
    그래서 글자 읽기(칸 맞춤 자르기·빈 칸 표시·글머리·칸 표시)는 그 격자를 버리던 때와 같다. 같은 그림에서 하위 항목 위 가로선을
    0열까지 그으면 직사각형 칸만 남아 읽기에 넘긴다."""
    from screen_text import engine
    image, boxes, _ = step_table()
    grids = find_grids(image, boxes)
    assert grids and any(cell.piece >= 0 for cell in grids[0].cells)
    assert not _header_shape(list(table_lines._open_groups(grids[0]).values())[0])
    assert engine._reading_grids(grids) == []
    for y in (80, 110):
        image[y, 20:61] = 0
    image[50:141, 60] = 0
    closed = find_grids(image, boxes)
    assert closed and all(cell.piece == -1 for cell in closed[0].cells)
    assert engine._reading_grids(closed) == closed


def excel_sheet(letters=True, columns=5, rows=7, width=64, letter=(10, 5), cut_top=0):
    """엑셀 화면 꼴 (rows+1)행 (columns+1)열 그림, 상자, 글자 상자. 열 머리 띠(맨 윗행)와 행 머리 띠(맨 왼쪽 열)는 구분선이 잡히지
    않아 둘이 두 조각 ㄱ자 묶음 하나(맨 윗행 + 맨 왼쪽 열)가 된다. letters면 열 머리 칸에 'A B C …'를 한 칸씩 띄어 놓고(상자 폭·
    위아래 여백 letter), 아니면 제목 한 덩어리를 놓는다. 행 머리 칸에는 '1'~, 본문 칸마다 수 하나다(좁은 열에서도 칸 안).
    cut_top이면 위 끝 가로선이 없고 바깥 세로선이 열 머리 띠 위에서 cut_top 아래부터 잡힌다(_clear_top이 맡는 꼴)."""
    left, top, label, height = 20, 20, 40, 24
    xs = [left] + [left + label + width * k for k in range(columns + 1)]
    ys = [top + height * k for k in range(rows + 2)]
    image = np.full((ys[-1] + 30, xs[-1] + 30, 3), 255, np.uint8)
    if not cut_top:
        image[ys[0], xs[0]:xs[-1] + 1] = 0
    image[ys[-1], xs[0]:xs[-1] + 1] = 0
    for y in ys[1:-1]:
        image[y, xs[1]:xs[-1] + 1] = 0     # 행 머리 띠 안에는 가로선이 없다
    for x in (xs[0], xs[-1]):
        image[ys[0] + cut_top:ys[-1] + 1, x] = 0
    for x in xs[1:-1]:
        image[ys[1]:ys[-1] + 1, x] = 0     # 열 머리 띠 안에는 세로선이 없다
    boxes, items = [], []

    def put(x0, y0, x1, y1, text):
        boxes.append((x0, y0, x1, y1))
        items.append(TextBox(x0, y0, x1 - x0, y1 - y0, text, .99))
        image[y0 + 2:y1 - 2, x0 + 2:x0 + 4] = 0

    if letters:
        for k, name in enumerate("ABCDEFGHIJKL"[:columns]):
            middle = (xs[k + 1] + xs[k + 2]) // 2
            put(middle - letter[0] // 2, ys[0] + letter[1], middle + letter[0] // 2, ys[1] - letter[1], name)
    else:
        put(xs[1] + 40, ys[0] + 5, xs[1] + 200, ys[1] - 5, "2024년 시도별 현황")
    for r in range(rows):
        y0, y1 = ys[r + 1] + 5, ys[r + 2] - 5
        put(xs[0] + 14, y0, xs[0] + 26, y1, str(r + 1))
        for c in range(columns):
            put(xs[c + 1] + min(8, width // 6), y0, xs[c + 1] + min(40, width - 6), y1, str(10 * r + c))
    return image, boxes, items


def test_excel_row_and_column_header_bands_are_a_sparse_grid(monkeypatch):
    """엑셀 행·열 머리 띠가 만든 두 조각 ㄱ자 격자는 진짜 표가 아니다(시안에서 29종 엑셀 머리 띠 그림 6장이 나빠졌다).
    기대: 열 머리 칸 한 줄에 상자 다섯이 상자 높이보다 넓게 떨어져 성긴 격자라 버린다(격자 없음). 놓친 선 자리 판정(_lost_line,
    2026-11-28)만 꺼도 버리고, 성긴 판정만 꺼도 버리며(열 머리 글자가 열마다 하나, 행 번호가 행마다 하나), 둘 다 끄면 8행 6열 격자가
    생기므로 버린 까닭은 그 둘이다. 맨 윗행이 제목 한 덩어리면 성기지 않지만 행 번호가 행마다 하나라 _lost_line이 버린다."""
    sparse, lost = table_lines._sparse, table_lines._lost_line
    image, boxes, _ = excel_sheet()
    assert find_grids(image, boxes) == []
    monkeypatch.setattr(table_lines, "_lost_line", lambda grid, boxes: False)
    assert find_grids(image, boxes) == []
    monkeypatch.undo()
    monkeypatch.setattr(table_lines, "_sparse", lambda grid, boxes: False)
    assert find_grids(image, boxes) == []
    monkeypatch.setattr(table_lines, "_lost_line", lambda grid, boxes: False)
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(8, 6)]
    assert sorted((cell.row, cell.column, cell.row_span, cell.column_span) for cell in grids[0].cells if cell.piece >= 0) == [(0, 0, 1, 6), (1, 0, 7, 1)]
    assert sparse(grids[0], boxes) and lost(grids[0], boxes)
    image, boxes, _ = excel_sheet(letters=False)
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(8, 6)]
    assert sum(cell.piece >= 0 for cell in grids[0].cells) == 2
    assert not sparse(grids[0], boxes) and lost(grids[0], boxes)
    monkeypatch.undo()
    assert find_grids(image, boxes) == []


def test_statistics_header_grids_are_not_checked_for_sparse_lines():
    """머리글 꼴 ㄱ자 묶음만 든 격자에는 성긴 판정을 걸지 않는다(2026-11-26부터 받던 대로, 결과를 바꾸지 않는다).
    기대: 본문 '가' 칸에 서로 떨어진 상자 셋을 넣어 그 칸이 성겨도(_scattered) 4행 4열 격자를 받고 머리글 묶음 번호도 그대로다."""
    image, boxes, _ = statistics_header()
    assert (28, 87, 92, 103) in boxes
    boxes = [box for box in boxes if box != (28, 87, 92, 103)] + [(26, 87, 36, 103), (54, 87, 64, 103), (82, 87, 92, 103)]
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(4, 4)]
    assert table_lines._scattered(grids[0], boxes) and not table_lines._sparse(grids[0], boxes)
    pieces = {(cell.row, cell.column): cell.piece for cell in grids[0].cells}
    assert pieces[0, 1] == pieces[1, 1] == 0 and sum(piece >= 0 for piece in pieces.values()) == 2


def lattice_grid(labels, width=60, height=30):
    """묶음 이름을 쓴 행 목록으로 _grid와 같은 꼴의 격자를 만든다(칸 왼·위는 선 다음 화소, 오른·아래는 다음 선)."""
    rows, columns = len(labels), len(labels[0])
    merged = _merged_cells(rows, columns, *open_maps(labels))
    cells = tuple(GridCell(r, c, rs, cs, c * width + 1, r * height + 1, (c + cs) * width, (r + rs) * height, piece) for r, c, rs, cs, piece in sorted(merged))
    return Grid(rows, columns, cells, 0, 0, columns * width, rows * height)


SCATTERED = [(2, 8, 8, 24), (26, 8, 32, 24), (50, 8, 56, 24)]   # 한 칸(60×30) 안의 한 줄 상자 셋, 틈 18·18(높이 16) → 세 토막
SPACED = [(4, 8, 14, 24), (34, 8, 44, 24), (52, 8, 58, 24)]      # 같은 칸 한 줄 상자 셋, 틈 20·8 → 두 토막


def test_sparse_needs_an_open_group_other_than_the_statistics_header():
    """성긴 판정은 머리글 꼴이 아닌 ㄱ자 묶음이 든 격자에만 건다. 기대: 묶음 없는 격자·머리글 꼴만 든 격자는 성긴 칸이 있어도
    False, 새로 받은 꼴(계단)이 든 격자는 성긴 칸이 있을 때만 True다. 성김: 틈이 그 줄 상자 높이(16) 이상인 토막이 셋 이상."""
    plain = lattice_grid(["abcd", "efgh", "ijkl", "mnop"])
    header = lattice_grid(["aBBB", "aBcd", "efgh", "ijkl"])
    step = lattice_grid(["abcd", "EEfg", "Ehij", "Eklm"])
    sparse = [(x0, y0 + 90, x1, y1 + 90) for x0, y0, x1, y1 in SCATTERED]   # 3행 0열 칸
    dense = [(x0, y0 + 90, x1, y1 + 90) for x0, y0, x1, y1 in SPACED]
    assert all(table_lines._scattered(grid, sparse) for grid in (plain, header, step))
    assert not table_lines._sparse(plain, sparse) and not table_lines._sparse(header, sparse)
    assert table_lines._sparse(step, sparse) and not table_lines._sparse(step, dense)
    assert not table_lines._sparse(step, sparse[:2]) and not table_lines._sparse(step, [])


def scattered_by_scanning(grid, boxes):
    """색인 없이 칸마다 모든 상자를 훑는 판(시안 kg4의 _sparse 본문에 틈 재기만 고친 것). table_lines._scattered와 결과가 같아야 한다.
    틈은 다음 상자 왼쪽 끝과 지금까지 놓인 상자들의 오른쪽 끝 최댓값 사이다(2026-11-28, 긴 상자 안에 겹친 작은 상자는 틈이 아니다)."""
    for cell in grid.cells:
        inside = sorted((box for box in boxes if cell.left <= (box[0] + box[2]) / 2 <= cell.right and cell.top <= (box[1] + box[3]) / 2 <= cell.bottom),
                        key=lambda box: ((box[1] + box[3]) / 2, box[0]))
        lines = []
        for box in inside:
            middle, height = (box[1] + box[3]) / 2, box[3] - box[1]
            if lines and abs(middle - lines[-1][0]) <= 0.5 * height:
                lines[-1][1].append(box)
            else:
                lines.append((middle, [box]))
        for _, line in lines:
            line.sort()
            height = sorted(box[3] - box[1] for box in line)[len(line) // 2]
            pieces, reach = 1, line[0][2]
            for box in line[1:]:
                pieces += box[0] - reach >= height
                reach = max(reach, box[2])
            if pieces >= 3:
                return True
    return False


def box_layouts(rows, columns, width=60, height=30):
    """격자 크기에 맞춘 정해진 상자 배치 {이름: 상자 목록}(무작위 없음)."""
    cells = [(r, c) for r in range(rows) for c in range(columns)]
    layouts = {
        "칸마다 하나": [(c * width + 20, r * height + 8, c * width + 40, r * height + 24) for r, c in cells],
        "맨 윗행 칸마다 성긴 셋": [(c * width + x0, y0, c * width + x1, y1) for c in range(columns) for x0, y0, x1, y1 in SCATTERED],
        "맨 아래행 칸마다 두 토막": [(c * width + x0, (rows - 1) * height + y0, c * width + x1, (rows - 1) * height + y1)
                                     for c in range(columns) for x0, y0, x1, y1 in SPACED],
        "붙은 낱말": [(c * width + 2 + 12 * k, r * height + 8, c * width + 12 + 12 * k, r * height + 24) for r, c in cells for k in range(4)],
        "두 줄 칸": [(c * width + 2 + 20 * k, r * height + 2 + 13 * line, c * width + 12 + 20 * k, r * height + 12 + 13 * line)
                     for r, c in cells[::2] for line in range(2) for k in range(3)],
        "칸 경계·선 위 가운데": [(c * width - 4 + d, r * height + 8, c * width + 6 + d, r * height + 24) for r, c in cells for d in (-1, 0, 1, 2)],
        "왼·오른 끝에 가운데가 닿은 셋": [(c * width + x - 3, 8, c * width + x + 3, 24) for c in range(columns) for x in (1, width // 2, width)],
        "위 끝에 가운데가 닿은 줄": [(x0, r * height + 1 - 8, x1, r * height + 1 + 8) for r in range(rows) for x0, _, x1, _ in SCATTERED],
        "아래 끝에 가운데가 닿은 줄": [(x0, (r + 1) * height - 8, x1, (r + 1) * height + 8) for r in range(rows) for x0, _, x1, _ in SCATTERED],
        "반 화소 좌표": [(c * width + 4.5 + 19.5 * k, r * height + 7.5, c * width + 13.5 + 19.5 * k, r * height + 23.5) for r, c in cells[1::3] for k in range(3)],
        "겹친 상자·같은 상자": [(c * width + 10, r * height + 8, c * width + 30, r * height + 24) for r, c in cells for _ in range(2)]
                               + [(c * width + 25, r * height + 6, c * width + 45, r * height + 26) for r, c in cells],
        "긴 상자 안 작은 상자 셋": [(c * width + x0, r * height + 8, c * width + x1, r * height + 24) for r, c in cells
                                    for x0, x1 in ((2, 58), (6, 12), (26, 32), (46, 52))],
        "긴 상자 안 둘 + 떨어진 하나": [(c * width + x0, r * height + 8, c * width + x1, r * height + 24) for r, c in cells
                                       for x0, x1 in ((2, 30), (4, 10), (20, 26), (48, 56))],
        "격자 밖": [(-30, -20, -10, -4), (columns * width + 5, 8, columns * width + 25, 24), (5, rows * height + 5, 25, rows * height + 21)],
        "흩어진 상자": [((k * 37) % (columns * width), (k * 53) % (rows * height), (k * 37) % (columns * width) + 4 + k % 23,
                         (k * 53) % (rows * height) + (8, 12, 16, 20)[k % 4]) for k in range(80)],
    }
    return layouts


@pytest.mark.parametrize("labels", [
    ["abcd", "efgh", "ijkl", "mnop"],               # 묶음 없음
    ["aBBB", "aBcd", "efgh", "ijkl"],               # 머리글 꼴
    ["abcd", "EEfg", "Ehij", "Eklm"],               # 계단 꼴
    ["AAAAA", "Abcde", "Afghi", "jklmn", "opqrs"],  # 맨 윗행 + 맨 왼쪽 열(엑셀 머리 띠)
    ["abbc", "dbbe", "fghi", "jjjk"],               # 직사각형 병합만
])
def test_indexed_scatter_check_matches_scanning_every_box(labels):
    """색인 판(_scattered)이 칸마다 모든 상자를 훑는 판과 같은 답을 낸다. 정해진 상자 배치마다 견주고, 배치 가운데 성긴 것과
    성기지 않은 것이 모두 있다(빈 견줌이 아니다)."""
    grid = lattice_grid(labels)
    answers = {}
    for name, boxes in box_layouts(grid.rows, grid.columns).items():
        answers[name] = table_lines._scattered(grid, boxes)
        assert answers[name] == scattered_by_scanning(grid, boxes), name
        assert table_lines._scattered(grid, boxes[::-1]) == scattered_by_scanning(grid, boxes[::-1]), name
    assert set(answers.values()) == {True, False}


def test_indexed_scatter_check_keeps_the_box_order_of_a_cell():
    """같은 (가운데 높이, 왼쪽)의 두 상자는 원래 순서대로 줄에 들어간다. 높이가 다르면 순서에 따라 줄이 갈려 답이 바뀌므로 색인 판도
    칸마다 훑는 판처럼 원래 순서를 지켜야 한다. 기대: B가 C보다 앞이면 A·B·D가 한 줄 세 토막(True), 뒤면 두 줄로 갈려 False."""
    grid = Grid(1, 1, (GridCell(0, 0, 1, 1, 0, 0, 100, 100),), 0, 0, 100, 100)
    a, b, c, d = (0, 0, 10, 20), (30, 4, 40, 28), (30, 12, 50, 20), (60, 0, 70, 20)
    assert table_lines._scattered(grid, [a, b, c, d]) is scattered_by_scanning(grid, [a, b, c, d]) is True
    assert table_lines._scattered(grid, [a, c, b, d]) is scattered_by_scanning(grid, [a, c, b, d]) is False


# ---------- 두 조각 ㄱ자 받기 검토 뒤 수정(2026-11-28, Codex·Claude 검토 재현) ----------

def test_small_boxes_inside_a_long_box_are_not_gaps():
    """긴 상자 안에 겹친 작은 상자 사이는 틈이 아니다. 틈은 지금까지 놓인 상자의 오른쪽 끝 최댓값부터 잰다(Codex 중요 3).
    기대: 덮인 범위가 이어진 줄은 한 토막이고, 계단 표의 '가 사업' 칸이 그 꼴이어도 격자를 받는다(고치기 전에는 세 토막이라 버렸다)."""
    line = [(62, 87, 150, 103), (66, 87, 72, 103), (94, 87, 100, 103), (122, 87, 128, 103)]
    assert table_lines._line_pieces(line) == 1
    assert table_lines._line_pieces([(0, 0, 10, 16), (5, 0, 40, 16), (60, 0, 70, 16)]) == 2
    image, boxes, items = step_table()
    boxes = [box for box, item in zip(boxes, items) if item.text != "가 사업"] + line
    assert len(boxes) == 18
    assert [(grid.rows, grid.columns) for grid in find_grids(image, boxes)] == [(5, 4)]


def faint_schedule(blank=(), faint=246):
    """4×4 일정표(80×30 칸, 선 밝기 150)의 그림·상자·글자 상자. 둘째 행 0·1열 사이 세로 경계와 (1,0)·(2,0) 사이 가로 경계만
    faint 밝기라 선으로 잡히지 않는다(Codex 중요 1). blank의 칸에는 글자를 두지 않는다."""
    xs, ys = (20, 100, 180, 260, 340), (20, 50, 80, 110, 140)
    texts = [("구분", "월", "화", "수"), ("오전", "교육", "회의", "출장"), ("오후", "보고", "점검", "휴가"), ("야간", "당직", "순찰", "대기")]
    image = np.full((160, 360, 3), 255, np.uint8)
    for y in ys:
        image[y, xs[0]:xs[-1] + 1] = 150
    for x in xs:
        image[ys[0]:ys[-1] + 1, x] = 150
    image[ys[2], xs[0] + 1:xs[1]] = faint
    image[ys[1] + 1:ys[2], xs[1]] = faint
    cells = [((xs[c], xs[c + 1]), (ys[r], ys[r + 1]), texts[r][c]) for r in range(4) for c in range(4) if (r, c) not in blank]
    return (image, *boxes_and_items(image, cells))


@pytest.mark.parametrize("blank", [(), ((2, 0),)])
def test_cells_joined_by_a_missed_faint_line_drop_the_grid(blank, monkeypatch):
    """흐린 선 둘을 놓쳐 '오전'·'교육'·(그 아래 칸)이 두 조각 ㄱ자 묶음이 되면, 두 열 조각에 상자가 열마다 하나씩 놓여 선이 있어야
    할 자리가 보인다(_lost_line). 기대: 격자를 버려 예전처럼 두 낱말이 다른 칸에 남는다. 그 판정만 끄면 두 칸이 colspan=2 한 칸이
    된다(고치기 전의 결과)."""
    image, boxes, items = faint_schedule(blank)
    assert find_grids(image, boxes) == []
    assert "오전\t교육" in layout.to_tsv(build_blocks(RecognizedBoxes(items, [])))
    monkeypatch.setattr(table_lines, "_lost_line", lambda grid, boxes: False)
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(4, 4)]
    assert sorted((cell.row, cell.column, cell.row_span, cell.column_span) for cell in grids[0].cells if cell.piece >= 0) == [(1, 0, 1, 2), (2, 0, 1, 1)]
    assert '<td colspan="2">오전 교육</td>' in to_html(build_blocks(RecognizedBoxes(items, grids)))


def test_narrow_excel_columns_drop_the_grid(monkeypatch):
    """열 폭 26px 엑셀은 열 머리 글자 틈(14)이 상자 높이(18)보다 작아 성긴 판정(_sparse)을 빠져나간다(Claude 중요 1a, 실제 위치 찾기로
    잰 꼴). 기대: 열 머리 글자가 열마다 하나, 행 번호가 행마다 하나라 _lost_line이 버린다. 그 판정만 끄면 11행 11열 격자가 생긴다."""
    image, boxes, _ = excel_sheet(columns=10, rows=10, width=26, letter=(12, 3))
    assert find_grids(image, boxes) == []
    monkeypatch.setattr(table_lines, "_lost_line", lambda grid, boxes: False)
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(11, 11)]
    assert not table_lines._sparse(grids[0], boxes)


def test_sparse_check_sees_header_letters_above_a_cut_top(monkeypatch):
    """엑셀 열 머리 띠의 위 끝 선이 없고 바깥 세로선이 머리 글자 아래(14px)부터 잡히면 _grid의 격자 위 끝이 글자 가운데보다 아래다.
    성긴 판정은 _clear_top이 위 끝을 올린 뒤에 봐야 그 글자를 센다(Claude 중요 1b). 기대: _lost_line을 꺼도 _sparse가 버린다.
    _clear_top을 건너뛰면(고치기 전처럼 위 끝을 올리기 전에 보면) 격자를 받는다."""
    image, boxes, _ = excel_sheet(cut_top=14)
    assert find_grids(image, boxes) == []
    monkeypatch.setattr(table_lines, "_lost_line", lambda grid, boxes: False)
    assert find_grids(image, boxes) == []
    monkeypatch.setattr(table_lines, "_clear_top", lambda grid, boxes, horizontal, margin: grid)
    assert [(grid.rows, grid.columns) for grid in find_grids(image, boxes)] == [(8, 6)]


def test_sparse_check_runs_before_spread_cells_are_split(monkeypatch):
    """성긴 판정은 _open_spread_cells가 칸을 나누기 전에 본다(Codex 의견). 엑셀 머리 띠의 빈 왼쪽 위 칸에 상자를 하나 더하면 열 머리
    여섯 칸에 상자가 하나씩이라 _open_spread_cells가 머리 띠를 여섯 칸으로 나누고, 나눈 칸은 성기지 않다. 기대: _lost_line을 꺼도
    격자를 버린다. 성긴 판정까지 끄면 나뉜 격자가 나오고, 그 격자에는 성긴 칸이 없다(나눈 뒤에 보면 받았을 것이다)."""
    sparse = table_lines._sparse
    image, boxes, _ = excel_sheet()
    boxes = boxes + [(35, 25, 45, 39)]
    monkeypatch.setattr(table_lines, "_lost_line", lambda grid, boxes: False)
    assert find_grids(image, boxes) == []
    monkeypatch.setattr(table_lines, "_sparse", lambda grid, boxes: False)
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(8, 6)]
    assert sum(cell.row == 0 for cell in grids[0].cells) == 6 and not sparse(grids[0], boxes)


def nested_tables(inner, outer_ink=150, faint=246, blank=()):
    """한 칸(3행 3열)을 넓힌 일정표 안에 표를 하나 넣은 그림·상자·글자 상자(Codex 중요 2). inner: 'header'(통계표 머리글 꼴,
    '구분·2023년·계·남·가·1·나·4') 또는 'approval'(2×2 결재란 '담당 승인 김 박'). faint가 outer_ink면 바깥 격자도 직사각형 칸뿐이다.
    blank의 바깥 칸에는 글자를 두지 않는다."""
    xs, ys = (20, 100, 180, 260, 600), (20, 50, 80, 110, 300)
    texts = [("구분", "월", "화", "수"), ("오전", "교육", "회의", "출장"), ("오후", "보고", "점검", "휴가"), ("야간", "당직", "순찰", None)]
    image = np.full((320, 620, 3), 255, np.uint8)
    for y in ys:
        image[y, xs[0]:xs[-1] + 1] = outer_ink
    for x in xs:
        image[ys[0]:ys[-1] + 1, x] = outer_ink
    image[ys[2], xs[0] + 1:xs[1]] = faint
    image[ys[1] + 1:ys[2], xs[1]] = faint
    cells = [((xs[c], xs[c + 1]), (ys[r], ys[r + 1]), texts[r][c]) for r in range(4) for c in range(4) if texts[r][c] and (r, c) not in blank]
    if inner == "header":
        dx, dy = 270, 120
        for y in (20, 80, 110, 140):
            image[y + dy, 20 + dx:281 + dx] = 0
        image[50 + dy, 160 + dx:281 + dx] = 0
        for x in (20, 100, 280):
            image[20 + dy:141 + dy, x + dx] = 0
        for x in (160, 220):
            image[50 + dy:141 + dy, x + dx] = 0
        cells += [((x0 + dx, x1 + dx), (y0 + dy, y1 + dy), text) for (x0, x1), (y0, y1), text in (
            ((20, 100), (20, 80), "구분"), ((100, 280), (20, 50), "2023년"), ((100, 160), (50, 80), "계"), ((160, 220), (50, 80), "남"),
            ((20, 100), (80, 110), "가"), ((100, 160), (80, 110), "1"), ((20, 100), (110, 140), "나"), ((100, 160), (110, 140), "4"))]
    else:
        x0, y0 = 300, 150
        for y in (y0, y0 + 30, y0 + 70):
            image[y, x0:x0 + 161] = 0
        for x in (x0, x0 + 80, x0 + 160):
            image[y0:y0 + 71, x] = 0
        cells += [((x0, x0 + 80), (y0, y0 + 30), "담당"), ((x0 + 80, x0 + 160), (y0, y0 + 30), "승인"),
                  ((x0, x0 + 80), (y0 + 30, y0 + 70), "김"), ((x0 + 80, x0 + 160), (y0 + 30, y0 + 70), "박")]
    return (image, *boxes_and_items(image, cells))


@pytest.mark.parametrize("inner, size", [("header", (4, 4)), ("approval", (2, 2))])
@pytest.mark.parametrize("blank", [(), ((1, 1),)])
def test_new_open_outer_grid_does_not_swallow_an_inner_table(inner, size, blank, monkeypatch):
    """새로 받은 꼴(머리글 꼴 아님)의 바깥 격자가 안에 다른 격자를 품으면 바깥 격자를 받지 않는다(_holds_grid). layout은 상자를
    먼저 만난 바깥 격자에 넣어 안쪽 통계표 머리글·결재란이 한 칸으로 뭉개졌다(Codex 중요 2). 기대: 안쪽 격자만 남아 그 표의 병합이
    그대로다. Codex 재현 그대로(blank 없음)는 '오전'·'교육'이 열마다 하나라 _lost_line도 바깥 격자를 버리고, '교육'을 빼면(blank)
    _holds_grid만 버린다. 그 판정을 끄면 안쪽 글자가 바깥 한 칸에 뭉친다. 바깥 격자가 직사각형 칸뿐이면 예전(2026-11-26)에도 둘 다
    받았고 이번 수정 범위가 아니라 그대로 둘 다 나온다."""
    image, boxes, items = nested_tables(inner, blank=blank)
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [size]
    html = to_html(build_blocks(RecognizedBoxes(items, grids)))
    if inner == "header":
        assert '<td rowspan="2">구분</td><td colspan="3">2023년</td>' in html
    else:
        assert "<tr><td>담당</td><td>승인</td></tr><tr><td>김</td><td>박</td></tr>" in html
    if blank:
        monkeypatch.setattr(table_lines, "_holds_grid", lambda grid, grids: False)
        grids = find_grids(image, boxes)
        assert sorted((grid.rows, grid.columns) for grid in grids) == sorted([(4, 4), size]) and grids[0].rows == 4
        assert ("<td>2023년 구분 계 남 가 1 나 4</td>" if inner == "header" else "<td>담당 승인 김 박</td>") in to_html(build_blocks(RecognizedBoxes(items, grids)))
        monkeypatch.undo()
    image, boxes, _ = nested_tables(inner, faint=150, blank=blank)
    assert sorted((grid.rows, grid.columns) for grid in find_grids(image, boxes)) == sorted([(4, 4), size])


def budget_table(missing_row):
    """예산 표 5행 4열: '인건비'·'운영비'가 0열 두 행 병합 칸이고, 0·1열 사이 세로선이 missing_row 행에서만 끊겼다(Claude 사소 1).
    None이면 끊긴 곳이 없다."""
    xs, ys = (20, 120, 220, 300, 380), (20, 50, 80, 110, 140, 170)
    image = np.full((190, 400, 3), 255, np.uint8)
    for y in (20, 50, 110, 170):
        image[y, xs[0]:xs[-1] + 1] = 0
    for y in (80, 140):
        image[y, xs[1]:xs[-1] + 1] = 0      # 병합 칸 '인건비'·'운영비' 가운데로는 선이 없다
    for k, x in enumerate(xs):
        image[ys[0]:ys[-1] + 1, x] = 0
        if k == 1 and missing_row is not None:
            image[ys[missing_row] + 1:ys[missing_row + 1], x] = 255
    rows = [("구분", "항목", "예산", "집행"), (None, "기본급", "100", "90"), (None, "수당", "50", "40"),
            (None, "사무용품", "10", "8"), (None, "여비", "20", "15")]
    cells = [((xs[c], xs[c + 1]), (ys[r], ys[r + 1]), text) for r, row in enumerate(rows) for c, text in enumerate(row) if text]
    cells += [((xs[0], xs[1]), (ys[1], ys[3]), "인건비"), ((xs[0], xs[1]), (ys[3], ys[5]), "운영비")]
    return (image, *boxes_and_items(image, cells))


@pytest.mark.parametrize("missing_row", [1, 2, 3])
def test_merged_label_beside_a_broken_vertical_line_is_cut_by_columns(missing_row):
    """두 행 병합 칸 옆 세로선이 한 행에서 끊기면 ㄴ자 두 조각 묶음이다. 병합 칸 글자는 두 행 가운데라 행부터 자른 자리를 가로지르므로
    열부터 자른다(_cut_along_text). 기대: 선이 다 있는 표와 같은 HTML('인건비'·'운영비' rowspan=2, '수당'은 항목 열). 고치기 전에는
    '인건비'를 윗행 한 칸으로 자르고 끊긴 행 두 칸을 묶어 '기본급 인건비'·'수당'이 항목 열을 잃었다."""
    image, boxes, items = budget_table(missing_row)
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns, sum(cell.piece >= 0 for cell in grid.cells)) for grid in grids] == [(5, 4, 2)]
    pieces = sorted((cell.row, cell.column, cell.row_span, cell.column_span) for cell in grids[0].cells if cell.piece >= 0)
    label = 1 if missing_row < 3 else 3
    assert pieces == [(label, 0, 2, 1), (missing_row, 1, 1, 1)]
    ideal, ideal_boxes, _ = budget_table(None)
    expected = to_html(build_blocks(RecognizedBoxes(items, find_grids(ideal, ideal_boxes))))
    assert '<td rowspan="2">인건비</td>' in expected
    assert to_html(build_blocks(RecognizedBoxes(items, grids))) == expected


@pytest.mark.parametrize("title_box", [(64, 58, 136, 72), (24, 58, 52, 72)])
def test_step_title_over_a_continuing_vertical_line_keeps_the_row_cut(title_box):
    """계단 꼴에서 위 항목('합계')이 두 열에 걸친 행은 그 위아래로 0·1열 사이 세로선이 이어진다. 선만 보면 끊긴 세로선과 같아
    열부터 자르기 쉽지만(선으로 고른 첫 판은 벤치 표·통계표 4쪽을 나쁘게 했다), 글자가 행부터 자른 자리를 가로지르지 않으므로
    행부터 그대로다(_cut_along_text).
    기대: '합계' 행 두 열 조각과 그 아래 빈 0열 조각. 위 항목 글자가 세로선 자리에 걸치든(64~136) 0열 안에 들든(24~52) 같다."""
    image = np.full((230, 340, 3), 255, np.uint8)
    for y in (20, 50, 140, 170, 200):
        image[y, 20:321] = 0
    for y in (80, 110):
        image[y, 60:321] = 0
    for x in (20, 60, 160, 240, 320):
        image[20:201, x] = 0
    image[51:80, 60] = 255   # '합계' 행에서만 0·1열 사이가 트였다
    texts = [((20, 60), (20, 50), "번호"), ((60, 160), (20, 50), "구분"), ((160, 240), (20, 50), "2023"), ((240, 320), (20, 50), "2024"),
             ((160, 240), (50, 80), "10"), ((240, 320), (50, 80), "20"),
             ((60, 160), (80, 110), "가 사업"), ((160, 240), (80, 110), "4"), ((240, 320), (80, 110), "8"),
             ((60, 160), (110, 140), "나 사업"), ((160, 240), (110, 140), "6"), ((240, 320), (110, 140), "12"),
             ((20, 60), (140, 170), "2"), ((60, 160), (140, 170), "기타"), ((160, 240), (140, 170), "1"), ((240, 320), (140, 170), "2"),
             ((20, 60), (170, 200), "3"), ((60, 160), (170, 200), "계"), ((160, 240), (170, 200), "11"), ((240, 320), (170, 200), "22")]
    boxes, items = boxes_and_items(image, texts)
    boxes.append(title_box)
    items.append(TextBox(title_box[0], title_box[1], title_box[2] - title_box[0], title_box[3] - title_box[1], "합계", .99))
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(6, 4)]
    assert sorted((cell.row, cell.column, cell.row_span, cell.column_span) for cell in grids[0].cells if cell.piece >= 0) == [(1, 0, 1, 2), (2, 0, 2, 1)]


def test_lost_line_marks_need_one_box_per_column_or_one_line_per_row():
    """_lost_line 표지: 조각의 행 토막에 상자가 열마다 하나씩(다른 조각과 맞닿은 모서리 칸 하나는 비어도 된다), 또는 열 토막에 글줄이
    행마다 하나씩. 기대(맨 윗행 다섯 열 + 0열 두 행 묶음): 1~4열에 하나씩이면 True(0열이 모서리), 1~3열에만이면 False(4열은
    모서리가 아니다), 두 열 조각에 상자 하나('합계')는 False, 한 상자가 두 열에 걸치면 False, 0열 1·2행에 하나씩이면 True."""
    grid = lattice_grid(["AAAAA", "Abcde", "Afghi", "jklmn", "opqrs"])
    def at(column, row, x0=24, x1=36):
        return (column * 60 + x0, row * 30 + 8, column * 60 + x1, row * 30 + 22)
    assert table_lines._lost_line(grid, [at(c, 0) for c in (1, 2, 3, 4)])
    assert not table_lines._lost_line(grid, [at(c, 0) for c in (1, 2, 3)])
    assert not table_lines._lost_line(grid, [at(1, 0, 40, 80)])
    assert not table_lines._lost_line(grid, [at(1, 0, 40, 80), at(3, 0)])
    assert table_lines._lost_line(grid, [at(0, 1), at(0, 2)])
    step = lattice_grid(["abcd", "EEfg", "Ehij", "Eklm"])
    assert not table_lines._lost_line(step, [at(1, 1)]) and table_lines._lost_line(step, [at(0, 1), at(1, 1)])
    header = lattice_grid(["aBBB", "aBcd", "efgh", "ijkl"])
    assert not table_lines._lost_line(header, [at(c, 0) for c in (1, 2, 3)])


def test_straddle_index_matches_scanning_every_box():
    """_straddles의 색인 판이 모든 상자를 훑는 판과 같은 답을 낸다. 정해진 상자 배치(칸 안·경계 걸침·한쪽으로 조금만 걸침·반 화소)와
    가로·세로 경계 토막마다 견주고, 가로지름이 있는 경우와 없는 경우가 모두 나온다."""
    xs = [(60.0 * c, 60 * c, 60 * c) for c in range(5)]
    ys = [(30.0 * r, 30 * r, 30 * r) for r in range(5)]

    def scanning(boxes, edge):
        across, k, first, last = edge
        if across:
            y, low, high = ys[k + 1][0], xs[first][0], xs[last + 1][0]
            return any(min(y - y0, y1 - y) >= 0.25 * (y1 - y0) and low < (x0 + x1) / 2 < high for x0, y0, x1, y1 in boxes)
        x, low, high = xs[k + 1][0], ys[first][0], ys[last + 1][0]
        return any(min(x - x0, x1 - x) >= 0.25 * (x1 - x0) and low < (y0 + y1) / 2 < high for x0, y0, x1, y1 in boxes)
    answers = set()
    edges = [(across, k, first, last) for across in (True, False) for k in range(3) for first in range(4) for last in range(first, 4)]
    for dx, dy, width, height in [(20, 8, 20, 14), (50, 22, 20, 14), (45, 26, 20, 14), (55, 27, 10, 4), (52.5, 23.5, 15, 13), (0, 0, 120, 60)]:
        boxes = [(60 * c + dx, 30 * r + dy, 60 * c + dx + width, 30 * r + dy + height) for r in range(4) for c in range(4)]
        straddled = table_lines._straddles(boxes, xs, ys)
        for edge in edges:
            answers.add(straddled(edge))
            assert straddled(edge) == scanning(boxes, edge), (dx, dy, edge)
    assert answers == {True, False}
    assert not table_lines._straddles([], xs, ys)((True, 0, 0, 1))


@pytest.mark.parametrize("spans, bands, corners, expected", [
    ([(1, 9), (11, 19), (21, 29)], [(0, 10), (10, 20), (20, 30)], (), True),
    ([(1, 9), (11, 19)], [(0, 10), (10, 20), (20, 30)], (), False),        # 빈 띠가 모서리가 아니다
    ([(11, 19), (21, 29)], [(0, 10), (10, 20), (20, 30)], {0}, True),      # 빈 띠가 모서리다
    ([(11, 19)], [(0, 10), (10, 20)], {0}, False),                         # 모서리를 빼면 하나뿐이다
    ([(1, 9), (5, 9), (11, 19)], [(0, 10), (10, 20)], (), False),          # 한 띠에 둘
    ([(5, 15), (21, 29)], [(0, 10), (10, 20), (20, 30)], {0}, False),      # 띠 경계에 걸친 구간
])
def test_one_each_counts_one_span_per_band(spans, bands, corners, expected):
    assert table_lines._one_each(spans, bands, corners) is expected


def test_form_label_over_three_rows_keeps_the_new_grid():
    """신청서의 세 행 병합 '신청인' 아래 가로선 한 토막이 빠진 두 조각 묶음은 받는다(새로 받는 꼴의 좋은 예, Claude 검토 7a).
    '신청인' 상자는 세 행 가운데 하나뿐이라 _lost_line 표지가 아니다. 기대: 6행 4열, 조각 (0,0)의 세 행과 (3,0)의 두 열."""
    xs, ys = (20, 100, 180, 300, 380, 500), (20, 50, 80, 110, 140, 170, 200)
    image = np.full((220, 520, 3), 255, np.uint8)
    image[ys[0], xs[0]:xs[-1] + 1] = 0
    for y in ys[1:4]:
        image[y, xs[1]:xs[-1] + 1] = 0
    for y in ys[4:]:
        image[y, xs[0]:xs[-1] + 1] = 0
    for x in (xs[0], xs[-1]):
        image[ys[0]:ys[-1] + 1, x] = 0
    image[ys[0]:ys[3] + 1, xs[1]] = 0
    for x in (xs[2], xs[4]):
        image[ys[0]:ys[2] + 1, x] = 0
    image[ys[3]:ys[-1] + 1, xs[2]] = 0
    texts = [((xs[0], xs[1]), (ys[0], ys[3]), "신청인"), ((xs[1], xs[2]), (ys[0], ys[1]), "성명"), ((xs[2], xs[4]), (ys[0], ys[1]), "홍길동"),
             ((xs[4], xs[5]), (ys[0], ys[1]), "1980"), ((xs[1], xs[2]), (ys[1], ys[2]), "전화"), ((xs[2], xs[4]), (ys[1], ys[2]), "042"),
             ((xs[4], xs[5]), (ys[1], ys[2]), "a@b"), ((xs[1], xs[2]), (ys[2], ys[3]), "주소"), ((xs[2], xs[5]), (ys[2], ys[3]), "대전 서구"),
             ((xs[0], xs[2]), (ys[3], ys[4]), "구분"), ((xs[2], xs[5]), (ys[3], ys[4]), "신규"), ((xs[0], xs[2]), (ys[4], ys[5]), "사유"),
             ((xs[2], xs[5]), (ys[4], ys[5]), "업무 이관"), ((xs[0], xs[2]), (ys[5], ys[6]), "비고")]
    boxes, _ = boxes_and_items(image, texts)
    grids = find_grids(image, boxes)
    assert [(grid.rows, grid.columns) for grid in grids] == [(6, 4)]
    assert sorted((cell.row, cell.column, cell.row_span, cell.column_span) for cell in grids[0].cells if cell.piece >= 0) == [(0, 0, 3, 1), (3, 0, 1, 2)]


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


def adverse_events_row(offset, labels=("호흡기", "기침", "코피", "호흡곤란")):
    """의약품 허가 표의 한 행: 왼쪽 칸은 분류 한 줄과 항목 세 줄, 숫자 두 칸은 세 줄이 세로 가운데 맞춤이라 항목 줄과 어긋난다.
    offset은 숫자 줄이 항목 줄(둘째 줄부터)보다 위에 놓인 화소 수다(글자 높이 16). labels는 왼쪽 칸의 네 줄이다."""
    cells = [(0, c, 1, 1, x0, 0, x1, 20) for c, (x0, x1) in enumerate(((0, 120), (120, 220), (220, 320)))]
    cells += [(1, c, 1, 1, x0, 20, x1, 110) for c, (x0, x1) in enumerate(((0, 120), (120, 220), (220, 320)))]
    items = [box(10, 2, "이상반응", w=60), box(130, 2, "투여군", w=50), box(230, 2, "대조군", w=50)]
    items += [box(10, 24 + 20 * k, text, w=80) for k, text in enumerate(labels)]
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
    [["1,234원", "(5.6%)"], ["2,345원", "(7.8%)"], ["3,456원", "(9.0%)"]],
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


# ---------- 행마다 가로선이 있는 표의 칸 안 선 없는 하위 열(2026-11-27) ----------

def ruled_rows(rows, columns):
    """행마다 가로선이 있는 격자(행 높이 20). columns는 열마다 (왼쪽, 오른쪽)이다."""
    return grid_of(rows, len(columns), [(r, c, 1, 1, x0, 20 * r, x1, 20 * r + 20) for r in range(rows) for c, (x0, x1) in enumerate(columns)])


STAFF = [[(255, "과 장", 36), (310, "조현준", 42), (370, "(044-215-4505)", 100)],
         [(255, "사무관", 42), (310, "김민수", 42), (370, "(044-215-4512)", 100)],
         [(255, "주무관", 42), (310, "이서연", 42), (370, "(044-215-4513)", 100)],
         [(255, "주무관", 42), (310, "박지훈", 42), (370, "(044-215-4514)", 100)]]


def contact_table(lines):
    """보도자료 담당자 표: 담당 부서(행 병합) | 부서 | 구분 | 직위·이름·전화가 세로선 없이 놓인 칸. lines는 행마다 [(x, 글자, 폭)]이다."""
    rows = len(lines)
    cells = [(0, 0, rows, 1, 0, 0, 90, 20 * rows)]
    cells += [(r, c, 1, 1, x0, 20 * r, x1, 20 * r + 20) for r in range(rows) for c, (x0, x1) in ((1, (90, 190)), (2, (190, 250)), (3, (250, 520)))]
    items = [box(10, 2 + 10 * (rows - 1), "기획재정부", w=70)]
    for r, line in enumerate(lines):
        y = 2 + 20 * r
        items += [box(100, y, "예산총괄과", w=70), box(200, y, "책임자" if r == 0 else "담당자", w=42)]
        items += [box(x, y, text, w=w) for x, text, w in line]
    return items, grid_of(rows, 4, cells)


@pytest.mark.parametrize("rows", [2])
def test_left_aligned_text_without_a_sub_header_stays_in_one_cell(rows):
    """머리글 없이 같은 자리에 되풀이된 글자(보도자료 담당자 표의 직위·이름·전화)가 두 줄뿐이면 우연히 맞은 자리일 수 있어 칸을 나누지 않는다
    (OPEN_COLUMN_LINES 미만). 세 줄 이상이고 한 열이 연락처면 나눈다(아래 '머리글 없는 연락처 띠'). 공백 자르기로 나누던 지운 시안은 이름·부서를
    잘못 가르고 감긴 끝말을 직위 칸에 붙였으며 상자 32개에 5초가 걸렸다(2026-11-27 2차 검토)."""
    items, grid = contact_table(STAFF[:rows])
    table = table_of(items, grid)
    assert [row[3:] for row in texts_of(table)] == [[" ".join(text for _, text, _ in line)] for line in STAFF[:rows]]
    assert_well_formed(table, items)


def test_number_columns_under_a_sub_header_in_ruled_rows_become_table_columns():
    """행마다 가로선이 있어 쌓인 행이 아니어도, 띠마다 하나씩 놓인 하위 열 머리글 아래 숫자 열은 표의 열이다."""
    items = SUB_HEADER + body([("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9")])
    table = table_of(items, ruled_rows(4, ((0, 100), (100, 280))))
    assert texts_of(table) == [["구분", "7월", "8월", "9월"], ["가", "1", "2", "3"], ["나", "4", "5", "6"], ["다", "7", "8", "9"]]
    assert_well_formed(table, items)


def test_number_columns_in_ruled_rows_without_a_sub_header_stay_in_one_cell():
    """하위 열 머리글이 없으면 행마다 가로선이 있는 표에서도 숫자 자리가 맞는 칸을 쪼개지 않는다."""
    items = [box(10, 2, "구분", w=40), box(160, 2, "2023년", w=60)] + body([("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9")])
    table = table_of(items, ruled_rows(4, ((0, 100), (100, 280))))
    assert texts_of(table) == [["구분", "2023년"], ["가", "1 2 3"], ["나", "4 5 6"], ["다", "7 8 9"]]


def account_rows(names):
    """회계표의 과목 칸(글머리 번호 + 과목명, 또는 자간 벌린 글자)과 금액 칸. names는 행마다 [(x, 글자, 폭)]이다."""
    items = [box(80, 2, "과목", w=40), box(230, 2, "금액", w=40)]
    for r, line in enumerate(names, start=1):
        items += [box(x, 2 + 20 * r, text, w=w) for x, text, w in line]
        items.append(box(230, 2 + 20 * r, f"{r},000", w=40))
    return items, ruled_rows(len(names) + 1, ((0, 200), (200, 300)))


@pytest.mark.parametrize("names", [
    [[(10, "I.", 14), (40, "유동자산", 60)], [(10, "1.", 14), (40, "현금및현금성자산", 120)], [(10, "2.", 14), (40, "매출채권", 60)],
     [(10, "3.", 14), (40, "재고자산", 60)], [(10, "II.", 18), (40, "비유동자산", 76)]],
    [[(10, "가.", 18), (40, "인건비", 44)], [(10, "나.", 18), (40, "운영비", 44)], [(10, "다.", 18), (40, "여비", 30)], [(10, "라.", 18), (40, "업무추진비", 76)]],
    [[(10, "(1)", 20), (40, "보통예금", 60)], [(10, "(2)", 20), (40, "정기예금", 60)], [(10, "(3)", 20), (40, "외화예금", 60)]],
    [[(20, "자", 16), (90, "산", 16)], [(20, "부", 16), (90, "채", 16)], [(20, "자", 16), (90, "본", 16)], [(20, "합", 16), (90, "계", 16)]],
    [[(10, "- 2016 예", 70), (90, "산", 16)], [(10, "- 2017 예", 70), (90, "산", 16)], [(10, "- 2018 예", 70), (90, "산", 16)]],
])
def test_list_markers_and_spaced_letters_are_not_sub_columns(names):
    """과목 칸의 글머리 번호('I.' '1.' '가.' '(1)')와 과목명, 자간 벌린 한 글자('자 산', 관보 계속비 표의 '- 2016 예 산')는 같은 자리에
    되풀이돼도 열이 아니다."""
    items, grid = account_rows(names)
    table = table_of(items, grid)
    assert texts_of(table) == [["과목", "금액"]] + [[" ".join(text for _, text, _ in line), f"{r},000"] for r, line in enumerate(names, start=1)]


@pytest.mark.parametrize("parts", [
    [["1,234", "(5.6%)"], ["2,345", "(7.8%)"], ["3,456", "(9.0%)"]],
    [["1,234원", "(5.6%)"], ["2,345원", "(7.8%)"], ["3,456원", "(9.0%)"]],
    [["2026.", "11.", "24."], ["2026.", "11.", "25."], ["2026.", "12.", "01."]],
    [["042-", "123-", "4567"], ["042-", "234-", "5678"], ["042-", "345-", "6789"]],
])
def test_pieces_of_one_field_in_ruled_rows_are_not_sub_columns(parts):
    """행마다 가로선이 있는 표에서도 한 필드의 조각(금액·비율, 날짜, 전화번호)은 머리글이 없으면 열로 쪼개지 않는다. 단위 붙은 금액
    ('1,234원 (5.6%)')도 숫자 조각이다. 하위 열의 숫자 판정이 단위를 몰라 글자 열로 보고 '1,234원 | (5.6%)'로 갈랐다(Codex 검토 6)."""
    items = [box(10, 2, "구분", w=40), box(120, 2, "값", w=40), box(250, 2, "상태", w=40)]
    for k, line in enumerate(parts, start=1):
        items.append(box(10, 2 + 20 * k, LABELS[k - 1], w=30))
        x = 90
        for part in line:
            items.append(box(x, 2 + 20 * k, part, w=8 * len(part)))
            x += 8 * len(part) + 10
        items.append(box(250, 2 + 20 * k, "완료", w=30))
    table = table_of(items, ruled_rows(4, ((0, 80), (80, 240), (240, 320))))
    assert texts_of(table) == [["구분", "값", "상태"]] + [[LABELS[k], " ".join(line), "완료"] for k, line in enumerate(parts)]


# ---------- 칸 안 하위 열의 오판 막기(2026-11-27 코드 검토 지적) ----------
# assert_well_formed는 글자 수만 견주어 어순 뒤집힘·칸 옮김을 놓친다. 아래 시험은 행·열마다의 글자와 병합 범위(spans_of)를 본다.

def note_table(rows, heights=None, header=("번호", "담당"), right=400):
    """번호 칸(0~80)과 내용 칸(80~right)의 표. 맨 위는 머리글 행이고 rows는 본문 행마다 [(x, 행 위에서의 y, 글자, 폭)]이다."""
    heights = heights or [20] * (len(rows) + 1)
    tops = [sum(heights[:k]) for k in range(len(heights) + 1)]
    cells = [(r, c, 1, 1, x0, tops[r], x1, tops[r + 1]) for r in range(len(heights)) for c, (x0, x1) in enumerate(((0, 80), (80, right)))]
    items = [box(10, 2, header[0], w=40), box(200, 2, header[1], w=12 * len(header[1]))]
    for r, line in enumerate(rows, start=1):
        items.append(box(10, tops[r] + 2, str(r), w=10))
        items += [box(x, tops[r] + 2 + dy, text, w=w) for x, dy, text, w in line]
    return items, grid_of(len(heights), 2, cells)


MONTH_ROWS = [["구분", "7월", "8월", "9월"], ["가", "1", "2", "3"], ["나", "4", "5", "6"], ["다", "7", "8", "9"]]


def monthly_rows(extra, height=20):
    """행마다 가로선이 있는 '7월 8월 9월' 하위 열 표(하위 열 경계 155, 215) 아래에 '라' 행 하나를 더한다. extra는 그 행의 [(x, 행 위에서의 y,
    글자, 폭)], height는 그 행의 높이다."""
    heights = [20, 20, 20, 20, height]
    tops = [sum(heights[:k]) for k in range(len(heights) + 1)]
    cells = [(r, c, 1, 1, x0, tops[r], x1, tops[r + 1]) for r in range(len(heights)) for c, (x0, x1) in enumerate(((0, 100), (100, 280)))]
    items = SUB_HEADER + body([("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9")]) + [box(10, 82, "라")]
    items += [box(x, 82 + dy, text, w=w) for x, dy, text, w in extra]
    return items, grid_of(len(heights), 2, cells)


def test_multi_line_cell_keeps_its_reading_order_under_sub_columns():
    """다른 행에서 찾은 하위 열 경계는 한 조각이 다른 조각 아래에만 놓인 여러 줄 칸을 나누지 않는다. 첫 줄 오른쪽 '승인은', 둘째 줄
    왼쪽 '추후 공지'를 열로 나누면 '추후 공지 | 승인은'으로 뒤집혔다(Codex 검토 4)."""
    items, grid = monthly_rows([(235, 0, "승인은", 36), (110, 20, "추후 공지", 40)], height=40)
    assert spans_of(table_of(items, grid)) == MONTH_ROWS + [["라", "승인은 추후 공지<1x3>"]]


def test_three_line_note_zigzagging_across_sub_columns_keeps_its_reading_order():
    """오른쪽 '승인은', 왼쪽 '별도로', 오른쪽 '안내한다'로 감긴 세 줄 칸은 조각마다의 글자가 같은 높이에 함께 놓인 적이 없다. 조각의 맨
    윗변~맨 아랫변 구간으로 재면 오른쪽 조각이 둘째 줄 높이까지 덮어 나란하다고 보고 '별도로 | 승인은 안내한다'로 뒤집었다(Codex 2차 검토 3)."""
    items, grid = monthly_rows([(235, 0, "승인은", 36), (110, 20, "별도로", 36), (235, 40, "안내한다", 48)], height=60)
    assert spans_of(table_of(items, grid)) == MONTH_ROWS + [["라", "승인은 별도로 안내한다<1x3>"]]


def test_sentence_across_sub_columns_keeps_its_cell_merged():
    """하위 열 경계를 깊이 지나는 문장 상자가 든 칸은 세 열에 걸친 병합 칸으로 남는다."""
    items, grid = monthly_rows([(105, 0, "※ 9월 자료는 잠정치입니다", 150)])
    table = table_of(items, grid)
    assert spans_of(table) == MONTH_ROWS + [["라", "※ 9월 자료는 잠정치입니다<1x3>"]]
    assert_well_formed(table, items)


def test_two_line_header_cell_with_bands_side_by_side_is_split():
    """여러 줄 칸이어도 조각마다의 글자가 나란하면 나눈다. '7월' 아래에만 감긴 '(잠정)'이 있는 머리글은 '8월 9월'과 첫 줄에 함께 놓인다."""
    cells = [(0, 0, 1, 1, 0, 0, 100, 40), (0, 1, 1, 1, 100, 0, 280, 40)]
    cells += [(r, c, 1, 1, x0, 20 + 20 * r, x1, 40 + 20 * r) for r in range(1, 4) for c, (x0, x1) in enumerate(((0, 100), (100, 280)))]
    items = SUB_HEADER + [box(110, 22, "(잠정)", w=30)]
    for k, line in enumerate((("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"))):
        items += [box(10, 42 + 20 * k, LABELS[k])] + [box(x, 42 + 20 * k, text) for x, text in zip((115, 175, 235), line)]
    assert spans_of(table_of(items, grid_of(4, 2, cells))) == [["구분", "7월 (잠정)", "8월", "9월"]] + MONTH_ROWS[1:]


def monthly_table(title):
    """'7월 8월 9월' 하위 열 머리글과 숫자 세 행. title이면 그 위 행에 넓은 상위 제목 상자 하나가 있다."""
    cells = [(r, c, 1, 1, x0, 20 * r, x1, 20 * r + 20) for r in range(5) for c, (x0, x1) in enumerate(((0, 100), (100, 280)))]
    items = [box(10, 22, "구분", w=40), box(115, 22, "7월"), box(175, 22, "8월"), box(235, 22, "9월")]
    items += [box(130, 2, "월별 처리 건수 집계", w=120)] if title else []
    for k, line in enumerate((("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"))):
        items += [box(10, 42 + 20 * k, LABELS[k])] + [box(x, 42 + 20 * k, text) for x, text in zip((115, 175, 235), line)]
    return items, grid_of(5, 2, cells)


def test_empty_cell_under_sub_columns_stays_one_merged_cell():
    """하위 열로 나눈 열의 빈 칸은 나누지 않고 하위 열 모두에 걸친 병합 칸으로 둔다."""
    items, grid = monthly_rows([])
    table = table_of(items, grid)
    assert spans_of(table) == MONTH_ROWS + [["라", "<1x3>"]]
    assert_well_formed(table, items)


def test_long_grid_with_sub_columns_in_a_few_rows_keeps_its_empty_rows_whole():
    """긴 격자의 첫 네 행에만 하위 열이 있으면 빈 아래 행은 나누지 않는다. 모두 나누면 500행 x 2열이 출력 6만여 칸이 되어 상자 1,024개에
    수 초가 걸렸다(Codex 2차 검토 계산량)."""
    rows, subs = 60, 10
    cells = [(r, c, 1, 1, x0, 20 * r, x1, 20 * r + 20) for r in range(rows) for c, (x0, x1) in enumerate(((0, 100), (100, 420)))]
    items = [box(10, 20 * r + 2, f"행{r}", w=40) for r in range(rows)]
    items += [box(110 + 30 * k, 20 * r + 2, f"{k}월" if r == 0 else str(r * 7 + k)) for r in range(4) for k in range(subs)]
    table = table_of(items, grid_of(rows, 2, cells))
    assert [len(row) for row in spans_of(table)] == [1 + subs] * 4 + [2] * (rows - 4)
    assert_well_formed(table, items)


def test_wide_title_above_a_sub_header_keeps_the_sub_columns():
    """하위 열 머리글 위의 넓은 상위 제목은 띠를 합치지 않고 병합 칸으로 남는다. 제목이 띠를 합치면 '8월 9월'이 한 칸이 됐다(Codex 7)."""
    assert spans_of(table_of(*monthly_table(True))) == [["", "월별 처리 건수 집계<1x3>"]] + MONTH_ROWS
    assert texts_of(table_of(*monthly_table(False)))[1:] == MONTH_ROWS


def test_note_wrapped_over_two_lines_is_not_a_sub_header():
    """다른 줄에 감긴 설명('금액은' / '잠정치')은 띠마다 상자가 하나씩이어도 한 줄의 머리글이 아니다. 머리글로 보면 아래 '1,234 (5.6%)'가
    열로 갈렸다(Codex 7)."""
    cells = [(0, 0, 1, 1, 0, 0, 80, 40), (0, 1, 1, 1, 80, 0, 300, 40)]
    cells += [(r, c, 1, 1, x0, 20 + 20 * r, x1, 40 + 20 * r) for r in range(1, 4) for c, (x0, x1) in enumerate(((0, 80), (80, 300)))]
    items = [box(10, 2, "구분", w=40), box(100, 2, "금액은", w=40), box(200, 22, "잠정치", w=40)]
    for k, (amount, share) in enumerate((("1,234", "(5.6%)"), ("2,345", "(7.8%)"), ("3,456", "(9.0%)"))):
        items += [box(10, 42 + 20 * k, LABELS[k]), box(100, 42 + 20 * k, amount, w=40), box(200, 42 + 20 * k, share, w=48)]
    assert spans_of(table_of(items, grid_of(4, 2, cells))) == [["구분", "금액은 잠정치"], ["가", "1,234 (5.6%)"], ["나", "2,345 (7.8%)"],
                                                               ["다", "3,456 (9.0%)"]]


def test_note_zigzagging_over_three_lines_is_not_a_sub_header():
    """오른쪽 '금액은', 왼쪽 '잠정치', 오른쪽 '입니다'로 감긴 세 줄 설명은 띠마다의 글자가 같은 높이에 함께 놓인 적이 없어 머리글이 아니다.
    띠마다 맨 윗변~맨 아랫변 한 구간으로 재면 오른쪽 띠가 둘째 줄 높이까지 덮어 나란하다고 보고 아래 '1,234 (5.6%)'를 갈랐다(Codex 2차 검토 3)."""
    cells = [(0, 0, 1, 1, 0, 0, 80, 60), (0, 1, 1, 1, 80, 0, 300, 60)]
    cells += [(r, c, 1, 1, x0, 40 + 20 * r, x1, 60 + 20 * r) for r in range(1, 4) for c, (x0, x1) in enumerate(((0, 80), (80, 300)))]
    items = [box(10, 2, "구분", w=40), box(200, 2, "금액은", w=40), box(100, 22, "잠정치", w=40), box(200, 42, "입니다", w=40)]
    for k, (amount, share) in enumerate((("1,234", "(5.6%)"), ("2,345", "(7.8%)"), ("3,456", "(9.0%)"))):
        items += [box(10, 62 + 20 * k, LABELS[k]), box(100, 62 + 20 * k, amount, w=40), box(200, 62 + 20 * k, share, w=48)]
    assert spans_of(table_of(items, grid_of(4, 2, cells))) == [["구분", "금액은 잠정치 입니다"], ["가", "1,234 (5.6%)"], ["나", "2,345 (7.8%)"],
                                                               ["다", "3,456 (9.0%)"]]


def test_sub_header_half_a_line_higher_still_counts():
    """한 칸 머리글의 글자가 반 줄 어긋나도('7월'이 '8월 9월'보다 반 줄 위) 띠마다 나란하면 한 줄 머리글이다(벤치 v2 tables 156728866_p046의
    '전 체' / '남자 여자'). 아래위로 놓인 감긴 설명과 달리 띠마다의 글자가 함께 걸치는 높이가 있다."""
    cells = [(0, 0, 1, 1, 0, 0, 100, 30), (0, 1, 1, 1, 100, 0, 280, 30)]
    cells += [(r, c, 1, 1, x0, 10 + 20 * r, x1, 30 + 20 * r) for r in range(1, 4) for c, (x0, x1) in enumerate(((0, 100), (100, 280)))]
    items = [box(10, 6, "구분", w=40), box(115, 2, "7월"), box(175, 12, "8월"), box(235, 12, "9월")]
    for k, line in enumerate((("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"))):
        items += [box(10, 32 + 20 * k, LABELS[k])] + [box(x, 32 + 20 * k, text) for x, text in zip((115, 175, 235), line)]
    assert spans_of(table_of(items, grid_of(4, 2, cells))) == [["구분", "7월", "8월", "9월"], ["가", "1", "2", "3"], ["나", "4", "5", "6"],
                                                               ["다", "7", "8", "9"]]


def test_few_rows_with_a_second_box_do_not_split_the_column():
    """12행 가운데 3행만 '보류 (예산 부족)'처럼 둘째 상자가 같은 자리에서 시작해도 열이 아니다(머리글 없는 글자 열은 나누지 않는다)."""
    rows = [[(100, 0, "보류", 28), (150, 0, "(예산 부족)", 70)] if k in (3, 7, 11) else [(100, 0, ("완료", "진행 중", "예정")[k % 3], 40)]
            for k in range(1, 13)]
    items, grid = note_table(rows, header=("번호", "비고"))
    assert spans_of(table_of(items, grid)) == [["번호", "비고"]] + [[str(k), " ".join(text for _, _, text, _ in line)] for k, line in enumerate(rows, start=1)]


@pytest.mark.parametrize("rows", [
    [[(100, 0, "성명", 28), (150, 0, name, 42), (210, 0, "(인)", 26)] for name in ("홍길동", "김민수", "이서연")],
    [[(100, 0, f"제{k}호", 36), (150, 0, "검토 사항", 60)] for k in (1, 2, 3)],
    [[(100, 0, f"제{k}조", 36), (150, 0, title, 60)] for k, title in ((1, "목적"), (2, "정의"), (3, "적용 범위"))],
    [[(100, 0, "2026년", 42), (150, 0, month, 28), (190, 0, day, 28)] for month, day in (("11월", "24일"), ("12월", "1일"), ("1월", "15일"))],
    [[(100, 0, phone, 90), (200, 0, extension, 56)] for phone, extension in
     (("042-123-4567", "(내선 24)"), ("042-234-5678", "(내선 31)"), ("042-345-6789", "(내선 47)"))],
    [[(100, 0, "□ 예", 30), (180, 0, "□ 아니오", 50)] for _ in range(4)],
    [[(100, 0, name, 42), (220, 0, mark, 26)] for name, mark in (("홍길동", "(합)"), ("김민수", "(인)"), ("이서연", "서명"), ("박지훈", "(서명)"))],
])
def test_one_field_of_a_form_is_not_split_into_sub_columns(rows):
    """서식의 한 필드(같은 이름표 '성명', 서명·날인 표시, 조항·호 번호와 제목, 날짜, 전화와 내선, 행마다 같은 선택지)는 같은 자리에 되풀이돼도
    열이 아니다(Codex 8, Claude 검토 재현)."""
    items, grid = note_table(rows)
    assert spans_of(table_of(items, grid)) == [["번호", "담당"]] + [[str(k), " ".join(text for _, _, text, _ in line)]
                                                                for k, line in enumerate(rows, start=1)]


@pytest.mark.parametrize("text, marker", [("가.", True), ("하)", True), ("(나)", True), ("(12)", True), ("I.", True),
                                          ("합.", False), ("(합)", False), ("한)", False), ("(인)", False), ("(서명)", False)])
def test_list_markers_are_the_fourteen_letters_only(text, marker):
    """글머리 번호의 한글은 '가 나 다 … 하' 14자다. '[가-하]'는 그 사이 한글 음절 1만여 자라 '(인)'·'(서명)'은 번호, '(합)'은 값이 됐다(Claude 6)."""
    assert (_LIST_NUMBER.fullmatch(text) is not None) == marker


# ---------- 단위가 붙은 수의 쌓인 행(2026-11-27) ----------

FUND = [("○ 자체수입", "23,943,000,000 원", "○ 사업비", "20,940,000,000 원"), ("○ 정부내부수입", "- 원", "○ 기금운영비", "- 원"),
        ("○ 차입금", "- 원", "○ 정부내부지출", "- 원"), ("○ 여유자금회수 등", "14,537,000,000 원", "○ 여유자금운용 등", "17,540,000,000 원")]


def test_amounts_with_a_unit_split_the_budget_rows():
    """관보 기금 운용계획표: 조달·운용 항목과 금액('23,943,000,000 원', 값 없는 '- 원')이 행 사이 가로선 없이 한 칸씩 쌓였다.
    단위가 붙었다고 숫자 줄로 보지 않으면 한 칸이 되어 항목을 다 읽은 뒤 금액을 읽었다(벤치 v2 관보 p157, 2026-11-27)."""
    cells = [(0, 0, 1, 2, 0, 0, 440, 20), (0, 2, 1, 2, 440, 0, 880, 20)]
    cells += [(1, c, 1, 1, 220 * c, 20, 220 * c + 220, 110) for c in range(4)]
    items = [box(160, 2, "자 금 조 달", w=100), box(600, 2, "자 금 운 용", w=100)]
    for k, (source, money, use, spent) in enumerate(FUND):
        y = 24 + 20 * k
        items += [box(10, y, source, w=12 * len(source)), box(430 - 9 * len(money), y, money, w=9 * len(money)),
                  box(450, y, use, w=12 * len(use)), box(870 - 9 * len(spent), y, spent, w=9 * len(spent))]
    table = table_of(items, grid_of(2, 4, cells))
    assert texts_of(table) == [["자 금 조 달", "", "자 금 운 용", ""]] + [list(line) for line in FUND]
    assert_well_formed(table, items)


def test_counts_with_a_unit_split_the_rows():
    """'795건'처럼 단위가 붙은 건수가 쌓인 칸도 숫자 줄이다(벤치 v2 표 156755999_p002, 2026-11-27)."""
    rows = [("LG에너지솔루션", "배터리 교환 아이디어", "795건"), ("주성엔지니어링", "에너지 부족 아이디어", "577건"),
            ("싸이노스", "부품 세정 아이디어", "519건"), ("과기정통부", "AI 에이전트 아이디어", "1,315건")]
    cells = [(r, c, 1, 1, x0, top, x1, bottom) for r, (top, bottom) in enumerate(((0, 20), (20, 110)))
             for c, (x0, x1) in enumerate(((0, 120), (120, 320), (320, 400)))]
    items = [box(30, 2, "소관", w=40), box(200, 2, "주제", w=40), box(340, 2, "건수", w=40)]
    for k, line in enumerate(rows):
        items += [box(x, 24 + 20 * k, text, w=w) for x, text, w in zip((10, 130, 340), line, (100, 150, 50))]
    table = table_of(items, grid_of(2, 3, cells))
    assert texts_of(table) == [["소관", "주제", "건수"]] + [list(line) for line in rows]


@pytest.mark.parametrize("texts", [["795건"], ["23,943,000,000 원"], ["- 원"], ["- 건"], ["1,234천원", "56 백만원"], ["3 매", "12가구"],
                                   ["9,494 1,390 원"], ["(12) 명"]])
def test_number_line_allows_a_unit_after_each_number(texts):
    assert _is_number_line([box(10 + 30 * k, 0, text) for k, text in enumerate(texts)])


@pytest.mark.parametrize("texts", [["3명이 5개를"], ["원"], ["원", "원"], ["-", "원"], ["가구"], ["1개 시·도"], ["795건수"], ["합계 12건"],
                                   ["(  ) 명"], ["... 명"], ["()명"],
                                   ["20대"], ["1회"], ["101호"], ["1세대"], ["3 대 1"], ["100 대 200"]])
def test_number_line_rejects_units_without_a_number_and_numbers_in_words(texts):
    """단위만 있는 줄('원')과 글 속의 수('3명이 5개를')는 숫자 줄이 아니다. 단위는 수와 같은 상자에서 수 바로 뒤에만 온다. 단위 앞에는
    숫자가 있어야 하고 숫자 없이는 값 없는 '- 원'만 받는다(서식 빈칸 '(  ) 명'은 수가 아니다, Codex 검토 9). '20대' '1회' '101호'
    '1세대'는 행·열 이름이라 단위로 받지 않는다(Claude 검토 5·9, 띄어 쓴 '3 대 1'은 비율이다)."""
    items = [box(10 + 30 * k, 0, text) for k, text in enumerate(texts)]
    assert not _is_number_line(items) and not _is_single_number(items)


@pytest.mark.parametrize("labels", [("20대", "30대", "40대", "50대"), ("1회", "2회", "3회", "4회"), ("101호", "102호", "103호", "104호"),
                                    ("1세대", "2세대", "3세대", "4세대"), ("1명", "2명", "3명", "4명"), ("1개", "2개", "3개", "4개"),
                                    ("구분", "1명", "2명", "3명 이상")])
@pytest.mark.parametrize("offset", [10, 6])
def test_row_names_like_age_groups_keep_the_half_line_guard(labels, offset):
    """행 이름이 '20대'·'1회'·'101호'·'1세대'여도 숫자가 반 줄 어긋난 한 행은 나누지 않는다. 이런 낱말을 단위 붙은 수로 받으면 행 이름이
    숫자 줄이 되어 글자 칸이 없어지고 높이 맞춤 판단(ROW_ALIGN)을 건너뛰어, 숫자가 다른 나이대와 짝지어진 7행이 됐다(Claude 검토 5).
    단위로 받는 '1명'·'2개'가 행 이름이어도(가구원 수별 표) 칸마다 줄 수가 다르면 줄 수가 다른 칸끼리 높이가 맞는 줄이 있어야 나눈다
    (Codex 2차 검토 4)."""
    items, grid = adverse_events_row(offset, labels)
    assert texts_of(table_of(items, grid)) == [["이상반응", "투여군", "대조군"],
                                               [" ".join(labels), "13 (13.1%) 11 (11.1%) 10 (10.1%)", "11 (11.2%) 6 (6.1%) 11 (11.2%)"]]


def test_unit_row_names_level_with_their_counts_still_split():
    """행 이름이 '1명'처럼 숫자 줄이고 칸마다 줄 수가 달라도, 줄 수가 다른 칸끼리 높이가 맞는 줄이 있으면 쌓인 행으로 나눈다."""
    items, grid = adverse_events_row(0, ("1명", "2명", "3명", "4명"))
    assert texts_of(table_of(items, grid))[1:] == [["1명", "", ""], ["2명", "13 (13.1%)", "11 (11.2%)"], ["3명", "11 (11.1%)", "6 (6.1%)"],
                                                   ["4명", "10 (10.1%)", "11 (11.2%)"]]


def test_age_group_rows_level_with_their_counts_still_split():
    """나이대 행 이름('30대')이 건수('54명')와 같은 높이에 놓이면 쌓인 행으로 나눈다(벤치 v2 tables 156760717_p001의 연령별 칸 꼴)."""
    rows = [("20대 이하", "29명", "(22.3%)"), ("30대", "54명", "(41.5%)"), ("40대", "29명", "(22.3%)")]
    cells = [(r, c, 1, 1, x0, top, x1, bottom) for r, (top, bottom) in enumerate(((0, 20), (20, 90)))
             for c, (x0, x1) in enumerate(((0, 100), (100, 180), (180, 260)))]
    items = [box(10, 2, "연령", w=40), box(120, 2, "인원", w=40), box(200, 2, "비율", w=40)]
    for k, line in enumerate(rows):
        items += [box(x, 24 + 20 * k, text, w=8 * len(text)) for x, text in zip((10, 120, 190), line)]
    assert texts_of(table_of(items, grid_of(2, 3, cells))) == [["연령", "인원", "비율"]] + [list(line) for line in rows]


def test_blank_count_fields_beside_a_wrapped_note_stay_one_row():
    """숫자 없는 서식 빈칸 '(  ) 명' 세 줄은 쌓인 숫자 줄이 아니다. 옆에 감긴 설명('예상 인원은 / 추후 조사해 / 기입합니다')과 함께 한
    행이다(Codex 검토 9)."""
    cells = [(r, c, 1, 1, x0, top, x1, bottom) for r, (top, bottom) in enumerate(((0, 20), (20, 90)))
             for c, (x0, x1) in enumerate(((0, 100), (100, 220), (220, 300)))]
    items = [box(10, 2, "구분", w=40), box(140, 2, "설명", w=40), box(240, 2, "인원", w=40), box(10, 44, "참석자", w=40)]
    items += [box(110, 24 + 20 * k, text, w=80) for k, text in enumerate(("예상 인원은", "추후 조사해", "기입합니다"))]
    items += [box(240, 24 + 20 * k, "(  ) 명", w=50) for k in range(3)]
    assert texts_of(table_of(items, grid_of(2, 3, cells))) == [["구분", "설명", "인원"],
                                                               ["참석자", "예상 인원은 추후 조사해 기입합니다", "(  ) 명 (  ) 명 (  ) 명"]]


@pytest.mark.parametrize("unit", ["", "건"])
def test_counts_with_a_unit_under_a_sub_header_in_ruled_rows_become_table_columns(unit):
    """행마다 가로선이 있는 표에서 '1월 | 2월' 머리글 아래 오른쪽 맞춤 수는 단위('12건')가 붙어도 표의 열이다. 하위 열의 숫자 판정이 단위를
    몰라 본문 줄까지 머리글로 보고 한 열로 합쳤다(Codex 검토 6)."""
    values = [("12", "5"), ("1,234", "12,345"), ("123", "678")]
    items = [box(10, 2, "구분", w=40), box(140, 2, "1월"), box(220, 2, "2월")]
    for k, line in enumerate(values, start=1):
        left, right = (text + unit for text in line)
        items += [box(10, 2 + 20 * k, LABELS[k - 1]), box(170 - 8 * len(left), 2 + 20 * k, left, w=8 * len(left)),
                  box(250 - 8 * len(right), 2 + 20 * k, right, w=8 * len(right))]
    table = table_of(items, ruled_rows(4, ((0, 100), (100, 280))))
    assert texts_of(table) == [["구분", "1월", "2월"]] + [[LABELS[k], line[0] + unit, line[1] + unit] for k, line in enumerate(values)]


@pytest.mark.parametrize("unit", ["원", ""])
def test_missing_values_under_a_sub_header_are_not_a_header(unit):
    """값 없는 '- 원'·'-'만 든 행은 하위 열 머리글이 아니다. 숫자 줄(_is_number_line)은 '- 원'을 값으로 보는데 하위 열 판정은 숫자를 요구해
    그 행을 머리글로 보았고, 본문 증거가 세 줄에서 두 줄로 줄어 '1월 2월'과 금액이 한 칸에 모였다(Codex 2차 검토 6)."""
    values = [("1,234", "12,345"), ("-", "-"), ("123", "678")]
    values = [tuple(f"{text} {unit}" if text == "-" and unit else text + unit for text in line) for line in values]
    items = [box(10, 2, "구분", w=40), box(140, 2, "1월"), box(220, 2, "2월")]
    for k, (left, right) in enumerate(values, start=1):
        items += [box(10, 2 + 20 * k, LABELS[k - 1]), box(170 - 8 * len(left), 2 + 20 * k, left, w=8 * len(left)),
                  box(250 - 8 * len(right), 2 + 20 * k, right, w=8 * len(right))]
    table = table_of(items, ruled_rows(4, ((0, 100), (100, 280))))
    assert texts_of(table) == [["구분", "1월", "2월"]] + [[LABELS[k], *line] for k, line in enumerate(values)]


def test_two_line_cells_count_a_number_with_its_unit_as_one_number():
    """두 줄만 쌓인 칸은 상자마다 수 하나여야 한다. 단위가 붙은 수 하나는 수 하나이고, 수 둘에 단위가 붙은 상자는 아니다."""
    assert _is_single_number([box(0, 0, "23,943,000,000 원", w=120)]) and _is_single_number([box(0, 0, "795건")])
    assert _is_single_number([box(0, 0, "- 원")])
    assert not _is_single_number([box(0, 0, "9,494 1,390 원", w=90)])


def test_counts_with_a_unit_are_numbers_for_split_bands_and_sub_columns():
    """단위 붙은 수는 가짜 행 경계 걷기(_without_split_bands)와 쌓인 행의 하위 열(_sub_bands)에서도 숫자 줄이다. 쌓인 행 판단만
    단위를 받으면 한 열에만 선 가짜 경계 때문에 쌓인 행을 찾고도 묶음을 합치지 못하고, 하위 열 머리글 아래 건수를 한 칸에 둔다."""
    counts = [("가", "1건", "2건", "3건"), ("나", "4건", "5건", "6건"), ("다", "7건", "8건", "9건")]
    banded = table_of(HEADER4 + lines_at(counts), band_grid(4, {2: (46,)}))
    assert texts_of(banded) == [["구분", "2023", "2024", "2025"]] + [list(line) for line in counts]
    table = table_of(SUB_HEADER + body([line[1:] for line in counts]), sub_column_grid())
    assert texts_of(table) == [["구분", "7월", "8월", "9월"]] + [list(line) for line in counts]


def test_text_with_counts_inside_a_cell_stays_one_row():
    """글 속에 수가 든 줄('3명이 5개를 만들었다')이 쌓인 칸은 감긴 문장일 수 있어 나누지 않는다."""
    cells = [(r, c, 1, 1, x0, top, x1, bottom) for r, (top, bottom) in enumerate(((0, 20), (20, 90)))
             for c, (x0, x1) in enumerate(((0, 100), (100, 340)))]
    labels, lines = ["만들기", "고치기", "검사"], ["3명이 5개를 만들고", "2명이 4개를 고쳐", "1명이 검사했다"]
    items = [box(10, 2, "구분", w=40), box(200, 2, "내용", w=40)]
    items += [box(10, 24 + 20 * k, label, w=40) for k, label in enumerate(labels)]
    items += [box(110, 24 + 20 * k, text, w=12 * len(text)) for k, text in enumerate(lines)]
    assert texts_of(table_of(items, grid_of(2, 2, cells))) == [["구분", "내용"], [" ".join(labels), " ".join(lines)]]


# ---------- 3차 검토 지적(2026-11-27, 수정 5) ----------

STAFF_HEAD = [(100, "직위", 28), (160, "성명", 28), (220, "전화", 28), (330, "담당 업무", 60)]
STAFF_ROWS = [("과 장", "조현준", "4505", "예산 총괄"), ("사무관", "김민수", "4512", "기금 운용 계획"), ("주무관", "이서연", "4513", "성과 평가")]


def staff_table(last, tail):
    """번호 칸과 직위·성명·전화·담당 업무가 세로선 없이 놓인 칸의 표. 마지막 행은 두 줄이고, 담당 업무 끝말 tail이 칸 왼쪽 끝으로 감긴다."""
    heights = [20] * (len(STAFF_ROWS) + 1) + [40]
    tops = [sum(heights[:k]) for k in range(len(heights) + 1)]
    cells = [(r, c, 1, 1, x0, tops[r], x1, tops[r + 1]) for r in range(len(heights)) for c, (x0, x1) in enumerate(((0, 80), (80, 460)))]
    widths = [w for _, _, w in STAFF_HEAD]
    items = [box(10, 2, "번호", w=30)] + [box(x, 2, text, w=w) for x, text, w in STAFF_HEAD]
    for r, line in enumerate(STAFF_ROWS + [last], start=1):
        items.append(box(10, tops[r] + 2, str(r), w=10))
        items += [box(x, tops[r] + 2, text, w=w) for (x, _, _), text, w in zip(STAFF_HEAD, line, widths[:3] + [125 if r > len(STAFF_ROWS) else 60])]
    items.append(box(100, tops[-2] + 22, tail, w=11 * len(tail)))
    return items, grid_of(len(heights), 2, cells)


@pytest.mark.parametrize("tail", ["총괄", "관리 총괄"])
def test_wrapped_last_words_under_sub_columns_keep_the_row_merged(tail):
    """머리글 있는 하위 열(직위·성명·전화·담당 업무) 아래 본문 칸에서 담당 업무의 끝말이 칸 왼쪽 끝으로 감기면 그 칸은 나누지 않는다.
    나누면 끝말이 첫 하위 열(직위)에 붙어 '주무관 총괄'이 되었다(Claude 3차 검토). 본문의 여러 줄 칸은 줄마다 모든 조각을 채울 때만 나눈다."""
    items, grid = staff_table(("주무관", "박지훈", "4514", "예산 편성 및 집행"), tail)
    table = table_of(items, grid)
    assert spans_of(table) == ([["번호", "직위", "성명", "전화", "담당 업무"]] + [[str(r), *line] for r, line in enumerate(STAFF_ROWS, start=1)]
                               + [["4", f"주무관 박지훈 4514 예산 편성 및 집행 {tail}<1x4>"]])
    assert_well_formed(table, items)


@pytest.mark.parametrize("extra, text", [
    ([(235, 0, "승인은", 36), (110, 15, "별도로", 36), (235, 30, "안내한다", 48)], "승인은 별도로 안내한다"),
    ([(105, 0, "※", 12), (235, 0, "승인은", 36), (110, 20, "별도 안내", 48)], "※ 승인은 별도 안내"),
])
def test_wrapped_note_in_a_body_row_keeps_its_reading_order(extra, text):
    """감긴 설명은 줄 상자가 1화소 겹쳐도(15화소 간격의 16화소 상자) 문장 순서대로 한 칸이다. 첫 줄이 '※'와 '승인은' 두 상자여도 같다.
    어느 한 높이에서만 겹쳐도 칸 전체를 하위 열로 나누면 '별도로 | 빈칸 | 승인은 안내한다', '※ 별도 안내 | 승인은'이 되었다(Codex 3차 검토 3)."""
    items, grid = monthly_rows(extra, height=60)
    assert spans_of(table_of(items, grid)) == MONTH_ROWS + [["라", f"{text}<1x3>"]]


def test_first_body_row_with_a_wrapped_word_follows_the_body_rule():
    """머리글 바로 아래 첫 본문 행이 두 줄 칸이어도 본문 행이다. 첫 한 줄짜리 본문 줄을 맨 위 본문 행으로 삼으면 그 위의 두 줄 칸이 머리글
    쪽이 되어 감긴 '(겸)'이 8월 열로 갔다(3차 검토 뒤 무작위 시험)."""
    cells = [(0, 0, 1, 1, 0, 0, 100, 20), (0, 1, 1, 1, 100, 0, 280, 20), (1, 0, 1, 1, 0, 20, 100, 60), (1, 1, 1, 1, 100, 20, 280, 60)]
    cells += [(r, c, 1, 1, x0, 20 + 20 * r, x1, 40 + 20 * r) for r in range(2, 5) for c, (x0, x1) in enumerate(((0, 100), (100, 280)))]
    items = SUB_HEADER + [box(10, 22, "가"), box(115, 22, "1"), box(175, 22, "2"), box(235, 22, "3"), box(175, 42, "(겸)", w=24)]
    for k, line in enumerate((("4", "5", "6"), ("7", "8", "9"), ("10", "11", "12"))):
        items += [box(10, 62 + 20 * k, "나다라"[k])] + [box(x, 62 + 20 * k, text) for x, text in zip((115, 175, 235), line)]
    assert spans_of(table_of(items, grid_of(5, 2, cells))) == [["구분", "7월", "8월", "9월"], ["가", "1 2 3 (겸)<1x3>"], ["나", "4", "5", "6"],
                                                               ["다", "7", "8", "9"], ["라", "10", "11", "12"]]


def test_two_line_body_cell_filling_every_sub_column_is_split():
    """본문의 두 줄 칸도 줄마다 모든 하위 열을 채우면 나눈다(값 아래 '잠정'·'확정' 표시)."""
    extra = [(115, 0, "10", 20), (175, 0, "11", 20), (235, 0, "12", 20), (113, 20, "잠정", 24), (173, 20, "잠정", 24), (233, 20, "확정", 24)]
    items, grid = monthly_rows(extra, height=40)
    assert spans_of(table_of(items, grid)) == MONTH_ROWS + [["라", "10 잠정", "11 잠정", "12 확정"]]


@pytest.mark.parametrize("title", [
    [(112, "※", 12), (130, "월별 처리 건수 집계", 120)],
    [(120, "월별 처리", 60), (185, "건수 집계", 60)],
    [(110, "처리", 30), (200, "(단위: 건)", 70)],
])
def test_title_in_two_boxes_above_a_sub_header_keeps_the_sub_columns(title):
    """하위 열 머리글 위 제목이 '※'와 제목, 두 낱말, '(단위: 건)'처럼 두 상자로 읽혀도 띠를 합치지 않는다. 띠는 숫자 토막이 든 본문 후보
    줄로만 만들고 머리글은 그 띠에 맞춘다. 제목 상자가 띠를 합치면 '7월 | 8월 9월'이 되었다(Codex 2차 검토 6b, Claude 3차 검토)."""
    items, grid = monthly_table(False)
    items = [box(x, 2, text, w=w) for x, text, w in title] + items
    assert spans_of(table_of(items, grid)) == [["", " ".join(text for _, text, _ in title) + "<1x3>"]] + MONTH_ROWS


def test_header_box_over_two_sub_columns_still_finds_the_sub_columns():
    """하위 열 머리글 상자 하나가 하위 열 둘에 걸쳐 읽혀도('0~9세 : 10~19세', 점선 통계표) 머리글 줄로 띠를 합쳐 나머지 하위 열은 나눈다. 숫자
    줄로만 띠를 만들면 머리글이 띠를 채우지 못해 하위 열을 모두 잃었다(stat edge-dev-dot-044)."""
    items = [box(10, 2, "구분", w=40), box(105, 2, "0~9세 : 10~19세", w=95), box(225, 2, "20~29세", w=42), box(285, 2, "30~39세", w=42)]
    values = [("1", "2", "3", "4"), ("5", "6", "7", "8"), ("9", "10", "11", "12")]
    for k, line in enumerate(values, start=1):
        items += [box(10, 2 + 20 * k, LABELS[k - 1])] + [box(x, 2 + 20 * k, text, w=30) for x, text in zip((110, 170, 230, 290), line)]
    table = table_of(items, ruled_rows(4, ((0, 100), (100, 400))))
    assert spans_of(table) == [["구분", "0~9세 : 10~19세", "20~29세", "30~39세"]] + [[LABELS[k], f"{a} {b}", c, d] for k, (a, b, c, d) in enumerate(values)]


def test_group_title_inside_one_sub_column_spans_all_of_them():
    """하위 열 머리글 위의 묶음 제목('2023년')이 가운데 하위 열 안에만 놓여도 세 하위 열에 걸친 병합 칸이다. 증거 줄 위의 칸은 상자가 모두
    한 조각에 들면 나누지 않는다(나누면 '2023년'이 8월 열에만 붙는다)."""
    items, grid = monthly_table(False)
    items = [box(170, 2, "2023년", w=40)] + items
    assert spans_of(table_of(items, grid)) == [["", "2023년<1x3>"]] + MONTH_ROWS


def test_two_number_rows_under_a_sub_header_stay_in_one_cell():
    """하위 열 머리글 아래 숫자 줄이 둘뿐이면 우연히 맞은 자리일 수 있어 나누지 않는다(OPEN_COLUMN_LINES 이상이어야 한다)."""
    items = SUB_HEADER + body([("1", "2", "3"), ("4", "5", "6")])
    assert texts_of(table_of(items, ruled_rows(3, ((0, 100), (100, 280))))) == [["구분", "7월 8월 9월"], ["가", "1 2 3"], ["나", "4 5 6"]]


def two_column_staff(header, rows):
    """번호 칸(0~80)과 세로선 없이 두 필드가 놓인 칸(80~300). header는 머리글 두 상자, rows는 행마다 [(x, 글자, 폭)]이다."""
    cells = [(r, c, 1, 1, x0, 20 * r, x1, 20 * r + 20) for r in range(len(rows) + 1) for c, (x0, x1) in enumerate(((0, 80), (80, 300)))]
    items = [box(10, 2, "번호", w=30)] + [box(x, 2, text, w=w) for x, text, w in header]
    for r, line in enumerate(rows, start=1):
        items += [box(10, 2 + 20 * r, str(r), w=10)] + [box(x, 2 + 20 * r, text, w=w) for x, text, w in line]
    return items, grid_of(len(rows) + 1, 2, cells)


def test_name_and_extension_header_words_are_two_columns():
    """머리글 '성명 | 내선'은 한 필드가 아니라 두 열의 머리글이다. 숫자 없는 '내선'까지 앞 토막과 한 필드로 보아 머리글만 '성명 내선' 병합 칸이
    되고 본문은 나뉘었다(Codex 3차 검토 사소). 한 필드인 내선 표시는 번호가 붙은 '(내선 24)'다."""
    rows = [[(100, name, 42), (200, extension, 32)] for name, extension in (("홍길동", "4512"), ("김민수", "4513"), ("이서연", "4514"))]
    items, grid = two_column_staff([(100, "성명", 28), (200, "내선", 28)], rows)
    assert spans_of(table_of(items, grid)) == [["번호", "성명", "내선"]] + [[str(r), line[0][1], line[1][1]] for r, line in enumerate(rows, start=1)]


def test_extension_after_a_phone_number_is_not_cut_by_a_sub_column():
    """'전화 | 비고' 하위 열 아래에서 전화번호 뒤의 '(내선 24)'가 비고 열 자리까지 뻗어도 전화번호와 한 필드다. 나누면 '(내선 24)'가 비고 열로
    갔다(서식의 한 필드, _one_field)."""
    rows = [[(100, phone, 100), (240, "완료", 28)] for phone in ("042-123-4567", "042-234-5678", "042-345-6789")]
    rows.append([(100, "042-456-7890", 100), (205, "(내선 24)", 56)])
    items, grid = two_column_staff([(100, "전화", 28), (240, "비고", 28)], rows)
    assert spans_of(table_of(items, grid)) == ([["번호", "전화", "비고"]] + [[str(r), line[0][1], "완료"] for r, line in enumerate(rows[:3], start=1)]
                                               + [["4", "042-456-7890 (내선 24)<1x2>"]])


def wide_unit_table(subs):
    """3행 x 2열 격자의 둘째 열에 세로선 없는 하위 열 subs개: 하위 열 머리글 행, 한 줄짜리 소계 행, '1건'처럼 단위 붙은 값이 세 줄 쌓인 행."""
    width = 100 + 24 * subs + 20
    cells = [(r, c, 1, 1, x0, top, x1, bottom) for r, (top, bottom) in enumerate(((0, 20), (20, 40), (40, 110)))
             for c, (x0, x1) in enumerate(((0, 100), (100, width)))]
    items = [box(10, 2, "구분", w=40), box(10, 22, "소계", w=40)] + [box(10, 44 + 20 * line, LABELS[line], w=12) for line in range(3)]
    items += [box(104 + 24 * k, 2, f"{k % 12 + 1}월", w=18) for k in range(subs)] + [box(104 + 24 * k, 22, f"{k + 3}건", w=18) for k in range(subs)]
    items += [box(104 + 24 * k, 44 + 20 * line, f"{line + 1}건", w=18) for line in range(3) for k in range(subs)]
    return items, grid_of(3, 2, cells)


def test_wide_table_with_unit_counts_finds_each_box_column_once(monkeypatch):
    """하위 열 220개의 넓은 표에서 상자마다 소속 하위 열을 한 번씩만 찾는다. 한 줄짜리 머리글·소계 행을 내보낼 때 하위 열마다 모든 상자의
    열을 다시 찾아 상자 1,105개에 _column_of가 9만 8천 번 불리고 2.2초가 걸렸다(Codex 3차 검토 1)."""
    import screen_text.layout as layout
    lookups = [0]
    real_column_of, real_finder = layout._column_of, layout._band_finder

    def column_of(*args):
        lookups[0] += 1
        return real_column_of(*args)

    def band_finder(bands):
        find = real_finder(bands)

        def counted(item):
            lookups[0] += 1
            return find(item)
        return counted
    monkeypatch.setattr(layout, "_column_of", column_of)
    monkeypatch.setattr(layout, "_band_finder", band_finder)
    items, grid = wide_unit_table(220)
    table = table_of(items, grid)
    assert [len(row) for row in spans_of(table)] == [221] * 5
    assert texts_of(table)[2][:3] == ["가", "1건", "1건"]
    assert lookups[0] <= 5 * len(items)


@pytest.mark.parametrize("offset", [10, 6])
def test_one_missing_value_does_not_release_the_half_line_guard(offset):
    """행 이름이 '1명'(숫자 줄)인 칸 옆에서 대조군 값 하나가 빠져 숫자 칸끼리 줄 수가 달라도, 숫자 줄이 행 이름과 반 줄 어긋나면 한 행이다.
    줄 수가 다른 숫자 칸끼리 높이가 맞는 것만 보면 나눠 '1명'이 값 없는 행, 다음 행이 이름 없는 '13 (13.1%)'가 되었다(Codex 3차 검토 2)."""
    items, grid = adverse_events_row(offset, ("1명", "2명", "3명", "4명"))
    items = [item for item in items if not (item.x == 225 and item.y == 84 - offset)]
    assert texts_of(table_of(items, grid)) == [["이상반응", "투여군", "대조군"],
                                               ["1명 2명 3명 4명", "13 (13.1%) 11 (11.1%) 10 (10.1%)", "11 (11.2%) 6 (6.1%)"]]


def household_row(offset):
    """가구원 수별 표의 한 행: '1명' '2명' '3명' 세 줄 옆에 가구 수·비율 세 줄이 offset 화소 위에 놓인다(줄 수가 같다)."""
    cells = [(r, c, 1, 1, x0, top, x1, bottom) for r, (top, bottom) in enumerate(((0, 20), (20, 90)))
             for c, (x0, x1) in enumerate(((0, 120), (120, 220), (220, 320)))]
    items = [box(10, 2, "가구원", w=60), box(130, 2, "가구", w=50), box(230, 2, "비율", w=50)]
    items += [box(10, 24 + 20 * k, f"{k + 1}명", w=30) for k in range(3)]
    for k, (count, share) in enumerate((("1,234", "12.3%"), ("2,345", "23.4%"), ("3,456", "34.5%"))):
        items += [box(130, 24 + 20 * k - offset, count, w=50), box(230, 24 + 20 * k - offset, share, w=50)]
    return items, grid_of(2, 3, cells)


def test_numbers_more_than_half_a_line_above_same_count_row_names_stay_one_row():
    """줄 수가 같아도 숫자 줄이 행 이름('1명')보다 반 줄 넘게 위에 놓여 한 줄로 묶이지 않으면 짝지을 수 없어 한 행으로 둔다. 나누면 행 이름
    줄과 숫자 줄이 번갈아 놓인 여섯 행이 되었다(Claude 3차 검토)."""
    items, grid = household_row(10)
    assert texts_of(table_of(items, grid)) == [["가구원", "가구", "비율"], ["1명 2명 3명", "1,234 2,345 3,456", "12.3% 23.4% 34.5%"]]


def test_numbers_slightly_above_same_count_row_names_still_split():
    """줄 수가 같은 칸의 숫자 줄이 행 이름과 한 줄로 묶이는 만큼(6화소) 위면 차례대로 짝지어 나눈다."""
    items, grid = household_row(6)
    assert texts_of(table_of(items, grid))[1:] == [["1명", "1,234", "12.3%"], ["2명", "2,345", "23.4%"], ["3명", "3,456", "34.5%"]]


def test_one_missing_value_beside_level_row_names_still_splits():
    """값 하나가 빠져도 숫자 줄이 행 이름('2명' '3명' '4명')과 같은 높이면 쌓인 행으로 나눈다."""
    items, grid = adverse_events_row(0, ("1명", "2명", "3명", "4명"))
    items = [item for item in items if not (item.x == 225 and item.y == 84)]
    assert texts_of(table_of(items, grid))[1:] == [["1명", "", ""], ["2명", "13 (13.1%)", "11 (11.2%)"], ["3명", "11 (11.1%)", "6 (6.1%)"],
                                                   ["4명", "10 (10.1%)", ""]]


def test_sub_headers_of_two_neighbour_groups_are_both_headers():
    """이웃한 두 하위 열 묶음('증감' | '증감률')의 머리글 '전 체 | 남자 | 여자'는 서로의 행 이름이 아니다. 숫자 열을 이름 열로 보면 오른쪽 묶음의
    머리글 때문에 왼쪽 묶음의 머리글이 본문 행이 되어 하위 열을 잃었다(벤치 v2 tables 156728866_p046)."""
    columns = ((0, 180), (180, 360), (360, 440))
    cells = [(0, 0, 1, 1, 0, 0, 180, 20), (0, 1, 1, 1, 180, 0, 360, 20), (0, 2, 2, 1, 360, 0, 440, 40)]
    cells += [(r, c, 1, 1, x0, 20 * r, x1, 20 * r + 20) for r in range(1, 5) for c, (x0, x1) in enumerate(columns[:2])]
    cells += [(r, 2, 1, 1, 360, 20 * r, 440, 20 * r + 20) for r in range(2, 5)]
    items = [box(40, 2, "증감", w=40), box(220, 2, "증감률", w=50), box(380, 12, "산업", w=40)]
    for left in (0, 180):
        items += [box(left + 10, 22, "전 체", w=30), box(left + 70, 22, "남자", w=30), box(left + 130, 22, "여자", w=30)]
    rows = [("11.1", "-6.6", "17.7", "0.5", "-0.6", "1.9", "전체"), ("0.3", "0.2", "0.1", "3.1", "3.1", "3.1", "A"),
            ("-0.1", "-0.1", "0.0", "-6.9", "-7.8", "-1.3", "B")]
    for r, line in enumerate(rows, start=2):
        items += [box(x, 20 * r + 2, text, w=28) for x, text in zip((10, 70, 130, 190, 250, 310), line[:6])] + [box(380, 20 * r + 2, line[6], w=28)]
    assert spans_of(table_of(items, grid_of(5, 3, cells))) == [["증감<1x3>", "증감률<1x3>", "산업<2x1>"], ["전 체", "남자", "여자"] * 2,
                                                               *[list(line) for line in rows]]


def test_first_body_row_with_two_words_is_not_a_sub_header():
    """머리글이 한 상자('금액(비중)')인 칸에서 첫 본문 행만 '미집계 | (잠정)' 두 글자 상자여도 그 행은 하위 열 머리글이 아니다. 행 이름 칸의
    머리글('구분')이 이미 위에 있는 행은 본문 행이다. 머리글로 보면 모든 행의 금액과 비중이 열로 갈렸다(Codex 3차 검토 6)."""
    cells = [(r, c, 1, 1, x0, 20 * r, x1, 20 * r + 20) for r in range(5) for c, (x0, x1) in enumerate(((0, 80), (80, 300)))]
    items = [box(10, 2, "구분", w=40), box(130, 2, "금액(비중)", w=80)]
    rows = [("미집계", "(잠정)"), ("1,234", "(5.6%)"), ("2,345", "(7.8%)"), ("3,456", "(9.0%)")]
    for r, (amount, share) in enumerate(rows, start=1):
        items += [box(10, 2 + 20 * r, "가나다라"[r - 1], w=12), box(100, 2 + 20 * r, amount, w=8 * len(amount)), box(200, 2 + 20 * r, share, w=8 * len(share))]
    assert texts_of(table_of(items, grid_of(5, 2, cells))) == [["구분", "금액(비중)"]] + [["가나다라"[r], f"{a} {b}"] for r, (a, b) in enumerate(rows)]


# ---------- 이웃 칸의 수가 공백 낀 한 상자로 묶인 표(2026-11-27) ----------

ROW_NAMES = "가나다라마"


def bundle_rows(rows):
    """'7월 8월 9월' 하위 열 머리글 아래 칸에 놓인 줄. rows는 줄마다 [(x, 글자, 폭)]이다. 묶인 상자('4 5')는 폭이 하위 열 띠 둘을 덮는다."""
    items = list(SUB_HEADER)
    for k, line in enumerate(rows):
        items.append(box(10, 24 + 20 * k, ROW_NAMES[k]))
        items += [box(x, 24 + 20 * k, text, w=w) for x, text, w in line]
    return items


def numbers_at(*texts):
    """하위 열 띠마다(x 115·175·235) 수 하나짜리 상자."""
    return [(115 + 60 * k, text, 20) for k, text in enumerate(texts)]


def stacked_cell(lines):
    """세로선만 있는 '구분 | 7월 8월 9월' 두 칸 격자. 본문 lines줄이 격자의 한 행에 쌓인다."""
    bottom = 24 + 20 * lines
    return grid_of(2, 2, [(0, 0, 1, 1, 0, 0, 100, 20), (0, 1, 1, 1, 100, 0, 280, 20), (1, 0, 1, 1, 0, 20, 100, bottom), (1, 1, 1, 1, 100, 20, 280, bottom)])


BUNDLED = [numbers_at("1", "2", "3"), [(115, "4 5", 80), (235, "6", 20)], numbers_at("7", "8", "9")]
SPLIT = [["구분", "7월", "8월", "9월"], ["가", "1", "2", "3"], ["나", "4", "5", "6"], ["다", "7", "8", "9"]]


def test_bundled_numbers_are_split_into_the_sub_columns_of_other_lines():
    """위치 찾기가 이웃 하위 열의 두 수를 한 상자('4 5')로 읽어도 다른 줄의 수 하나짜리 상자가 그 폭 안에 띠 둘을 만들면 그 띠 자리로 나눠
    하위 열이 된다. 묶인 상자가 띠를 합쳐 열을 통째로 잃었다(벤치 v2 통계표 33쪽에 이런 상자 420개, 2026-11-27)."""
    items = bundle_rows(BUNDLED)
    table = table_of(items, stacked_cell(3))
    assert texts_of(table) == SPLIT
    assert_well_formed(table, items)


def test_bundled_numbers_are_split_in_ruled_rows():
    """행마다 가로선이 있는 표(_open_sub_columns)에서도 묶인 상자가 하위 열 둘을 하나로 합치지 않는다('7월 8월 | 9월'로 갈렸다)."""
    items = bundle_rows(BUNDLED)
    table = table_of(items, ruled_rows(4, ((0, 100), (100, 280))))
    assert texts_of(table) == SPLIT
    assert_well_formed(table, items)


def test_bundled_numbers_keep_a_table_without_lines_in_one_piece():
    """표 선이 없는 표에서 묶인 상자 하나가 두 열에 걸쳐 열 대응을 깨 표가 그 줄에서 끊겼다. 나누면 한 표다."""
    items = HEADER + bundle_rows(BUNDLED)[len(SUB_HEADER):]
    blocks = build_blocks(items)
    assert len(blocks) == 1 and texts_of(blocks[0]) == [["구분", "2023", "2024", "2025"]] + SPLIT[1:]


def test_split_pieces_keep_their_marks_and_score():
    """나눈 토막은 제 글자의 확인 필요 표시를 가져가고(묶인 '4 56'의 '6'은 '56'의 둘째 글자), 점수가 낮은 상자의 토막은 모두 확인 필요다."""
    rows = [numbers_at("1", "2", "3"), [(115, "4 56", 80), (235, "6", 20)], [(115, "7 8", 80), (235, "9", 20)], numbers_at("1", "2", "3")]
    items = [replace(item, unsure_chars=(3,)) if item.text == "4 56" else replace(item, score=.5) if item.text == "7 8" else item
             for item in bundle_rows(rows)]
    table = table_of(items, stacked_cell(4))
    assert texts_of(table)[2:4] == [["나", "4", "56", "6"], ["다", "7", "8", "9"]]
    four, fifty_six = table.rows[2][1], table.rows[2][2]
    assert not four.flagged and fifty_six.unsure_chars == (1,) and not fifty_six.unsure
    assert table.rows[3][1].unsure and table.rows[3][2].unsure and not table.rows[3][3].unsure
    assert [token for _, _, token in plain_with_spans([table])[1]] == ["6", "7", "8"]


def evidence_lines(*lines):
    """묶인 상자(y 24) 아래 줄(y 44·64·…)의 상자. lines는 줄마다 [(x, 글자, 폭)]이다."""
    return [box(x, 44 + 20 * k, text, w=w) for k, line in enumerate(lines) for x, text, w in line]


@pytest.mark.parametrize("text", ["2026. 11. 24.", "2026. 11. 24", "'25. 2.", "’25. 2.", "(2025. 11.)", "3 대 1", "총 12 34", "12 -", "- 12",
                                  "1,234 원", "1회 2회"])
def test_boxes_that_are_not_bundled_numbers_stay_whole(text):
    """날짜('2026. 11. 24.', 연도를 줄인 "'25. 2.", 괄호 든 '(2025. 11.)'), 글 속의 수('3 대 1', '총 12 34'), 수 하나와 줄표, 단위 붙은 수 하나,
    행 이름('1회')은 다른 줄의 띠가 토막 수만큼 있어도 나누지 않는다. 시안은 "'25. 2."를 날짜로 보지 않아, 아래 줄에서 따로 읽힌 "'25."와 '2.'를
    증거로 추진 일정 표의 날짜를 두 열로 갈랐다(29종 web plan-p015, 2026-11-27)."""
    count = len(text.split())
    item = box(115, 24, text, w=60 * count - 40)
    evidence = evidence_lines(numbers_at(*"123"[:count]), numbers_at(*"456"[:count]))
    assert layout._unbundle_numbers([item] + evidence) == [item] + evidence


def test_bundled_numbers_without_a_band_for_each_piece_stay_whole():
    """토막마다 띠가 없으면 나누지 않는다(글자 폭으로 자리를 어림하지 않는다): 다른 줄이 한 상자로 읽힌 전화번호(띠 하나), 한 칸의 숫자 목록
    ('1, 2, 3' 옆 줄의 수는 한 자리), 하위 열 하나에만 수가 있는 줄, 같은 줄의 상자(증거가 아니다)."""
    cases = [(box(115, 24, "042 123 4567", w=100), evidence_lines([(115, "042-123-4500", 100)], [(115, "042-123-4501", 100)])),
             (box(115, 24, "1, 2, 3", w=60), evidence_lines([(135, "4", 20)], [(135, "5", 20)])),
             (box(115, 24, "4 5", w=80), evidence_lines([(115, "1", 20)], [(115, "7", 20)])),
             (box(115, 24, "4 5", w=80), [box(115, 28, "1"), box(175, 20, "2")])]
    for item, evidence in cases:
        assert layout._unbundle_numbers([item] + evidence) == [item] + evidence


def test_boxes_outside_grids_use_only_nearby_lines_as_evidence():
    """표 선 밖에서는 세로로 상자 높이의 BUNDLE_REACH배 안의 상자만 증거다(멀리 있는 표의 수로 나누지 않는다). 격자 안은 격자 전체를 본다."""
    item = box(115, 4, "4 5", w=80)

    def numbers_below(lines):
        return [box(115, 4 + 16 * lines, "1"), box(175, 4 + 16 * lines, "2")]
    near, far = numbers_below(layout.BUNDLE_REACH - 1), numbers_below(layout.BUNDLE_REACH + 1)
    split = layout._unbundle_numbers([item] + near, layout.BUNDLE_REACH)
    assert [(b.text, b.x, b.w) for b in split[:2]] == [("4", 115, 20), ("5", 175, 20)] and split[2:] == near
    assert layout._unbundle_numbers([item] + far, layout.BUNDLE_REACH) == [item] + far
    assert [b.text for b in layout._unbundle_numbers([item] + far)] == ["4", "5", "1", "2"]


def test_pieces_of_a_split_box_are_evidence_for_the_next_bundled_box():
    """나눈 토막도 다음 묶인 상자의 증거다. 맨 위 묶인 줄은 수 줄과 BUNDLE_REACH보다 멀지만 가운데 묶인 줄과는 가깝다."""
    top, middle = box(115, 0, "1 2", w=80), box(115, 16 * 20, "3 4", w=80)
    bottom = [box(115, 16 * 40, "5"), box(175, 16 * 40, "6")]
    assert [b.text for b in layout._unbundle_numbers([top, middle] + bottom, layout.BUNDLE_REACH)] == ["1", "2", "3", "4", "5", "6"]


def test_glued_numbers_do_not_merge_the_sub_columns():
    """공백 없이 두 수가 붙어 읽힌 상자('180.1161.2')는 나눌 수 없어도 하위 열 띠를 합치지 않는다. 띠는 수 하나짜리 상자로만 만든다."""
    items = bundle_rows([numbers_at("1", "2", "3"), [(115, "180.1161.2", 80), (235, "6", 20)], numbers_at("7", "8", "9")])
    table = table_of(items, stacked_cell(3))
    assert texts_of(table) == [["구분", "7월", "8월", "9월"], ["가", "1", "2", "3"], ["나", "180.1161.2", "", "6"], ["다", "7", "8", "9"]]
    assert_well_formed(table, items)


SPACED_MINUS = [(113, "-", 6), (121, "5", 14), (175, "6", 20), (235, "7", 20)]   # 띠 하나에 상자 둘('- 5'의 줄표와 수)


@pytest.mark.parametrize("doubled", [1, 2])
def test_a_few_lines_with_two_boxes_in_one_band_still_split(doubled):
    """한 띠에 상자 둘이 든 줄('- 5')이 SUB_DUPLICATE_SHARE(다섯 줄 중 한 줄)까지면 하위 열로 나누고 두 상자는 한 칸에 모인다. 넘으면(두 줄)
    예전처럼 나누지 않는다. 그런 줄이 하나만 있어도 열을 통째로 포기했다(2026-11-27)."""
    assert 1 / 5 <= layout.SUB_DUPLICATE_SHARE < 2 / 5
    items = bundle_rows([SPACED_MINUS] * doubled + [numbers_at("1", "2", "3")] * (5 - doubled))
    table = table_of(items, stacked_cell(5))
    if doubled == 1:
        assert texts_of(table)[1:] == [["가", "- 5", "6", "7"]] + [[name, "1", "2", "3"] for name in "나다라마"]
    else:
        assert texts_of(table)[1:] == [["가", "- 5 6 7"], ["나", "- 5 6 7"]] + [[name, "1 2 3"] for name in "다라마"]
    assert_well_formed(table, items)


def test_a_page_of_bundled_numbers_is_split_without_scanning_every_box():
    """상자 1,024개(묶인 상자 256개의 폭 안에 수 하나짜리 상자 512개가 모두 든 최악 꼴)도 곧 나눈다. 증거는 가운데 x 차례의 이분 탐색으로 폭
    안의 상자만 본다(이 꼴 약 60 ms, 2026-11-27). 공백 조합을 훑던 지운 시안은 상자 32개에 5초가 걸렸다."""
    import time
    items = []
    for r in range(512):
        y = 4 + 20 * r
        items += [box(50, y, "1 2", w=60), box(4, y, "가")] if r % 2 else [box(50, y, "1"), box(90, y, "2")]
    started = time.perf_counter()
    out = layout._unbundle_numbers(items)
    assert time.perf_counter() - started < 1.0
    assert len(out) == 1280 and not any(" " in b.text for b in out)


def ruled_bundles(tokens, lines, bundles):
    """행마다 가로선이 있는 2열 격자(행 높이 20)의 오른쪽 칸에 수 하나짜리 상자 lines줄(줄마다 tokens개)과 tokens개가 묶인 상자 bundles줄(검토 재현 꼴)."""
    right = 100 + 40 * tokens + 10
    items = []
    for r in range(lines + bundles):
        y = 20 * r + 2
        if r < lines:
            items += [box(100 + 40 * k, y, str(k)) for k in range(tokens)]
        else:
            items.append(box(100, y, " ".join(str(k) for k in range(tokens)), w=40 * tokens - 20))
    return items, ruled_rows(lines + bundles, ((0, 90), (90, right)))


@pytest.mark.parametrize("tokens, lines", [(16, 32), (32, 16)])
def test_bundles_with_too_many_pieces_stay_whole_and_the_page_stays_fast(tokens, lines):
    """토막이 BUNDLE_PIECES보다 많은 묶인 상자는 나누지 않는다. 행마다 가로선이 있는 2열 격자에 상자 1,024개(묶인 상자 512줄)를 나누면 8,704·16,880상자가
    되어 조립이 1.9·3.5초였다(2026-11-27 검토, 조립은 UI 스레드에서 돈다). 벤치 v2·29종·stat에서 실제로 나눈 묶인 상자는 10토막까지였다."""
    import time
    items, grid = ruled_bundles(tokens, lines, 512)
    assert len(items) == 1024 and tokens > layout.BUNDLE_PIECES
    assert layout._unbundle_numbers(items) is items
    started = time.perf_counter()
    table_of(items, grid)
    assert time.perf_counter() - started < 1.0


def test_a_page_without_lines_full_of_wide_bundles_stays_fast():
    """선 없는 97행에 행마다 32수가 묶인 상자 8개, 가운데 한 행만 낱개로 읽힌 1,024상자(Codex 검토)는 나누면 24,832상자가 되어 조립이 23 ms에서 4초가
    되었다. 토막이 많은 묶음은 나누지 않는다."""
    import time
    items = []
    for r in range(97):
        for g in range(8):
            x = 4 + 396 * g
            if r == 48:
                items += [box(x + 12 * c, 20 * r + 2, "1", w=8) for c in range(32)]
            else:
                items.append(box(x, 20 * r + 2, " ".join(["1"] * 32), w=380))
    assert len(items) == 1024 and layout._unbundle_numbers(items, layout.BUNDLE_REACH) is items
    started = time.perf_counter()
    build_blocks(items)
    assert time.perf_counter() - started < 1.0


@pytest.mark.parametrize("tokens, lines, bundles, split", [(8, 64, 448, False), (4, 64, 300, True)])
def test_bundles_split_only_while_the_page_grows_by_at_most_bundle_extra_boxes(tokens, lines, bundles, split):
    """한 번 조립에서 나눠 늘어나는 상자는 BUNDLE_EXTRA까지다. 넘으면 그 칸의 묶인 상자를 하나도 나누지 않는다(8토막 448개는 3,136개가 는다). 실제 쪽에서
    가장 많이 는 것은 143개였다(벤치 v2 통계표). 그 안이면 나누고 곧 조립한다(4토막 300개는 900개가 는다)."""
    import time
    items, grid = ruled_bundles(tokens, lines, bundles)
    out = layout._unbundle_numbers(items)
    assert (out is not items) == split and (len(out) - len(items) <= layout.BUNDLE_EXTRA)
    started = time.perf_counter()
    table_of(items, grid)
    assert time.perf_counter() - started < 1.0


def test_slots_pick_the_same_cell_as_a_scan_of_every_cell():
    """_slots는 칸 위아래 끝으로 나눈 띠의 칸만 보지만 모든 칸을 격자 차례로 훑을 때와 같은 칸을 고른다: 가운데가 칸 끝 위에 놓이면 격자 차례로 앞
    칸, 어느 칸에도 들지 않으면 가장 가까운 칸이다. 모든 칸을 훑으면 상자 수 x 칸 수라 나눈 상자 8,704개 x 칸 1,088개에 1.9초가 걸렸다."""
    cells = [(0, 0, 2, 1, 0, 0, 50, 40), (0, 1, 1, 1, 50, 0, 100, 20), (1, 1, 1, 1, 50, 20, 100, 40), (2, 0, 1, 2, 0, 40, 100, 60)]
    grid = grid_of(3, 2, cells)
    items = [TextBox(x - 4, y - 3, 8, 6, "1", .99) for x in (-10, 0, 25, 50, 75, 100, 130) for y in (-5, 0, 10, 20, 30, 40, 50, 60, 70)]

    def scan(item):
        cell = next((c for c in grid.cells if layout._inside(item, c)), None)
        if cell is None:
            x, y = item.x + item.w / 2, item.y + item.h / 2
            cell = min(grid.cells, key=lambda c: abs((c.left + c.right) / 2 - x) + abs((c.top + c.bottom) / 2 - y))
        return cell.row, cell.column
    expected = {(cell.row, cell.column): [] for cell in grid.cells}
    for item in items:
        expected[scan(item)].append(item)
    assert layout._slots(grid, items) == expected


@pytest.mark.parametrize("neighbour", [True, False])
def test_bundle_just_over_a_column_line_keeps_its_pieces_in_its_own_cell(neighbour):
    """한 칸의 묶인 상자가 세로선을 조금 넘었으면 너머 칸의 수를 증거로 토막을 그 칸에 보내지 않는다(_over_line: 너머로 가는 토막은 글자 차례로 어림한
    자리도 너머여야 한다). ㄱ자 머리글 표에서 '계' 칸의 '1,234 (5.6%)'가 세로선을 7px 넘자 '남' 칸이 '(5.6%) 77'이 되었다(Codex 검토)."""
    image, coords, original = statistics_header()
    items = [b for b in original if b.text not in ("1", "2", "4", "5")]
    items += [box(102, 87, "1,234 (5.6%)", w=65), box(122, 117, "27", w=14), box(161, 117, "3", w=6)] + ([box(184, 87, "77", w=22)] if neighbour else [])
    table = table_of(items, find_grids(image, coords)[0])
    assert texts_of(table)[2:] == [["가", "1,234 (5.6%)", "77" if neighbour else "", "3"], ["나", "27", "3", "6"]]
    assert_well_formed(table, items)


def test_bundle_read_across_a_column_line_goes_to_both_cells():
    """위치 찾기가 세로선을 가로질러 이웃 두 칸의 수를 한 상자로 읽었으면('2,233 106.8'이 두 칸에 반씩 걸침) 토막은 제 칸으로 간다. ㄱ자 머리글 격자는
    상자를 칸에 맞춰 자르지 않아 벤치 v2 통계표에 이런 상자가 많다(토막을 원래 칸에 가두던 수정 시안은 통계표 5쪽이 나빠졌다)."""
    image, coords, original = statistics_header()
    items = [b for b in original if b.text not in ("1", "2")]
    items += [box(115, 87, "1 2", w=95)]
    table = table_of(items, find_grids(image, coords)[0])
    assert texts_of(table)[2:] == [["가", "1", "2", "3"], ["나", "4", "5", "6"]]
    assert_well_formed(table, items)


@pytest.mark.parametrize("gap", [14, 20])
def test_a_date_with_its_time_stays_one_field(gap):
    """날짜가 든 상자('2026-11-24 09:30')는 묶인 수가 아니다. 네 줄 중 한 줄만 날짜와 시각이 두 상자로 읽히자 나머지 세 줄도 갈렸고, 2단 판정이 날짜
    넷을 먼저, 시각 넷을 나중에 읽었다(Codex 검토)."""
    items = [box(2, 20 * r + 2, f"2026-11-{24 + r} {9 + r:02d}:30", w=123 + gap) for r in range(3)]
    items += [box(2, 62, "2026-11-27", w=77), box(79 + gap, 62, "12:30", w=46)]
    assert layout._unbundle_numbers(items, layout.BUNDLE_REACH) is items
    assert layout.to_plain(build_blocks(items)).split("\n") == ["2026-11-24 09:30", "2026-11-25 10:30", "2026-11-26 11:30", "2026-11-27 12:30"]


def test_split_boxes_outside_grids_do_not_turn_lines_into_two_columns():
    """표 선 밖에서 나눈 토막이 두 단 사이 빈 띠를 만들면(2단 판정 _gutter가 바뀌면) 나누지 않는다. 네 줄 중 한 줄만 두 상자로 읽힌 수 두 개를 줄마다
    나누면 왼쪽 수 넷을 먼저, 오른쪽 수 넷을 나중에 읽었다(Codex 검토의 날짜·시각과 같은 길)."""
    items = [box(2, 20 * r + 2, f"{r + 1}23,456,789 {r + 1}2,345", w=137) for r in range(3)]
    items += [box(2, 62, "423,456,789", w=77), box(93, 62, "42,345", w=46)]
    assert len(layout._unbundle_numbers(items, layout.BUNDLE_REACH)) == 8
    assert layout.to_plain(build_blocks(items)).split("\n") == ["123,456,789 12,345", "223,456,789 22,345", "323,456,789 32,345", "423,456,789 42,345"]


@pytest.mark.parametrize("text, pieces", [
    ("044 200 1215", [(115, "044", 21), (145, "200", 21), (175, "1781", 28)]),    # 띄어 쓴 전화번호(staff hold-spaced-21)
    ("02 2100 6295", [(115, "02", 14), (145, "2100", 28), (185, "1323", 28)]),
    ("044 200", [(115, "044", 21), (145, "200", 21)]),
    ("110 123 456789", [(115, "110", 21), (145, "234", 21), (175, "567890", 42)]),   # 띄어 쓴 계좌번호
])
def test_spaced_phone_and_account_numbers_stay_whole(text, pieces):
    """맨 숫자 2~3토막이고 첫 토막이 0으로 시작하는 두 자리 이상이거나, 세 토막의 끝 토막이 4자리 이상인 번호 꼴은 나누지 않는다. 다른 줄에 따로 읽힌
    '044 | 200 | 1781'을 증거로 '044 200 1215'를 세 칸으로 갈랐다(staff hold-spaced-21, 반례 필드 갈림 22→26)."""
    item = box(115, 24, text, w=100)
    evidence = evidence_lines(pieces, pieces)
    assert layout._unbundle_numbers([item] + evidence) == [item] + evidence


@pytest.mark.parametrize("text", ["2016 2017 2018", "2020 2021", "362 8271", "0 12", "12 345 6"])
def test_years_and_plain_counts_are_still_split(text):
    """모두 연도인 토막('2016 2017 2018', 벤치 v2 통계표 머리글)과 번호 꼴이 아닌 맨 숫자('362 8271', stat edge-dev-dot-041)는 그대로 나눈다."""
    tokens = text.split()
    item = box(115, 24, text, w=60 * len(tokens) - 20)
    evidence = evidence_lines(numbers_at(*tokens), numbers_at(*tokens))
    assert [b.text for b in layout._unbundle_numbers([item] + evidence)][:len(tokens)] == tokens


def test_four_number_columns_without_a_sub_header_stay_in_one_cell():
    """띠가 넷이어도 하위 열 머리글이 없으면 나누지 않는다. 머리글 없이 띠 넷 이상을 나누는 시안 규칙은 표 선 격자를 바꾸지 않는 지금 벤치·stat·
    29종에서 바꾼 판독이 없어 넣지 않았다(2026-11-27)."""
    items = [box(10, 2, "구분", w=40), box(160, 2, "2023년", w=60)]
    for k in range(3):
        items += [box(10, 24 + 20 * k, ROW_NAMES[k])] + [box(110 + 42 * c, 24 + 20 * k, str(4 * k + c)) for c in range(4)]
    assert texts_of(table_of(items, stacked_cell(3))) == [["구분", "2023년"]] + [[ROW_NAMES[k], " ".join(str(4 * k + c) for c in range(4))] for k in range(3)]


# ---------- 값 줄 아래 괄호 수 줄('1,315' / '(100.0%)')이 두 행인 표(2026-11-27) ----------

PAIR_COLUMNS = ((0, 100), (100, 180), (180, 260), (260, 340))
PAIR_HEADER = [box(10, 2, "구분", w=40), box(120, 2, "2023", w=40), box(200, 2, "2024", w=40), box(280, 2, "합계", w=40)]


def paired_rows(rows):
    """행마다 가로선이 있는 표(본문 행 높이 64). 행 이름과 한 줄짜리 칸은 첫 두 줄의 세로 가운데(행 위 끝 14)에, 여러 줄 칸은 행 위 끝 4부터 20px
    간격으로 놓는다. rows는 행마다 (이름, 칸마다 줄 글자 튜플…)이다."""
    cells = [(0, c, 1, 1, x0, 0, x1, 20) for c, (x0, x1) in enumerate(PAIR_COLUMNS)]
    cells += [(r + 1, c, 1, 1, x0, 20 + 64 * r, x1, 84 + 64 * r) for r in range(len(rows)) for c, (x0, x1) in enumerate(PAIR_COLUMNS)]
    items = list(PAIR_HEADER)
    for r, (name, *values) in enumerate(rows):
        top = 20 + 64 * r
        items.append(box(10, top + 14, name, w=12 * len(name)))
        for (x0, _), lines in zip(PAIR_COLUMNS[1:], values):
            items += [box(x0 + 5, top + (14 if len(lines) == 1 else 4 + 20 * k), text, w=8 * len(text)) for k, text in enumerate(lines)]
    return items, grid_of(len(rows) + 1, len(PAIR_COLUMNS), cells)


def test_values_over_bracketed_numbers_are_two_rows():
    """사방에 선이 있는 행에서 칸 둘 이상이 '값 / (괄호 수)' 두 줄이고 윗줄끼리·아랫줄끼리 높이가 맞으면 두 행이다. 행 이름과 한 줄짜리 칸은 두 행에
    걸친다(벤치 v2 tables 156756008_p015 등, 정답은 두 행). 예전에는 '1,315 (100.0%)'를 한 칸으로 이었다."""
    items, grid = paired_rows([("서울", ("1,315", "(100.0%)"), ("2,000", "(50.0%)"), ("3,315",)),
                               ("부산", ("300", "(22.8%)"), ("40", "(△2.0)"), ("340",))])
    table = table_of(items, grid)
    assert spans_of(table) == [["구분", "2023", "2024", "합계"], ["서울<2x1>", "1,315", "2,000", "3,315<2x1>"], ["(100.0%)", "(50.0%)"],
                               ["부산<2x1>", "300", "40", "340<2x1>"], ["(22.8%)", "(△2.0)"]]
    assert_well_formed(table, items)


@pytest.mark.parametrize("values", [
    (("1,315", "(100.0%)", "(잠정)"), ("2,000", "(50.0%)")),   # 세 줄 칸이 있다
    (("1,315", "(100.0%)"), ("2,000",)),                      # 두 줄 칸이 하나뿐이다
    (("정비", "(예정)"), ("보수", "(완료)")),                   # 글자만 든 두 줄(감긴 글)
    (("1,315", "100.0%"), ("2,000", "50.0%")),                # 아랫줄이 괄호 수가 아니다
])
def test_two_line_cells_that_are_not_values_over_brackets_stay_one_row(values):
    """세 줄 넘는 칸이 있거나, 값 / 괄호 수 칸이 하나뿐이거나, 두 줄이 수 / 괄호 수가 아니면 예전처럼 칸 글자를 이은 한 행이다."""
    items, grid = paired_rows([("서울", *values, ("3,315",))])
    table = table_of(items, grid)
    assert texts_of(table) == [["구분", "2023", "2024", "합계"], ["서울", *(" ".join(lines) for lines in values), "3,315"]]
    assert_well_formed(table, items)


def test_other_cells_of_a_value_and_share_row_follow_their_line_heights():
    """값 / (괄호 수) 두 행으로 나눈 행의 나머지 칸도 줄 높이대로 놓는다: 아랫줄 높이의 '(10%)'만 든 칸은 아랫행, '20 / -'는 줄마다 제 행이다. 두 행에
    걸친 한 칸으로 두면 '(10%)'가 윗행에 가고 '20 -'가 한 칸이 되었다(Codex 검토). 두 줄 가운데에 놓인 행 이름은 두 행에 걸친다."""
    items, grid = paired_rows([("서울", ("100", "(50%)"), ("80", "(40%)"), ("20", "-"))])
    table = table_of(items, grid)
    assert spans_of(table)[1:] == [["서울<2x1>", "100", "80", "20"], ["(50%)", "(40%)", "-"]]
    assert_well_formed(table, items)
    items, grid = paired_rows([("서울", ("100", "(50%)"), ("80", "(40%)"), ("(10%)",))])
    items = [replace(item, y=44) if item.text == "(10%)" else item for item in items]
    table = table_of(items, grid)
    assert spans_of(table)[1:] == [["서울<2x1>", "100", "80", ""], ["(50%)", "(40%)", "(10%)"]]
    assert_well_formed(table, items)


@pytest.mark.parametrize("bundled", [False, True])
def test_value_and_share_rows_keep_the_sub_columns_of_their_cells(bundled):
    """'1월 | 2월' 하위 열이 있는 칸의 값 / 괄호 수 두 줄도 하위 열대로 나눈다. 두 행 모두 두 하위 열에 걸친 한 칸('10 20' / '(33%) (67%)')이 되어 2월이
    비었다(Codex 검토). 묶여 읽힌 상자('10 20')도 나눈 토막으로 같다."""
    cells = [(r, c, 1, 1, x0, top, x1, bottom) for r, (top, bottom) in enumerate([(0, 20), (20, 90), (90, 146)])
             for c, (x0, x1) in enumerate(((0, 100), (100, 260), (260, 360)))]
    items = [box(10, 2, "구분", w=35), box(112, 2, "1월", w=30), box(198, 2, "2월", w=30), box(270, 2, "합계", w=43)]
    for k, name in enumerate(["서울", "대전", "부산"]):
        y = 24 + 20 * k
        items += [box(10, y, name, w=35), box(112, y, "12"), box(198, y, "18"), box(270, y, "30")]
    items += [box(10, 106, "인천", w=35), box(270, 96, "30"), box(270, 116, "(100%)", w=52)]
    if bundled:
        items += [box(112, 96, "10 20", w=110), box(112, 116, "(33%) (67%)", w=125)]
    else:
        items += [box(112, 96, "10"), box(198, 96, "20"), box(112, 116, "(33%)", w=45), box(198, 116, "(67%)", w=45)]
    table = table_of(items, grid_of(3, 3, cells))
    assert spans_of(table)[4:] == [["인천<2x1>", "10", "20", "30"], ["(33%)", "(67%)", "(100%)"]]
    assert_well_formed(table, items)


def test_names_level_with_the_value_line_still_span_the_share_row():
    """행 이름·합계가 값 줄 높이에 놓여 쌓인 행 두 줄로 나뉠 때도 둘째 줄이 괄호 수 줄이면, 그 줄에 글자가 없는 칸은 두 행에 걸친다(Claude 검토). 걸치지
    않으면 괄호 수 행의 이름 칸이 빈 칸으로 남아 행 이름이 가운데 놓인 같은 표와 모양이 달랐다."""
    items, grid = paired_rows([("서울", ("1,315", "(100.0%)"), ("2,000", "(50.0%)"), ("3,315",)),
                               ("부산", ("300", "(22.8%)"), ("40", "(△2.0)"), ("340",))])
    items = [replace(item, y=item.y - 10) if item.text in ("서울", "부산", "3,315", "340") else item for item in items]
    table = table_of(items, grid)
    assert spans_of(table) == [["구분", "2023", "2024", "합계"], ["서울<2x1>", "1,315", "2,000", "3,315<2x1>"], ["(100.0%)", "(50.0%)"],
                               ["부산<2x1>", "300", "40", "340<2x1>"], ["(22.8%)", "(△2.0)"]]
    assert_well_formed(table, items)


def test_bracketed_lines_at_different_heights_stay_one_row():
    """괄호 수 줄끼리 높이가 맞지 않으면(줄 높이의 LINE_OVERLAP 넘게 어긋남) 두 행으로 나누지 않는다."""
    items, grid = paired_rows([("서울", ("1,315", "(100.0%)"), ("2,000", "(50.0%)"), ("3,315",))])
    items = [replace(item, y=item.y + 10) if item.text == "(50.0%)" else item for item in items]
    assert texts_of(table_of(items, grid))[1] == ["서울", "1,315 (100.0%)", "2,000 (50.0%)", "3,315"]


@pytest.mark.parametrize("offset", [10, 6])
def test_numbers_beside_their_bracketed_shares_half_a_line_off_stay_one_row(offset):
    """의약품 허가 표(분류 한 줄과 항목 세 줄 옆 숫자 세 줄)에서 값과 비율이 따로 읽힌 상자('13' '(13.1%)')여도 한 행이다(434e759와 같다)."""
    items, grid = adverse_events_row(offset)
    split = []
    for item in items:
        if " (" in item.text:
            value, share = item.text.split(" ")
            split += [replace(item, w=8 * len(value), text=value), replace(item, x=item.x + 8 * len(value) + 6, w=8 * len(share), text=share)]
        else:
            split.append(item)
    assert texts_of(table_of(split, grid)) == [["이상반응", "투여군", "대조군"],
                                               ["호흡기 기침 코피 호흡곤란", "13 (13.1%) 11 (11.1%) 10 (10.1%)", "11 (11.2%) 6 (6.1%) 11 (11.2%)"]]


def stacked_pairs(plain, records):
    """세로선과 머리글 선만 있는 '구분 | 2023 | 2024 | 합계' 표(본문 한 격자 행). plain은 이름과 값이 한 줄에 놓인 행 (이름, 값, 값, 합계)이고, 그 아래
    records는 (이름, 값, 값, 합계, 괄호 수, 괄호 수)마다 두 값 열의 값 줄 / 이름·합계 줄 / 두 값 열의 괄호 수 줄을 12px(글자 높이의 0.75배)씩 어긋나게 놓는다."""
    items = list(PAIR_HEADER)
    xs = [x0 + 5 for x0, _ in PAIR_COLUMNS]
    for k, line in enumerate(plain):
        items += [box(x, 24 + 20 * k, text, w=8 * len(text)) for x, text in zip(xs, line)]
    for k, (name, left, right, total, left_share, right_share) in enumerate(records):
        y = 24 + 20 * len(plain) + 40 * k
        items += [box(xs[1], y, left, w=8 * len(left)), box(xs[2], y, right, w=8 * len(right))]
        items += [box(xs[0], y + 12, name, w=12 * len(name)), box(xs[3], y + 12, total, w=8 * len(total))]
        items += [box(xs[1], y + 24, left_share, w=8 * len(left_share)), box(xs[2], y + 24, right_share, w=8 * len(right_share))]
    bottom = 24 + 20 * len(plain) + 40 * len(records) + 4
    cells = [(0, c, 1, 1, x0, 0, x1, 20) for c, (x0, x1) in enumerate(PAIR_COLUMNS)] + [(1, c, 1, 1, x0, 20, x1, bottom) for c, (x0, x1) in enumerate(PAIR_COLUMNS)]
    return items, grid_of(2, len(PAIR_COLUMNS), cells)


PAIR_RECORDS = [("부산", "1,315", "2,000", "3,315", "(100.0%)", "(50.0%)"), ("대구", "300", "40", "340", "(22.8%)", "(2.0%)")]


def test_stacked_values_over_brackets_beside_centred_names_join_into_two_rows():
    """본문이 격자의 한 행에 쌓인 표에서 일부 열의 값 줄 / 행 이름·나머지 열 줄 / 같은 열의 괄호 수 줄이 반 줄씩 어긋나 되풀이되면 앞 두 줄이 한 행이다.
    괄호 수 줄에 글자가 없는 칸(행 이름·합계)은 두 행에 걸친다(벤치 v2 tables 156731572_p008). 예전에는 값·이름·괄호 수가 따로 세 행이었다."""
    items, grid = stacked_pairs([("서울", "10", "20", "30")], PAIR_RECORDS)
    table = table_of(items, grid)
    assert spans_of(table) == [["구분", "2023", "2024", "합계"], ["서울", "10", "20", "30"],
                               ["부산<2x1>", "1,315", "2,000", "3,315<2x1>"], ["(100.0%)", "(50.0%)"],
                               ["대구<2x1>", "300", "40", "340<2x1>"], ["(22.8%)", "(2.0%)"]]
    assert_well_formed(table, items)


def test_one_stacked_value_over_brackets_keeps_its_three_rows():
    """세 줄 묶음이 한 번뿐이면(PAIR_REPEATS 미만) 합치지 않고 예전처럼 줄마다 행이다. 행 이름은 두 글자다(한 글자 이름만 쌓이면 세로로 쓴 칸이다)."""
    assert layout.PAIR_REPEATS == 2
    items, grid = stacked_pairs([("서울", "10", "20", "30"), ("인천", "40", "50", "90")], PAIR_RECORDS[:1])
    assert texts_of(table_of(items, grid))[1:] == [["서울", "10", "20", "30"], ["인천", "40", "50", "90"], ["", "1,315", "2,000", ""],
                                                   ["부산", "", "", "3,315"], ["", "(100.0%)", "(50.0%)", ""]]


# ---------- 머리글 없는 연락처 띠(보도자료 담당자 표, 2026-11-27) ----------
# 직위·이름·연락처가 세로선 없이 한 칸에 놓이고 머리글이 없는 표. 상자를 자르지 않고 줄마다 k번째 상자를 한 열로 모아 열마다 한쪽 끝이나
# 가운데가 맞고 한 열이 전화번호·메일일 때만 나눈다(layout._contact_cuts). 아래 반례는 모두 예전처럼 한 칸이다.

def contact_texts(lines):
    """contact_table(lines)의 연락처 칸 쪽 글자(행마다 넷째 열부터)."""
    items, grid = contact_table(lines)
    table = table_of(items, grid)
    assert_well_formed(table, items)
    return [row[3:] for row in texts_of(table)]


def one_cell(lines):
    return [[" ".join(text for _, text, _ in line)] for line in lines]


def fields(lines):
    return [[text for _, text, _ in line] for line in lines]


@pytest.mark.parametrize("rows", [3, 4])
def test_contact_fields_without_a_header_become_table_columns(rows):
    """머리글 없는 담당자 표의 직위·이름·전화는 세 줄 이상 같은 자리에 되풀이되면 표의 열이다(벤치 v2 tables 담당자 표 11쪽)."""
    assert contact_texts(STAFF[:rows]) == fields(STAFF[:rows])


def test_mail_addresses_count_as_the_contact_column():
    """연락처 열은 전화번호와 메일 주소가 섞여도 된다."""
    lines = [STAFF[0], [(255, "사무관", 42), (310, "김민수", 42), (370, "minsu@korea.kr", 98)],
             [(255, "주무관", 42), (310, "이서연", 42), (370, "seoyeon@korea.kr", 112)]]
    assert contact_texts(lines) == fields(lines)


def test_contact_fields_lined_up_by_their_centre_or_right_edge_are_columns():
    """열마다 왼쪽 끝이 아니라 가운데(직위·이름)나 오른쪽 끝(전화)이 맞아도 열이다."""
    lines = [[(269, "장", 14), (318, "한별", 28), (386, "02-2100-4338", 84)],
             [(255, "사무관", 42), (311, "김민수", 42), (370, "044-215-4512", 100)],
             [(255, "주무관", 42), (304, "제갈하은", 56), (370, "044-215-4513", 100)]]
    assert contact_texts(lines) == fields(lines)


def test_contact_line_read_as_one_box_stays_one_merged_cell():
    """한 상자로 붙어 읽힌 줄은 자르지 않고 하위 열 모두에 걸친 병합 칸으로 둔다(상자를 공백에서 자르던 지운 시안은 이름·부서를 잘못 갈랐다)."""
    lines = STAFF[:3] + [[(255, "주무관 박지훈 (044-215-4514)", 215)]]
    items, grid = contact_table(lines)
    table = table_of(items, grid)
    assert [row[-3:] for row in spans_of(table)[:3]] == fields(STAFF[:3])
    assert spans_of(table)[3][-1] == "주무관 박지훈 (044-215-4514)<1x3>"
    assert_well_formed(table, items)


def test_title_above_contact_fields_spans_all_of_them():
    """연락처 줄 위의 제목은 한 하위 열 안에만 놓여도 하위 열 모두에 걸친다."""
    items = [box(10, 2, "구분", w=30), box(230, 2, "연락처", w=42)]
    for r, line in enumerate(STAFF[:3], start=1):
        items += [box(10, 2 + 20 * r, "담당", w=28)] + [box(x - 150, 2 + 20 * r, text, w=w) for x, text, w in line]
    table = table_of(items, ruled_rows(4, ((0, 80), (80, 400))))
    assert spans_of(table) == [["구분", "연락처<1x3>"]] + [["담당", *line] for line in fields(STAFF[:3])]


ADDRESSES = [[(255, "문연우", 42), (303, "세종시", 42), (351, "나래길", 42), (399, "42", 14), (419, "044-200-4000", 96)],
             [(255, "홍지우", 42), (303, "경기도", 42), (351, "한누리대로", 70), (427, "7", 7), (440, "02-2100-4675", 72)],
             [(255, "한별이", 42), (303, "대전시", 42), (351, "청사로", 42), (399, "189", 21), (426, "042-481-4114", 90)]]
NOTES = [[(255, "044-200-7084", 96), (357, "인사", 28), (391, "발령", 28), (425, "대기", 28)],
         [(255, "044-200-4338", 96), (357, "복귀", 28), (391, "예정일", 42), (439, "통보", 28)],
         [(255, "044-200-1234", 96), (357, "교육", 28), (391, "파견", 28), (425, "예정", 28)]]
FORM = [[(255, "성명", 28), (289, "윤봄", 28), (323, "(인)", 26)], [(255, "연락처", 42), (303, "010-5443-9187", 104)],
        [(255, "소속", 28), (289, "부서", 28), (323, "정책기획과", 70)]] * 2
APPROVALS = [[(255, "류담", 28), (289, "(서명)", 40)], [(255, "김솔", 28), (289, "(인)", 26)], [(255, "한별", 28), (289, "(인)", 26)]]
SCHEDULE = [[(255, "09:30", 35), (296, "조사 대상 지역 점검", 110), (412, "교육장", 42)],
            [(255, "10:30", 35), (296, "장비 사용 안내", 80), (412, "본관 회의실", 70)],
            [(255, "11:30", 35), (296, "질의 응답", 56), (412, "본관 회의실", 70)]]
SPACED_PHONES = [[(255, "윤봄", 28), (310, "044 200 6352", 84)], [(255, "정하람", 42), (310, "044 200 9429", 84)],
                 [(255, "선우지안", 56), (310, "02 2100 8467", 84)]]
SPACED_PIECES = [[(255, "윤봄", 28), (310, "044", 21), (337, "200", 21), (364, "6352", 28)],
                 [(255, "정하람", 42), (310, "044", 21), (337, "200", 21), (364, "9429", 28)],
                 [(255, "선우지안", 56), (310, "02", 14), (330, "2100", 28), (364, "8467", 28)]]
GWANBO = [[(255, "증)", 20), (281, "269", 21)], [(255, "증)", 20), (281, "1,290", 35)], [(255, "감)", 20), (281, "57", 14)]]
UNEVEN = [STAFF[0], [(310, "김민수", 42), (370, "(044-215-4512)", 100)], STAFF[2] + [(475, "(겸)", 26)], [(370, "(044-215-4514)", 100)],
          [(255, "주무관", 42), (370, "(044-215-4515)", 100)]]
EXTENSIONS = [[(255, phone, 100), (365, extension, 56)] for phone, extension in
              (("044-215-4505", "(내선 24)"), ("044-215-4512", "(내선 31)"), ("044-215-4513", "(내선 47)"))]
MAIL_PIECES = [[(255, name, 28), (305, f"{user}@", 40), (346, "korea.kr", 57)] for name, user in (("윤봄", "yoon"), ("김솔", "kims"), ("이준", "joon"))]
ACCOUNTS = [[(255, bank, 28), (290, number, 105), (400, owner, 42)]
            for bank, number, owner in (("국민", "1002-123-456789", "홍길동"), ("신한", "1101-234-567890", "김민수"), ("우리", "1005-345-678901", "이서연"))]
ADDRESS_PHONES = [[(255, code, 49), (310, address, 200)] for code, address in
                  (("(04524)", "서울 중구 세종대로 110 02-120-1234"), ("(30128)", "세종 한누리대로 2130 044-300-1234"), ("(34134)", "대전 서구 둔산로 100 042-270-1234"))]


@pytest.mark.parametrize("lines", [ADDRESSES, NOTES, FORM, APPROVALS, SCHEDULE, SPACED_PHONES, SPACED_PIECES, GWANBO, UNEVEN, EXTENSIONS,
                                   MAIL_PIECES, ACCOUNTS, ADDRESS_PHONES],
                         ids=["address", "notes", "form", "approval", "schedule", "spaced-phone", "spaced-pieces", "gwanbo", "uneven", "extension",
                              "mail-pieces", "accounts", "address-phone"])
def test_lines_that_are_not_contact_fields_stay_in_one_cell(lines):
    """연락처 띠가 아닌 줄은 같은 상자 수로 되풀이돼도 한 칸이다: 띄어 쓴 주소·비고 문장(낱말이 줄마다 다른 자리), 서식('성명 윤봄 (인)'),
    결재란, 일정표, 띄어 쓴 전화번호(대시 없는 수는 전화번호로 보지 않는다), 관보의 '증) 269', 상자 수가 줄마다 다른 칸. 연락처 열을 요구하지
    않던 넓은 시안은 관보의 '증) | 269'처럼 한 필드를 갈랐다. 줄마다 한 필드인 '전화번호 (내선 24)'는 증거 줄을 나눌 수 없어(_cuttable) 열을
    늘리지 않는다(늘리면 모든 칸이 두 열에 걸친 병합 칸이 됐다). 두 상자로 읽힌 메일 주소('yoon@ | korea.kr'), 계좌번호('1002-123-456789'), 전화번호가 붙은
    주소는 연락처 열이 아니다(상자 전체가 전화번호나 메일이어야 한다, Codex·Claude 검토)."""
    assert contact_texts(lines) == one_cell(lines)


@pytest.mark.parametrize("text, contact", [
    ("044-215-4505", True), ("(044-215-4505)", True), ("02 - 2100 - 4675", True), ("044-200-9553 (내선 4776)", True), ("minsu@korea.kr", True),
    ("(minsu@korea.kr)", True), ("김유미 (044-203-3291)", True), ("(044)200–6815", True), ("044–200–7992 (LH 선 3996)", True), ("연락처 010-5443-9187", True),
    ("044–−200–6448", True),
    ("office201 @example. kr", True), ("water 116@e×ample.kr", True), ("044–200-2013 (내선 1006) water481@example.kr", True),
    ("yoon@", False), ("korea.kr", False), ("서울 중구 세종대로 110 02-120-1234", False), ("세종 한누리대로 2130 044-300-1234", False),
    ("1002-123-456789", False), ("110-123-456789", False), ("044-215-45051", False), ("2 044-215-4505", False), ("2026-11-24", False),
])
def test_contact_box_holds_a_phone_number_or_mail_address_and_no_other_number(text, contact):
    """연락처 상자는 전화번호(앞뒤에 숫자가 더 붙지 않는다)나 메일 주소가 들고, 그것과 괄호 속 글을 뺀 나머지에 숫자가 없다. 전화번호 꼴을 찾기만 하면
    주소+전화와 계좌번호('110-123-456789'의 '110-123-4567')도 연락처였고, '@'만 보면 메일의 앞 조각 'yoon@'도 연락처였다(Codex 검토). 상자 전체가
    전화번호나 메일이어야 하는 시안은 실제로 읽힌 '김유미 (044-203-3291)'·공백 낀 메일·잘못 읽은 내선을 잃어 담당자 표가 예전으로 돌아갔다."""
    assert layout._is_contact(box(0, 0, text, w=100)) is contact


def test_rows_without_a_contact_below_contact_rows_stay_one_cell():
    """연락처 띠는 연락처 상자가 든 행만 나눈다. 담당자 세 줄 뒤 같은 자리에 놓인 비고 문장('문의는 | 담당 | 부서로')이 직위·이름·전화 세 칸에
    흩어졌다(Codex 검토)."""
    lines = STAFF[:3] + [[(255, "문의는", 42), (310, "담당", 28), (370, "부서로", 42)]]
    items, grid = contact_table(lines)
    table = table_of(items, grid)
    assert [row[-3:] for row in spans_of(table)[:3]] == fields(STAFF[:3])
    assert spans_of(table)[3][-1] == "문의는 담당 부서로<1x3>"
    assert_well_formed(table, items)


def contact_rows_with_two_lines(second):
    """'담당' 칸과 직위·이름·전화 칸의 표에서 넷째 행 칸에 두 줄(STAFF[3] / second)이 든 꼴. second는 [(x, 글자, 폭)]이다."""
    cells = [(r, c, 1, 1, x0, 20 * r, x1, 20 * r + 20) for r in range(3) for c, (x0, x1) in enumerate(((0, 250), (250, 520)))]
    cells += [(3, c, 1, 1, x0, 60, x1, 100) for c, (x0, x1) in enumerate(((0, 250), (250, 520)))]
    items = []
    for r, line in enumerate(STAFF[:3]):
        items += [box(10, 2 + 20 * r, "담당", w=28)] + [box(x, 2 + 20 * r, text, w=w) for x, text, w in line]
    items += [box(10, 72, "담당", w=28)] + [box(x, 62, text, w=w) for x, text, w in STAFF[3]] + [box(x, 82, text, w=w) for x, text, w in second]
    return items, grid_of(4, 2, cells)


def test_a_cell_with_a_contact_on_every_line_is_split_too():
    """한 칸에 담당자 두 줄이 든 행도 줄마다 연락처가 있으면 나눈다(벤치 v2 tables 156766496_p003의 '사무관 전 연 진 (044-…)' / '주무관 이상백 (044-…)').
    연락처가 든 한 줄짜리 칸만 나누던 수정 시안은 이 칸을 병합 칸으로 두었다. 둘째 줄이 비고 문장이면 예전처럼 병합 칸이다."""
    items, grid = contact_rows_with_two_lines(STAFF[1])
    table = table_of(items, grid)
    assert spans_of(table)[3] == ["담당", "주무관 사무관", "박지훈 김민수", "(044-215-4514) (044-215-4512)"]
    assert_well_formed(table, items)
    items, grid = contact_rows_with_two_lines([(255, "문의는", 42), (310, "담당", 28), (370, "부서로", 42)])
    table = table_of(items, grid)
    assert spans_of(table)[3] == ["담당", "주무관 박지훈 (044-215-4514) 문의는 담당 부서로<1x3>"]
    assert_well_formed(table, items)


def test_a_long_contact_list_is_split_in_one_pass():
    """상자 1,024개(256행 x 직위·이름·전화 + 번호)의 연락처 목록도 곧 나눈다. 줄과 상자를 한 번씩만 보고 자리 조합을 찾지 않는다(조합을 찾던
    지운 시안은 상자 32개에 5초가 걸렸다)."""
    import time
    rows = 256
    items = []
    for r in range(rows):
        y = 2 + 20 * r
        items += [box(10, y, str(r + 1), w=24), box(110, y, "주무관", w=42), box(160, y, f"직원{r % 10}", w=42),
                  box(210, y, f"044-215-{4000 + r}", w=100)]
    started = time.perf_counter()
    table = table_of(items, ruled_rows(rows, ((0, 100), (100, 420))))
    assert time.perf_counter() - started < 1.0
    assert texts_of(table)[7] == ["8", "주무관", "직원7", "044-215-4007"] and [len(row) for row in texts_of(table)] == [4] * rows


def test_contact_rows_split_even_when_one_evidence_line_cannot_be():
    """증거 줄 하나가 나눌 수 없어도(전화번호와 내선이 한 상자로 읽혀 메일 열 경계를 깊이 지난다) 나머지 줄은 나누고 그 줄만 병합 칸으로 둔다
    (staff dev-staff-09). 증거 줄이 모두 나눌 수 없을 때만 열을 늘리지 않는다."""
    lines = [[(90, "과장", 28), (140, "윤봄", 28), (210, "044-200-9553 (내선 4776)", 150), (370, "press725@korea.kr", 119)],
             [(90, "주무관", 42), (140, "제갈하은", 56), (210, "(042-250-4058)", 98), (370, "water230@korea.kr", 119)],
             [(90, "연구사", 42), (140, "오찬", 28), (210, "044-200-7930", 84), (370, "press135@korea.kr", 119)]]
    items = []
    for r, line in enumerate(lines):
        items += [box(10, 2 + 20 * r, str(r + 1), w=10)] + [box(x, 2 + 20 * r, text, w=w) for x, text, w in line]
    table = table_of(items, ruled_rows(3, ((0, 80), (80, 600))))
    assert spans_of(table) == [["1", " ".join(fields(lines)[0]) + "<1x4>"], ["2", *fields(lines)[1]], ["3", *fields(lines)[2]]]
    assert_well_formed(table, items)


# ---------- 표 조립 셋 보강: 부호 −·–, 담당자 표 보강(2026-11-28, 검토 반영 같은 날. 붙은 수 가르기·'|' 토막은 2차 검토 뒤 뺐다) ----------

@pytest.mark.parametrize("text", ["−4.0", "–1.2", "−0.3 1.5", "(−2.1)", "–", "−795건", "– 원", "(–4.0%)"])
def test_unicode_minus_and_en_dash_are_number_signs(text):
    """숫자 꼴은 ASCII '-'와 함께 U+2212 '−'·U+2013 '–' 부호도 받는다(_SIGN 한 곳에서, 단위 붙은 수·괄호 수도). 통계표의 '−4.0' 줄이 숫자 줄이 아니라
    쌓인 행·하위 열을 잃었고, '−795건'·'(−4.0%)'만 숫자 줄·괄호 수 줄이 아니었다(벤치 v2 kostat 204_419974_p023, stat hold 두 장, 2026-11-28 검토)."""
    assert layout._number_piece_box(box(0, 0, text))
    ascii_text = text.replace("−", "-").replace("–", "-")
    for check in (_is_number_line, layout._bracket_line, _is_single_number):
        assert check([box(0, 0, text)]) == check([box(0, 0, ascii_text)])
    if any(char.isdigit() for char in text):
        assert _is_number_line([box(0, 0, text)]) and layout._number_box(box(0, 0, text))


@pytest.mark.parametrize("text", ["서울–부산", "A–B 구간", "2023–2024년 계획", "−", "– 항목"])
def test_dashes_in_words_are_not_number_lines(text):
    """부호를 받아도 글자 토막이 든 상자('서울–부산')나 부호만 든 상자는 숫자 줄이 아니다."""
    assert not _is_number_line([box(0, 0, text)])


def test_stacked_rows_with_unicode_minus_split_like_ascii_minus():
    """세로선과 머리글 선만 있는 표에 '−4.0'처럼 U+2212로 읽힌 값이 쌓여도 ASCII '-' 값처럼 행으로 나눈다(예전에는 한 행이었다)."""
    lines = [("−4.0", "1.2", "−0.3"), ("2.5", "−1.1", "0.4"), ("–0.2", "3.0", "–1.5")]
    table = table_of(HEADER + body(lines), header_only_columns())
    assert texts_of(table)[1:] == [["가", *lines[0]], ["나", *lines[1]], ["다", *lines[2]]]
    plain = [tuple(text.replace("−", "-").replace("–", "-") for text in line) for line in lines]
    assert texts_of(table_of(HEADER + body(plain), header_only_columns()))[1:] == [["가", *plain[0]], ["나", *plain[1]], ["다", *plain[2]]]


@pytest.mark.parametrize("sign", ["−", "–"])
def test_values_over_unicode_minus_shares_are_two_rows_like_ascii(sign):
    """값 줄 아래 괄호 수 줄이 '(−4.0%)'처럼 U+2212·U+2013 부호여도 ASCII '(-4.0%)'와 같이 두 행이다(_BRACKETED도 같은 부호, Codex 검토 12)."""
    def rows(mark):
        return [("서울", ("1,315", f"({mark}4.0%)"), ("2,000", f"({mark}3.1%)"), ("3,315",)), ("부산", ("300", f"({mark}2.8%)"), ("40", f"({mark}2.0%)"), ("340",))]
    items, grid = paired_rows(rows(sign))
    plain, plain_grid = paired_rows(rows("-"))
    assert [[cell.replace(sign, "-") for cell in row] for row in spans_of(table_of(items, grid))] == spans_of(table_of(plain, plain_grid))


@pytest.mark.parametrize("text", ["10.123.45.6", "1.23.4", "180.1161.2", "1,2343,456", "25,90425,871", "9:0018:00", "2:092:28", "20192024",
                                  "16 | 9", "|12| 34", "12|34|56", "9,854|6,441"])
def test_glued_numbers_and_bars_are_not_split(text):
    """공백 없이 붙어 읽힌 수(IPv4·버전·소수·쉼표·시각·연도)와 '|'가 든 상자는 다른 줄의 띠가 그 폭 안에 둘 서도 나누지 않는다(main과 같다). 붙은 수를
    수 꼴로 가르고 양쪽에 수가 붙은 '|'를 토막 경계로 보던 시안은 남는 이득이 벤치 v2 +0.0002인데 왼쪽 단 안 표의 끝 행 이탈, 겹친 띠의 증거 오용,
    '12|34|56'의 글자·표시 유실, 다시 이은 뒤 줄 순서 뒤집힘이 나와 뺐다(2026-11-28 2차 검토)."""
    items = bundle_rows([numbers_at("1", "2", "3"), [(115, text, 80), (235, "6", 20)], numbers_at("7", "8", "9")])
    assert layout._unbundle_numbers(items, grid=stacked_cell(3)) is items
    assert any(text in cell for row in texts_of(table_of(items, stacked_cell(3))) for cell in row)


@pytest.mark.parametrize("text", ["1:1000", "1:5000", "20192024", "16:10"])
def test_scales_and_long_numbers_are_still_single_numbers(text):
    """축척·8자리 번호·비율은 예전처럼 수 하나짜리 상자다(증거·하위 열 띠가 된다)."""
    assert layout._single_number(box(0, 0, text, w=60))


def test_a_long_number_below_a_bundle_is_still_evidence():
    """'48 63' 아래 줄의 '20192024 │ 5'는 예전처럼 두 띠의 증거다(가르기 꼴이 수 하나짜리 판정을 바꿔 '48 63'이 한 칸이 되었다, Codex 검토 6)."""
    items = bundle_rows([numbers_at("1", "2", "3"), [(115, "48 63", 80), (235, "6", 20)], [(115, "20192024", 40), (175, "5", 20), (235, "9", 20)]])
    assert texts_of(table_of(items, stacked_cell(3)))[2] == ["나", "48", "63", "6"]


@pytest.mark.parametrize("text", ["12|가", "|", "9,854|", "|12| 34", "12||34", "12 34|"])
def test_bars_without_numbers_on_both_sides_are_letters(text):
    """'|'가 든 토막은 수 토막이 아니라 그 상자는 묶인 숫자 상자가 아니다(바깥 '|12| 34'의 첫 '|'가 사라졌다, Codex 검토 5)."""
    assert layout._bundle_pieces(box(0, 0, text, w=80)) is None


def test_bar_inside_an_unsplit_box_is_kept():
    """'|'가 든 상자는 '|'까지 그대로다."""
    item = box(115, 24, "9,854|6,441", w=80)
    assert layout._unbundle_numbers([item]) == [item]


@pytest.mark.parametrize("spare, split", [(1, False), (2, True)])
def test_bundles_over_the_budget_on_the_second_pass_split_none(spare, split):
    """둘째 돌기에서 몫(spare)을 넘으면 첫 돌기에 나눈 상자까지 하나도 나누지 않는다(넘칠 때 통째로 되돌린다, Codex 검토 8). 가운데 묶음은 첫 돌기에,
    맨 위 묶음은 그 토막을 증거로 둘째 돌기에 나뉜다."""
    items = [box(115, 0, "1 2", w=80), box(115, 16 * 20, "3 4", w=80), box(115, 16 * 40, "5"), box(175, 16 * 40, "6")]
    out = layout._unbundle_numbers(items, layout.BUNDLE_REACH, spare=spare)
    assert (out is not items) == split and len(out) == len(items) + (2 if split else 0)


SAME_PLACE_LISTS = {   # 번호 열과 수 열 하나만 있는 업무 목록: 같은 자리에 줄마다 놓인 한 필드 묶음(2026-11-28 검토, 진단의 self 시안이 갈랐다)
    "inventory": [[(10, str(1024 + k), 30), (70, name, 60), (170, size, 64), (270, count, 20), (330, price, 40)]
                  for k, (name, size, count, price) in enumerate([("복사 용지", "210 297", "30", "5,200"), ("액자", "300 400", "12", "8,000"),
                                                                ("현수막", "900 600", "3", "45,000"), ("봉투", "220 105", "100", "90")])],
    "coordinates": [[(10, str(k + 1), 10), (60, name, 70), (150, place, 120), (300, height, 20)]
                    for k, (name, place, height) in enumerate([("큰솔 취수장", "36.7083 128.7033", "120"), ("나래 취수장", "37.4741 127.4799", "85"),
                                                             ("가람 취수장", "34.9381 127.6519", "40"), ("마루 전망대", "34.5558 128.4311", "310")])],
    "schedule": [[(10, str(k + 1), 10), (60, hours, 88), (180, people, 20), (240, room, 20)]
                 for k, (hours, people, room) in enumerate([("09:00 10:30", "12", "301"), ("10:30 12:00", "8", "302"), ("13:00 14:30", "20", "301"),
                                                           ("15:00 16:00", "6", "405")])],
    "game": [[(10, str(k + 1), 10), (70, name, 50), (170, score, 44), (270, minutes, 20)]
             for k, (name, score, minutes) in enumerate([("김가람", "21 15", "34"), ("이나래", "21 18", "41"), ("박다솜", "19 21", "38"), ("최라온", "21 12", "29")])],
    "board": [[(10, str(120 - k), 20), (60, title, 120), (220, f"11.2{k} 14:3{k}", 88), (330, str(40 + 7 * k), 20)]
              for k, title in enumerate(["회의실 예약 안내", "주간 업무 보고", "시스템 점검 공지", "연말 정산 일정"])],
}


@pytest.mark.parametrize("name", list(SAME_PLACE_LISTS))
def test_same_place_bundles_in_lists_stay_whole(name):
    """같은 자리에 줄마다 놓인 한 필드 묶음(규격 '210 297', 좌표, 시작·끝 시각, 점수, 날짜와 시각)은 증거 띠가 없으면 나누지 않는다. 같은 자리 묶음끼리
    글자 폭으로 나누던 진단 시안(self)은 이 목록들을 갈라 제품에 넣지 않는다(2026-11-28 검토)."""
    items = [box(x, 2 + 20 * r, text, w=w) for r, line in enumerate(SAME_PLACE_LISTS[name]) for x, text, w in line]
    assert layout._unbundle_numbers(items, layout.BUNDLE_REACH) is items
    bundles = [text for line in SAME_PLACE_LISTS[name] for _, text, _ in line if " " in text and any(char.isdigit() for char in text)]
    lines = layout.to_plain(build_blocks(items)).split("\n")
    assert all(any(bundle in line for line in lines) for bundle in bundles)


JOINED = [[(255, "주무관", 42), (310, "박지훈 (044-215-4514)", 160)], [(255, "주무관", 42), (310, "정하람 (044-215-4515)", 160)],
          [(255, "사무관", 42), (310, "오정화(044-215-4516)", 156)], [(255, "주무관", 42), (310, "김 정 환 (044-215-4517)", 160)]]


def test_lines_with_the_name_and_phone_in_one_box_count_as_evidence_and_are_split():
    """이름과 전화가 한 상자로 붙어 읽힌 줄('주무관 | 박지훈 (044-…)', 상자가 하나 적고 앞말이 이름 꼴)도 첫 상자가 증거 줄 첫 열과 맞으면 증거 줄 셈에
    더하고, 붙은 상자는 연락처 열의 왼쪽 경계에서 나눈다(벤치 v2 tables 156744797_p001 등 5쪽). 괄호 없이 붙은 '오정화(044-…)'·띄어 읽힌 '김 정 환'도
    나눈다. 붙은 줄이 온전한 줄보다 많아도 온전한 줄이 열 수를 정한다(온전한 3줄 + 붙은 4줄에서 온전한 줄까지 두 칸이 되었다, Codex 검토 9)."""
    lines = STAFF[:3] + JOINED
    assert contact_texts(lines) == fields(STAFF[:3]) + [["주무관", "박지훈", "(044-215-4514)"], ["주무관", "정하람", "(044-215-4515)"],
                                                        ["사무관", "오정화", "(044-215-4516)"], ["주무관", "김 정 환", "(044-215-4517)"]]


def test_joined_lines_that_do_not_line_up_are_not_evidence():
    """붙은 줄의 첫 상자가 증거 줄 첫 열과 맞지 않으면 세지 않는다(증거 줄 셋은 일곱 줄의 60%에 모자라 예전처럼 한 칸이다)."""
    lines = STAFF[:3] + [[(x + 30, text, w) for x, text, w in line] for line in JOINED]
    assert contact_texts(lines) == one_cell(lines)


@pytest.mark.parametrize("tail", [
    [[(255, "문 의", 36), (310, f"{part} (044-215-45{k}0)", 170)] for k, part in enumerate(["예산총괄과", "재정관리과", "기금운용과"])],
    [[(255, "주무관", 42), (310, "박", 14), (338, "지훈", 28), (370, f"(044-215-451{k})", 100)] for k in range(3)],
    [[(255, "주무관", 42), (310, "박", 14), (330, f"지훈 (044-215-451{k})", 140), (475, "(겸)", 26)] for k in range(3)],
    [[(255, "주무관", 42), (310, f"{n} 02-123-456{k}", 150)] for k, n in enumerate(["Kim", "Lee", "Park"])],
], ids=["department-heads", "more-boxes", "more-boxes-with-a-name", "latin-names"])
def test_lines_that_are_not_name_and_phone_joined_do_not_count(tail):
    """붙은 줄은 상자가 꼭 하나 적고 앞말이 사람 이름 꼴(한글 2~4자)인 연락처 줄뿐이다: 부서 이름('문 의 | 예산총괄과 (044-…)'), 상자가 더 많은 줄('박 |
    지훈'), 영문 이름은 세지 않아 온전한 세 줄은 여섯 줄의 60%에 모자라 예전처럼 한 칸이다(2026-11-28 검토)."""
    assert contact_texts(STAFF[:3] + tail) == one_cell(STAFF[:3] + tail)


def test_few_whole_lines_fall_back_to_the_old_count():
    """온전한 줄이 셋이 안 되면 예전처럼 모든 줄의 가장 흔한 상자 수로 띠를 찾는다(붙은 줄 넷 + 온전한 줄 둘은 직위 | 이름·연락처 두 칸이다)."""
    lines = STAFF[:2] + JOINED
    assert contact_texts(lines) == [[line[0][1], " ".join(text for _, text, _ in line[1:])] for line in lines]


@pytest.mark.parametrize("last, merged", [
    ([(255, "Kim (044-215-4517)", 150)], "Kim (044-215-4517)"),                   # 앞말이 이름 꼴이 아니다
    ([(255, "홍길동 (02-123-4567)", 100)], "홍길동 (02-123-4567)"),                 # 직위·이름 자리에 치우쳐 연락처 열 왼쪽 경계가 상자 안을 지나지 않는다
    ([(255, "이은정 (042-481-3626)", 160)], "이은정 (042-481-3626)"),               # 직위부터 걸쳐 경계 둘이 상자 안을 지난다
    ([(255, "주무관", 42), (310, "박지훈 (직통 044-215-4514)", 190)], "주무관 박지훈 (직통 044-215-4514)"),   # 괄호가 앞말 쪽에서 닫히지 않는다
    ([(255, "주무관", 42), (310, "홍길동 (Kim) 02-123-4567", 190)], "주무관 홍길동 (Kim) 02-123-4567"),        # 영문 괄호가 든 앞말
    ([(255, "대 표", 36), (310, "기획재정부 민원실 (044-215-2114)", 230)], "대 표 기획재정부 민원실 (044-215-2114)"),  # 기관 이름
    ([(255, "공 통", 36), (310, "부서 메일 budget@korea.kr", 190)], "공 통 부서 메일 budget@korea.kr"),            # 두 자 넘는 낱말 둘
], ids=["latin", "left-shifted", "from-the-left", "open-paren", "latin-paren", "agency", "two-words"])
def test_boxes_that_are_not_a_name_and_phone_stay_merged(last, merged):
    """연락처 띠의 행에서도 이름과 연락처가 붙은 상자가 아니거나 연락처 열의 왼쪽 경계에서만 자를 수 없으면 병합 칸으로 둔다(Codex 검토 4·11, 2026-11-28
    검토). 다른 줄은 나눈다."""
    lines = STAFF[:3] + [last]
    items, grid = contact_table(lines)
    table = table_of(items, grid)
    assert [row[-3:] for row in spans_of(table)[:3]] == fields(STAFF[:3])
    assert spans_of(table)[3][-1] == f"{merged}<1x3>"
    assert_well_formed(table, items)


def test_contact_pieces_keep_their_marks():
    """자른 이름·연락처 토막은 제 글자의 앞글자 표시·확인 필요 글자를 가져간다(앞글자 7자 표시는 이름 3자·연락처 2자, Codex 검토 13)."""
    item = replace(box(310, 2, "홍길동  02-123-4567", w=160), unsure_prefix=7, unsure_chars=(1, 9))
    head, tail = layout._contact_split(item, 361, [303, 361], 16)
    assert (head.text, head.unsure_prefix, head.unsure_chars) == ("홍길동", 3, (1,)) and (tail.text, tail.unsure_prefix, tail.unsure_chars) == ("02-123-4567", 2, (4,))


def test_contact_split_cuts_only_at_the_one_bound_inside_the_box():
    """붙은 상자는 그 안을 깊이 지나는 경계가 연락처 열 왼쪽 경계 하나일 때만 자른다: 직위–이름 경계도 깊이 지나면(직위부터 걸친 '이은정 (042-…)')
    자르지 않고, 왼쪽 끝을 3px 스친 직위–이름 경계는 셈하지 않는다(_cuttable과 같은 깊이)."""
    across = box(255, 2, "이은정 (042-481-3626)", w=160)
    assert layout._contact_split(across, 361, [303, 361], 16) == [across]
    grazed = box(300, 2, "박지훈 (044-215-4514)", w=160)
    assert [piece.text for piece in layout._contact_split(grazed, 361, [303, 361], 16)] == ["박지훈", "(044-215-4514)"]


def test_contact_split_is_undone_when_the_cell_still_cannot_be_cut():
    """자른 뒤에도 칸을 경계로 나눌 수 없으면(_cuttable, 아래 줄이 연락처 조각에만 든다) 자르지 않은 상자 그대로다(몫도 쓰지 않는다)."""
    boxes = [box(310, 2, "박지훈 (044-215-4514)", w=160), box(370, 22, "(044-215-4599)", w=100)]
    budget = [5]
    assert layout._split_contacts(boxes, 361, [303, 361], False, 16, budget) is boxes and budget == [5]


def staff_with_a_tall_last_row(last, span):
    """STAFF 세 줄 아래 넷째 행(높이 40)에 last 줄들(줄마다 [(x, 글자, 폭)], 20px 간격)이 든 '담당 | 직위·이름·연락처' 격자. span이 2면 넷째 행의
    연락처 칸이 두 행(행 높이 20)에 걸친다."""
    rows = 3 + span
    cells = [(r, c, 1, 1, x0, 20 * r, x1, 20 * r + 20) for r in range(3) for c, (x0, x1) in enumerate(((0, 250), (250, 520)))]
    if span == 1:
        cells += [(3, 0, 1, 1, 0, 60, 250, 100), (3, 1, 1, 1, 250, 60, 520, 100)]
    else:
        cells += [(3, 0, 1, 1, 0, 60, 250, 80), (4, 0, 1, 1, 0, 80, 250, 100), (3, 1, 2, 1, 250, 60, 520, 100)]
    items = [box(10, 2 + 20 * r, f"담당{r + 1}", w=42) for r in range(rows)]
    items += [box(x, 2 + 20 * r, text, w=w) for r, line in enumerate(STAFF[:3]) for x, text, w in line]
    items += [box(x, 72 + 20 * k, text, w=w) for k, line in enumerate(last) for x, text, w in line]
    return items, grid_of(rows, 2, cells)


def test_joined_boxes_in_a_cell_over_two_rows_are_not_cut():
    """연락처 띠의 행이라도 두 행에 걸친 칸의 붙은 상자는 자르지 않는다(증거는 한 행짜리 칸에서만 센다). 병합 칸으로 남는다."""
    items, grid = staff_with_a_tall_last_row([[(255, "주무관", 42), (310, "오정화(044-215-4516)", 156)]], 2)
    table = table_of(items, grid)
    assert [row[1:] for row in spans_of(table)] == [*fields(STAFF[:3]), ["주무관 오정화(044-215-4516)<2x3>"], []]
    assert_well_formed(table, items)


def test_joined_boxes_in_a_row_that_is_not_split_are_not_cut():
    """연락처가 없는 물리 줄이 든 칸('비고 | 출장 | 중')의 행은 나눌 행이 아니라 붙은 상자도 자르지 않는다(병합 칸의 글자가 원래 그대로다)."""
    last = [[(255, "주무관", 42), (310, "오정화(044-215-4516)", 156)], [(255, "비고", 28), (310, "출장", 28), (370, "중", 14)]]
    items, grid = staff_with_a_tall_last_row(last, 1)
    table = table_of(items, grid)
    assert [row[1:] for row in spans_of(table)] == [*fields(STAFF[:3]), ["주무관 오정화(044-215-4516) 비고 출장 중<1x3>"]]
    assert_well_formed(table, items)


def test_a_joined_box_is_cut_even_when_another_line_of_the_cell_fills_its_column():
    """앞말 토막의 하위 열에 든 다른 상자는 같은 물리 줄의 것만 센다: 두 줄 칸의 윗줄 '주무관 | 박지훈 (044-…)'은 아랫줄 '김민수'가 이름 열에 있어도 자른다."""
    last = [[(255, "주무관", 42), (310, "박지훈 (044-215-4514)", 160)], [(255, "사무관", 42), (310, "김민수", 42), (370, "(044-215-4512)", 100)]]
    items, grid = staff_with_a_tall_last_row(last, 1)
    table = table_of(items, grid)
    assert spans_of(table)[3][1:] == ["주무관 사무관", "박지훈 김민수", "(044-215-4514) (044-215-4512)"]
    assert_well_formed(table, items)


def test_contact_pieces_count_against_the_box_budget():
    """이름·연락처 자르기로 느는 상자도 묶인 숫자 나누기와 같은 몫(BUNDLE_EXTRA)에서 쓴다. 남은 몫이 없으면 자르지 않는다(Codex 검토 8)."""
    boxes = [box(310, 2, "박지훈 (044-215-4514)", w=160)]
    assert layout._split_contacts(boxes, 361, [303, 361], False, 16, [0]) is boxes
    budget = [1]
    assert [b.text for b in layout._split_contacts(boxes, 361, [303, 361], False, 16, budget)] == ["박지훈", "(044-215-4514)"] and budget == [0]


def five_token_grid(top):
    """하위 열 머리글 다섯 아래 수 다섯 줄 넷과 다섯 토막 묶음 256줄이 든 격자(나누면 상자가 BUNDLE_EXTRA 1,024개 는다)."""
    tokens, lines, bundles = 5, 4, 256
    items = [box(100 + 40 * k, top + 2, "가나다라마"[k], w=20) for k in range(tokens)]
    for r in range(1, 1 + lines + bundles):
        y = top + 20 * r + 2
        items += [box(100 + 40 * k, y, str(k), w=20) for k in range(tokens)] if r <= lines else [box(100, y, " ".join(map(str, range(tokens))), w=40 * tokens - 20)]
    rows = 1 + lines + bundles
    cells = tuple(GridCell(r, c, 1, 1, x0, top + 20 * r, x1, top + 20 + 20 * r) for r in range(rows) for c, (x0, x1) in enumerate(((0, 90), (90, 310))))
    return items, Grid(rows, 2, cells, 0, top, 310, top + 20 * rows)


def test_contact_pieces_use_the_budget_left_by_other_grids():
    """한 조립의 몫(BUNDLE_EXTRA)은 격자끼리 나눠 쓴다: 앞 격자의 묶인 수 나누기가 몫을 다 쓰면 뒤 격자의 이름·연락처는 자르지 않는다(병합 칸)."""
    lines = STAFF[:3] + JOINED
    items, grid = contact_table(lines)
    assert spans_of(table_of(items, grid))[3][-3:] == ["주무관", "박지훈", "(044-215-4514)"]
    big, big_grid = five_token_grid(1000)
    assert len(layout._unbundle_numbers(big, grid=big_grid)) - len(big) == layout.BUNDLE_EXTRA
    blocks = build_blocks(RecognizedBoxes(big + items, [big_grid, grid]))
    table = next(block for block in blocks if isinstance(block, Table) and len(block.rows) == len(lines))
    assert spans_of(table)[3][-1] == "주무관 박지훈 (044-215-4514)<1x3>"


TWO_LINE_CONTACTS = {
    "staff": [[(255, "과 장", 36), (310, "최재혁", 42), (370, "(042-481-3675)", 100)], [(255, "사무관", 42), (310, "이은정 (042-481-3626)", 160)]],
    "phone-fax": [[(255, "전화", 28), (310, "044-215-2555", 84)], [(255, "팩스", 28), (310, "044-215-8033", 84)]],
    "phone-fax-hours": [[(255, "전화", 28), (310, "044-215-2555", 84), (410, "평일", 28)], [(255, "팩스", 28), (310, "044-215-8033", 84), (410, "상시", 28)]],
    "address-phone": [[(255, "주소", 28), (310, "세종시 갈매로 477", 110)], [(255, "전화", 28), (310, "044-215-2114", 84)]],
    "same-label": [[(255, "문의", 28), (310, "예산총괄과 (044-215-4505)", 170)], [(255, "문의", 28), (310, "재정관리과 (044-215-4512)", 170)]],
    "agency": [[(255, "대표", 28), (310, "민원실 (044-215-2114)", 150)], [(255, "팩스", 28), (310, "총무과 (044-215-8033)", 150)]],
    "sentence": [[(255, "문의는", 42), (310, "예산총괄과", 70), (390, "(044-215-4505)로", 120)], [(255, "팩스는", 42), (310, "재정관리과", 70), (390, "(044-215-4512)로", 120)]],
    "address-mail": [[(255, "주소", 28), (310, "세종특별자치시 도움로 (044-215-2114)", 230)], [(255, "누리집", 42), (310, "기획재정부 help@korea.kr", 180)]],
    "one-line": [[(255, "과 장", 36), (310, "최재혁", 42), (370, "(042-481-3675)", 100)]],
}


@pytest.mark.parametrize("name", list(TWO_LINE_CONTACTS))
def test_two_line_contacts_stay_in_one_cell(name):
    """상자가 둘 이상인 줄이 둘뿐이면 담당자 표('과 장 | 최재혁 | (042-…)' / '사무관 | 이은정 (042-…)')도 나누지 않는다: 이름 꼴로도 담당자 표와 문의처
    ('대표 | 민원실 (…)' / '팩스 | 총무과 (…)')·주소·문장 두 줄을 가를 수 없어 두 줄 예외를 뺐다(2026-11-28 검토, '두 줄이면 나누지 않음' 계약)."""
    lines = TWO_LINE_CONTACTS[name]
    assert contact_texts(lines) == one_cell(lines)


def test_two_line_contact_inside_one_cell_stays_one_cell():
    """한 칸 안에 두 줄로 든 문의처('예산실 044-…' / '팩스 044-…')는 한 줄짜리 칸이 아니라 증거가 되지 않는다."""
    cells = [(0, c, 1, 1, x0, 0, x1, 40) for c, (x0, x1) in enumerate(((0, 250), (250, 520)))]
    items = [box(10, 12, "문의처", w=42), box(255, 2, "예산실", w=42), box(310, 2, "044-215-4505", 84), box(255, 22, "팩스", w=28), box(310, 22, "044-215-8033", 84)]
    assert texts_of(table_of(items, grid_of(1, 2, cells))) == [["문의처", "예산실 044-215-4505 팩스 044-215-8033"]]


REVERSED = [[(255, "민원책임 안내 담당", 260), (295, "김민수", 12), (315, "02-123-4567", 80)],
            [(255, "민원책임 안내 담당", 260), (295, "이서연", 12), (315, "02-234-5678", 80)], [(255, "팀장", 20), (295, "박연우", 12), (315, "02-345-6789", 80)]]


def test_overlapping_boxes_that_reverse_the_bounds_are_not_a_contact_band():
    """겹친 상자로 연락처 띠의 경계가 거꾸로 서면([405, 311]) 띠가 아니다. _cuttable의 이분 탐색이 그 순서로는 '팀장' 줄을 나눌 수 있다고 보아 열이
    둘 늘고 '팀장 박연우 | 02-… | 빈칸'으로 갈렸다(Codex 검토 10)."""
    rows = [(r, [box(x, 2 + 20 * r, text, w=w) for x, text, w in line]) for r, line in enumerate(REVERSED)]
    assert layout._contact_cuts(rows, 16) is None
    items, grid = contact_table(REVERSED)
    table = table_of(items, grid)
    assert len(table.rows[0]) == 4 and [row[3:] for row in texts_of(table)] == one_cell(REVERSED)


def bundles_above_a_full_width_table():
    """전폭 표 위 구간: 두 줄씩 놓인 수('111' | '222') 넷과 그 두 자리를 한 상자로 묶은 '991 992'·'993 994', 표 아래에 전폭 문구 셋(Codex 검토 꼴).
    구간마다 묶인 수를 보호하던 시안은 2차 검토 뒤 쪽 단위 보호로 되돌렸다(이 꼴의 전폭 표 위 구간 한계는 main과 같다)."""
    items = []
    for k in range(4):
        items += [box(10, 4 + 20 * k, "111", w=200), box(330, 4 + 20 * k, "222", w=200)]
    items += [box(10, 84, "991 992", w=520), box(10, 104, "993 994", w=520)]
    items += [box(10, 136, "구분", w=40), box(280, 136, "내용", w=40)] + [box(10, 170 + 20 * k, f"아래 문구 {k}", w=520) for k in range(3)]
    return items, grid_of(1, 2, [(0, 0, 1, 1, 0, 130, 270, 160), (0, 1, 1, 1, 270, 130, 540, 160)])


def test_bundles_split_in_a_part_whose_columns_they_do_not_change():
    """쪽의 2단 판정을 바꾸지 않는 토막은 나눈 채 읽는다: 전폭 표 위의 선 없는 표에서 '4 5'가 다른 줄의 띠대로 나뉘어 한 표다."""
    _, grid = bundles_above_a_full_width_table()
    upper = HEADER + bundle_rows(BUNDLED)[len(SUB_HEADER):]
    lower = [box(10, 136, "구분", w=40), box(280, 136, "내용", w=40)] + [box(10, 170 + 20 * k, f"아래 문구 {k}", w=520) for k in range(3)]
    blocks = build_blocks(RecognizedBoxes(upper + lower, [grid]))
    assert isinstance(blocks[0], Table) and texts_of(blocks[0]) == [["구분", "2023", "2024", "2025"]] + SPLIT[1:]


# ---------- 2차 검토(2026-11-28): main과 같은 꼴, 담당자 표 빈틈 ----------

def test_bundle_under_shifted_evidence_keeps_the_table_like_main():
    """선 없는 4열 표에서 잔액 열 상자가 한 줄만 왼쪽(301~357)이고 끝 줄에 '1838 793.2' 한 상자(299~379)면 main처럼 6행 표다. 겹친 증거 띠에서 토막을
    가운데에서 맞닿게 하던 시안은 끝 행을 표 밖 글 줄로 뺐다(Codex 1차 13번 반영분, 2026-11-28 2차 검토에서 main 꼴로 되돌림)."""
    rows = [("구분", "접수", "처리", "잔액"), ("가", "20", "39", "967,799"), ("나", "31", "154", "2960"), ("다", "762", "301", "24,220"),
            ("라", "541", "30", "281,442"), ("마", "11", "948", "1838 793.2")]
    places = [(36, 40, 40, 42), (14, 40, 30, 56), (14, 40, 38, 32), (14, 40, 40, 48), (14, 40, 29, 56), (14, 40, 38, 80)]
    lefts = [342, 340, 341, 342, 301, 299]
    items = [box(x, 2 + 22 * r + (0 if r == 0 else 2), text, w=w) for r, (line, widths) in enumerate(zip(rows, places))
             for x, text, w in zip((10, 127, 223, lefts[r]), line, widths)]
    blocks = build_blocks(items)
    assert len(blocks) == 1 and texts_of(blocks[0]) == [list(line) for line in rows]


@pytest.mark.parametrize("bundle, rest", [("1:1000 12", ("1:5000", "1:2000", "1:1000")), ("20202021 12", ("20192024", "20211987", "20192005"))])
def test_scale_or_long_number_bundles_in_a_list_split_like_main(bundle, rest):
    """'구분 | 축척 | 매수' 목록에서 한 줄만 '1:1000 12'(또는 '20202021 12') 한 상자로 읽히면 main처럼 다른 줄의 띠로 '나 | 1:1000 | 12'로 나뉜다."""
    lines = [[(110, rest[0], 44), (205, "3", 20)], [(110, bundle, 115)], [(110, rest[1], 44), (205, "8", 20)], [(110, rest[2], 44), (205, "20", 20)]]
    items = [box(10, 2, "구분", w=40), box(115, 2, "축척", w=30), box(205, 2, "매수")]
    for r, line in enumerate(lines):
        items += [box(10, 24 + 20 * r, "가나다라"[r], w=14)] + [box(x, 24 + 20 * r, text, w=w) for x, text, w in line]
    blocks = build_blocks(items)
    assert texts_of(blocks[0]) == [["구분", "축척", "매수"], ["가", rest[0], "3"], ["나", *bundle.split()], ["다", rest[1], "8"], ["라", rest[2], "20"]]


def contact_cell(lines):
    """'담당 부서 | 연락처 칸' 두 칸 격자(행마다 가로선, 연락처 칸 90~520)의 연락처 칸 쪽 읽기. lines는 행마다 [(x, 글자, 폭)]이다(2차 검토 재현 꼴)."""
    rows = len(lines)
    cells = [(0, 0, rows, 1, 0, 0, 90, 20 * rows)] + [(r, 1, 1, 1, 90, 20 * r, 520, 20 * r + 20) for r in range(rows)]
    items = [box(10, 2 + 10 * (rows - 1), "담당 부서", w=70)] + [box(x, 2 + 20 * r, text, w=w) for r, line in enumerate(lines) for x, text, w in line]
    table = table_of(items, grid_of(rows, 2, cells))
    assert_well_formed(table, items)
    return [[cell.text + (f"<{cell.row_span}x{cell.column_span}>" if cell.row_span > 1 or cell.column_span > 1 else "") for cell in row[1:] if not cell.covered]
            for row in table.rows]


VENDOR = [[(100, "한빛상사", 56), (190, "영업부", 42), (270, "02-123-4567", 80)], [(100, "가람전자", 56), (190, "구매팀", 42), (270, "031-234-5678", 84)],
          [(100, "새솔물산", 56), (190, "총무과", 42), (270, "051-345-6789", 84)]]


def test_a_head_that_would_join_another_box_in_its_column_is_not_cut():
    """연락처 칸에서 시작해 왼쪽으로 조금 넘친 '직통 02-…'를 연락처 열 경계에서 자르면 '직통'이 같은 줄 '영업부' 칸에 붙어 '영업부 직통'이 된다. 앞말 토막이
    들 하위 열에 같은 줄의 다른 상자가 있으면 자르지 않아 main처럼 병합 칸이다(2026-11-28 2차 검토 N7)."""
    lines = VENDOR + [[(100, "누리통상", 56), (190, "영업부", 42), (238, "직통 02-456-7890", 120)]]
    assert contact_cell(lines)[:3] == [[text for _, text, _ in line] for line in VENDOR]
    assert contact_cell(lines)[3] == ["누리통상 영업부 직통 02-456-7890<1x3>"]


def test_one_box_lines_are_not_joined_lines_of_two_box_evidence():
    """붙은 줄은 상자가 둘 이상이어야 한다(count - 1 >= 2): '이름 | 전화' 두 상자 증거 줄 셋과 '박지훈 044-…' 한 상자 줄 셋은 증거 줄이 반이라 main처럼
    줄마다 한 칸이다."""
    whole = [[(160, name, 42), (220, f"044-215-45{k}0", 84)] for k, name in enumerate(["조현준", "김민수", "이서연"])]
    joined = [[(160, f"{name} 044-215-46{k}0", 144)] for k, name in enumerate(["박지훈", "정하람", "오정화"])]
    assert contact_cell(whole + joined) == [[" ".join(text for _, text, _ in line)] for line in whole + joined]


def test_one_syllable_heads_are_not_cut():
    """앞말은 한글 2자 이상이다: '김 044-…'·'이 044-…'는 붙은 줄로도, 자를 상자로도 보지 않아 main처럼 병합 칸이다."""
    staff = [[(100, "과 장", 36), (160, "조현준", 42), (220, "044-215-4505", 84)], [(100, "사무관", 42), (160, "김민수", 42), (220, "044-215-4512", 84)],
             [(100, "주무관", 42), (160, "이서연", 42), (220, "044-215-4513", 84)]]
    short = [[(100, "주무관", 42), (160, f"{name} 044-215-451{k}", 144)] for k, name in ((4, "김"), (5, "이"))]
    out = contact_cell(staff + short)
    assert out[:3] == [[text for _, text, _ in line] for line in staff]
    assert out[3:] == [[f"주무관 {name} 044-215-451{k}<1x3>"] for k, name in ((4, "김"), (5, "이"))]


def test_joined_box_is_cut_at_the_first_contact_column():
    """연락처 열이 둘(전화·메일)이면 붙은 상자는 첫 연락처 열(전화)의 왼쪽 경계에서 자른다: '주무관 | 박지훈 044-… | park@…'은 네 칸이다."""
    four = [[(100, "과 장", 36), (160, "조현준", 42), (220, "044-215-4505", 84), (330, "cho@korea.kr", 90)],
            [(100, "사무관", 42), (160, "김민수", 42), (220, "044-215-4512", 84), (330, "kim@korea.kr", 90)],
            [(100, "주무관", 42), (160, "이서연", 42), (220, "044-215-4513", 84), (330, "lee@korea.kr", 90)]]
    out = contact_cell(four + [[(100, "주무관", 42), (160, "박지훈 044-215-4514", 144), (330, "park@korea.kr", 96)]])
    assert out[3] == ["주무관", "박지훈", "044-215-4514", "park@korea.kr"]
