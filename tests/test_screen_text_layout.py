"""화면 글자 따기 줄·표 재구성: 순수 Python 규칙만 검사한다."""
from collections import Counter
from dataclasses import replace

import pytest

from screen_text.layout import (
    Cell, Grid, GridCell, RecognizedBoxes, Table, TextBox, TextLine, build_blocks, group_lines, has_table, plain_with_spans, rows_of,
    to_html, to_plain, to_tsv, unsure_count,
)


def box(x, y, text, w=None, h=16, score=0.99):
    return TextBox(x, y, w if w is not None else 10 * len(text), h, text, score)


# 테두리 없는 표: 머리글 + 3행, '충북' 위반 칸은 '51'을 '5l'로 잘못 읽은 상태
TABLE_BOXES = [
    box(10, 10, "구분", w=30), box(120, 10, "점검 사업장", w=70), box(260, 10, "위반", w=30),
    box(12, 34, "대전", w=30), box(140, 34, "42", w=16), box(265, 34, "3", w=8),
    box(12, 58, "충북", w=30), box(140, 58, "5l", w=16, score=0.95), box(265, 58, "4", w=8),
    box(12, 82, "계", w=14), box(136, 82, "176", w=24), box(262, 82, "15", w=16),
]


def texts(rows):
    return [[cell.text for cell in row] for row in rows]


def test_group_lines_orders_rows_top_to_bottom_and_left_to_right():
    lines = group_lines(list(reversed(TABLE_BOXES)))
    assert [[b.text for b in line] for line in lines] == [
        ["구분", "점검 사업장", "위반"], ["대전", "42", "3"], ["충북", "5l", "4"], ["계", "176", "15"],
    ]


def test_group_lines_keeps_slightly_offset_boxes_on_one_line():
    assert len(group_lines([box(0, 10, "가"), box(50, 14, "나")])) == 1
    assert len(group_lines([box(0, 10, "가"), box(50, 30, "나")])) == 2


def test_borderless_aligned_rows_become_table():
    blocks = build_blocks(TABLE_BOXES)
    assert len(blocks) == 1 and isinstance(blocks[0], Table)
    assert texts(blocks[0].rows) == [
        ["구분", "점검 사업장", "위반"], ["대전", "42", "3"], ["충북", "5l", "4"], ["계", "176", "15"],
    ]


def test_numeric_column_lookalike_letter_is_marked_unsure_not_corrected():
    table = build_blocks(TABLE_BOXES)[0]
    assert table.rows[2][1].text == "5l"
    assert table.rows[2][1].unsure
    assert not table.rows[2][0].unsure
    assert unsure_count([table]) == 1


def test_low_score_box_is_unsure():
    blocks = build_blocks([box(0, 0, "점검", score=0.5)])
    assert isinstance(blocks[0], TextLine) and blocks[0].cells[0].unsure


def test_paragraph_line_spanning_columns_ends_table():
    boxes = TABLE_BOXES + [box(10, 106, "붙임", w=30), box(60, 106, "점검 결과 세부 내역 1부. 끝.", w=260)]
    blocks = build_blocks(boxes)
    assert isinstance(blocks[0], Table) and len(blocks[0].rows) == 4
    assert isinstance(blocks[1], TextLine)
    assert [c.text for c in blocks[1].cells] == ["붙임", "점검 결과 세부 내역 1부. 끝."]


def test_single_row_is_not_a_table():
    assert not has_table(build_blocks([box(0, 0, "구분", w=30), box(100, 0, "위반", w=30)]))


def test_missing_cell_stays_empty_in_its_column():
    boxes = TABLE_BOXES[:3] + [box(12, 34, "대전", w=30), box(265, 34, "3", w=8)]
    table = build_blocks(boxes)[0]
    assert texts(table.rows)[1] == ["대전", "", "3"]


def test_plain_tsv_and_html_outputs():
    shifted = [TextBox(b.x, b.y + 40, b.w, b.h, b.text, b.score) for b in TABLE_BOXES]
    blocks = build_blocks([box(0, 0, "제목", w=30)] + shifted)
    assert to_plain(blocks).splitlines()[:2] == ["제목", "구분 점검 사업장 위반"]
    assert to_tsv(blocks).splitlines()[:2] == ["제목", "구분\t점검 사업장\t위반"]
    html_text = to_html(blocks)
    assert "<p>제목</p>" in html_text
    assert html_text.count("<tr>") == 4
    assert "<td>점검 사업장</td>" in html_text


def test_html_escapes_markup_and_tsv_flattens_tabs_and_newlines():
    blocks = [Table([[Cell("a<b>&c"), Cell("x\ty\nz")], [Cell("1"), Cell("2")]])]
    assert "a&lt;b&gt;&amp;c" in to_html(blocks)
    assert to_tsv(blocks).splitlines()[0] == "a<b>&c\tx y z"


def test_rows_of_and_empty_input():
    line = TextLine([Cell("가")])
    assert rows_of(line) == [[Cell("가")]]
    assert build_blocks([]) == []
    assert to_plain([]) == "" and to_tsv([]) == "" and unsure_count([]) == 0


def test_line_merging_two_columns_while_adding_one_ends_table():
    boxes = TABLE_BOXES + [box(10, 106, "붙임 세부 내역", w=190), box(400, 106, "2026.10.8", w=60)]
    blocks = build_blocks(boxes)
    assert isinstance(blocks[0], Table) and len(blocks[0].rows) == 4 and len(blocks[0].rows[0]) == 3
    assert texts(blocks[0].rows)[0] == ["구분", "점검 사업장", "위반"]
    assert isinstance(blocks[1], TextLine)


def test_sentence_line_above_table_is_not_absorbed():
    boxes = [box(10, -14, "붙임", w=30), box(60, -14, "점검 결과 세부 내역 1부. 끝.", w=260)] + TABLE_BOXES
    blocks = build_blocks(boxes)
    assert isinstance(blocks[0], TextLine)
    assert isinstance(blocks[1], Table) and texts(blocks[1].rows)[0] == ["구분", "점검 사업장", "위반"]


def test_small_table_lookalike_is_still_marked():
    small_table = [
        box(10, 10, "구분", w=30), box(120, 10, "위반", w=30),
        box(12, 34, "대전", w=30), box(140, 34, "42", w=16),
        box(12, 58, "충북", w=30), box(140, 58, "5l", w=16),
    ]
    table = build_blocks(small_table)[0]
    assert table.rows[2][1].text == "5l"
    assert table.rows[2][1].unsure


def test_text_column_with_letters_and_digits_is_not_marked():
    text_column = [
        box(10, 10, "비고", w=30), box(120, 10, "숫자", w=30),
        box(12, 34, "S1 구역", w=30), box(140, 34, "42", w=16),
        box(12, 58, "B2 구역", w=30), box(140, 58, "100", w=24),
        box(12, 82, "주차장", w=30), box(140, 82, "3", w=8),
    ]
    table = build_blocks(text_column)[0]
    assert not table.rows[1][0].unsure
    assert not table.rows[2][0].unsure
    assert not table.rows[3][0].unsure


def utf16_slice(text, start, length):
    """QTextCursor 위치와 같은 UTF-16 코드 단위로 잘라 되돌린다."""
    return text.encode("utf-16-le")[start * 2:(start + length) * 2].decode("utf-16-le")


def test_plain_with_spans_text_equals_to_plain_and_spans_point_at_unsure_cells():
    shifted = [TextBox(b.x, b.y + 40, b.w, b.h, b.text, b.score) for b in TABLE_BOXES]
    blocks = build_blocks([box(0, 0, "제목", w=30)] + shifted)
    text, spans = plain_with_spans(blocks)
    assert text == to_plain(blocks)
    assert [token for _, _, token in spans] == ["5l"]
    start, length, token = spans[0]
    assert utf16_slice(text, start, length) == token
    assert text[start:start + length] == token  # BMP 글자만 있으면 파이썬 위치와 같다


def test_span_marks_the_unsure_cell_not_an_earlier_substring_occurrence():
    blocks = build_blocks([box(0, 0, "합계", w=30), box(60, 0, "42", w=20), box(0, 30, "4", w=10, score=0.5)])
    text, spans = plain_with_spans(blocks)
    assert text == "합계 42\n4"
    assert spans == [(len("합계 42\n"), 1, "4")]


def test_spans_count_utf16_units_for_characters_outside_the_bmp():
    blocks = [TextLine([Cell("😀"), Cell("5l", True)]), TextLine([Cell("가", True), Cell("😀😀"), Cell("나", True)])]
    text, spans = plain_with_spans(blocks)
    assert text == "😀 5l\n가 😀😀 나"
    assert spans == [(3, 2, "5l"), (6, 1, "가"), (13, 1, "나")]
    assert [utf16_slice(text, *span[:2]) for span in spans] == ["5l", "가", "나"]


def test_spans_use_cleaned_tokens_and_skip_empty_and_sure_cells():
    blocks = [Table([[Cell("a\tb\nc", True), Cell("", True), Cell("x"), Cell("  ", True)]])]
    text, spans = plain_with_spans(blocks)
    assert text == to_plain(blocks)
    assert spans == [(0, 5, "a b c")]
    assert plain_with_spans([]) == ("", [])


def transform_boxes(boxes, scale, reverse):
    result = [replace(b, x=round(b.x * scale) - 83, y=round(b.y * scale) + 57,
                      w=round(b.w * scale), h=round(b.h * scale)) for b in boxes]
    return result[::-1] if reverse else result


@pytest.mark.parametrize("scale", [1, 1.25, 1.5, 2])
@pytest.mark.parametrize("reverse", [False, True])
def test_merged_row_label_does_not_mix_values_from_two_rows(scale, reverse):
    boxes = [box(0, 8, "묶음", w=40, h=24),
             box(100, 0, "12", w=24, h=20), box(200, 0, "34", w=24, h=20),
             box(100, 18, "56", w=24, h=20), box(200, 18, "78", w=24, h=20)]
    actual = transform_boxes(boxes, scale, reverse)
    blocks = build_blocks(actual)
    assert len(blocks) == 1 and isinstance(blocks[0], Table)
    assert texts(blocks[0].rows) == [["묶음", "12", "34"], ["", "56", "78"]]
    assert Counter(b for line in group_lines(actual) for b in line) == Counter(actual)


@pytest.mark.parametrize("scale", [1, 1.25, 1.5, 2])
def test_multiline_cell_keeps_top_to_bottom_order_and_warning(scale):
    boxes = []
    for y, name, number in [(0, "첫 항목", "20"), (60, "둘째 항목", "30")]:
        boxes += [box(28, y, name, w=86, h=28),
                  box(27, y + 25, "(단위)", w=86, h=27, score=0.6),
                  box(150, y + 15, number, w=30, h=24),
                  box(250, y + 15, "기준", w=40, h=24)]
    blocks = build_blocks(transform_boxes(boxes, scale, True))
    assert len(blocks) == 1 and isinstance(blocks[0], Table)
    assert texts(blocks[0].rows) == [["첫 항목 (단위)", "20", "기준"], ["둘째 항목 (단위)", "30", "기준"]]
    text, spans = plain_with_spans(blocks)
    assert [utf16_slice(text, start, length) for start, length, _ in spans] == ["첫 항목 (단위)", "둘째 항목 (단위)"]
    assert to_tsv(blocks).splitlines()[0] == "첫 항목 (단위)\t20\t기준"


@pytest.mark.parametrize("scale", [1, 1.25, 1.5, 2])
def test_small_overlap_with_next_column_does_not_end_or_merge_table(scale):
    boxes = [box(10, 0, "가", w=40), box(60, 0, "나", w=50), box(140, 0, "다", w=20),
             box(10, 30, "라", w=51), box(61, 30, "마", w=49), box(140, 30, "바", w=20),
             box(10, 60, "사", w=40), box(60, 60, "아", w=50), box(140, 60, "자", w=20)]
    blocks = build_blocks(transform_boxes(boxes, scale, True))
    assert len(blocks) == 1 and isinstance(blocks[0], Table)
    assert texts(blocks[0].rows) == [["가", "나", "다"], ["라", "마", "바"], ["사", "아", "자"]]


@pytest.mark.parametrize("scale", [1, 1.25, 1.5, 2])
def test_centered_spanning_headers_use_first_body_column_without_extra_columns(scale):
    boxes = [box(55, 0, "상반기", w=40), box(255, 0, "하반기", w=40)]
    for y, values in [(26, ("1월", "2월", "7월", "8월")), (52, ("10", "20", "30", "40"))]:
        boxes.extend(box(10 + c * 100, y, value, w=30) for c, value in enumerate(values))
    blocks = build_blocks(transform_boxes(boxes, scale, True))
    assert len(blocks) == 1 and isinstance(blocks[0], Table)
    assert texts(blocks[0].rows) == [["상반기", "", "하반기", ""], ["1월", "2월", "7월", "8월"], ["10", "20", "30", "40"]]


def test_distant_heading_is_not_attached_to_table():
    boxes = [box(55, -100, "상반기", w=40), box(255, -100, "하반기", w=40)]
    boxes += [box(10 + c * 100, y, str(c), w=30) for y in (0, 26) for c in range(4)]
    blocks = build_blocks(boxes)
    assert isinstance(blocks[0], TextLine)
    assert isinstance(blocks[1], Table) and len(blocks[1].rows) == 2


def test_only_one_repeating_column_does_not_split_multiline_cell():
    boxes = [box(0, 0, "위", w=30, h=28), box(80, 14, "수치", w=30, h=24),
             box(0, 25, "아래", w=30, h=26)]
    assert len(group_lines(boxes)) == 1


def test_sparse_first_row_without_denser_body_is_not_reinterpreted_as_header():
    boxes = [box(10, 0, "왼쪽", w=30), box(310, 0, "오른쪽", w=30),
             box(110, 26, "중간1", w=30), box(210, 26, "중간2", w=30)]
    assert texts(build_blocks(boxes)[0].rows) == [["왼쪽", "", "", "오른쪽"], ["", "중간1", "중간2", ""]]


def test_overlapping_word_fragments_inside_one_column_stay_in_same_cell():
    boxes = [box(0, 0, "항목", w=35), box(80, 0, "내용", w=75), box(190, 0, "값", w=35),
             box(0, 30, "테마", w=35), box(81, 30, "화면", w=44),
             box(114, 30, "색상", w=41), box(190, 30, "밝게", w=35)]
    blocks = build_blocks(boxes)
    assert len(blocks) == 1 and isinstance(blocks[0], Table)
    assert texts(blocks[0].rows) == [["항목", "내용", "값"], ["테마", "화면 색상", "밝게"]]


def test_touching_paragraph_fragments_do_not_create_a_new_table():
    boxes = [box(10, y, "왼쪽 단어", w=70) for y in (0, 30)]
    boxes += [box(75, y, "오른쪽 단어", w=80) for y in (0, 30)]
    assert not has_table(build_blocks(boxes))
    assert to_plain(build_blocks(boxes)) == "왼쪽 단어 오른쪽 단어\n왼쪽 단어 오른쪽 단어"


def _column_boxes(lines=6, line_width=280, right_x=320, height=16, step=24):
    left = [TextBox(10, 40 + k * step, line_width, height, f"왼쪽 단 {k}번 줄", .99) for k in range(lines)]
    right = [TextBox(right_x, 40 + k * step, line_width, height, f"오른쪽 단 {k}번 줄", .99) for k in range(lines)]
    return left, right


def test_two_columns_read_left_column_first():
    left, right = _column_boxes()
    text = to_plain(build_blocks(left + right)).split("\n")
    assert text == [box.text for box in left] + [box.text for box in right]


def test_title_across_both_columns_stays_in_place():
    left, right = _column_boxes()
    title = TextBox(10, 5, 590, 18, "두 단에 걸친 제목", .99)
    below = TextBox(10, 200, 590, 18, "아래쪽 넓은 문장", .99)
    text = to_plain(build_blocks([title, below] + left + right)).split("\n")
    assert text[0] == title.text and text[-1] == below.text
    assert text[1:-1] == [box.text for box in left] + [box.text for box in right]


def test_short_cells_in_two_bands_stay_as_rows():
    """칸이 짧은 표는 2단이 아니다. 행을 유지해야 한다."""
    left, right = _column_boxes(line_width=60)
    blocks = build_blocks(left + right)
    assert isinstance(blocks[0], Table) and len(blocks[0].rows) == 6


def test_single_column_is_untouched():
    lines = [TextBox(10, 10 + k * 24, 500, 16, f"줄 {k}", .99) for k in range(10)]
    assert to_plain(build_blocks(lines)).split("\n") == [box.text for box in lines]


def _choice_column(x, name, shift_from=None, long_width=280, short_width=50):
    """문제 글 5줄 뒤에 짧은 선지 7줄이 붙은 단 하나(수능 시험지 꼴). 상자 폭 중앙값은 선지 폭이다.
    shift_from 번 줄부터 반 줄 내려간다(그림·수식 뒤에서 두 단의 줄 높이가 어긋난다)."""
    widths = [long_width] * 5 + [short_width] * 7
    return [TextBox(x, 40 + k * 24 + (12 if shift_from is not None and k >= shift_from else 0), width, 16, f"{name} {k}번 줄", .99)
            for k, width in enumerate(widths)]


def test_two_columns_with_many_short_choice_lines_read_left_column_first():
    """선지·짧은 줄이 많아 폭 중앙값이 낮아도 단을 채운 줄이 충분하면 2단이다(수능 87쪽 중 51쪽이 두 단의 줄이 한 줄로 붙었다)."""
    left, right = _choice_column(10, "왼쪽"), _choice_column(320, "오른쪽", shift_from=8)
    text = to_plain(build_blocks(left + right)).split("\n")
    assert text == [box.text for box in left] + [box.text for box in right]


def test_two_columns_with_rare_long_lines_but_offset_rows_read_left_column_first():
    """긴 줄이 줄 수의 30%에 못 미쳐도 두 단의 줄 높이가 서로 맞지 않으면(반 줄 어긋남) 표의 행이 아니라 2단이다."""
    widths = [280 if k % 4 == 0 else 50 for k in range(16)]
    left = [TextBox(10, 40 + k * 24, width, 16, f"왼쪽 {k}번 줄", .99) for k, width in enumerate(widths)]
    right = [TextBox(320, 52 + k * 24, width, 16, f"오른쪽 {k}번 줄", .99) for k, width in enumerate(widths)]
    text = to_plain(build_blocks(left + right)).split("\n")
    assert text == [box.text for box in left] + [box.text for box in right]


def _fragment_rows(rows, left_widths, right_widths, left_x=10, right_x=320, names=("왼쪽 조각", "오른쪽 조각"), shift=0):
    """줄마다 왼쪽·오른쪽 상자 하나씩이 같은 높이에 놓인다(손글씨의 조각난 줄, 선 없는 2열 표). 오른쪽 상자는 shift 화소 아래다."""
    left = [TextBox(left_x, 40 + k * 24, left_widths[k], 16, f"{names[0]} {k}", .99) for k in range(rows)]
    right = [TextBox(right_x, 40 + k * 24 + shift, right_widths[k], 16, f"{names[1]} {k}", .99) for k in range(rows)]
    return left, right


def test_fragmented_handwriting_lines_keep_their_rows():
    """손글씨 편지는 한 줄이 가운데 틈에서 두 조각으로 갈린다. 긴 조각이 드물고 두 조각이 같은 높이면 2단이 아니다
    (보호 없는 시안은 벤치 손글씨 쪽 하나를 2단으로 갈라 글자 오류 0.413→0.601)."""
    wide_rows = {1, 5, 9, 13}
    left, right = _fragment_rows(16, [200 if k in wide_rows else 90 for k in range(16)],
                                 [200 if k in wide_rows else 90 for k in range(16)])
    text = to_plain(build_blocks(left + right)).split("\n")
    assert text == [f"{a.text} {b.text}" for a, b in zip(left, right)]


def test_borderless_two_column_list_with_few_long_entries_keeps_rows():
    """이름·값 2열 목록에 긴 항목이 몇 개 있어도 행이 같은 높이에 맞으면 표의 행을 유지한다."""
    long_names, long_values = {0, 6, 12, 18}, {3, 9, 15, 19}
    left, right = _fragment_rows(20, [190 if k in long_names else 60 for k in range(20)],
                                 [220 if k in long_values else 70 for k in range(20)], names=("항목", "값"))
    blocks = build_blocks(left + right)
    assert to_plain(blocks).split("\n") == [f"{a.text} {b.text}" for a, b in zip(left, right)]


def test_paired_rows_of_long_sentences_keep_their_rows():
    """긴 줄이 많아도 두 단의 줄이 거의 모두 같은 높이에 짝이 있으면 행이 짝지어진 목록이다(공문서의 '보기/수정' 비교,
    '항목 : 금액' 목록, 숫자가 한 상자로 묶인 선 없는 통계표를 2단으로 읽어 짝이 떨어졌다)."""
    long_rows = {0, 2, 4, 6, 8}
    left, right = _fragment_rows(12, [200 if k in long_rows else 100 for k in range(12)],
                                 [220 if k in long_rows else 120 for k in range(12)], names=("보기", "수정"))
    text = to_plain(build_blocks(left + right)).split("\n")
    assert text == [f"{a.text} {b.text}" for a, b in zip(left, right)]


def _two_cell_rows_grid(left, top, right, bottom, names="가나다라"):
    """2행 2열 격자와 칸마다 상자 하나('가 나' / '다 라')."""
    middle_x, middle_y = (left + right) / 2, (top + bottom) / 2
    cells = (GridCell(0, 0, 1, 1, left, top, middle_x, middle_y), GridCell(0, 1, 1, 1, middle_x, top, right, middle_y),
             GridCell(1, 0, 1, 1, left, middle_y, middle_x, bottom), GridCell(1, 1, 1, 1, middle_x, middle_y, right, bottom))
    boxes = [box(left + 10, top + 10, names[0], w=20), box(middle_x + 10, top + 10, names[1], w=20),
             box(left + 10, middle_y + 10, names[2], w=20), box(middle_x + 10, middle_y + 10, names[3], w=20)]
    return Grid(2, 2, cells, left, top, right, bottom), boxes


def test_table_inside_left_column_is_read_in_column_order():
    """한쪽 단 안의 표는 그 단의 흐름에서 읽는다. 표 위 끝에서 쪽을 가로로 자르면 왼쪽 단이 표 앞뒤로 끊긴다."""
    grid, cells = _two_cell_rows_grid(10, 140, 290, 220)
    above = [TextBox(10, 40 + k * 24, 280, 16, f"왼쪽 위 {k}", .99) for k in range(4)]
    below = [TextBox(10, 230 + k * 24, 280, 16, f"왼쪽 아래 {k}", .99) for k in range(4)]
    right = [TextBox(320, 40 + k * 24, 280, 16, f"오른쪽 {k}", .99) for k in range(12)]
    blocks = build_blocks(RecognizedBoxes(above + below + right + cells, [grid]))
    assert to_plain(blocks).split("\n") == ([b.text for b in above] + ["가 나", "다 라"] + [b.text for b in below]
                                            + [b.text for b in right])


def test_table_across_both_columns_is_read_where_it_stands():
    """두 단을 가로지른 표는 그 자리에서 읽고, 표 위와 아래의 글을 따로 2단으로 읽는다."""
    grid, cells = _two_cell_rows_grid(10, 140, 600, 220)
    up_left = [TextBox(10, 40 + k * 24, 280, 16, f"위 왼쪽 {k}", .99) for k in range(4)]
    up_right = [TextBox(320, 40 + k * 24, 280, 16, f"위 오른쪽 {k}", .99) for k in range(4)]
    down_left = [TextBox(10, 230 + k * 24, 280, 16, f"아래 왼쪽 {k}", .99) for k in range(4)]
    down_right = [TextBox(320, 230 + k * 24, 280, 16, f"아래 오른쪽 {k}", .99) for k in range(4)]
    blocks = build_blocks(RecognizedBoxes(up_left + up_right + down_left + down_right + cells, [grid]))
    assert to_plain(blocks).split("\n") == ([b.text for b in up_left + up_right] + ["가 나", "다 라"]
                                            + [b.text for b in down_left + down_right])


def _left_table_page(table_right=290):
    """왼쪽 단 가운데에 작은 표가 든 2단 쪽: 왼쪽 위 4줄, 표, 왼쪽 아래 4줄, 오른쪽 12줄(320부터). 빈 띠 가운데는 296.4다."""
    grid, cells = _two_cell_rows_grid(10, 140, table_right, 220)
    above = [TextBox(10, 40 + k * 24, 280, 16, f"왼쪽 위 {k}", .99) for k in range(4)]
    below = [TextBox(10, 230 + k * 24, 280, 16, f"왼쪽 아래 {k}", .99) for k in range(4)]
    right = [TextBox(320, 40 + k * 24, 280, 16, f"오른쪽 {k}", .99) for k in range(12)]
    return grid, cells, above, below, right


def test_full_width_table_below_does_not_cut_a_column_table_out_of_its_column():
    """쪽 아래에 두 단을 가로지른 표가 더 있어도 그 표만 쪽을 나눈다. 왼쪽 단의 작은 표는 단의 흐름에서 읽는다
    (표가 하나라도 단을 가로지르면 모든 표로 쪽을 나눠 '왼쪽 위 → 오른쪽 위 → 작은 표 → 왼쪽 아래'가 되었다)."""
    grid, cells, above, below, right = _left_table_page()
    wide_grid, wide_cells = _two_cell_rows_grid(10, 340, 600, 420, names="마바사아")
    blocks = build_blocks(RecognizedBoxes(above + below + right + cells + wide_cells, [grid, wide_grid]))
    assert [texts(block.rows) for block in blocks if isinstance(block, Table)] == [[["가", "나"], ["다", "라"]],
                                                                                   [["마", "바"], ["사", "아"]]]
    assert to_plain(blocks).split("\n") == ([b.text for b in above] + ["가 나", "다 라"] + [b.text for b in below]
                                            + [b.text for b in right] + ["마 바", "사 아"])


@pytest.mark.parametrize("notes", [3, 4, 8])
def test_full_width_notes_below_a_full_width_table_keep_the_column_order_above(notes):
    """전폭 표 아래의 전폭 설명 줄이 많아 쪽 전체로는 2단이 아니어도, 전폭 표 위 구간은 따로 2단으로 읽는다. 쪽 전체 판정만 보면 설명이
    네 줄일 때부터 모든 표가 쪽을 나눠 '왼쪽 위 → 오른쪽 위 → 작은 표'가 되었다(Codex 2차 검토 5)."""
    grid, cells, above, below, right = _left_table_page()
    wide_grid, wide_cells = _two_cell_rows_grid(10, 340, 600, 420, names="마바사아")
    note_lines = [TextBox(10, 430 + 24 * k, 590, 16, f"설명 {k}", .99) for k in range(notes)]
    blocks = build_blocks(RecognizedBoxes(above + below + right + cells + wide_cells + note_lines, [grid, wide_grid]))
    assert to_plain(blocks).split("\n") == ([b.text for b in above] + ["가 나", "다 라"] + [b.text for b in below]
                                            + [b.text for b in right] + ["마 바", "사 아"] + [b.text for b in note_lines])


def test_column_table_reaching_past_the_gutter_middle_stays_in_its_column():
    """표 오른쪽 끝(300)이 빈 띠 가운데(296.4)를 몇 화소 넘어도 오른쪽 단 글자(320부터)에 닿지 않으면 왼쪽 단의 표다."""
    grid, cells, above, below, right = _left_table_page(table_right=300)
    blocks = build_blocks(RecognizedBoxes(above + below + right + cells, [grid]))
    assert sum(isinstance(block, Table) for block in blocks) == 1
    assert to_plain(blocks).split("\n") == ([b.text for b in above] + ["가 나", "다 라"] + [b.text for b in below]
                                            + [b.text for b in right])


def test_overlapping_titles_of_different_height_read_a_column_table_once():
    """두 단을 가로지른 상자 둘의 윗변 순서와 가운데 순서가 다르면(키 큰 상자 안의 작은 상자) 구간이 겹쳐, 그 겹친 곳에
    가운데가 든 표가 두 번 나왔다. 구간은 가운데 높이로 정렬해 나누고 표와 상자는 한 구간에만 든다."""
    grid, cells = _two_cell_rows_grid(10, 111, 290, 191)   # 표 가운데 높이 151
    tall, short = TextBox(10, 120, 590, 76, "키 큰 상자", .99), TextBox(10, 136, 590, 14, "작은 상자", .99)   # 가운데 158, 143
    above = [TextBox(10, 40 + k * 24, 280, 16, f"왼쪽 위 {k}", .99) for k in range(3)]
    below = [TextBox(10, 200 + k * 24, 280, 16, f"왼쪽 아래 {k}", .99) for k in range(4)]
    right = [TextBox(320, 40 + k * 24, 280, 16, f"오른쪽 {k}", .99) for k in range(12)]
    blocks = build_blocks(RecognizedBoxes(above + below + right + cells + [tall, short], [grid]))
    assert sum(isinstance(block, Table) for block in blocks) == 1
    assert to_plain(blocks).split("\n") == ([b.text for b in above] + [b.text for b in right[:4]]
                                            + [short.text, "가 나", "다 라", right[4].text, tall.text]
                                            + [b.text for b in below] + [b.text for b in right[5:]])


def _chat(pairs=12, times=False):
    """메신저 화면: 왼쪽(상대)과 오른쪽(나) 말풍선이 번갈아 놓이고 내 말풍선은 오른쪽 끝을 맞춘다. 세 쌍마다 긴 말풍선이다.
    times면 말풍선 옆에 시각이 붙는다. 돌려주는 것은 (상자 목록, 시간 순서의 줄 글자)."""
    items, lines, y = [], [], 40
    for k in range(pairs):
        width = 220 if k % 3 == 0 else 70
        items.append(TextBox(10, y, width, 16, f"말 {2 * k}", .99))
        lines.append(f"말 {2 * k}")
        if times:
            items.append(TextBox(10 + width + 5, y + 4, 40, 12, f"3:{2 * k:02d}", .99))
            lines[-1] += f" 3:{2 * k:02d}"
        y += 30
        items.append(TextBox(590 - width, y, width, 16, f"말 {2 * k + 1}", .99))
        lines.append(f"말 {2 * k + 1}")
        if times:
            items.append(TextBox(590 - width - 45, y + 4, 40, 12, f"3:{2 * k + 1:02d}", .99))
            lines[-1] = f"3:{2 * k + 1:02d} " + lines[-1]
        y += 30
    return items, lines


@pytest.mark.parametrize("times", [False, True])
def test_alternating_chat_bubbles_keep_their_order(times):
    """말풍선 대화는 두 사람의 말이 서로 다른 높이에 번갈아 놓인다. 2단으로 읽으면 상대의 말을 다 읽은 뒤 내 말을 읽는다."""
    items, lines = _chat(times=times)
    assert to_plain(build_blocks(items)).split("\n") == lines


@pytest.mark.parametrize("pitch", [32, 36, 40, 48])
def test_two_columns_with_wide_line_spacing_read_left_column_first(pitch):
    """줄 간격이 글자 높이의 2배 이상인 2단(발표 자료의 두 글상자, 오른쪽 단은 반 줄 아래에서 시작)은 두 단의 줄이 세로로 겹치지 않아도
    줄이 단을 채우면 왼쪽 단을 끝까지 읽는다. 말풍선 검사는 폭 중앙값이 단을 채우지 못한 쪽에만 쓴다(Claude 2차 검토 4, Codex 2차 5)."""
    left = [TextBox(10, 40 + k * pitch, 270, 16, f"왼쪽 {k}", .99) for k in range(8)]
    right = [TextBox(320, 40 + pitch // 2 + k * pitch, 270, 16, f"오른쪽 {k}", .99) for k in range(8)]
    assert to_plain(build_blocks(left + right)).split("\n") == [b.text for b in left + right]


@pytest.mark.parametrize("names", [("왼쪽 조각", "오른쪽 조각"), ("항목", "값")])
def test_rows_with_right_pieces_evenly_a_little_lower_keep_their_rows(names):
    """기운 손글씨처럼 오른쪽 조각이 줄마다 고르게 5화소(글자 높이의 0.31배) 아래여도 한 줄의 조각이다. 같은 높이 허용
    폭(0.25배)만 보면 모든 줄이 짝 없는 줄이 되어 2단으로 갈렸다."""
    wide_rows = {1, 5, 9, 13}
    left, right = _fragment_rows(16, [200 if k in wide_rows else 90 for k in range(16)],
                                 [200 if k in wide_rows else 90 for k in range(16)], names=names, shift=5)
    text = to_plain(build_blocks(left + right)).split("\n")
    assert text == [f"{a.text} {b.text}" for a, b in zip(left, right)]


def test_rows_with_right_pieces_jittered_within_a_line_keep_their_rows():
    """오른쪽 조각이 줄마다 -5~+5화소(글자 높이의 0.31배까지) 들쭉날쭉해도 group_lines가 한 줄로 묶는 조각이면 짝지어진 행이다.
    짝 판정을 쌓인 행의 허용 폭(ROW_ALIGN, 0.25배)으로 재면 짝 없는 줄이 많아져 왼쪽 조각 16개를 다 읽은 뒤 오른쪽을 읽었다
    (Claude 3차 검토, 16px 글자 ±5px 흔들림의 84~98%)."""
    offsets = [0, 5, -4, 3, -5, 2, 5, -3, 4, -5, 1, 5, -2, 4, -5, 3]
    wide_rows = {1, 4, 7, 10, 13}
    left = [TextBox(10, 40 + 24 * k, 200 if k in wide_rows else 90, 16, f"왼쪽 조각 {k}", .99) for k in range(16)]
    right = [TextBox(320, 40 + 24 * k + dy, 200 if k in wide_rows else 90, 16, f"오른쪽 조각 {k}", .99) for k, dy in enumerate(offsets)]
    text = to_plain(build_blocks(left + right)).split("\n")
    assert text == [f"{a.text} {b.text}" for a, b in zip(left, right)]


@pytest.mark.parametrize("gap", [30, 24])
def test_sent_messages_above_received_messages_keep_their_order(gap):
    """오른쪽에 보낸 말 8개, 그 아래 왼쪽에 받은 말 8개는 두 단이 같은 높이에 함께 놓인 적이 없다. 번갈아 놓인 줄을 셀 높이가 없어
    말풍선 검사가 0을 내고 2단으로 읽어 받은 말을 먼저 읽었다(Codex 3차 검토 4)."""
    items, lines, y = [], [], 40
    for name, x_of in (("보냄", lambda width: 590 - width), ("받음", lambda width: 10)):
        for k in range(8):
            width = 230 if k % 2 == 0 else 80
            items.append(TextBox(x_of(width), y, width, 16, f"{name} {k}", .99))
            lines.append(f"{name} {k}")
            y += gap
    assert to_plain(build_blocks(items)).split("\n") == lines


@pytest.mark.parametrize("start", [320, 300, 299])
@pytest.mark.parametrize("line", [11, 5])
def test_one_right_line_starting_inside_a_column_table_edge_does_not_make_it_cross(start, line):
    """오른쪽 단 줄 하나(표 아래 멀리 있는 11번이나 표 옆 5번)의 시작이 표 오른쪽 끝(300)보다 1화소 왼쪽이어도 글자 높이에 비례한 여유 안이라
    왼쪽 단의 표다. 여유 없이 재면 1화소 차이로 표가 쪽을 가로질러 오른쪽 위 본문이 표보다 먼저 나왔다(Codex 3차 검토 5)."""
    grid, cells, above, below, right = _left_table_page(table_right=300)
    right = right[:line] + [TextBox(start, right[line].y, 600 - start, 16, right[line].text, .99)] + right[line + 1:]
    blocks = build_blocks(RecognizedBoxes(above + below + right + cells, [grid]))
    assert to_plain(blocks).split("\n") == ([b.text for b in above] + ["가 나", "다 라"] + [b.text for b in below]
                                            + [b.text for b in right])


def test_table_reaching_into_the_right_column_beside_it_crosses_both_columns():
    """오른쪽 단 글자 자리까지 글자 높이보다 깊이 들어간 표는 두 단을 가로지른다."""
    grid, cells, above, below, right = _left_table_page(table_right=360)
    blocks = build_blocks(RecognizedBoxes(above + below + right + cells, [grid]))
    assert to_plain(blocks).split("\n")[:8] == [b.text for b in above] + [b.text for b in right[:4]]


def test_table_beside_short_lines_of_the_left_column_still_crosses_into_it():
    """왼쪽 단 글 오른쪽에 놓여 빈 띠 가운데를 넘은 표(시험지의 표준정규분포표)는 그 높이의 왼쪽 단 글이 표 왼쪽에서 끝나도 왼쪽 단의 글자 자리
    (단 전체의 오른쪽 끝)를 차지하므로 두 단을 가로지른다. 표 높이 근처의 글로만 재면 오른쪽 단의 표가 되어 문항 순서가 바뀌었다(벤치 v2
    suneung2026/math_p32)."""
    grid, cells = _two_cell_rows_grid(200, 140, 420, 220)   # 가운데 310 > 빈 띠 가운데
    left = [TextBox(10, 40 + k * 24, 280 if k < 3 or k > 8 else 150, 16, f"왼쪽 {k}", .99) for k in range(12)]   # 표 높이 근처 줄은 표 왼쪽에서 끝난다
    right = [TextBox(320, 40 + k * 24, 280, 16, f"오른쪽 {k}", .99) for k in range(12)]
    right = [b for b in right if not 136 <= b.y <= 224]   # 표 높이의 오른쪽 단은 표가 차지한다
    blocks = build_blocks(RecognizedBoxes(left + right + cells, [grid]))
    lines = to_plain(blocks).split("\n")
    assert lines.index("가 나") > lines.index("오른쪽 3") and lines.index("가 나") < lines.index("왼쪽 4")


def grid_of_one_tall_cell():
    return Grid(1, 2, (GridCell(0, 0, 1, 1, 0, 0, 30, 110), GridCell(0, 1, 1, 1, 30, 0, 200, 110)), 0, 0, 200, 110)


def test_cell_written_downward_is_one_word():
    """좁은 칸에 한 자씩 세로로 쓴 머리글이 '구 분'으로 나왔다."""
    boxes = [box(5, 5, "구", w=20, h=20), box(5, 30, "분", w=20, h=20), box(60, 30, "기록", w=40, h=20)]
    table = build_blocks(RecognizedBoxes(boxes, [grid_of_one_tall_cell()]))[0]
    assert table.rows[0][0].text == "구분"


def test_cell_of_short_lines_keeps_its_spaces():
    boxes = [box(5, 5, "수질", w=24, h=20), box(5, 30, "기준", w=24, h=20), box(60, 30, "기록", w=40, h=20)]
    table = build_blocks(RecognizedBoxes(boxes, [grid_of_one_tall_cell()]))[0]
    assert table.rows[0][0].text == "수질 기준"


def test_unsure_mark_stays_on_its_character_in_a_downward_cell():
    boxes = [box(5, 5, "구", w=20, h=20), replace(box(5, 30, "분", w=20, h=20), unsure_chars=(0,)), box(60, 30, "기록", w=40, h=20)]
    table = build_blocks(RecognizedBoxes(boxes, [grid_of_one_tall_cell()]))[0]
    assert table.rows[0][0].unsure_chars == (1,)
