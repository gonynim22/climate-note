"""인식 상자를 줄·표로 재구성하고 불확실한 곳을 표시한다.

Qt·numpy를 쓰지 않는 순수 Python이다. 규칙은 docs/SCREEN_TEXT.md를 따른다.
글자를 자동으로 고치지 않고 불확실한 곳만 표시한다(추정 금지).
"""
from dataclasses import dataclass, replace
import html
import re
from statistics import median

UNSURE_SCORE = 0.80          # 이 값 미만의 인식 점수는 확인 필요 (Task 4 측정으로 확정)
LINE_OVERLAP = 0.5           # 세로 겹침이 작은 쪽 높이의 이 비율 이상이면 같은 줄
STACKED_NUMBERS = 3          # 격자의 한 칸에 숫자만 있는 줄이 이만큼 쌓이면 표 선이 없는 실제 행들이다
ROW_ALIGN = 0.25             # 쌓인 행의 숫자와 행 이름 글자의 세로 가운데 차이 상한(글자 높이 대비). 반 줄 어긋남은 0.4 이상이다
SUB_COLUMN_SHARE = 0.6       # 쌓인 줄의 이 비율 이상이 띠마다 숫자 하나씩이면 칸 안의 선 없는 하위 열이다
LOOKALIKE = frozenset("lIOoSB")
COLUMN_MIN_BOXES = 8         # 2단을 말하려면 글자 상자가 이만큼은 있어야 한다
COLUMN_MIN_SIDE = 4          # 단마다 이만큼
COLUMN_MAX_WIDE = 0.15       # 두 단을 가로지른 제목·머리글 상자는 이 비율까지만 있다
COLUMN_GAP = 0.8             # 두 단 사이 빈 띠의 폭 하한(글자 상자 높이 대비)
COLUMN_MIDDLE = (0.3, 0.7)   # 빈 띠의 자리(영역 폭 대비)
COLUMN_FILL = 0.55           # 상자 폭 중앙값이 단 폭의 이 비율 이상이어야 문장이 단을 채운다(표의 칸은 짧다)
_NUMERIC = re.compile(r"[0-9.,%△▲▽+\-()]+")


@dataclass(frozen=True)
class TextBox:
    """원본 이미지 픽셀 좌표의 글자 상자와 인식 결과."""
    x: int
    y: int
    w: int
    h: int
    text: str
    score: float
    unsure_prefix: int = 0  # 앞 몇 글자가 확인 필요인가(모양으로 알아본 고리 글머리 기호: ㅇ ◦ ○ o 를 구별할 수 없다)
    unsure_chars: tuple = ()  # 모델 확신도가 낮은 글자의 위치(text 안의 번호)


@dataclass(frozen=True)
class GridCell:
    """표 선으로 찾은 칸 하나(원본 이미지 좌표). 병합 칸은 span이 1보다 크다."""
    row: int
    column: int
    row_span: int
    column_span: int
    left: float
    top: float
    right: float
    bottom: float
    piece: int = -1   # 0 이상이면 ㄱ자로 열린 칸 묶음 하나를 나눈 조각이다. 같은 값의 조각 사이에는 표 선이 없다


@dataclass(frozen=True)
class Grid:
    """표 선으로 찾은 표 하나."""
    rows: int
    columns: int
    cells: tuple
    left: float
    top: float
    right: float
    bottom: float


class RecognizedBoxes(list):
    """TextBox 목록과 화면에서 찾은 표 격자. 격자가 없으면 그냥 목록처럼 쓴다."""

    def __init__(self, boxes=(), grids=()):
        super().__init__(boxes)
        self.grids = tuple(grids)


@dataclass
class Cell:
    text: str
    unsure: bool = False
    unsure_prefix: int = 0  # unsure가 아닐 때 앞 몇 글자만 확인 필요
    unsure_chars: tuple = ()  # 확신도가 낮은 글자의 위치(text 안의 번호)
    row_span: int = 1
    column_span: int = 1
    covered: bool = False   # 왼쪽이나 위의 병합 칸에 덮인 자리

    @property
    def flagged(self):
        """칸 전체나 그 안의 글자가 확인 필요."""
        return self.unsure or self.unsure_prefix > 0 or bool(self.unsure_chars)


@dataclass
class TextLine:
    cells: list[Cell]


@dataclass
class Table:
    rows: list[list[Cell]]


def rows_of(block):
    """TextLine은 한 행, Table은 모든 행을 돌려준다."""
    return block.rows if isinstance(block, Table) else [block.cells]


def _physical_lines(boxes):
    """합집합 높이가 다음 줄까지 번지지 않도록 중심 중앙값으로 묶는다."""
    lines = []
    for item in sorted(boxes, key=lambda b: (b.y + b.h / 2, b.x)):
        if lines:
            members = lines[-1]
            center = median(b.y + b.h / 2 for b in members)
            height = median(b.h for b in members)
            if abs(item.y + item.h / 2 - center) <= LINE_OVERLAP * min(height, item.h):
                members.append(item)
                continue
        lines.append([item])
    return [sorted(line, key=lambda b: b.x) for line in lines]


def group_lines(boxes):
    """세로로 겹친 행은 유지하되, 여러 열에서 반복되는 다음 행은 분리한다."""
    lines = []  # [상자 목록, 위, 아래]
    for item in sorted(boxes, key=lambda b: (b.y + b.h / 2, b.x)):
        if lines:
            members, top, bottom = lines[-1]
            overlap = min(bottom, item.y + item.h) - max(top, item.y)
            if overlap >= LINE_OVERLAP * min(bottom - top, item.h):
                members.append(item)
                lines[-1][1], lines[-1][2] = min(top, item.y), max(bottom, item.y + item.h)
                continue
        lines.append([[item], item.y, item.y + item.h])
    result = []
    for members, _, _ in lines:
        physical = _physical_lines(members)
        repeated = any(_repeated_columns(left, right) >= 2
                       for left, right in zip(physical, physical[1:]))
        result.extend(physical if repeated else [sorted(members, key=lambda b: b.x)])
    return result


def _merge_bands(intervals):
    """겹치는 x 구간을 합쳐 왼쪽부터 열 띠 목록을 만든다."""
    bands = []
    for start, end in sorted(intervals):
        if bands and _overlaps((start, end), bands[-1]):
            bands[-1] = (bands[-1][0], max(bands[-1][1], end))
        else:
            bands.append((start, end))
    return bands


def _intervals(line):
    return [(item.x, item.x + item.w) for item in line]


def _overlaps(a, b):
    """작은 구간의 절반 이상 겹쳐야 같은 열로 본다. 가장자리 접촉은 제외한다."""
    return min(a[1], b[1]) - max(a[0], b[0]) >= 0.5 * min(a[1] - a[0], b[1] - b[0])


def _repeated_columns(left, right):
    pairs = [(i, j) for i, a in enumerate(_merge_bands(_intervals(left)))
             for j, b in enumerate(_merge_bands(_intervals(right))) if _overlaps(a, b)]
    return sum(sum(i == a for a, _ in pairs) == 1 and sum(j == b for _, b in pairs) == 1
               for i, j in pairs)


def _compatible(bands, intervals):
    """의미 있는 겹침이 1:1이어야 한다. 강한 대응이 있으면 가장자리 접촉은 버린다."""
    line_bands = _merge_bands(intervals)
    hits = [_band_hits(item, bands) for item in line_bands]
    if any(len(columns) > 1 for columns in hits):
        return False
    for column, band in enumerate(bands):
        fragments = [interval for interval, columns in zip(line_bands, hits) if column in columns]
        if len(fragments) > 1:
            if (fragments[0][0] < band[0] or fragments[-1][1] > band[1]
                    or any(left[1] <= right[0] for left, right in zip(fragments, fragments[1:]))):
                return False
    return True


def _band_hits(interval, bands):
    strong = [column for column, band in enumerate(bands) if _overlaps(interval, band)]
    return strong or [column for column, band in enumerate(bands)
                      if min(interval[1], band[1]) > max(interval[0], band[0])]


def _extend_bands(bands, intervals):
    """대응한 열만 넓힌다. 옆 열과 작은 접촉이 생겨도 열 수를 줄이지 않는다."""
    extended = list(bands)
    for interval in _merge_bands(intervals):
        hits = _band_hits(interval, bands)
        if hits:
            column = hits[0]
            start, end = extended[column]
            extended[column] = (min(start, interval[0]), max(end, interval[1]))
        else:
            extended.append(interval)
    extended.sort()
    for column in range(1, len(extended)):
        left, right = extended[column - 1], extended[column]
        if left[1] > right[0]:
            boundary = (left[1] + right[0]) / 2
            extended[column - 1] = (left[0], boundary)
            extended[column] = (boundary, right[1])
    return extended


def _grow_table(lines, index):
    bands = _merge_bands(_intervals(lines[index]))
    end = index + 1
    while end < len(lines) and len(lines[end]) >= 2:
        if not _compatible(bands, _intervals(lines[end])):
            break
        bands = _extend_bands(bands, _intervals(lines[end]))
        end += 1
    return end, bands


def _nearby(upper, lower):
    gap = min(b.y for b in lower) - max(b.y + b.h for b in upper)
    return gap <= median(b.h for b in lower)


def _separated_columns(line):
    """겹쳐 이어지는 문장 조각만으로 새 표를 시작하지 않는다."""
    count, right = 0, None
    for start, end in sorted(_intervals(line)):
        if right is None or start >= right:
            count += 1
        right = end if right is None else max(right, end)
    return count


def _table_runs(lines):
    """표가 되는 연속 줄 구간 (시작, 끝, 열 띠). 2칸 이상인 줄 2개 이상이 같은 열에 맞아야 한다."""
    runs, index = [], 0
    while index < len(lines):
        if len(lines[index]) < 2 or _separated_columns(lines[index]) < 2:
            index += 1
            continue
        end, bands = _grow_table(lines, index)
        # 드문 머리글이 본문 열 사이에 있을 때 가짜 열을 만들지 않는다.
        # 본문 전체에서 확인한 열에 맞는 경우만 머리글을 첫 칸에 넣는다.
        if index + 2 < len(lines) and len(lines[index]) < len(lines[index + 1]):
            body_end, body_bands = _grow_table(lines, index + 1)
            if body_end - index > 2 and _header_columns(lines[index], body_bands) is not None:
                if not _nearby(lines[index], lines[index + 1]):
                    index += 1
                    continue
                end, bands = body_end, body_bands
        if end - index >= 2 and len(bands) >= 2:
            runs.append((index, end, bands))
        index = end
    return runs


def _is_vertical(lines):
    """글자를 한 자씩 세로로 쓴 칸인가. 좁은 칸의 머리글에 흔하고, 띄어 내면 '구 분'이 된다."""
    return len(lines) >= 2 and all(len(line) == 1 and len(line[0].text) == 1 and "가" <= line[0].text <= "힣" for line in lines)


def _cell(items):
    lines = _physical_lines(items)
    ordered = [item for line in lines for item in line]
    joint = "" if _is_vertical(lines) else " "
    text = joint.join(item.text for item in ordered).strip()
    first = lines[0][0] if lines else None  # 칸의 맨 앞 상자의 앞글자 표시만 칸의 앞글자다(표의 빈 칸은 상자가 없다)
    prefix = min(first.unsure_prefix, len(first.text)) if first else 0
    marks, offset = [], 0
    for item in ordered:
        marks.extend(offset + position for position in item.unsure_chars)
        offset += len(item.text) + len(joint)
    return Cell(text, any(item.score < UNSURE_SCORE for item in items), prefix, tuple(marks))


def _column_of(item, bands):
    interval = (item.x, item.x + item.w)
    overlaps = [max(0, min(interval[1], end) - max(interval[0], start)) for start, end in bands]
    if any(overlaps):
        return max(range(len(bands)), key=overlaps.__getitem__)
    center = item.x + item.w / 2
    return min(range(len(bands)), key=lambda c: abs((bands[c][0] + bands[c][1]) / 2 - center))


def _header_columns(line, bands):
    """본문 열의 가운데에 놓인 병합 머리글만 각 묶음 첫 칸에 대응시킨다."""
    if not 2 <= len(line) < len(bands):
        return None
    centers = [item.x + item.w / 2 for item in line]
    column_centers = [(start + end) / 2 for start, end in bands]
    groups = [[] for _ in line]
    for column, center in enumerate(column_centers):
        nearest = min(range(len(line)), key=lambda i: abs(centers[i] - center))
        groups[nearest].append(column)
    for item, columns in zip(line, groups):
        if not columns:
            return None
        first, last = columns[0], columns[-1]
        left_gap = bands[first][0] - bands[first - 1][1] if first else bands[1][0] - bands[0][1]
        right_gap = bands[last + 1][0] - bands[last][1] if last + 1 < len(bands) else bands[-1][0] - bands[-2][1]
        if item.x < bands[first][0] - left_gap / 2 or item.x + item.w > bands[last][1] + right_gap / 2:
            return None
        if len(columns) > 1:
            positions = [column_centers[c] for c in columns]
            step = median(b - a for a, b in zip(positions, positions[1:]))
            if abs(item.x + item.w / 2 - (positions[0] + positions[-1]) / 2) > step / 2:
                return None
    return [columns[0] for columns in groups]


def _table(lines, bands):
    rows = []
    denser_body = any(len(_merge_bands(_intervals(body))) > len(lines[0]) for body in lines[1:])
    header = _header_columns(lines[0], bands) if denser_body else None
    for index, line in enumerate(lines):
        slots = [[] for _ in bands]
        columns = header if index == 0 and header is not None else [_column_of(item, bands) for item in line]
        for item, column in zip(line, columns):
            slots[column].append(item)
        rows.append([_cell(slot) for slot in slots])
    return Table(rows)


def _mark_lookalikes(table):
    """숫자처럼 보이는 열에서 숫자와 닮은 영문자가 섞인 칸을 확인 필요로 표시한다."""
    trans_map = str.maketrans("lIOoSB", "110058")

    def is_numeric_like(text):
        translated = text.translate(trans_map)
        return _NUMERIC.fullmatch(translated) is not None

    for column in range(len(table.rows[0])):
        cells = [row[column] for row in table.rows if row[column].text]
        numeric_like = [cell for cell in cells if is_numeric_like(cell.text)]
        if not cells or len(numeric_like) * 2 < len(cells):
            continue
        for cell in cells:
            if is_numeric_like(cell.text) and any(ch.isdigit() for ch in cell.text) and LOOKALIKE & set(cell.text):
                cell.unsure = True


def _inside(item, area):
    center_x, center_y = item.x + item.w / 2, item.y + item.h / 2
    return area.left <= center_x <= area.right and area.top <= center_y <= area.bottom


def _is_number_line(items):
    """숫자만 있는 줄인가. 성긴 격자의 한 칸에는 숫자 상자가 여럿 들거나 위치 찾기가 이웃 수를 한 상자('9,494 1,390 5,759')로
    묶어 공백이 끼므로 공백으로 나뉜 토막마다 본다. 쌓인 행을 세 줄 이상으로 나눌 때만 쓴다(_stacked_rows)."""
    tokens = " ".join(item.text for item in items).split()
    return bool(tokens) and all(_NUMERIC.fullmatch(token) is not None for token in tokens) and any(char.isdigit() for token in tokens for char in token)


def _is_single_number(items):
    """줄의 상자마다 공백 없는 숫자 하나인가. 두 줄만 쌓인 칸은 이것으로 센다.

    공백으로 쪼갠 토막으로 세면 공백 든 상자 하나로 읽힌 날짜가 숫자 줄이 되어, 두 줄로 감긴 공사기간('2026. 01. 01.' /
    '- 2026. 06. 30.')의 한 공사가 두 행으로 갈렸다(2026-11-26). 숫자 상자가 여럿인 줄(한 격자 행에 든 '서울'·'부산' 두 행)은
    그대로 숫자 줄이다.
    """
    texts = [item.text.strip() for item in items if item.text.strip()]
    return bool(texts) and all(_NUMERIC.fullmatch(text) is not None for text in texts) and any(char.isdigit() for text in texts for char in text)


def _row_lines(items):
    """칸을 가리지 않은 글자 줄. '-'처럼 낮은 상자도 제 줄에 들도록 행 전체의 글자 높이로 묶는다."""
    height = median(item.h for item in items)
    lines = []
    for item in sorted(items, key=lambda b: (b.y + b.h / 2, b.x)):
        center = item.y + item.h / 2
        if lines and abs(center - median(b.y + b.h / 2 for b in lines[-1])) <= LINE_OVERLAP * height:
            lines[-1].append(item)
        else:
            lines.append([item])
    return lines


def _stacked_rows(cells):
    """표 선 없이 한 칸에 쌓인 실제 행들을 글자 줄 목록으로 돌려준다. 정말 한 행이면 None이다.

    세로선과 머리글 선만 있는 표는 본문 전체가 격자의 한 행이다. 글자만 있는 여러 줄 칸은 감긴 문장일 수 있어 나누지 않고,
    숫자만 있는 줄이 쌓였을 때만 행으로 본다. 두 줄뿐이면 값과 비율을 한 칸에 쓴 표일 수 있어 여러 칸이 쌓이고 남는 줄이 없어야
    하고, 그 두 줄은 상자마다 공백 없는 숫자여야 한다(_is_single_number).
    글자 칸이 있는데 숫자 줄 어디에도 높이가 맞는(ROW_ALIGN 안) 글자가 없으면 나누지 않는다. 쌓인 실제 행은 행 이름(사업명·
    나이대·지역)이 숫자와 같은 높이에 놓이지만, 칸마다 세로 가운데 맞춘 줄 수가 다른 한 행(분류 한 줄과 항목 세 줄 옆의 숫자
    세 줄)은 숫자 줄이 항목 줄과 반 줄씩 어긋난다. 나누면 숫자가 위 항목과 짝지어졌다(의약품 허가 표, 벤치 v2 drug_label,
    2026-11-26). 감긴 회계 이름은 제 줄을 따로 만들거나 어긋나도 행 이름이 맞으면 나눈다. 한 자씩 세로로 쓴 칸('중/위', '내/국/인',
    _is_vertical)은 여러 행을 묶는 이름이라 숫자와 높이가 맞지 않아도 되므로 이 판단에서 뺀다(행 이름이 연도 숫자인 통계표).
    """
    filled = [items for items in cells if items]
    if len(filled) < 2:
        return None
    vertical = {index for index, items in enumerate(filled) if _is_vertical(_physical_lines(items))}
    owner = {id(item): index for index, items in enumerate(filled) for item in items}
    lines = _row_lines([item for items in filled for item in items])
    height = median(item.h for items in filled for item in items)
    line_counts, number_counts, single_counts = [0] * len(filled), [0] * len(filled), [0] * len(filled)
    shared = worded = anchored = 0
    for line in lines:
        indexes = {owner[id(item)] for item in line}
        shared += len(indexes) >= 2
        numbers, words = [], []
        for index in indexes:
            part = [item for item in line if owner[id(item)] == index]
            line_counts[index] += 1
            is_number = _is_number_line(part)
            number_counts[index] += is_number
            single_counts[index] += _is_single_number(part)
            if is_number or index not in vertical:
                (numbers if is_number else words).append(median(item.y + item.h / 2 for item in part))
        worded += bool(words)
        if numbers and words:
            middle = median(numbers)
            anchored += any(abs(center - middle) <= ROW_ALIGN * height for center in words)
    if shared < 2 or (worded and not anchored):
        return None
    if max(number_counts) >= STACKED_NUMBERS:
        return lines
    return lines if sum(count >= 2 for count in single_counts) >= 2 and len(lines) <= max(line_counts) else None


def _sub_bands(grid, slots, stacked):
    """격자 열 번호 → 그 열을 다시 나눌 글자 자리 띠 목록. 칸 안의 선 없는 하위 열을 찾는다.

    굵은 묶음 선 사이에 점선이나 선 없이 놓인 하위 열('2023년' 아래 '7월 8월 9월')은 격자에 없어 한 칸에 숫자 여러 열이 든다.
    쌓인 행으로 나눈 한 칸짜리 칸의 줄이 STACKED_NUMBERS 이상이고, 글자 자리 띠가 둘 이상이며, 한 줄의 상자 둘이 한 띠에 들지
    않고, 줄의 SUB_COLUMN_SHARE 이상이 띠 수만큼의 숫자일 때가 후보다. 후보 열의 쌓이지 않은 칸에 띠마다 상자 하나씩 놓인
    줄(하위 열 머리글이나 쌓이지 않은 숫자 행)이 있거나, 띠 수가 같은 다른 후보 열에 그런 줄이 있을 때만 나눈다. 머리글 없이
    나누면 한 필드의 조각('1,234 (5.6%)', '2026. 11. 24.', '042- 123- 4567')이 열로 갈렸다(2026-11-26). 실제 통계표에서 나누던 열
    29개 중 28개는 제 열에 그런 줄이 있었고, 나머지 하나는 같은 표의 이웃 열에 있었다(그 열의 행 하나에서 값 하나가 빠졌다).
    """
    candidates = {}
    for column in range(grid.columns):
        lines_items = []
        for cell in grid.cells:
            if cell.column == column and cell.column_span == 1 and cell.row_span == 1 and stacked[cell.row]:
                mine = {id(item) for item in slots[cell.row, cell.column]}
                for line in stacked[cell.row]:
                    own = [item for item in line if id(item) in mine]
                    if own:
                        lines_items.append(own)
        if len(lines_items) < STACKED_NUMBERS:
            continue
        bands = _merge_bands([interval for own in lines_items for interval in _intervals(own)])
        if len(bands) < 2:
            continue
        hits = [[_column_of(item, bands) for item in own] for own in lines_items]
        if any(len(set(found)) < len(found) for found in hits):
            continue
        full = sum(len(own) == len(bands) and _is_number_line(own) for own in lines_items)
        if full >= SUB_COLUMN_SHARE * len(lines_items):
            candidates[column] = bands, any(_fills_bands(line, bands) for cell in grid.cells
                                            if cell.column == column and cell.column_span == 1 and not (cell.row_span == 1 and stacked[cell.row])
                                            for line in _physical_lines(slots[cell.row, cell.column]))
    headed = {len(bands) for bands, header in candidates.values() if header}
    return {column: bands for column, (bands, header) in candidates.items() if header or len(bands) in headed}


def _fills_bands(line, bands):
    """한 줄의 상자가 띠마다 하나씩 놓였는가."""
    return len(line) == len(bands) and len({_column_of(item, bands) for item in line}) == len(bands)


def _slots(grid, items):
    """격자 칸 (행, 열) → 그 칸에 든 글자 상자. 가운데가 어느 칸에도 들지 않으면 가장 가까운 칸이다."""
    slots = {(cell.row, cell.column): [] for cell in grid.cells}
    for item in items:
        cell = next((c for c in grid.cells if _inside(item, c)), None)
        if cell is None:
            center_x, center_y = item.x + item.w / 2, item.y + item.h / 2
            cell = min(grid.cells, key=lambda c: abs((c.left + c.right) / 2 - center_x) + abs((c.top + c.bottom) / 2 - center_y))
        slots[cell.row, cell.column].append(item)
    return slots


def _row_bands(grid):
    """칸이 넘나들지 않는 행 묶음 [(첫 행, 끝 행 다음)]. 여러 행에 걸친 칸이 없으면 행 하나가 한 묶음이다."""
    reach = list(range(1, grid.rows + 1))
    for cell in grid.cells:
        reach[cell.row] = max(reach[cell.row], cell.row + cell.row_span)
    bands, start, end = [], 0, 0
    for row in range(grid.rows):
        end = max(end, reach[row])
        if end == row + 1:
            bands.append((start, end))
            start = end
    return bands


def _band_cells(grid, start, end):
    """행 묶음을 한 행으로 볼 때의 칸 [(칸, 묶음 높이를 다 채운 한 칸이었나)]. 합칠 수 없으면 None.

    열 구간마다 칸이 묶음 높이를 채워야 하고(행마다 열 구간이 다르면 머리글 같은 병합 구조다), 나뉜 열이 절반 미만이어야 한다.
    """
    groups = {}
    for cell in grid.cells:
        if start <= cell.row < end:
            groups.setdefault((cell.column, cell.column_span), []).append(cell)
    if any(sum(cell.row_span for cell in group) != end - start for group in groups.values()):
        return None
    split = sum(span for (_, span), group in groups.items() if len(group) > 1)
    if 2 * split >= sum(span for _, span in groups):
        return None
    return [(GridCell(start, column, 1, span, min(c.left for c in group), min(c.top for c in group), max(c.right for c in group), max(c.bottom for c in group)),
             len(group) == 1) for (column, span), group in groups.items()]


def _collapse(grid, bands):
    """bands {첫 행: _band_cells 결과}의 행 묶음을 한 행으로 합친 격자와 {첫 행: 합친 행 번호}."""
    cells, rows, shift = [], {}, 0
    for start, end in _row_bands(grid):
        if start in bands:
            rows[start] = start - shift
            cells.extend(replace(cell, row=start - shift) for cell, _ in bands[start])
            shift += end - start - 1
        else:
            cells.extend(replace(cell, row=cell.row - shift) for cell in grid.cells if start <= cell.row < end)
    return replace(grid, rows=grid.rows - shift, cells=tuple(sorted(cells, key=lambda cell: (cell.row, cell.column)))), rows


def _without_split_bands(grid, items):
    """몇 열에만 선 가로 경계를 걷어 그 행 묶음을 한 행으로 합친다. 쌓인 행은 그다음 _stacked_rows가 나눈다.

    줄인 화면에서는 칸 하나의 숫자 윗변·아랫변이 가로 선분이 되어 그 열에만 행 경계가 섰다. 나머지 열은 여러 행에 걸친 병합
    칸이 되어 쌓인 행을 나누지 못하고 본문 전체가 한 줄로 나왔다(벤치 0.48배 통계표 13행→9행, 2026-11-26). 묶음 높이를 다 채운
    칸 가운데 둘 이상에 숫자 줄이 STACKED_NUMBERS 이상 쌓였을 때만 합친다(가짜 경계 꼴은 본문 여러 열이 쌓인 숫자다). 공문서
    표의 진짜 아래 행(합계·국비·도비)은 묶음을 채운 칸에 숫자가 쌓이지 않고, 좁은 칸에 감긴 수('45,10' / '0', '123,' / '456,' /
    '789')나 병합 칸 하나의 대상 연도 세 줄은 한 칸뿐이다.
    """
    bands = {}
    for start, end in _row_bands(grid):
        cells = _band_cells(grid, start, end) if end - start > 1 else None
        if cells is not None:
            bands[start] = cells
    if not bands:
        return grid
    trial, rows = _collapse(grid, bands)
    slots = _slots(trial, items)
    kept = {}
    for start, cells in bands.items():
        whole = [slots[rows[start], cell.column] for cell, alone in cells if alone]
        lines = _stacked_rows(whole)
        if lines is None or not _stacked_rows([slots[rows[start], cell.column] for cell, _ in cells]):
            continue
        if sum(sum(_is_number_line([item for item in line if id(item) in mine]) for line in lines) >= STACKED_NUMBERS
               for mine in ({id(item) for item in part} for part in whole if part)) >= 2:
            kept[start] = cells
    return _collapse(grid, kept)[0] if kept else grid


def _edge_column(item, columns, edges):
    """병합 칸이 걸친 열 columns 가운데 글자 가운데가 놓인 열. 열 구간 밖이면 가까운 끝 열이다."""
    center = item.x + item.w / 2
    inside = next((column for column in columns if edges[column][0] <= center < edges[column][1]), None)
    if inside is not None:
        return inside
    return columns[0] if center < edges[columns[0]][0] else columns[-1]


def _grid_table(grid, items):
    """표 선으로 찾은 격자에 글자를 넣는다. 칸 안의 글자는 물리 줄 순서로 잇고, 칸에 쌓인 실제 행은 표의 행으로 나눈다.

    세로선이 머리글에만 있는 표는 본문이 여러 열에 걸친 병합 칸이 된다. 쌓인 행으로 나눈 병합 칸의 글자는 다른 행의 한 칸짜리
    칸이 정한 열 구간으로 보낸다(이웃 열과 맞닿게 경계를 가운데로 맞춘다). 두 열 이상에 글자가 놓인 줄이 둘 이상이고 글자 든
    줄의 절반 이상일 때만 보낸다. 줄마다 상자가 하나뿐인 병합 칸은 나눌 글자가 없는 진짜 병합 칸이고(공시 표의 두 열에 걸친
    금액), 첫 줄의 '1,234 (잠정)'만 열 경계에 걸친 '재원 미구분' 칸을 흩으면 다음 줄 금액까지 한 열로 옮겨 갔다(2026-11-26).
    칸 안의 하위 열(_sub_bands)은 표의 열로 늘린다. 그 열의 쌓이지 않은 칸이 띠마다 상자 하나씩 놓인 한 줄뿐이면(하위 열 머리글
    '7월 8월 9월', 한 줄짜리 합계) 그 칸도 띠대로 나눈다. 여러 줄 칸까지 나누면 행이 다른 값이 한 칸에 모였다.
    """
    grid = _without_split_bands(grid, items)
    slots = _slots(grid, items)
    stacked = [_stacked_rows([slots[c.row, c.column] for c in grid.cells if c.row == row and c.row_span == 1]) for row in range(grid.rows)]
    first = [0]
    for lines in stacked:
        first.append(first[-1] + (len(lines) if lines else 1))
    sub = _sub_bands(grid, slots, stacked)
    start = [0]   # 격자 열 → 표의 첫 열 번호(하위 열로 나눈 열은 띠 수만큼 차지한다)
    for column in range(grid.columns):
        start.append(start[-1] + len(sub.get(column, (None,))))
    rows = [[Cell("", covered=True) for _ in range(start[-1])] for _ in range(first[-1])]
    edges = {}   # 한 칸짜리 칸이 정한 열 구간(왼쪽, 오른쪽)
    for cell in grid.cells:
        if cell.column_span == 1:
            left, right = edges.get(cell.column, (cell.left, cell.right))
            edges[cell.column] = (min(left, cell.left), max(right, cell.right))
    for column in sorted(edges):
        if column + 1 in edges:
            middle = (edges[column][1] + edges[column + 1][0]) / 2
            edges[column], edges[column + 1] = (edges[column][0], middle), (middle, edges[column + 1][1])

    def place(target, column, part):
        bands = sub.get(column)
        if bands is None:
            target[start[column]] = _cell(part)
            return
        groups = [[] for _ in bands]
        for item in part:
            groups[_column_of(item, bands)].append(item)
        for k, group in enumerate(groups):
            target[start[column] + k] = _cell(group)

    for cell in grid.cells:
        lines = stacked[cell.row] if cell.row_span == 1 else None
        width = start[cell.column + cell.column_span] - start[cell.column]
        if lines is None:
            bands = sub.get(cell.column) if cell.column_span == 1 else None
            physical = _physical_lines(slots[cell.row, cell.column])
            if bands is not None and len(physical) == 1 and _fills_bands(physical[0], bands):   # 하위 열 머리글 줄('7월 8월 9월')도 띠대로
                for k in range(len(bands)):
                    made = _cell([item for item in physical[0] if _column_of(item, bands) == k])
                    made.row_span = first[cell.row + cell.row_span] - first[cell.row]
                    rows[first[cell.row]][start[cell.column] + k] = made
                continue
            made = _cell(slots[cell.row, cell.column])
            made.row_span, made.column_span = first[cell.row + cell.row_span] - first[cell.row], width
            rows[first[cell.row]][start[cell.column]] = made
            continue
        mine = {id(item) for item in slots[cell.row, cell.column]}
        owns = [[item for item in line if id(item) in mine] for line in lines]
        columns = range(cell.column, cell.column + cell.column_span)
        spread = cell.column_span > 1 and all(column in edges for column in columns)
        if spread:
            filled = [own for own in owns if own]
            across = sum(len({_edge_column(item, columns, edges) for item in own}) >= 2 for own in filled)
            spread = across >= 2 and 2 * across >= len(filled)
        for offset, own in enumerate(owns):
            target = rows[first[cell.row] + offset]
            if spread:   # 쌓인 행의 병합 칸: 글자를 제 열로 보낸다
                parts = {column: [] for column in columns}
                for item in own:
                    parts[_edge_column(item, columns, edges)].append(item)
                for column, part in parts.items():
                    place(target, column, part)
            elif cell.column_span == 1:
                place(target, cell.column, own)
            else:
                made = _cell(own)
                made.column_span = width
                target[start[cell.column]] = made
    return Table(rows)


def _gutter(boxes):
    """2단 조판이면 두 단 사이 빈 띠의 가운데 x, 아니면 None.

    영역 가운데쯤에 상자가 거의 지나가지 않는 띠가 있고 양쪽 줄이 단을 채울 때만 2단으로 본다. 표처럼 칸이 짧으면 행을
    유지해야 하므로 해당하지 않는다.
    """
    if len(boxes) < COLUMN_MIN_BOXES:
        return None
    left, right = min(b.x for b in boxes), max(b.x + b.w for b in boxes)
    width = right - left
    height = median(b.h for b in boxes)
    best = None
    for start in sorted({b.x + b.w for b in boxes}):
        end = start + COLUMN_GAP * height
        if not left + COLUMN_MIDDLE[0] * width <= (start + end) / 2 <= left + COLUMN_MIDDLE[1] * width:
            continue
        crossing = sum(b.x < end and b.x + b.w > start for b in boxes)
        if crossing <= COLUMN_MAX_WIDE * len(boxes) and (best is None or crossing < best[0]):
            best = crossing, (start + end) / 2
    if best is None:
        return None
    middle = best[1]
    sides = ([b for b in boxes if b.x + b.w <= middle], [b for b in boxes if b.x >= middle])
    for side, room in zip(sides, (middle - left, right - middle)):
        if len(side) < COLUMN_MIN_SIDE or median(b.w for b in side) < COLUMN_FILL * room:
            return None
    return middle


def _text_blocks(boxes):
    """2단 조판은 왼쪽 단을 끝까지 읽고 오른쪽 단으로 넘어간다. 두 단을 가로지른 제목은 그 자리에서 읽는다."""
    middle = _gutter(boxes)
    if middle is None:
        return _blocks_of_lines(boxes)
    wide = sorted((b for b in boxes if b.x < middle < b.x + b.w), key=lambda b: b.y)
    rest = [b for b in boxes if not b.x < middle < b.x + b.w]
    blocks = []
    for top, bottom in zip([None] + wide, wide + [None]):
        low = top.y + top.h / 2 if top else float("-inf")
        high = bottom.y + bottom.h / 2 if bottom else float("inf")
        part = [b for b in rest if low <= b.y + b.h / 2 < high]
        blocks.extend(_blocks_of_lines([b for b in part if b.x + b.w / 2 < middle]))
        blocks.extend(_blocks_of_lines([b for b in part if b.x + b.w / 2 >= middle]))
        if bottom:
            blocks.extend(_blocks_of_lines([bottom]))
    return blocks


def _blocks_of_lines(boxes):
    lines = group_lines(boxes)
    runs, previous_end = {}, 0
    for start, end, bands in _table_runs(lines):
        if start > previous_end:
            header, first = lines[start - 1], lines[start]
            denser_body = any(len(_merge_bands(_intervals(line))) > len(header) for line in lines[start:end])
            if (denser_body and _nearby(header, first)
                    and _header_columns(header, bands) is not None):
                start -= 1
        runs[start] = (end, bands)
        previous_end = end
    blocks, index = [], 0
    while index < len(lines):
        if index in runs:
            end, bands = runs[index]
            table = _table(lines[index:end], bands)
            _mark_lookalikes(table)
            blocks.append(table)
            index = end
        else:
            blocks.append(TextLine([_cell([item]) for item in lines[index]]))
            index += 1
    return blocks


def build_blocks(boxes, grids=None):
    """글자 상자를 위에서 아래로 TextLine·Table 블록 목록으로 만든다. 표 선을 찾은 곳은 그 격자가 표를 정한다."""
    grids = getattr(boxes, "grids", ()) if grids is None else grids
    members = [[] for _ in grids]
    free = []
    for item in boxes:
        index = next((i for i, grid in enumerate(grids) if _inside(item, grid)), None)
        (free if index is None else members[index]).append(item)
    tables = []
    for grid, items in zip(grids, members):
        if len(items) >= 2:
            tables.append((grid, items))
        else:
            free.extend(items)
    blocks = []
    for grid, items in sorted(tables, key=lambda pair: pair[0].top):
        above = [item for item in free if item.y + item.h / 2 < grid.top]
        free = [item for item in free if item.y + item.h / 2 >= grid.top]
        blocks.extend(_text_blocks(above))
        table = _grid_table(grid, items)
        _mark_lookalikes(table)
        blocks.append(table)
    blocks.extend(_text_blocks(free))
    return blocks


def _clean(text):
    """탭·줄바꿈이 칸 경계를 깨지 않도록 공백 하나로 바꾼다."""
    return " ".join(text.split())


def _line_text(cells):
    return " ".join(_clean(cell.text) for cell in cells if cell.text)


def _utf16_len(text):
    """QTextCursor 위치는 UTF-16 코드 단위다. 이모지 같은 BMP 밖 글자는 2로 센다."""
    return len(text.encode("utf-16-le")) // 2


def _runs_of(positions, start, length):
    """글자 번호들을 이어진 (시작, 끝) 구간으로. start 앞과 length 뒤는 뺀다."""
    runs = []
    for position in sorted(positions):
        if position < start or position >= length:
            continue
        if runs and runs[-1][1] == position:
            runs[-1][1] = position + 1
        else:
            runs.append([position, position + 1])
    return runs


def plain_with_spans(blocks):
    """(글자 모음, 확인 필요 칸 위치)를 함께 만든다.

    위치는 (시작, 길이, 칸 글자)이며 문서 순서다. 시작·길이는 UTF-16 코드 단위라
    QTextCursor.setPosition에 그대로 쓴다. 글자 모음은 to_plain과 같은 문자열이다.
    """
    lines, spans, offset = [], [], 0
    for block in blocks:
        for row in rows_of(block):
            position, parts = offset, []
            for cell in row:
                if not cell.text:
                    continue
                token = _clean(cell.text)
                if cell.unsure and token:
                    spans.append((position, _utf16_len(token), token))
                elif token:
                    if cell.unsure_prefix:
                        head = token[:cell.unsure_prefix]  # 칸 전체가 아니라 앞글자(기호)만 표시한다
                        spans.append((position, _utf16_len(head), head))
                    if cell.unsure_chars and token == cell.text:
                        for start, end in _runs_of(cell.unsure_chars, cell.unsure_prefix, len(token)):
                            spans.append((position + _utf16_len(token[:start]), _utf16_len(token[start:end]), token[start:end]))
                parts.append(token)
                position += _utf16_len(token) + 1
            line = " ".join(parts)
            lines.append(line)
            offset += _utf16_len(line) + 1
    return "\n".join(lines), spans


def to_plain(blocks):
    return plain_with_spans(blocks)[0]


def to_tsv(blocks):
    lines = []
    for block in blocks:
        if isinstance(block, Table):
            lines.extend("\t".join(_clean(cell.text) for cell in row) for row in block.rows)
        else:
            lines.append(_line_text(block.cells))
    return "\n".join(lines)


def _span_attributes(cell):
    rows = f' rowspan="{cell.row_span}"' if cell.row_span > 1 else ""
    columns = f' colspan="{cell.column_span}"' if cell.column_span > 1 else ""
    return rows + columns


def to_html(blocks):
    parts = []
    for block in blocks:
        if isinstance(block, Table):
            rows = "".join(
                "<tr>" + "".join(f"<td{_span_attributes(cell)}>{html.escape(_clean(cell.text))}</td>" for cell in row if not cell.covered) + "</tr>"
                for row in block.rows
            )
            parts.append(f'<table border="1" cellspacing="0" cellpadding="2">{rows}</table>')
        else:
            parts.append(f"<p>{html.escape(_line_text(block.cells))}</p>")
    return "<html><body>" + "".join(parts) + "</body></html>"


def unsure_count(blocks):
    return sum(cell.flagged for block in blocks for row in rows_of(block) for cell in row)


def has_table(blocks):
    return any(isinstance(block, Table) for block in blocks)
