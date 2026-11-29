"""인식 상자를 줄·표로 재구성하고 불확실한 곳을 표시한다.

Qt·numpy를 쓰지 않는 순수 Python이다. 규칙은 docs/SCREEN_TEXT.md를 따른다.
글자를 자동으로 고치지 않고 불확실한 곳만 표시한다(추정 금지).
"""
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass, replace
import html
import math
import re
from statistics import median

UNSURE_SCORE = 0.80          # 이 값 미만의 인식 점수는 확인 필요 (Task 4 측정으로 확정)
LINE_OVERLAP = 0.5           # 세로 겹침이 작은 쪽 높이의 이 비율 이상이면 같은 줄
STACKED_NUMBERS = 3          # 격자의 한 칸에 숫자만 있는 줄이 이만큼 쌓이면 표 선이 없는 실제 행들이다
ROW_ALIGN = 0.25             # 쌓인 행의 숫자와 행 이름 글자의 세로 가운데 차이 상한(글자 높이 대비). 반 줄 어긋남은 0.4 이상이다
PAIR_REPEATS = 2             # 값 줄 아래 괄호 수 줄('1,315' / '(100.0%)')은 쌓이지 않은 행에서는 그런 칸이, 쌓인 행에서는 세 줄 묶음이 이만큼 있어야 두 행으로 본다
PAIR_REACH = 2               # 쌓인 행의 값 줄과 같은 칸 괄호 수 줄의 세로 가운데 차이 상한(글자 높이 대비)
SUB_COLUMN_SHARE = 0.6       # 쌓인 줄의 이 비율 이상이 띠마다 숫자 하나씩이면 칸 안의 선 없는 하위 열이다
SUB_DUPLICATE_SHARE = 0.2    # 하위 열 띠 하나에 상자 둘이 든 줄('- 5.3'의 줄표와 수)은 쌓인 줄의 이 비율까지 있어도 하위 열을 찾는다
BUNDLE_REACH = 30            # 표 선 밖의 묶인 숫자 상자는 세로 가운데 차이가 상자 높이의 이 배수 안인 상자만 나눌 증거로 본다(격자 안은 격자 전체)
BUNDLE_PASSES = 2            # 묶인 숫자 상자 나누기를 되풀이하는 횟수(앞에서 나눈 토막이 다음 묶인 상자의 증거가 된다)
BUNDLE_PIECES = 12           # 토막이 이보다 많은 묶인 숫자 상자는 나누지 않는다(벤치 v2·29종·stat에서 실제로 나눈 묶음은 10토막까지였다)
BUNDLE_EXTRA = 1024          # 한 번 조립에서 묶인 숫자 상자를 나눠 늘어나는 상자 수 상한(엔진이 읽는 상자 한도와 같다). 넘게 늘어날 영역·격자는 나누지 않는다
OPEN_COLUMN_LINES = 3        # 쌓이지 않은 행의 하위 열은 같은 열 구간에 상자가 둘 이상인 한 줄짜리 칸이 이만큼 있어야 찾는다(두 줄이면 우연히 맞은 자리를 열로 봤다)
ALIGN_SPREAD = 0.5           # 머리글 없는 연락처 띠는 열마다 상자의 왼쪽 끝·가운데·오른쪽 끝 가운데 하나가 이 폭(글자 높이 대비) 안에서 맞아야 한다
EDGE_TOLERANCE = 0.4         # 하위 열의 새 경계를 이미 있는 열 경계에 붙이거나 다른 열 구간의 같은 자리 경계와 하나로 치는 거리(글자 높이 대비)
CUT_CROSS = 0.25             # 새 경계가 상자 폭의 이 비율보다 안쪽을 지나면 그 칸은 병합 칸으로 남긴다
CUT_DEPTH = 0.8              # 긴 상자는 경계가 양쪽 끝에서 이만큼(글자 높이 대비)보다 안쪽을 지나도 병합 칸으로 남긴다(하위 열 자리를 지나는 문장)
LOOKALIKE = frozenset("lIOoSB")
COLUMN_MIN_BOXES = 8         # 2단을 말하려면 글자 상자가 이만큼은 있어야 한다
COLUMN_MIN_SIDE = 4          # 단마다 이만큼
COLUMN_MAX_WIDE = 0.15       # 두 단을 가로지른 제목·머리글 상자는 이 비율까지만 있다
COLUMN_GAP = 0.8             # 두 단 사이 빈 띠의 폭 하한(글자 상자 높이 대비)
COLUMN_MIDDLE = (0.3, 0.7)   # 빈 띠의 자리(영역 폭 대비)
COLUMN_FILL = 0.55           # 상자 폭 중앙값이 단 폭의 이 비율 이상이어야 문장이 단을 채운다(표의 칸은 짧다)
COLUMN_WIDE = 4              # 폭 중앙값이 낮아도(선지·짧은 줄) 단 폭의 COLUMN_FILL 이상인 상자가 단마다 이만큼 있고
COLUMN_WIDE_SHARE = 0.3      # 그 상자가 단마다 줄 수의 이 비율 이상이거나
COLUMN_ROW_MATCH = 0.5       # 두 단에서 높이가 맞는 줄의 비율이 이 이하이면 2단이다(손글씨 조각·선 없는 표는 줄이 같은 높이다)
COLUMN_ROW_PAIRED = 0.9      # 이 비율 이상이 같은 높이에 짝이 있으면 행이 짝지어진 목록이다('보기/수정' 비교, '항목 : 금액', 선 없는 표)
COLUMN_ROWS = 6              # 줄 높이가 맞는지는 단마다 줄이 이만큼 있을 때만 잰다(적으면 짝지어진 것으로 본다)
COLUMN_ALTERNATE = 0.8       # 두 단의 줄이 이 비율 이상 다른 단의 줄과 세로로 겹치지 않으면 번갈아 놓인 말풍선 대화다(2단 쪽은 0.52 이하)
TABLE_REACH = 0.5            # 표가 반대쪽 단 글자 자리로 이만큼(글자 높이 대비) 넘게 들어가야 두 단을 가로지른다
RULE_SHARE = 0.5             # 단 사이 세로선은 글 세로 범위의 이 비율 이상을 달린다(_rule_gutter)
RULE_SAME = 7                # x가 이만큼(픽셀) 안으로 가까운 세로선은 한 선이다(7화소 이하. 이중선, table_lines.CLUSTER_GAP과 같다)
RULE_ROWS = 2                # 세로선이 가른 두 단은 단마다 줄이 이만큼만 있어도 줄 짝을 잰다(수식 조각뿐인 수학 쪽은 한 단이 2~5줄이다)
RULE_BALANCE = 0.6           # 세로선 양쪽 단의 글 폭 비(좁은 쪽/넓은 쪽) 하한. 2단 조판은 두 단 폭이 같고 '항목 | 값'·서식은 라벨 열이 좁다
_SIGN = "+\\-−–"   # 수의 부호: '+', '-'와 U+2212 '−'·U+2013 '–'(통계표의 '−4.0', 벤치 v2 kostat 204_419974_p023·stat hold 두 장, 2026-11-28). 수 꼴 정규식이 함께 쓴다
_NUMBER_TEXT = rf"[0-9.,%△▲▽{_SIGN}()]+"
_NUMERIC = re.compile(_NUMBER_TEXT)
_UNIT = r"(?:원|천원|백만원|억원|건|명|개|매|가구)"   # 값에 붙는 단위. '20대' '1회' '101호' '1세대'는 행·열 이름이라 넣지 않는다(벤치 v2의 '대'·'세대'는 모두 나이대·가구 이름 칸이다)
_COUNTED = rf"(?:[.,%△▲▽{_SIGN}()]*[0-9])+[.,%△▲▽{_SIGN}()]*\s*{_UNIT}|[-−–]\s*{_UNIT}"   # 단위 붙은 수('795건', '23,943,000,000 원'). 단위 앞에 숫자가 있어야 하고 숫자 없이는 값 없는 '- 원'만 받는다
_AMOUNT = re.compile(rf"{_COUNTED}|{_NUMBER_TEXT}")    # 수 하나. 서식 빈칸 '(  ) 명' '()명'은 수가 아니다
_COUNT = re.compile(_COUNTED)                          # 단위 붙은 수 하나
_NUMBER_TOKEN = re.compile(r"['’‘]?\(?[0-9.,:%△▲▽+\-−–~]*[0-9][0-9.,:%△▲▽+\-−–~]*\)?|[-−–]")   # 공백 없는 수 토막 하나(숫자가 든 토막이나 줄표 하나)
_GLUED = re.compile(r",\d{4,}|\)[0-9(]|[0-9]\(|\.\d+,")   # 공백 없이 두 수가 붙어 읽힌 자리('234,051215,413' '(100.0)305.5' '1.2,3')
_DATE_PIECE = re.compile(r"\(?['’‘]?\d{1,4}\.")         # 날짜의 앞 토막('2026.' '11.', 연도를 줄인 "'25.", 괄호 든 '(2025.')
_DATE_TOKEN = re.compile(r"\(?['’‘]?\d{2,4}[-./]\d{1,2}[-./]\d{1,2}\.?\)?")   # 공백 없는 날짜 한 토막('2026-11-24', '2026.11.24.', '26/11/24')
_PLAIN_DIGITS = re.compile(r"[0-9]+")                  # 쉼표·소수점·부호 없는 맨 숫자 토막
_WORD = re.compile(r"\S+")                             # 상자 글자의 공백으로 나뉜 토막
_BRACKETED = re.compile(rf"\([0-9.,%△▲▽{_SIGN}\s]*[0-9][0-9.,%△▲▽{_SIGN}\s]*\)\*?")   # 괄호로 싼 수 하나('(100.0%)', '(△18.7)', 주석 표시가 붙은 '(5.2)*')
_AMOUNTS = re.compile(rf"(?:{_AMOUNT.pattern})(?:\s+(?:{_AMOUNT.pattern}))*")   # 공백으로 나뉜 수 여럿
_NUMBER_PIECE = re.compile(rf"['’‘]?[0-9.,:%△▲▽{_SIGN}()~]+")    # 하위 열의 숫자 토막('24 같은 연도, 10:30, 1~3도 든다)
_NUMBER_PIECES = re.compile(rf"(?:{_COUNTED}|{_NUMBER_PIECE.pattern})(?:\s+(?:{_COUNTED}|{_NUMBER_PIECE.pattern}))*")   # 단위 붙은 수도 든 숫자 토막 여럿
_YEAR = re.compile(r"(?:(?:19|20)\d\d|['’‘]\d\d)년?")      # 연도 머리글('2023년', '24)
_ORDER = "가나다라마바사아자차카타파하"                        # 글머리 번호의 한글('[가-하]'는 그 사이 음절 1만여 자다)
_LIST_NUMBER = re.compile(rf"[IVXivx0-9]{{1,4}}[.)]|[{_ORDER}][.)]|\((?:[0-9]{{1,2}}|[{_ORDER}])\)")   # 글머리 번호('I.' '1.' '2)' '가.' '(1)' '(가)')
_FIELD_MARK = re.compile(r"\(?(?:(?:인|印|서명|날인|직인|합)(?:[\s\d)]|$)|내선\s*\d)")   # 앞 토막과 한 필드인 서명·날인 표시와 번호 붙은 내선('(내선 24)'. 머리글 '내선'은 열 이름이다)
_ARTICLE = re.compile(r"제\d+[조항호장절관편목](?:의\d+)?")   # 뒤 제목과 한 필드인 조항·호 번호('제1조', '제2조의2')
_DATE_NEXT = {"년": "월", "월": "일", "시": "분"}            # 날짜·시각의 이웃 토막('2026년 11월', '24일', '10시 30분')
# 전화번호('044-215-4505', '02 - 2100 - 4675', '(044)200-6815', 대시가 겹쳐 읽힌 '044–−200–6448'). 앞뒤에 숫자가 더 붙으면(계좌번호 '110-123-456789')
# 아니다. 대시 없이 띄어 쓴 '044 200 6352'는 수 여럿과 가를 수 없어 넣지 않는다
_PHONE = re.compile(r"(?<!\d)\d{2,4}\s*(?:[-–—−]+|\))\s*\d{3,4}\s*[-–—−]+\s*\d{4}(?!\d)")
_MAIL = re.compile(r"\S*\w\s*@\s*\w\S*")              # 메일 주소(읽을 때 공백이 낀 'office201 @example. kr'도). '@' 뒤에 글자가 없는 조각 'yoon@'은 아니다
_ASIDE = re.compile(r"\([^()]*\)?")                    # 괄호 속 글(내선 '(내선 24)', 잘못 읽은 '(LH 선 3996)')
_HANGUL_WORDS = re.compile(r"[가-힣]+(?: [가-힣]+)*")   # 한글 낱말이 공백 하나씩으로 이어진 글(_short_head)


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
    """TextBox 목록과 화면에서 찾은 표 격자·격자에 쓰이지 않은 긴 세로선. 격자·세로선이 없으면 그냥 목록처럼 쓴다.

    turned는 기운 스캔본을 바로 세워 읽었을 때만 있다: (돌린 각도, 세우기 전 폭·높이, 세운 뒤 폭·높이, 그때의 배율,
    잘라 낸 왼쪽·위 화소). 상자 좌표는 세운 그림 기준이므로, 넣은 그림 위의 자리가 필요하면 to_source로 되돌린다(개인정보 가림)."""

    def __init__(self, boxes=(), grids=(), rules=(), *, turned=None, can_enhance=False, enhanced=False):
        super().__init__(boxes)
        self.grids = tuple(grids)
        self.rules = tuple(tuple(rule) for rule in rules)   # (x 가운데, 위, 아래), 원본 이미지 좌표(table_lines.free_rules)
        self.turned = turned
        self.can_enhance = bool(can_enhance)   # 넓게 고른 작은 글씨라 enhanced=True로 다시 읽으면 2배로 읽는다(engine.recognize)
        self.enhanced = bool(enhanced)         # 그 조건으로 실제 2배로 읽은 결과다

    @property
    def skew(self):
        """바로 세우느라 돌린 각도(도). 돌리지 않았으면 0.0."""
        return self.turned[0] if self.turned else 0.0

    def to_source(self, x, y):
        """돌려준 좌표의 한 점을 넣은 그림의 좌표로(deskew.straighten의 역변환). 돌리지 않았으면 그대로."""
        if not self.turned:
            return float(x), float(y)
        degrees, width, height, straight_width, straight_height, scale, left, top = self.turned
        cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        u = (x - left) * scale - (straight_width - 1) / 2
        v = (y - top) * scale - (straight_height - 1) / 2
        return (((width - 1) / 2 + cos * u + sin * v) / scale + left,
                ((height - 1) / 2 - sin * u + cos * v) / scale + top)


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
    묶어 공백이 끼므로 공백으로 나뉜 토막마다 본다. 쌓인 행·가짜 행 경계·쌓인 행의 하위 열을 판단할 때 쓴다.

    수 뒤에는 단위(_UNIT)가 붙을 수 있다. 붙은 수를 숫자 줄로 보지 않으면 금액·건수가 쌓인 칸('23,943,000,000 원' / '- 원' / …,
    '795건' / '577건' / …)을 나누지 못해 한 칸이 되었다(벤치 v2 관보 기금표·표, 2026-11-27). 단위는 같은 상자에서 숫자 바로 뒤에만
    받는다. 단위만 든 상자('원'), 숫자 없는 서식 빈칸('(  ) 명', Codex 검토 9), 글 속의 수('3명이 5개를')는 숫자 줄이 아니다. 행 이름이
    되는 '20대' '1회' '101호' '1세대'를 수로 받으면 행 이름 칸이 숫자 줄이 되어 _stacked_rows의 높이 맞춤 판단을 건너뛰고, 반 줄
    어긋난 숫자가 다른 나이대와 짝지어졌다(Claude 검토 5). 그래서 이런 낱말의 '대 회 호 세대'는 단위에 넣지 않는다.
    """
    texts = [item.text.strip() for item in items if item.text.strip()]
    return bool(texts) and all(_AMOUNTS.fullmatch(text) is not None for text in texts) and _has_value(texts)


def _is_single_number(items):
    """줄의 상자마다 공백 없는 숫자 하나(단위가 붙을 수 있다)인가. 두 줄만 쌓인 칸은 이것으로 센다.

    공백으로 쪼갠 토막으로 세면 공백 든 상자 하나로 읽힌 날짜가 숫자 줄이 되어, 두 줄로 감긴 공사기간('2026. 01. 01.' /
    '- 2026. 06. 30.')의 한 공사가 두 행으로 갈렸다(2026-11-26). 숫자 상자가 여럿인 줄(한 격자 행에 든 '서울'·'부산' 두 행)은
    그대로 숫자 줄이다.
    """
    texts = [item.text.strip() for item in items if item.text.strip()]
    return bool(texts) and all(_AMOUNT.fullmatch(text) is not None for text in texts) and _has_value(texts)


def _has_value(texts):
    """수 꼴(_AMOUNTS)에 맞은 글자에 숫자나 단위가 있는가. 그 꼴의 단위는 숫자 뒤나 값 없는 '- 원'에만 붙으므로 '- 원'도 든다('-'만 든 줄은 아니다)."""
    return any(char.isdigit() or "가" <= char <= "힣" for text in texts for char in text)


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
    글자 칸이 없으면 줄 수가 다른 숫자 칸의 줄이 행 이름 칸의 줄과 높이가 맞아야 한다(_uneven_cells_meet, 단위 붙은 수로 읽히는 행
    이름 '1명' '2명').
    쌓인 줄의 '값 / 행 이름 / 괄호 수' 세 줄 묶음은 앞 두 줄을 한 줄로 합친다(_joined_pairs). 쌓인 행이 아닌 '값 / 괄호 수' 두 줄 칸(행 이름이
    두 줄의 가운데에 놓여 남는 줄이 생긴다)은 _value_pairs가 두 행으로 나눈다. 행 이름이 값 줄 높이에 놓여 두 줄로 나눌 때 둘째 줄이 괄호 수
    줄이면 _BracketLine으로 내어, 그 줄에 글자가 없는 칸(행 이름·합계)이 _value_pairs의 두 행처럼 두 행에 걸친다(Claude 검토, 2026-11-27).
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
    levels = []   # 줄마다 숫자 칸 [(칸 번호, 세로 가운데)]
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
                (numbers if is_number else words).append((index, median(item.y + item.h / 2 for item in part)))
        worded += bool(words)
        if numbers and words:
            middle = median(center for _, center in numbers)
            anchored += any(abs(center - middle) <= ROW_ALIGN * height for _, center in words)
        levels.append(numbers)
    if shared < 2 or (worded and not anchored) or not (worded or _uneven_cells_meet(levels, line_counts, height)):
        return None
    if max(number_counts) >= STACKED_NUMBERS:
        return _joined_pairs(lines, owner, height)
    if sum(count >= 2 for count in single_counts) < 2 or len(lines) > max(line_counts):
        return None
    if len(lines) == 2 and _bracket_line(lines[1]) and not _bracket_line(lines[0]):
        return [lines[0], _BracketLine(lines[1])]
    return lines


class _BracketLine(list):
    """쌓인 줄의 '값 / 행 이름 / 괄호 수' 세 줄 묶음에서 앞 두 줄을 합치고 남긴 괄호 수 줄(_joined_pairs). 이 줄에 글자가 없는 칸은 윗 행 칸이 두 행에
    걸친다(_grid_table)."""


def _middle(line):
    """줄 상자들의 세로 가운데(중앙값)."""
    return median(item.y + item.h / 2 for item in line)


def _bracket_line(items):
    """줄의 글자 상자가 모두 괄호로 싼 수 하나씩('(100.0%)' '(△18.7)', _BRACKETED)인가."""
    texts = [item.text.strip() for item in items if item.text.strip()]
    return bool(texts) and all(_BRACKETED.fullmatch(text) is not None for text in texts)


def _joined_pairs(lines, owner, height):
    """쌓인 줄 lines에서 '일부 칸의 값' / '다른 칸(행 이름과 한 줄짜리 값)' / '같은 일부 칸의 괄호 수' 세 줄이 반 줄씩 어긋나 놓인 묶음마다 앞 두 줄을
    한 줄로 합친 목록. 그런 묶음이 PAIR_REPEATS번 안 되면 lines 그대로다. owner는 id(상자) → 칸 번호, height는 글자 높이다.

    값과 비율을 두 줄로 쓴 칸('539,940' / '(17.3)') 옆에 행 이름과 한 줄짜리 값이 두 줄의 세로 가운데에 놓이면 쌓인 행이 한 실제 행을 값·이름·괄호 수
    세 행으로 갈랐다(벤치 v2 tables 156731572_p008, 정답은 행 이름이 두 행에 걸친 두 행, 2026-11-27). 첫 줄과 셋째 줄은 같은 칸들의 숫자 줄
    (_is_number_line, 괄호 수 줄은 아니다)과 괄호 수 줄(_bracket_line)이고 세로 가운데 차이가 글자 높이의 PAIR_REACH배 미만이며, 가운데 줄은 다른 칸들이고
    그 세로 가운데가 두 줄의 한가운데에서 ROW_ALIGN 안이어야 한다. 남긴 괄호 수 줄은 _BracketLine이다. 줄마다 한 번씩만 보므로 상자 수에 비례한다.
    """
    def cells_of(line):
        return {owner[id(item)] for item in line}

    joined, found, index = [], 0, 0
    while index < len(lines):
        if index + 2 < len(lines):
            values, named, shares = lines[index:index + 3]
            cells = cells_of(values)
            if (cells == cells_of(shares) and not cells & cells_of(named) and _bracket_line(shares)
                    and _is_number_line(values) and not _bracket_line(values)
                    and _middle(shares) - _middle(values) < PAIR_REACH * height
                    and abs(_middle(named) - (_middle(values) + _middle(shares)) / 2) <= ROW_ALIGN * height):
                joined += [values + named, _BracketLine(shares)]
                found += 1
                index += 3
                continue
        joined.append(lines[index])
        index += 1
    return joined if found >= PAIR_REPEATS else lines


def _value_pairs(cells, height):
    """한 격자 행의 칸들 cells(칸마다 상자 목록)에서 값 줄 아래 괄호 수 줄이 놓인 칸 {칸 번호: (값 줄, 괄호 수 줄)}. 그 행을 두 행으로 나누지 않으면 None.

    값과 비율을 두 줄로 쓰고('1,315' / '(100.0%)') 행 이름을 두 줄의 세로 가운데에 둔 표는 정답이 행 이름이 두 행에 걸친 두 행이다(벤치 v2 tables
    156756008_p015 등 4쪽, 2026-11-27). 그 전에는 이 꼴(29종 e5 p501의 '2' / '(0.9%)')을 줄마다 세 행으로 쪼개지 않도록 한 칸('2 (0.9%)')으로
    이었다(2026-11-07, _stacked_rows의 남는 줄 금지). 칸 PAIR_REPEATS개 이상이 이 꼴이고 그 하나 이상은 값 줄이 상자마다 공백 없는
    수(_is_single_number)이며, 값 줄끼리·괄호 수 줄끼리 세로 가운데 차이가 글자 높이(height)의 LINE_OVERLAP 안이어야 한다. 값 줄은 상자마다 숫자 토막
    (_NUMBER_PIECES, 값 없는 '-'도 든다)이고 괄호 수 줄(_bracket_line)이 아니어야 한다. 세 줄 넘는 칸이 있으면(감긴 글이나 다른 꼴) 나누지 않는다.
    글자만 든 두 줄(감긴 글)과 괄호 없는 비율 줄은 이 꼴이 아니다.
    """
    pairs = {}
    for index, items in enumerate(cells):
        physical = _physical_lines(items)
        if len(physical) > 2:
            return None
        if len(physical) == 2:
            values, shares = physical
            if _bracket_line(shares) and not _bracket_line(values) and all(_NUMBER_PIECES.fullmatch(item.text.strip()) for item in values):
                pairs[index] = (values, shares)
    if len(pairs) < PAIR_REPEATS or not any(_is_single_number(values) for values, _ in pairs.values()):
        return None
    for side in (0, 1):
        middles = [_middle(pair[side]) for pair in pairs.values()]
        if max(middles) - min(middles) > LINE_OVERLAP * height:
            return None
    return pairs


def _paired_cells(grid, slots, stacked, height):
    """쌓이지 않은 격자 행마다 값 줄 아래 괄호 수 줄이 놓인 칸(_value_pairs) {(행, 열): (값 줄, 괄호 수 줄)}. 이런 칸이 있는 행은 표의 두 행이 된다."""
    columns = {}   # 행 → 한 행짜리 칸의 열(격자 칸 차례)
    for cell in grid.cells:
        if cell.row_span == 1 and stacked[cell.row] is None:
            columns.setdefault(cell.row, []).append(cell.column)
    found = {}
    for row, row_columns in columns.items():
        pairs = _value_pairs([slots[row, column] for column in row_columns], height) if len(row_columns) >= PAIR_REPEATS else None
        for index, pair in (pairs or {}).items():
            found[row, row_columns[index]] = pair
    return found


def _pair_levels(pairs):
    """_paired_cells 결과에서 행 → (값 줄의 세로 가운데, 괄호 수 줄의 세로 가운데). 칸마다의 줄 가운데의 중앙값이다."""
    middles = {}
    for (row, _), (values, shares) in pairs.items():
        upper, lower = middles.setdefault(row, ([], []))
        upper.append(_middle(values))
        lower.append(_middle(shares))
    return {row: (median(upper), median(lower)) for row, (upper, lower) in middles.items()}


def _by_level(lines, levels, height):
    """값 / 괄호 수 두 행으로 나눈 행의 다른 칸 줄들 lines를 (윗행 상자, 아랫행 상자)로 나눈다. 나누지 않으면 None이다. levels는 그 행 값 줄과 괄호 수
    줄의 세로 가운데(_pair_levels), height는 글자 높이다.

    줄마다 더 가까운 쪽 높이에서 글자 높이의 LINE_OVERLAP 안이어야 하고 아랫행 줄이 하나는 있어야 한다. 두 줄 가운데에 놓인 행 이름이나 윗줄 높이에만
    글자가 있는 칸은 None이라 두 행에 걸친다(괄호 수 줄에 글자가 없는 칸, _stacked_rows의 _BracketLine과 같다). 두 행에 걸친 한 칸으로 두면 아랫줄
    높이의 '(10%)'가 윗행에 가고 '20' / '-'가 한 칸 '20 -'이 되었다(Codex 검토, 2026-11-27).
    """
    upper, lower = levels
    parts = ([], [])
    for line in lines:
        middle = _middle(line)
        up, down = abs(middle - upper), abs(middle - lower)
        if up < down and up <= LINE_OVERLAP * height:
            parts[0].extend(line)
        elif down < up and down <= LINE_OVERLAP * height:
            parts[1].extend(line)
        else:
            return None
    return parts if parts[1] else None


def _uneven_cells_meet(levels, counts, height):
    """숫자 칸만 쌓인 한 행을 나누면 행 이름과 수치가 짝지어지는가. levels는 줄마다 [(칸 번호, 세로 가운데)], counts는 칸마다 든 줄 수다.

    숫자가 든 줄이 가장 많은 칸의 줄 수보다 많으면(칸끼리 줄이 엇갈려 놓였다) 짝지어지지 않는다. 그다음 칸마다 줄 수가 같거나, 행 이름
    칸(맨 왼쪽 숫자 칸)과 줄 수가 다른 숫자 칸의 줄이 모두 행 이름 칸의 어느 줄과 높이가 맞아야(ROW_ALIGN 안) 한다.
    단위 붙은 수로 읽히는 행 이름('1명' '2명' '3명' '4명', 가구원 수별 표)은 숫자 줄이라 글자 칸의 높이 맞춤 판단을 건너뛰었다. 분류 한
    줄과 항목 세 줄 옆에 숫자 세 줄이 세로 가운데 맞춤된 한 행은 칸마다 줄 수가 다르고 숫자가 항목과 반 줄씩 어긋나, 나누면 숫자가 위
    항목과 짝지어졌다(Codex 2차 검토 4). 줄 수가 다른 숫자 칸끼리 높이가 맞는 것만 보면 대조군 값 하나가 빠진 표(투여군 세 줄, 대조군 두
    줄)에서 행 이름과 어긋난 채로 나눴다(Codex 3차 검토 2). 줄 수가 같아도 숫자 줄이 행 이름보다 반 줄 넘게 위에 놓이면 행 이름 줄과 숫자
    줄이 번갈아 빈 행 여섯이 되었다(Claude 3차 검토). 행 이름 칸과 줄 수가 같은 칸은 한 줄로 묶이는 만큼 어긋나도 따지지 않는다(연도 행
    이름 옆의 숫자 열).
    """
    cells = {index for numbers in levels for index, _ in numbers}
    if not cells or sum(bool(numbers) for numbers in levels) > max(counts[index] for index in cells):   # 세로쓰기 칸뿐이면 숫자가 없다
        return False
    if len({counts[index] for index in cells}) < 2:
        return True
    name = min(cells)
    names = [center for numbers in levels for index, center in numbers if index == name]
    return all(any(abs(center - other) <= ROW_ALIGN * height for other in names)
               for numbers in levels for index, center in numbers if counts[index] != counts[name])


def _sub_bands(grid, slots, stacked):
    """격자 열 번호 → 그 열을 다시 나눌 글자 자리 띠 목록. 칸 안의 선 없는 하위 열을 찾는다.

    굵은 묶음 선 사이에 점선이나 선 없이 놓인 하위 열('2023년' 아래 '7월 8월 9월')은 격자에 없어 한 칸에 숫자 여러 열이 든다.
    쌓인 행으로 나눈 한 칸짜리 칸의 줄이 STACKED_NUMBERS 이상이고, 글자 자리 띠가 둘 이상이며, 한 띠에 상자 둘이 든 줄이
    SUB_DUPLICATE_SHARE 이하이고, 줄의 SUB_COLUMN_SHARE 이상이 띠 수만큼의 숫자(한 띠에 하나씩)일 때가 후보다. 후보 열의 쌓이지 않은
    칸에 띠마다 상자 하나씩 놓인 줄(하위 열 머리글이나 쌓이지 않은 숫자 행)이 있거나, 띠 수가 같은 다른 후보 열에 그런 줄이 있을
    때만 나눈다. 머리글 없이 나누면 한 필드의 조각('1,234 (5.6%)', '2026. 11. 24.', '042- 123- 4567')이 열로 갈렸다(2026-11-26).
    실제 통계표에서 나누던 열 29개 중 28개는 제 열에 그런 줄이 있었고, 나머지 하나는 같은 표의 이웃 열에 있었다(그 열의 행 하나에서
    값 하나가 빠졌다).
    띠는 수 하나짜리 상자(_single_number)로만 만든다. 나눌 증거가 없어 남은 묶인 상자('9,494 1,390')나 공백 없이 붙어 읽힌 상자
    ('180.1161.2')가 이웃 띠를 하나로 합쳤고, 한 띠에 상자 둘('- 5.3'의 줄표와 수)이 든 줄이 하나만 있어도 열을 통째로 포기했다(벤치 v2
    통계표, 2026-11-27). 줄은 모든 상자로 센다. 그런 줄의 두 상자는 한 칸에 모인다.
    """
    candidates, single = {}, {}
    for cell in grid.cells:   # 열마다 한 칸짜리 칸(열 수만큼 격자 칸 전체를 되풀이해 훑지 않는다)
        if cell.column_span == 1:
            single.setdefault(cell.column, []).append(cell)
    for column, cells in single.items():
        lines_items = []
        for cell in cells:
            if cell.row_span == 1 and stacked[cell.row]:
                mine = {id(item) for item in slots[cell.row, cell.column]}
                for line in stacked[cell.row]:
                    own = [item for item in line if id(item) in mine]
                    if own:
                        lines_items.append(own)
        if len(lines_items) < STACKED_NUMBERS:
            continue
        bands = _merge_bands([interval for own in lines_items for interval in _intervals([item for item in own if _single_number(item)])])
        if len(bands) < 2:
            continue
        find = _band_finder(bands)
        doubled = [len({find(item) for item in own}) < len(own) for own in lines_items]   # 한 띠에 상자 둘이 든 줄
        if sum(doubled) > SUB_DUPLICATE_SHARE * len(lines_items):
            continue
        full = sum(len(own) == len(bands) and not twice and _is_number_line(own) for own, twice in zip(lines_items, doubled))
        if full >= SUB_COLUMN_SHARE * len(lines_items):
            candidates[column] = bands, any(_fills_bands(line, find, len(bands)) for cell in cells if not (cell.row_span == 1 and stacked[cell.row])
                                            for line in _physical_lines(slots[cell.row, cell.column]))
    headed = {len(bands) for bands, header in candidates.values() if header}
    return {column: bands for column, (bands, header) in candidates.items() if header or len(bands) in headed}


def _fills_bands(line, find, count):
    """한 줄의 상자가 띠(count개, find는 그 띠의 _band_finder)마다 하나씩 놓였는가."""
    return len(line) == count and len({find(item) for item in line}) == count


def _cell_finder(grid):
    """상자 → 그 상자가 든 격자 칸을 내는 함수. 격자 칸 차례로 가운데가 든(_inside) 첫 칸이고, 어느 칸에도 들지 않으면 가장 가까운 칸이다.

    칸 위아래 끝으로 나눈 가로 띠마다 그 띠를 덮는 칸을 격자 차례로 두고, 상자 가운데가 놓인 띠(띠 끝 위면 위 띠까지)와 높이 없는 칸만 본다. 가운데가
    든 칸은 반드시 그 띠를 덮으므로 모든 칸을 차례로 훑을 때와 같은 칸이다. 모든 칸을 훑으면 상자 수 x 칸 수라 나눈 상자 8,704개 x 칸 1,088개에
    1.9초가 걸렸다(2026-11-27 검토).
    """
    cells = grid.cells
    edges = sorted({cell.top for cell in cells} | {cell.bottom for cell in cells})
    bands = [[] for _ in edges[1:]]   # 띠 k(edges[k]~edges[k + 1])를 덮는 칸의 격자 차례 번호
    flat = []                         # 높이 없는 칸(어느 띠도 덮지 않는다)
    for order, cell in enumerate(cells):
        low, high = bisect_left(edges, cell.top), bisect_left(edges, cell.bottom)
        if low >= high:
            flat.append(order)
        for k in range(low, high):
            bands[k].append(order)

    def find(item):
        center_y = item.y + item.h / 2
        k = bisect_right(edges, center_y) - 1   # edges[k] <= center_y < edges[k + 1]
        nearby = [bands[b] for b in (k, k - 1) if 0 <= b < len(bands) and (b == k or edges[k] == center_y)] + [flat]
        best = None
        for orders in nearby:   # 띠마다 격자 차례라 앞 번호부터 보고, 이미 찾은 칸보다 뒤면 그만 본다
            for order in orders:
                if best is not None and order >= best:
                    break
                if _inside(item, cells[order]):
                    best = order
                    break
        if best is not None:
            return cells[best]
        center_x = item.x + item.w / 2
        return min(cells, key=lambda c: abs((c.left + c.right) / 2 - center_x) + abs((c.top + c.bottom) / 2 - center_y))
    return find


def _slots(grid, items):
    """격자 칸 (행, 열) → 그 칸에 든 글자 상자(_cell_finder). 가운데가 어느 칸에도 들지 않으면 가장 가까운 칸이다."""
    slots = {(cell.row, cell.column): [] for cell in grid.cells}
    find = _cell_finder(grid)
    for item in items:
        cell = find(item)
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


def _number_box(item):
    """하위 열의 값 상자인가: 공백으로 나뉜 토막이 모두 숫자 토막이고 숫자나 단위가 들었다. 숫자 줄(_is_number_line)과 같이 단위 붙은 수
    ('1,234원', '12건')와 값 없는 '- 원'도 값이다(_has_value). 단위를 모르면 '1월 | 2월' 아래 '12건'을 머리글로 보아 하위 열을 잃었다(Codex
    검토 6, 머리글 없는 칸까지 나누던 지운 시안은 '1,234원 (5.6%)'도 글자 열로 보고 갈랐다). '- 원'을 값으로 보지 않으면 그 행이 머리글이
    되었다(Codex 2차 검토 6)."""
    text = item.text.strip()
    return _NUMBER_PIECES.fullmatch(text) is not None and _has_value([text])


def _number_piece_box(item):
    """숫자 토막만 든 상자인가(숫자가 없는 '-' '△'도 든다). 이런 상자가 있는 줄은 하위 열 머리글이 아니다."""
    return _NUMBER_PIECES.fullmatch(item.text.strip()) is not None


def _one_field(head, tail):
    """한 줄에서 이웃한 두 토막(head 뒤에 tail)이 한 필드인가: 서명·날인 표시와 내선('홍길동 (인)', '042-123-4567 (내선 24)'), 조항·호
    번호와 제목('제1조 목적'), 날짜·시각('2026년 11월 24일'). 하위 열 경계가 이런 이음을 가르면 서식의 한 칸이 갈린다(Codex 검토 8).
    내선은 번호가 붙어야 한 필드다. 머리글 '성명 | 내선'의 '내선'은 열 이름인데 한 필드로 보아 머리글만 병합 칸이 되었다(Codex 3차 검토)."""
    words, after = head.split(), tail.split()
    if not words or not after:
        return False
    last, first = words[-1], after[0]
    if _FIELD_MARK.match(" ".join(after)) or _ARTICLE.fullmatch(last):
        return True
    unit = _DATE_NEXT.get(last[-1])
    return unit is not None and last[:-1][-1:].isdigit() and re.fullmatch(rf"\d{{1,2}}{unit}\S*", first) is not None


def _side_by_side(boxes, band):
    """띠(band: id(상자) → 띠 번호)마다 상자가 실제로 덮는 높이에 모든 띠가 함께 걸치는 높이가 있는가. 띠마다 따로 감긴 머리글('자연증가' 옆의
    '자연' / '증가율', 반 줄 위의 '전 체')은 나란하고, 한 문장이 감긴 설명('금액은' / '잠정치')은 아래위로 놓인다. 띠마다 맨 윗변~맨 아랫변
    한 구간으로 재면 오른쪽·왼쪽·오른쪽으로 감긴 세 줄 설명의 오른쪽 띠가 빈 둘째 줄 높이까지 덮어 나란하다고 보았다(Codex 2차 검토 3).
    함께 걸치는 높이가 있으면 그 맨 위 끝은 어느 상자의 윗변이므로 윗변 높이만 본다."""
    spans = {}
    for item in boxes:
        spans.setdefault(band[id(item)], []).append((item.y, item.y + item.h))
    return any(all(any(top <= y < bottom for top, bottom in covered) for covered in spans.values()) for y in {item.y for item in boxes})


def _band_finder(bands):
    """_column_of(상자, bands)와 같은 띠 번호를 이분 탐색으로 내는 함수. _merge_bands의 띠는 시작과 끝이 모두 오름차순이다."""
    starts, ends = [start for start, _ in bands], [end for _, end in bands]
    centers = [(start + end) / 2 for start, end in bands]

    def find(item):
        left, right = item.x, item.x + item.w
        best, most = None, 0
        for k in range(bisect_right(ends, left), bisect_left(starts, right)):
            overlap = min(right, ends[k]) - max(left, starts[k])
            if overlap > most:
                best, most = k, overlap
        if best is not None:
            return best
        center = item.x + item.w / 2
        near = bisect_left(centers, center)
        return min((k for k in (near - 1, near) if 0 <= k < len(bands)), key=lambda k: abs(centers[k] - center))
    return find


def _headed_cuts(lines, others, named=frozenset()):
    """머리글 있는 하위 열의 (경계 x 목록, 맨 위 본문 행). 없으면 None. lines는 같은 열 구간의 한 줄짜리 칸 [(행, 줄)], others는 나머지
    칸 [(행, 물리 줄들)], named는 본문 행(행 이름 칸의 머리글이 이미 위에 있는 행) 번호다. 맨 위 본문 행은 머리글 줄 바로 아래 행이다
    (첫 한 줄짜리 본문 줄로 정하면 그 위의 여러 줄 본문 칸이 머리글 쪽이 되어 감긴 '직무대리'·'9명'이 다른 하위 열로 갔다).

    _sub_bands가 쌓인 행에서 보는 조건을 쌓이지 않은 행(행마다 가로선이 있는 표)으로 옮겼다. 글자 자리 띠가 둘 이상이고, 줄의
    SUB_COLUMN_SHARE 이상(OPEN_COLUMN_LINES 줄 이상)이 띠를 모두 채우며, 띠 하나가 그 줄의 SUB_COLUMN_SHARE 이상에서 숫자이고, 그 줄들
    위에 띠를 모두 채운 숫자 아닌(또는 연도) 머리글 줄이 있어야 한다. 글머리 번호('1.' '(2)')는 숫자로 세지 않는다. 세면 과목 칸의
    'I. 유동자산'이 머리글이 되어 그 아래 '1. 현금'의 번호가 열로 갈린다(진단 시안의 합성 시험, 2026-11-27). 경계는 이웃 띠 사이의 가운데다.
    띠는 상자가 둘 이상인 줄 가운데 머리글 꼴 줄의 가장 아래 행(첫 숫자 본문 줄 위, 본문 행이 아닌 행)부터 아래의 줄로 만들고 그 위의
    제목 줄은 넣지 않는다. 제목이 띠를 합치면 한 칸이 됐다(넓은 상위 제목 '월별 처리 건수 집계'에 '8월 9월', 두 상자로 읽힌 '※'와 제목·
    '처리'와 '(단위: 건)'에 '7월 | 8월 9월', Codex 검토 7·2차 검토 6b). 머리글 줄은 띠에 넣는다. 숫자 줄로만 띠를 만들면 하위 열 둘에 걸친
    머리글 상자('0~9세 : 10~19세', 점선 통계표)가 띠를 채우지 못해 하위 열을 모두 잃었다(stat edge-dev-dot-044). 머리글은 한 줄이 띠를
    모두 채워야 한다(다른 줄에 감긴 설명 '금액은' / '잠정치'가 두 열 머리글이 되어 '1,234 (5.6%)'가 갈렸다, Codex 검토 7). 본문 행(named)은
    머리글이 아니다(한 상자 머리글 '금액(비중)' 아래 첫 본문 행 '미집계 | (잠정)'을 머리글로 보아 모든 행의 금액과 비중을 갈랐다, Codex
    3차 검토 6). 여러 줄 칸은 물리 줄마다 보고, 띠마다의 글자가 나란하면(_side_by_side) 칸 전체도 한 줄로 본다(반 줄 위에 놓인 '전 체',
    한 줄 '자연증가' 옆에 두 줄로 감긴 '자연 증가율', 벤치 v2 tables 156728866_p046·kostat_wide 204_432861_p005). 상자마다 띠를 한 번만
    찾는다(띠마다 모든 상자의 띠를 다시 찾으면 넓은 표에서 띠 수의 제곱으로 느려졌다).
    """
    def wordy(line):   # 머리글 꼴: 숫자 토막이 없거나 연도뿐인 줄(값 없는 '-' '- 원'만 든 줄은 머리글 꼴이 아니다)
        return not any(_number_piece_box(item) for item in line) or all(_YEAR.fullmatch(token) for item in line for token in item.text.split())

    numbered = [(row, line) for row, line in lines if len(line) >= 2 and not wordy(line)]
    body = _merge_bands([interval for _, line in numbered for interval in _intervals(line)])
    if len(body) < 2:
        return None
    body_band = _band_finder(body)
    first = min((row for row, line in numbered if len({body_band(item) for item in line}) == len(body)), default=None)
    if first is None:
        return None
    floor = max([row for row, line in lines if row < first and row not in named and len(line) >= 2 and wordy(line)]
                + [row for row, physical in others if row < first and row not in named and sum(map(len, physical)) >= 2
                   and wordy([item for line in physical for item in line])], default=None)
    if floor is None:
        return None
    bands = _merge_bands([interval for row, line in lines if row >= floor and len(line) >= 2 for interval in _intervals(line)])
    if len(bands) < 2:
        return None
    find = _band_finder(bands)
    band = {id(item): find(item) for _, line in lines for item in line}
    band.update((id(item), find(item)) for _, physical in others for line in physical for item in line)
    heads = list(lines)
    for row, physical in others:
        whole = sorted((item for line in physical for item in line), key=lambda item: item.x)
        heads += [(row, line) for line in physical] + ([(row, whole)] if len(physical) > 1 and _side_by_side(whole, band) else [])

    def fills(line):
        return len({band[id(item)] for item in line}) == len(bands)

    def is_header(row, line):
        return row not in named and fills(line) and wordy(line)

    full = [(row, line) for row, line in lines if fills(line)]
    data = [(row, line) for row, line in full if not is_header(row, line)]
    if len(full) < max(OPEN_COLUMN_LINES, SUB_COLUMN_SHARE * len(lines)) or len(data) < OPEN_COLUMN_LINES:
        return None
    numeric = [0] * len(bands)   # 띠마다 값(글머리 번호가 아닌 숫자)만 놓인 줄 수
    for _, line in data:
        other = {band[id(item)] for item in line if not _number_box(item) or _LIST_NUMBER.fullmatch(item.text.replace(" ", ""))}
        for k in range(len(bands)):
            numeric[k] += k not in other
    top = min(row for row, _ in data)
    header = max((row for row, line in heads if row < top and is_header(row, line)), default=None)
    if max(numeric) < SUB_COLUMN_SHARE * len(data) or header is None:
        return None
    return [(left[1] + right[0]) / 2 for left, right in zip(bands, bands[1:])], header + 1


def _is_contact(item):
    """연락처 상자인가: 전화번호(_PHONE, 앞뒤에 숫자가 더 붙지 않는다)나 메일 주소(_MAIL)가 들었고, 그것과 괄호 속 글(_ASIDE)을 뺀 나머지에 숫자가 없다.

    전화번호 꼴을 찾기만 하면 전화번호가 붙은 주소('서울 중구 세종대로 110 02-120-1234')와 계좌번호('110-123-456789'의 '110-123-4567')도 연락처였고,
    '@'만 보면 두 상자로 읽힌 메일의 앞 조각('yoon@ | korea.kr')이 연락처 열이 되어 주소 가운데를 갈랐다(Codex 검토, 2026-11-27). 상자 전체가 전화번호나
    메일이어야 하는 시안은 실제로 읽힌 연락처('김유미 (044-203-3291)', 공백이 낀 'kor ea. kr', 잘못 읽은 내선 '(LH 선 3996)', '(044)200-6815')를 잃어
    벤치 v2 담당자 표 9쪽과 staff 양성 16장이 나빠졌다(2026-11-27 수정 1). 이름·'연락처' 같은 앞말은 숫자가 없어 된다.
    """
    text = item.text
    if _PHONE.search(text) is None and _MAIL.search(text) is None:
        return False
    rest = _ASIDE.sub(" ", _MAIL.sub(" ", _PHONE.sub(" ", text)))
    return not any(char.isdigit() for char in rest)


def _lined_up(boxes, limit):
    """상자들의 왼쪽 끝·가운데·오른쪽 끝 가운데 하나가 limit 폭 안에서 맞는가(왼쪽·가운데·오른쪽 맞춤 열)."""
    return any(max(edges) - min(edges) <= limit for edges in zip(*((item.x, item.x + item.w / 2, item.x + item.w) for item in boxes)))


def _contact_cuts(lines, height, others=()):
    """머리글 없는 연락처 띠의 (경계 x 목록, 맨 위 증거 행, 나눌 행, 연락처 열 왼쪽 경계의 번호 또는 None). 없으면 None. lines는 같은 열 구간의
    한 줄짜리 칸 [(행, 줄)], others는 나머지 칸 [(행, 물리 줄들)], height는 글자 높이다.

    보도자료 담당자 표('과 장 | 조현준 | (044-215-4505)')는 직위·이름·연락처가 세로선 없이 한 칸에 놓이고 머리글이 없어 _headed_cuts가 찾지
    못한다(벤치 v2 tables 담당자 표 11쪽, 2026-11-27). 상자가 둘 이상인 줄 가운데 가장 흔한 상자 수(같으면 큰 수)의 줄이 증거 줄이다. 증거 줄이
    한 줄짜리 칸의 SUB_COLUMN_SHARE 이상(OPEN_COLUMN_LINES 줄 이상)이고, 증거 줄마다 k번째 상자를 한 열로 모아 열마다 왼쪽 끝·가운데·오른쪽
    끝 가운데 하나가 글자 높이의 ALIGN_SPREAD 안에서 맞으며(띄어 쓴 주소·비고 문장의 낱말은 줄마다 자리가 다르다), 한 열의 SUB_COLUMN_SHARE
    이상이 연락처(_is_contact)여야 한다. 연락처 열을 요구하지 않던 넓은 시안은 관보의 '증) | 269'처럼 한 필드를 갈랐다. 경계는 이웃 열 띠(열마다
    왼쪽 끝·오른쪽 끝의 중앙값) 사이의 가운데다. 증거 줄 하나는 그 경계로 나눌 수 있어야 한다(_cuttable). 전화번호 뒤 '(내선 24)'처럼 줄마다
    한 필드인 칸은 열만 늘고 나뉘는 칸이 없었다. 증거 줄 모두를 요구하면 전화번호와 내선이 한 상자로 읽혀 메일 열 경계를 지난 첫 줄 때문에
    나머지 줄까지 잃었다(staff dev-staff-09). 나눌 수 없는 줄은 _with_cuts가 병합 칸으로 남긴다.
    나눌 행은 연락처 상자가 든 한 줄짜리 칸과 물리 줄마다 연락처 상자가 든 여러 줄 칸의 행뿐이다. 담당자 세 줄 뒤 같은 자리에 놓인 비고 문장('문의는 |
    담당 | 부서로')이 세 칸에 흩어졌다(Codex 검토, 2026-11-27). 연락처가 없는 행은 하위 열 모두에 걸친 병합 칸이다. 여러 줄 칸을 빼면 한 칸에 담당자
    세 줄이 든 행('사무관 전 연 진 (044-…)' / '주무관 이상백 (044-…)', 벤치 v2 tables 156766496_p003)이 병합 칸이 되었다.
    11-27에 뺀 머리글 없는 글자 열과 다르다: 상자를 공백에서 자르지 않고(이름·부서를 잘못 가르고 비고 문장을 흩었다) 자리 조합을 찾지
    않는다(상자 32개에 5초). 줄과 상자를 한 번씩만 본다. 한 상자로 붙어 읽힌 줄은 _with_cuts가 병합 칸으로 남긴다(앞말과 연락처가 붙은 상자는 아래처럼 자른다).
    앞말과 연락처가 한 상자로 붙어 읽힌 줄('과 장 | 안길주 (044-205-6170)', 증거 줄보다 상자가 꼭 하나 적고 앞에 한글 2~4자가 붙은 연락처 상자가 든다,
    _contact_head)도 첫 상자가 증거 줄의 첫 열과 맞으면(_lined_up) SUB_COLUMN_SHARE를 셀 때 증거 줄에 더한다(증거 줄만으로 OPEN_COLUMN_LINES 줄은
    있어야 한다). 그런 줄이 섞인 담당자 표는 증거 줄이 9/16·5/9·16/27로 60%에 조금 못 미쳐 나누지 못했다(벤치 v2 tables, 2026-11-28). 증거 줄의 상자
    수는 붙은 줄을 뺀 줄에서 정한다(온전한 3줄과 붙은 4줄이면 붙은 줄의 2가 가장 흔해 온전한 줄까지 두 칸이 되었다, 2026-11-28 검토). 붙은 상자는
    _with_cuts가 연락처 열의 왼쪽 경계에서만 나눈다(_split_contacts, 넷째 값은 그 경계의 번호). 두 줄뿐인 연락처 띠는 앞말 꼴로도 담당자 표와 문의처
    ('대표 | 민원실 (…)' / '팩스 | 총무과 (…)')를 가를 수 없어 나누지 않는다(2026-11-28 검토에서 뺀 두 줄 예외).
    """
    sizes = Counter(len(line) for _, line in lines if len(line) >= 2)
    if not sizes:
        return None
    whole = Counter(len(line) for _, line in lines if len(line) >= 2 and not any(map(_contact_head, line)))
    counts = [max(found, key=lambda size: (found[size], size)) for found in (whole, sizes) if found]
    for count in dict.fromkeys(counts):   # 붙은 줄을 뺀 줄의 상자 수로 먼저, 안 되면 예전처럼 모든 줄의 상자 수로
        found = _contact_band(lines, others, height, count)
        if found is not None:
            return found
    return None


def _contact_band(lines, others, height, count):
    """증거 줄의 상자 수가 count일 때의 연락처 띠(_contact_cuts의 반환 꼴) 또는 None."""
    same = [(row, line) for row, line in lines if len(line) == count]
    if len(same) < OPEN_COLUMN_LINES:
        return None
    limit = ALIGN_SPREAD * height
    edges = [(min(values), max(values)) for values in zip(*((line[0].x, line[0].x + line[0].w / 2, line[0].x + line[0].w) for _, line in same))]
    joined = [row for row, line in lines if len(line) == count - 1 >= 2 and any(map(_contact_head, line))
              and any(max(high, edge) - min(low, edge) <= limit for (low, high), edge in zip(edges, (line[0].x, line[0].x + line[0].w / 2, line[0].x + line[0].w)))]
    if len(same) + len(joined) < SUB_COLUMN_SHARE * len(lines):
        return None
    contact, bands = None, []
    for k in range(count):   # 줄마다 k번째 상자가 한 열이다
        column = [line[k] for _, line in same]
        if not _lined_up(column, limit):
            return None
        if contact is None and sum(map(_is_contact, column)) >= SUB_COLUMN_SHARE * len(column):
            contact = k
        bands.append((median(item.x for item in column), median(item.x + item.w for item in column)))
    if contact is None or any(right[0] <= left[0] for left, right in zip(bands, bands[1:])):
        return None
    xs = [(left[1] + right[0]) / 2 for left, right in zip(bands, bands[1:])]
    if any(right <= left for left, right in zip(xs, xs[1:])):   # 겹친 상자로 경계가 뒤집히면(_cuttable의 이분 탐색이 깨진다) 띠가 아니다
        return None
    rows = frozenset([row for row, line in lines if any(map(_is_contact, line))]
                     + [row for row, physical in others if all(any(map(_is_contact, line)) for line in physical)])
    if not any(_cuttable(line, xs, False, height) for row, line in same if row in rows):
        return None
    return xs, min(row for row, _ in same), rows, contact - 1 if contact else None


def _column_edges(grid):
    """격자 열마다의 (왼쪽 끝 목록, 오른쪽 끝 목록). 그 열에서 시작하는 칸의 왼쪽 끝과 끝나는 칸의 오른쪽 끝이고, 없으면 이웃 열에서 채운다."""
    lefts, rights = [None] * grid.columns, [None] * grid.columns
    for cell in grid.cells:
        first, last = cell.column, cell.column + cell.column_span - 1
        lefts[first] = cell.left if lefts[first] is None else min(lefts[first], cell.left)
        rights[last] = cell.right if rights[last] is None else max(rights[last], cell.right)
    for column in range(grid.columns):
        if lefts[column] is None:
            lefts[column] = rights[column - 1] if column and rights[column - 1] is not None else grid.left
    for column in reversed(range(grid.columns)):
        if rights[column] is None:
            rights[column] = lefts[column + 1] if column + 1 < grid.columns else grid.right
    return lefts, rights


def _cuttable(boxes, xs, above, height):
    """칸 안의 상자 boxes를 새 경계 xs로 나눠도 되는가.

    경계가 상자 폭의 CUT_CROSS나 글자 높이의 CUT_DEPTH보다 안쪽을 지나면(머리글 '2023년', 나눌 수 없는 긴 상자, '※' 뒤 문장) 나누지 않는다.
    본문 행(증거 줄 위가 아닌 행)의 여러 줄 칸은 물리 줄마다 모든 조각을 채울 때만 나눈다. 담당 업무의 끝말('총괄')이 칸 왼쪽 끝으로
    감기면 첫 하위 열(직위)에 붙었고(Claude 3차 검토), 줄 상자가 1화소 겹친 감긴 설명('승인은' / '별도로' / '안내한다')이나 첫 줄이
    '※ | 승인은' 두 상자인 설명은 어순이 뒤집혔다(Codex 3차 검토 3). 머리글 행(above)의 여러 줄 칸은 칸을 읽는 차례(물리 줄 차례, 줄 안
    왼쪽부터)에서 조각 번호가 줄지 않거나(두 줄로 감긴 머리글 '자연 증가율'), 조각마다의 글자가 나란할 때(_side_by_side)만 나눈다. 첫 줄
    오른쪽 '승인 절차는', 둘째 줄 왼쪽 '추후 공지한다'처럼 한 조각이 다른 조각 아래에만 놓인 글자를 나누면 어순이 뒤집혔다(Codex 검토 4).
    한 필드의 이웃 토막(_one_field)을 가르거나, 증거 줄 위(above)에서 상자가 모두 한 조각에 들어도(하위 열 머리글 위의 넓은 상위 제목,
    Codex 검토 7) 나누지 않는다.
    """
    for item in boxes:   # xs는 오름차순이다. 상자 안을 지나는 경계만 본다
        depth = min(CUT_CROSS * item.w, CUT_DEPTH * height)
        if any(min(x - item.x, item.x + item.w - x) > depth for x in xs[bisect_right(xs, item.x):bisect_left(xs, item.x + item.w)]):
            return False
    physical = _physical_lines(boxes)
    piece = {id(item): bisect_left(xs, item.x + item.w / 2) for item in boxes}
    if not above and len(physical) > 1 and any(len({piece[id(item)] for item in line}) <= len(xs) for line in physical):
        return False
    order = [piece[id(item)] for line in physical for item in line]
    if any(a > b for a, b in zip(order, order[1:])) and not _side_by_side(boxes, piece):
        return False
    if above and len(set(order)) == 1:
        return False
    return not any(piece[id(left)] != piece[id(right)] and _one_field(left.text, right.text) for line in physical for left, right in zip(line, line[1:]))


def _with_cuts(grid, slots, cuts, height, budget=None):
    """cuts {(열, 열 수): (경계 x 목록, 맨 위 증거 행, 나눌 행 또는 None, 연락처 열 왼쪽 경계의 번호 또는 None)}로 칸을 나눈 (격자, 그 칸 → 상자).
    slots는 원래 격자 칸 → 상자다. 나눌 행이 None이면 모든 행을 보고, 아니면 그 행만 나눈다(연락처 띠, _contact_cuts).

    여러 열에 걸친 칸의 경계가 이미 있는 열 경계에 EDGE_TOLERANCE 안으로 가까우면 그 경계를 쓰고, 아니면 그 열 안의 새 경계가 되어 표의
    열이 하나 는다(다른 열 구간의 같은 자리 경계는 하나로 친다). 그 열을 지나는 다른 칸은 늘어난 열에 걸친다. 나누면 안 되는 칸
    (_cuttable)과 빈 칸은 병합 칸으로 남긴다(긴 격자의 첫 몇 행에만 하위 열이 있어도 빈 아래 행을 모두 나누면 500행 x 2열이 6만여 칸이
    되었다, Codex 2차 검토). 상자는 원래 칸에서 나온 조각에만 든다(새 격자 전체에서 다시 찾으면 칸 밖으로 옮겨 갈 수 있다).
    연락처 띠로 나눌 행의 한 행짜리 칸은 이름과 연락처가 한 상자로 읽힌 상자를 연락처 열의 왼쪽 경계에서 먼저 나눈다(_split_contacts). 연락처 상자만,
    그 상자 안을 지나는 경계가 그 하나일 때만 자르고 자리 조합은 찾지 않는다. 나눈 칸을 그 경계로 나눌 수 없으면 원래 상자 그대로 병합 칸이다. 나눠서
    느는 상자는 budget([남은 수], build_blocks가 묶인 숫자 나누기와 함께 BUNDLE_EXTRA를 나눠 준다)에서 뺀다.
    """
    lefts, rights = _column_edges(grid)
    tolerance = EDGE_TOLERANCE * height
    inner = [[] for _ in range(grid.columns)]   # 열 안에 새로 서는 경계 x
    marks = {}   # (열, 열 수) → [(열, 그 열 안의 새 경계 x, 열의 왼쪽 경계면 None)]
    for (first, span), (xs, *_) in cuts.items():
        columns = range(first, first + span)
        kept = []
        for x in xs:
            column = next((c for c in columns if lefts[c] - 1 <= x <= rights[c] + 1), None)
            if column is None:
                column = min(columns, key=lambda c: abs((lefts[c] + rights[c]) / 2 - x))
            if span > 1 and column > first and abs(lefts[column] - x) <= tolerance:
                kept.append((column, None))
            elif span > 1 and column + 1 < first + span and abs(rights[column] - x) <= tolerance:
                kept.append((column + 1, None))
            else:
                match = next((other for other in inner[column] if abs(x - other) <= tolerance), None)
                if match is None:
                    inner[column].append(x)
                    match = x
                kept.append((column, match))
        marks[first, span] = kept
    start = [0]   # 격자 열 → 새 격자의 첫 열 번호
    for column in range(grid.columns):
        inner[column].sort()
        start.append(start[-1] + 1 + len(inner[column]))

    def place(mark):
        """경계 표시 → (x, 그 경계에서 시작하는 새 열 번호)."""
        column, x = mark
        return (lefts[column], start[column]) if x is None else (x, start[column] + 1 + inner[column].index(x))

    placed_marks = {key: sorted({place(mark) for mark in kept}) for key, kept in marks.items()}   # 열 구간마다 한 번만 잰다
    contact_marks = {key: place(marks[key][cuts[key][3]])[0] for key in marks if cuts[key][3] is not None}   # 연락처 열의 왼쪽 경계 x
    cells, placed = [], {}
    for cell in grid.cells:
        first, end = start[cell.column], start[cell.column + cell.column_span]
        key = (cell.column, cell.column_span)
        boxes = slots[cell.row, cell.column]
        bounds = [(x, column) for x, column in placed_marks.get(key, ()) if cell.left < x < cell.right and first < column < end]
        if boxes and bounds and key in contact_marks and cell.row in cuts[key][2] and cell.row_span == 1:
            boxes = _split_contacts(boxes, contact_marks[key], [x for x, _ in bounds], cell.row < cuts[key][1], height, budget)
        if (not boxes or not bounds or (cuts[key][2] is not None and cell.row not in cuts[key][2])
                or not _cuttable(boxes, [x for x, _ in bounds], cell.row < cuts[key][1], height)):
            cells.append(replace(cell, column=first, column_span=end - first))
            placed[cell.row, first] = boxes
            continue
        cut = [x for x, _ in bounds]
        xs = [cell.left] + cut + [cell.right]
        firsts = [first] + [column for _, column in bounds] + [end]
        cells.extend(replace(cell, column=a, column_span=b - a, left=left, right=right)
                     for a, b, left, right in zip(firsts, firsts[1:], xs, xs[1:]))
        for a in firsts[:-1]:
            placed[cell.row, a] = []
        for item in boxes:   # 가운데가 경계 위면 왼쪽 조각이다(_slots가 앞 칸을 먼저 고르는 것과 같다)
            placed[cell.row, firsts[bisect_left(cut, item.x + item.w / 2)]].append(item)
    return replace(grid, columns=start[-1], cells=tuple(sorted(cells, key=lambda c: (c.row, c.column)))), placed


def _contact_head(item):
    """연락처 상자(_is_contact) 앞에 붙어 읽힌 (앞말, 연락처가 시작하는 위치). '안길주 (044-205-6170)'이면 ('안길주', 4)다. 여는 괄호가 전화번호·메일을
    바로 감싸면(사이에 공백뿐) 그 괄호부터 연락처다. 앞말이 한글 2~4자(_short_head)가 아니면 None이다: 긴 부서·기관 이름('예산총괄과',
    '기획재정부 민원실'), 괄호가 닫히지 않은 '박지훈 (직통 044-…)', 영문이 든 '홍길동 (Kim) 02-…'은 앞말과 연락처가 붙은 상자로 보지 않는다(2026-11-28
    검토). 사람 이름만 받는 것은 아니다('민원실'·'팩스'·'대표번호'도 받는다, 2차 검토): 증거 줄의 열 자리대로 놓이므로 받아들인다."""
    if not _is_contact(item):
        return None
    text = item.text
    start = min(found.start() for found in (_PHONE.search(text), _MAIL.search(text)) if found)
    paren = text.rfind("(", 0, start + 1)
    if paren >= 0 and not text[paren + 1:start].strip():
        start = paren
    head = text[:start].rstrip()
    return (head, start) if _short_head(head) else None


def _short_head(text):
    """한글 2~4자 앞말인가: 한글만 2~4자이고, 띄어 읽혔으면 두 자 넘는 낱말이 하나까지다('김태 연' '김 정 환'은 받고 '부서 메일' '공동 대표'는 받지
    않는다). 담당자 표의 이름 자리를 노린 꼴이지만 이름인지는 가리지 않는다('팩스' '대표번호'도 받는다)."""
    if _HANGUL_WORDS.fullmatch(text) is None:
        return False
    words = text.split()
    return 2 <= sum(map(len, words)) <= 4 and sum(len(word) >= 2 for word in words) <= 1


def _contact_split(item, x, xs, height):
    """이름과 연락처가 한 상자로 읽힌 상자('안길주 (044-205-6170)', _contact_head)를 연락처 열의 왼쪽 경계 x에서 둘로 나눈 목록. 못 나누면 [item].
    상자 안을 지나는 경계(xs 가운데 상자 폭의 CUT_CROSS나 글자 높이의 CUT_DEPTH보다 안쪽, _cuttable과 같다)가 x 하나뿐이어야 한다. 직위까지 한
    상자이거나 직위–이름 경계만 지나면 나누지 않는다(이름이 직위 칸으로, 전화가 이름 칸으로 갔다, 2026-11-28 검토). 앞글자 표시는 토막마다 자른다."""
    depth = min(CUT_CROSS * item.w, CUT_DEPTH * height)
    inside = [bound for bound in xs if min(bound - item.x, item.x + item.w - bound) > depth]
    found = _contact_head(item) if inside == [x] else None
    if found is None:
        return [item]
    head, start = found
    return [replace(item, w=x - item.x, text=head, unsure_prefix=min(item.unsure_prefix, len(head)),
                    unsure_chars=tuple(k for k in item.unsure_chars if k < len(head))),
            replace(item, x=x, w=item.x + item.w - x, text=item.text[start:], unsure_prefix=min(max(item.unsure_prefix - start, 0), len(item.text) - start),
                    unsure_chars=tuple(k - start for k in item.unsure_chars if k >= start))]


def _split_contacts(boxes, x, xs, above, height, budget=None):
    """연락처 띠로 나눌 칸의 상자 boxes에서 앞말과 연락처가 한 상자로 읽힌 상자를 연락처 열의 왼쪽 경계 x에서 나눈 목록(_contact_split). 나눈 칸을
    경계 xs로 나눌 수 없거나(_cuttable) 나눠서 느는 상자가 budget([남은 수])보다 많으면 boxes 그대로다. 앞말 토막이 들 하위 열에 같은 물리 줄의 다른
    상자가 있으면 그 상자는 자르지 않는다: '영업부 | 직통 02-…'를 자르면 '직통'이 옆 칸의 '영업부'에 붙어 '영업부 직통' 두 낱말이 되었다(main은 병합
    칸, 2026-11-28 2차 검토). 앞말은 그 하위 열에 홀로 드는 이름 자리일 때만 자른다."""
    line_of = {id(item): k for k, line in enumerate(_physical_lines(boxes)) for item in line}
    split = []
    for item in boxes:
        parts = _contact_split(item, x, xs, height)
        if len(parts) == 2:
            piece = bisect_left(xs, parts[0].x + parts[0].w / 2)
            if any(other is not item and line_of[id(other)] == line_of[id(item)] and bisect_left(xs, other.x + other.w / 2) == piece for other in boxes):
                parts = [item]
        split += parts
    grown = len(split) - len(boxes)
    if not grown or not _cuttable(split, xs, above, height) or (budget is not None and grown > budget[0]):
        return boxes
    if budget is not None:
        budget[0] -= grown
    return split


def _open_sub_columns(grid, items, budget=None):
    """칸 안에 세로선 없이 나란한 하위 열을 격자의 열로 더한 (격자, 그 칸 → 상자). 쌓이지 않은 행(칸마다 한 줄)에서 찾는다.

    행마다 가로선이 있는 표는 쌓인 행이 아니라 _sub_bands가 보지 않는다. 같은 열 구간(같은 열·같은 폭)의 한 줄짜리 칸을 모아,
    상자가 둘 이상인 줄이 OPEN_COLUMN_LINES 이상이면 머리글 있는 띠(_headed_cuts)로 선 없는 세로 경계를 찾는다. 머리글이 없으면 한 열이
    연락처인 정렬 띠(_contact_cuts, 보도자료 담당자 표의 '과 장 | 조현준 | (044-…)')만 찾는다. 머리글 없는 글자 열을 공백 자르기로 나누던 시안은
    이름·부서를 잘못 가르고, 감긴 끝말을 직위 칸에 붙이고, 문장을 열마다 흩고, 상자 32개에 5초가 걸려 뺐다(2026-11-27 2차 검토).
    다른 열 구간에 행 이름이 있는 행(이름 열에서 같은 열 구간의 위 행에 글자가 있다: '구분' 아래 '가')은 본문 행이라 머리글로 쓰지
    않는다. 이름 열은 글자 칸의 반 넘게 숫자 토막이 없는 열이다. 두 단 머리글의 아래 줄('구분 | 7월 8월 9월')은 위 행의 같은 칸이
    비었거나 병합 칸에 덮였고, 이웃 하위 열 묶음의 머리글('증감률' 아래 '전 체 | 남자 | 여자', 벤치 v2 tables 156728866_p046)은 숫자 열이라
    행 이름이 아니다.
    """
    slots = _slots(grid, items)
    if not items:
        return grid, slots
    height = median(item.h for item in items)
    groups = {}
    for cell in grid.cells:
        groups.setdefault((cell.column, cell.column_span), []).append(cell)
    named = {}   # 행 → 그 행에 행 이름이 든 열 구간(이름 열에서 같은 열 구간의 위 행에도 글자가 있는 칸)
    for key, cells in groups.items():
        texts = [cell for cell in cells if slots[cell.row, cell.column]]
        if 2 * sum(any(_number_piece_box(item) for item in slots[cell.row, cell.column]) for cell in texts) >= len(texts):
            continue   # 숫자 칸이 반 이상이면 이름 열이 아니다(이웃 하위 열 묶음의 머리글 '전 체 | 남자 | 여자'는 행 이름이 아니다)
        first = min((cell.row for cell in texts), default=grid.rows)
        for cell in texts:
            if first < cell.row:
                named.setdefault(cell.row, set()).add(key)
    cuts = {}
    for key, cells in groups.items():
        lines, others = [], []
        for cell in cells:
            physical = _physical_lines(slots[cell.row, cell.column])
            if cell.row_span == 1 and len(physical) == 1:
                lines.append((cell.row, physical[0]))
            elif physical:
                others.append((cell.row, physical))
        if sum(len(line) >= 2 for _, line in lines) < OPEN_COLUMN_LINES:
            continue
        headed = _headed_cuts(lines, others, {row for row, keys in named.items() if keys - {key}})
        found = (*headed, None, None) if headed else _contact_cuts(lines, height, others)
        if found:
            cuts[key] = found
    return _with_cuts(grid, slots, cuts, height, budget) if cuts else (grid, slots)


def _edge_column(item, columns, edges):
    """병합 칸이 걸친 열 columns 가운데 글자 가운데가 놓인 열. 열 구간 밖이면 가까운 끝 열이다."""
    center = item.x + item.w / 2
    inside = next((column for column in columns if edges[column][0] <= center < edges[column][1]), None)
    if inside is not None:
        return inside
    return columns[0] if center < edges[columns[0]][0] else columns[-1]


def _grid_table(grid, items, budget=None):
    """표 선으로 찾은 격자에 글자를 넣는다. 칸 안의 글자는 물리 줄 순서로 잇고, 칸에 쌓인 실제 행은 표의 행으로 나눈다.

    세로선이 머리글에만 있는 표는 본문이 여러 열에 걸친 병합 칸이 된다. 쌓인 행으로 나눈 병합 칸의 글자는 다른 행의 한 칸짜리
    칸이 정한 열 구간으로 보낸다(이웃 열과 맞닿게 경계를 가운데로 맞춘다). 두 열 이상에 글자가 놓인 줄이 둘 이상이고 글자 든
    줄의 절반 이상일 때만 보낸다. 줄마다 상자가 하나뿐인 병합 칸은 나눌 글자가 없는 진짜 병합 칸이고(공시 표의 두 열에 걸친
    금액), 첫 줄의 '1,234 (잠정)'만 열 경계에 걸친 '재원 미구분' 칸을 흩으면 다음 줄 금액까지 한 열로 옮겨 갔다(2026-11-26).
    칸 안의 하위 열(_sub_bands)은 표의 열로 늘린다. 그 열의 쌓이지 않은 칸이 띠마다 상자 하나씩 놓인 한 줄뿐이면(하위 열 머리글
    '7월 8월 9월', 한 줄짜리 합계) 그 칸도 띠대로 나눈다. 여러 줄 칸까지 나누면 행이 다른 값이 한 칸에 모였다.
    쌓이지 않은 행의 칸 안 하위 열(_open_sub_columns)은 그보다 먼저 격자의 열로 더한다.
    쌓이지 않은 행에서 값 줄 아래 괄호 수 줄이 놓인 칸(_paired_cells)은 줄마다 제 행의 칸이 되고, 그 행의 다른 칸은 줄 높이대로 윗행·아랫행에 놓거나
    (_by_level) 두 행에 걸친다. 하위 열이 있는 칸의 두 줄도 하위 열대로 나눈다(두 행 모두 하위 열 모두에 걸친 한 칸이 되어 2월이 비었다, Codex 검토).
    쌓인 행의 세 줄 묶음(_joined_pairs)·두 줄(_stacked_rows)에서 괄호 수 줄에 글자가 없는 한 칸짜리 칸도 윗 행 칸이 두 행에 걸친다.
    """
    grid = _without_split_bands(grid, items)
    grid, slots = _open_sub_columns(grid, items, budget)
    in_row = [[] for _ in range(grid.rows)]   # 행마다 한 행짜리 칸의 상자(행 수만큼 격자 칸 전체를 되풀이해 훑지 않는다)
    for cell in grid.cells:
        if cell.row_span == 1:
            in_row[cell.row].append(slots[cell.row, cell.column])
    stacked = [_stacked_rows(boxes) for boxes in in_row]
    height = median(item.h for item in items) if items else 0
    pairs = _paired_cells(grid, slots, stacked, height)
    paired_rows = _pair_levels(pairs)
    first = [0]
    for row, lines in enumerate(stacked):
        first.append(first[-1] + (len(lines) if lines else 2 if row in paired_rows else 1))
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

    finders = {column: _band_finder(bands) for column, bands in sub.items()}   # 상자마다 띠를 한 번만 찾는다(Codex 3차 검토 1)

    def grouped(column, part):
        """part를 하위 열 띠마다 나눈 목록."""
        groups = [[] for _ in sub[column]]
        for item in part:
            groups[finders[column](item)].append(item)
        return groups

    def place(target, column, part):
        if column not in sub:
            target[start[column]] = _cell(part)
            return
        for k, group in enumerate(grouped(column, part)):
            target[start[column] + k] = _cell(group)

    def put(row, cell, part, width):
        """한 줄(또는 그 일부) part를 표 행 row의 cell 자리에 놓는다. 하위 열이 있는 한 칸짜리 칸은 상자가 띠마다 하나씩이면 띠대로 나누고(하위 열 머리글
        줄과 같다), 아니면 하위 열 모두에 걸친 한 칸이다."""
        bands = sub.get(cell.column) if cell.column_span == 1 else None
        if bands is not None and len(part) == len(bands):
            groups = grouped(cell.column, part)
            if all(groups):
                for k, group in enumerate(groups):
                    rows[row][start[cell.column] + k] = _cell(group)
                return
        made = _cell(part)
        made.column_span = width
        rows[row][start[cell.column]] = made

    for cell in grid.cells:
        lines = stacked[cell.row] if cell.row_span == 1 else None
        width = start[cell.column + cell.column_span] - start[cell.column]
        if (cell.row, cell.column) in pairs:   # 값 줄 / 괄호 수 줄: 줄마다 제 행의 칸
            for offset, part in enumerate(pairs[cell.row, cell.column]):
                put(first[cell.row] + offset, cell, part, width)
            continue
        if lines is None:
            bands = sub.get(cell.column) if cell.column_span == 1 else None
            physical = _physical_lines(slots[cell.row, cell.column])
            levelled = _by_level(physical, paired_rows[cell.row], height) if cell.row in paired_rows and cell.row_span == 1 else None
            if levelled is not None:   # 두 행으로 나눈 행의 다른 칸: 줄 높이대로 윗행·아랫행
                for offset, part in enumerate(levelled):
                    put(first[cell.row] + offset, cell, part, width)
                continue
            if bands is not None and len(physical) == 1 and len(physical[0]) == len(bands):   # 하위 열 머리글 줄('7월 8월 9월')도 띠대로
                groups = grouped(cell.column, physical[0])
                if all(groups):
                    for k, group in enumerate(groups):
                        made = _cell(group)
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
            elif cell.column_span == 1 and not own and isinstance(lines[offset], _BracketLine) and cell.column not in sub and owns[offset - 1]:
                rows[first[cell.row] + offset - 1][start[cell.column]].row_span = 2   # 괄호 수 줄(합친 줄 바로 뒤)에 글자가 없으면 윗 행 칸이 두 행에 걸친다
            elif cell.column_span == 1:
                place(target, cell.column, own)
            else:
                made = _cell(own)
                made.column_span = width
                target[start[cell.column]] = made
    return Table(rows)


def _gutter(boxes):
    """2단 조판이면 두 단 사이 빈 띠의 가운데 x, 아니면 None.

    영역 가운데쯤에 상자가 거의 지나가지 않는 띠가 있고 양쪽 줄이 단을 채울 때만 2단으로 본다(상자 폭 중앙값이 단 폭의
    COLUMN_FILL 이상이거나 `_long_lines_fill`). 표처럼 칸이 짧으면 행을 유지해야 하므로 해당하지 않는다. 폭 중앙값이 단을
    채우지 못한 쪽에서 두 단이 같은 높이 구간에 함께 놓이지 않거나(`_level_sides`, 위에 보낸 말 아래에 받은 말) 두 단의 줄이
    서로 다른 높이에 번갈아 놓이면(`_alternating`, 말풍선 대화) 2단이 아니다. 폭 중앙값이 단을 채운 쪽은 줄 간격이 넓어 두 단의
    줄이 세로로 닿지 않아도(발표 자료의 두 글상자) 예전처럼 2단이다.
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
    rooms = (middle - left, right - middle)
    if min(len(side) for side in sides) < COLUMN_MIN_SIDE:
        return None
    if all(median(b.w for b in side) >= COLUMN_FILL * room for side, room in zip(sides, rooms)):
        return middle
    if not _level_sides(sides):
        return None
    lines = [_physical_lines(side) for side in sides]
    if _alternating(*lines) >= COLUMN_ALTERNATE:
        return None
    return middle if _long_lines_fill(sides, rooms, lines) else None


def _column_split(boxes, rules=()):
    """2단이면 (두 단을 가르는 x, 세로선으로 정했으면 그 선의 (위, 아래) 아니면 None), 2단이 아니면 None. 아래 끝은 반열림이다. 빈 띠(_gutter)로 2단이
    아니라고 본 뒤에만 단 사이 세로선(_rule_gutter)을 본다. 빈 띠로 이미 2단인 쪽은 세로선이 있어도 빈 띠대로 읽는다."""
    middle = _gutter(boxes)
    if middle is not None:
        return middle, None
    found = _rule_gutter(boxes, rules) if rules else None
    return None if found is None else (found[0], found[1:])


def _rule_gutter(boxes, rules):
    """격자 밖 긴 세로선 하나가 글을 두 단으로 가르면 그 선 (x, 위, 아래), 아니면 None. rules는 engine이 넘긴 (x, 위, 아래)다.

    시험지 수학 쪽은 상자가 수식·선지 조각뿐이라 폭 중앙값도 긴 줄 수도 단을 채우지 못해 _gutter가 2단으로 보지 않았고, 두 단의 줄이
    한 줄로 섞여 읽혔다(KoOCR-Bench v2 수능 수학 33쪽 중 26쪽, 2026-11-28). 그런 쪽은 두 단 사이에 세로선이 그려져 있다. 다음을 모두
    만족할 때만 그 선을 2단의 증거로 쓴다.
    - 글 세로 범위의 RULE_SHARE 이상을 달리고 양쪽에 글이 있는 세로선이 하나뿐이다(RULE_SAME 안의 이중선은 하나로 보고 겹치는 세로 범위를
      합친다: 짧은 왼쪽 선의 범위만 남아 그 아래 네 줄이 좌우로 섞였다, 2026-11-28 Codex 2차 검토). 여럿이면 표의 열 선이다.
    - 그 선이 영역 가운데쯤(COLUMN_MIDDLE)에 있고, 선의 세로 범위 안에 선을 가로지른 상자가 없으며, 양쪽에 상자가 COLUMN_MIN_SIDE 이상이고
      두 단이 같은 높이 구간에 놓인다(_level_sides).
    - 두 단의 글 폭(선 범위 안 상자의 왼쪽 끝~오른쪽 끝)이 비슷하다(좁은 쪽이 넓은 쪽의 RULE_BALANCE 이상). 2단 조판은 두 단 폭이 같다(받은
      시험지·관보 쪽 0.77 이상). 값이 여러 줄로 감긴 '항목 | 값' 목록과 서식은 짧은 라벨이 가운데 높이에 놓여 줄 짝이 0.2~0.6으로 낮지만 라벨
      열이 좁다(0.44 이하).
    - 두 단의 줄이 거의 모두(COLUMN_ROW_PAIRED) 같은 줄에 짝이 있지 않다. 가운데 세로선 하나만 있는 '항목 | 값' 목록과 세로선으로 나뉜 두 창의
      같은 높이 줄은 짝지어진 행이다. 짝은 _long_lines_fill처럼 LINE_OVERLAP으로 재고, 단마다 RULE_ROWS줄부터 잰다.
    - 두 단의 줄이 번갈아 놓이지 않는다(_alternating이 COLUMN_ALTERNATE 미만, _gutter와 같다). 가운데 세로선 양쪽에 항목이 번갈아 놓인 연표·
      말풍선 대화를 왼쪽 것 먼저·오른쪽 것 나중으로 읽었다(2026-11-28 검토, 받은 벤치 v2 29쪽은 0.71 이하).
    조건은 선 범위 안(위 <= 세로 가운데 < 아래) 상자로만 재므로 2단도 그 범위 안만이다(_text_blocks가 선 위·아래 구간을 따로 판정한다).
    선 아래 끝은 반열림(마지막 행 + 1, table_lines.free_rules)이다. 길이는 아래 − 위다(포함 좌표처럼 1을 더하면 120화소 선이 121화소로 세여 문턱을
    넘었다, 2026-11-28 Codex 2차 검토). 조건은 가운데가 [위, 아래)인 상자로 재고, 읽을 때는(_text_blocks) 선 범위와 겹치는 상자까지 2단에 넣는다.
    """
    if len(boxes) < COLUMN_MIN_BOXES:
        return None
    left, right = min(b.x for b in boxes), max(b.x + b.w for b in boxes)
    top, bottom = min(b.y for b in boxes), max(b.y + b.h for b in boxes)
    found = []
    for x, start, end in sorted(rules):
        if min(end, bottom) - max(start, top) < RULE_SHARE * (bottom - top):
            continue
        if not any(b.x + b.w <= x for b in boxes) or not any(b.x >= x for b in boxes):
            continue
        if not found or x - found[-1][0] > RULE_SAME:
            found.append([x, start, end])
        else:   # 같은 이중선의 다른 선: 세로 범위를 합친다(둘 다 글 범위의 RULE_SHARE 이상이라 늘 겹치거나 맞닿는다)
            found[-1][1:] = [min(found[-1][1], start), max(found[-1][2], end)]
    if len(found) != 1:
        return None
    x, start, end = found[0]
    if not left + COLUMN_MIDDLE[0] * (right - left) <= x <= left + COLUMN_MIDDLE[1] * (right - left):
        return None
    within = [b for b in boxes if start <= b.y + b.h / 2 < end]
    if any(b.x < x < b.x + b.w for b in within):
        return None
    sides = ([b for b in within if b.x + b.w <= x], [b for b in within if b.x >= x])
    if min(len(side) for side in sides) < COLUMN_MIN_SIDE or not _level_sides(sides):
        return None
    widths = [max(b.x + b.w for b in side) - min(b.x for b in side) for side in sides]
    if min(widths) < RULE_BALANCE * max(widths):
        return None
    lines = [_physical_lines(side) for side in sides]
    if _row_match(*lines, align=LINE_OVERLAP, least=RULE_ROWS) >= COLUMN_ROW_PAIRED or _alternating(*lines) >= COLUMN_ALTERNATE:
        return None
    return x, start, end


def _level_sides(sides):
    """두 단의 세로 범위가 짧은 쪽 범위의 LINE_OVERLAP 이상 겹치는가(group_lines가 두 상자를 한 줄로 보는 기준을 두 단에 쓴다).

    오른쪽에 보낸 말 8개, 그 아래 왼쪽에 받은 말 8개는 세로 범위가 겹치지 않아 번갈아 놓인 줄을 셀 높이가 없고, `_alternating`이 0을
    내 2단으로 읽혀 받은 말을 먼저 읽었다(Codex 3차 검토 4).
    """
    spans = [(min(b.y for b in side), max(b.y + b.h for b in side)) for side in sides]
    overlap = min(bottom for _, bottom in spans) - max(top for top, _ in spans)
    return overlap > 0 and overlap >= LINE_OVERLAP * min(bottom - top for top, bottom in spans)


def _alternating(left, right):
    """두 단의 세로 범위가 겹치는 높이 안의 줄 가운데 다른 단의 어느 줄과도 세로로 겹치지 않는 줄의 비율.

    말풍선 대화는 상대의 말과 내 말이 서로 다른 높이에 번갈아 놓여 1에 가깝다. 두 단 줄의 높이가 거의 안 맞아(_row_match ≈ 0)
    2단이 되면 상대의 말을 다 읽은 뒤 내 말을 읽었다. 2단 조판은 두 단이 줄로 차 있어 반 줄 어긋나도 겹친다(벤치·29종의 2단
    쪽은 0.52 이하). 내 말은 오른쪽 끝을 맞추지만 맞춤으로는 가르지 않는다: 들여 쓴 줄이 많은 2단 쪽(29종 kei-p010)의 오른쪽
    단도 왼끝은 흩어지고 오른끝은 모였다. 다른 단의 줄은 윗변 차례로 놓고 아랫변의 앞쪽 최댓값을 두어 이분 탐색으로 찾는다
    (줄마다 다른 단의 모든 줄과 견주면 2단 쪽 상자 1,024개에 줄 수의 제곱이 들었다).
    """
    spans = [[(min(b.y for b in line), max(b.y + b.h for b in line)) for line in lines] for lines in (left, right)]
    low = max(min(top for top, _ in side) for side in spans)
    high = min(max(bottom for _, bottom in side) for side in spans)
    alone = [not _touches(top, bottom, index) for mine, index in ((spans[0], _span_index(spans[1])), (spans[1], _span_index(spans[0])))
             for top, bottom in mine if top < high and bottom > low]
    return sum(alone) / len(alone) if alone else 0.0


def _span_index(spans):
    """세로 구간 목록을 (윗변 오름차순, 그 차례까지의 아랫변 최댓값)으로. 높이 없는 구간은 어느 구간과도 겹치지 않아 뺀다."""
    ordered = sorted((top, bottom) for top, bottom in spans if bottom > top)
    reach, most = [], float("-inf")
    for _, bottom in ordered:
        most = max(most, bottom)
        reach.append(most)
    return [top for top, _ in ordered], reach


def _touches(top, bottom, index):
    """구간 (top, bottom)이 index(_span_index)의 어느 구간과 세로로 겹치는가(겹친 높이가 0보다 크다)."""
    tops, reach = index
    count = bisect_left(tops, bottom)   # 윗변이 bottom보다 위인 구간들
    return bottom > top and count > 0 and reach[count - 1] > top


def _long_lines_fill(sides, rooms, lines):
    """선지·짧은 줄이 많아 폭 중앙값이 낮은 2단인가.

    단을 채운 긴 줄이 단마다 COLUMN_WIDE개 이상이고, 그 줄이 단의 줄 수의 COLUMN_WIDE_SHARE 이상이거나 두 단의 줄 높이가
    서로 맞지 않아야 한다. 손글씨의 조각난 줄과 선 없는 2열 표는 긴 상자가 드물고 두 단의 줄이 같은 높이에 있다. 긴 줄이
    많아도 두 단의 줄이 거의 모두(COLUMN_ROW_PAIRED) 같은 줄에 짝이 있으면 행이 짝지어진 목록이라 2단이 아니다
    (시험지는 선지·수식 때문에 두 단의 줄 높이가 어긋나 벤치 수능 쪽의 줄 대응이 0.56 이하였다). 짝은 group_lines가 한 줄로
    묶는 기준(가운데 차이가 LINE_OVERLAP 안)으로 잰다. 쌓인 행의 허용 폭(ROW_ALIGN)으로 재면 오른쪽 조각이 줄마다 ±5화소
    흔들린 16화소 글자의 짝지어진 줄(group_lines는 한 줄로 묶는다)을 2단으로 갈랐다(Claude 3차 검토). 줄 높이가 서로 맞지 않는지
    (COLUMN_ROW_MATCH)는 예전처럼 ROW_ALIGN으로 잰다.
    """
    wide = [sum(b.w >= COLUMN_FILL * room for b in side) for side, room in zip(sides, rooms)]
    if min(wide) < COLUMN_WIDE:
        return False
    if _row_match(*lines, align=LINE_OVERLAP) >= COLUMN_ROW_PAIRED:
        return False
    match = _row_match(*lines)
    return (match <= COLUMN_ROW_MATCH
            or all(count >= COLUMN_WIDE_SHARE * len(rows) for count, rows in zip(wide, lines)))


def _row_match(left, right, align=ROW_ALIGN, least=COLUMN_ROWS):
    """왼쪽 단의 줄 가운데 오른쪽 단에 세로 가운데가 맞는 줄이 있는 비율(표의 행·한 줄의 조각이면 1에 가깝다).

    같은 높이로 보는 차이는 두 줄 높이 중 작은 쪽의 align배(기본은 쌓인 행과 같은 ROW_ALIGN)다. 오른쪽 단이 고르게 조금
    어긋나 있으면(기운 손글씨의 조각, 오른쪽만 5화소 내려간 '항목 | 값') 그 어긋남(가장 가까운 줄과의 차이의 중앙값)을 빼고도
    재 큰 쪽을 쓴다. 허용 폭만 보면 모든 줄이
    짝 없는 줄이 되어 2단으로 갈렸다. 어긋남이 한 줄로 묶일 만큼(LINE_OVERLAP) 작을 때만 뺀다(반 줄 어긋난 2단은 빼지 않는다).
    시험지 2단은 어긋남이 들쭉날쭉해 빼도 맞는 줄이 거의 늘지 않는다(벤치 2단 쪽의 판정은 그대로였다). 줄이 least(기본 COLUMN_ROWS)보다
    적으면 잴 수 없어 1로 본다. 오른쪽 단의 줄은 가운데 차례로 놓고 이분 탐색으로 찾는다(왼쪽 줄마다 오른쪽 모든 줄과 견주면 2단 쪽 상자 1,024개에
    50만 번을 견줬다).
    """
    if min(len(left), len(right)) < least:
        return 1.0
    spans = [[((min(b.y for b in line) + max(b.y + b.h for b in line)) / 2, max(b.y + b.h for b in line) - min(b.y for b in line))
              for line in lines] for lines in (left, right)]   # (세로 가운데, 높이)
    others = sorted(spans[1])
    centers = [other for other, _ in others]

    def nearest(center):
        """가장 가까운 오른쪽 줄 가운데까지의 차이(같으면 위쪽 줄)."""
        k = bisect_left(centers, center)
        return min((centers[i] - center for i in (k - 1, k) if 0 <= i < len(centers)), key=abs)

    shift = median(nearest(center) for center, _ in spans[0])
    if abs(shift) > LINE_OVERLAP * median(height for _, height in spans[0] + spans[1]):
        shift = 0

    def hits(offset):
        count = 0
        for center, height in spans[0]:
            reach = align * height + 1   # 허용 폭은 두 줄 높이 중 작은 쪽이라 이 창 밖의 줄은 맞을 수 없다(1은 반올림 여유)
            low, high = bisect_left(centers, center + offset - reach), bisect_right(centers, center + offset + reach)
            count += any(abs(other - center - offset) <= align * min(height, other_height) for other, other_height in others[low:high])
        return count

    return max(hits(0), hits(shift)) / min(len(left), len(right))


def _text_blocks(boxes, tables=(), rules=()):
    """2단 조판은 왼쪽 단을 끝까지 읽고 오른쪽 단으로 넘어간다. 두 단을 가로지른 상자는 그 자리에서 읽는다.

    tables는 표 선으로 만든 (격자, 표) 목록이다. 두 단을 가로지른 표(_across)만 쪽을 가로로 나눠 표 위의 글, 표, 그 아래 글
    순서로 읽고, 나뉜 구간은 그 구간의 글과 표로 2단인지 다시 본다. 한쪽 단 안에 든 표는 그 단의 흐름에서 읽는다(표 위 끝에서
    쪽을 자르면 왼쪽 단이 표 앞뒤로 끊긴다). 쪽 전체가 2단이 아니면 빈 띠가 놓일 자리를 다 덮는 표(_full_width)로 먼저 쪽을 나눠
    구간마다 다시 보고(전폭 표 아래의 전폭 설명 네 줄이 위 구간의 2단까지 지웠다, Codex 2차 검토 5), 그런 표가 없으면 모든 표가
    쪽을 나눈다. 두 단을 가로지른 상자는 세로 가운데로 정렬해 그 가운데 사이를 구간으로 나눈다(윗변으로 정렬하면 키가 다른 두
    상자가 겹칠 때 구간이 겹쳐 그 사이의 표가 두 번 나왔다). 상자와 표는 가운데 높이로 정확히 한 구간에 든다. rules는 격자 밖 긴
    세로선이다(빈 띠로 2단이 아닌 쪽·구간에서만 본다, _column_split).
    세로선으로 정한 2단(_rule_gutter)은 그 선의 세로 범위 [위, 아래) 안만 2단이다. 범위와 겹치지 않는 상자(아랫변 <= 위, 윗변 >= 아래)나 가운데가
    범위 밖인 표가 있으면 선 위 구간, 2단, 선 아래 구간 차례로 읽고 위·아래 구간은 따로 판정한다. 상자는 가운데가 범위 밖이어도 범위와 겹치면 2단에
    든다(가운데에 반 줄 여유): 선이 단의 글보다 몇 화소 짧으면 끝 줄이 단에서 빠져 '왼0~6, 오0~6, 왼7, 오7'로 읽었다(2026-11-28 2차 검토). 선 범위로 조건을 재고 모든 상자를 단으로 나누면 선 아래 왼쪽에 붙은 한 단이 오른쪽
    단 앞에 끼어들고 짝지어진 두 열이 떨어졌다(2026-11-28 검토). 표만 범위 밖에 있어도 나눈다: 글은 모두 선 범위 안이고 선 아래 왼쪽에 놓인 표가 두
    단 사이에, 선 위 오른쪽 표가 두 단 사이에 나왔다(2026-11-28 Codex 2차 검토). 빈 띠로 정한 2단은 예전 그대로 쪽 전체다.
    """
    split = _column_split(boxes, rules)
    middle, span = split if split else (None, None)
    if middle is None:
        cuts = _full_width(boxes, tables) or list(tables)
        if cuts:
            return _around_tables(boxes, tables, cuts, lambda items, placed: _text_blocks(items, placed, rules))
        return _blocks_of_lines(boxes)
    if span is not None:
        start, end = span

        def part(level):   # 0 선 위, 1 선 범위 안, 2 선 아래
            return 0 if level < start else 1 if level < end else 2
        box_parts = [0 if b.y + b.h <= start else 2 if b.y >= end else 1 for b in boxes]   # 선 범위와 겹치면 선 구간
        table_parts = [part((grid.top + grid.bottom) / 2) for grid, _ in tables]
        if any(k != 1 for k in box_parts + table_parts):
            above, inside, below = (([b for b, k in zip(boxes, box_parts) if k == n], [pair for pair, k in zip(tables, table_parts) if k == n])
                                    for n in range(3))
            return _text_blocks(*above, rules) + _columns(*inside, middle, rules) + _text_blocks(*below, rules)
    return _columns(boxes, tables, middle, rules)


def _columns(boxes, tables, middle, rules=()):
    """두 단을 가르는 x middle로 읽은 블록. 두 단을 가로질러 놓인 표(_across)는 그 위 끝에서 쪽을 나눠 구간마다 다시 판정하고(_text_blocks), 두 단을
    가로지른 상자는 그 자리에서 읽는다."""
    cuts = [pair for pair in tables if _across(pair[0], middle, boxes)]
    if cuts:
        return _around_tables(boxes, tables, cuts, lambda items, placed: _text_blocks(items, placed, rules))
    wide = sorted((b for b in boxes if b.x < middle < b.x + b.w), key=lambda b: b.y + b.h / 2)
    rest = [b for b in boxes if not b.x < middle < b.x + b.w]
    blocks = []
    for top, bottom in zip([None] + wide, wide + [None]):
        low = top.y + top.h / 2 if top else float("-inf")
        high = bottom.y + bottom.h / 2 if bottom else float("inf")
        part = [b for b in rest if low <= b.y + b.h / 2 < high]
        inside = [pair for pair in tables if low <= (pair[0].top + pair[0].bottom) / 2 < high]
        for on_left in (True, False):
            placed = [pair for pair in inside if ((pair[0].left + pair[0].right) / 2 < middle) == on_left]
            blocks.extend(_around_tables([b for b in part if (b.x + b.w / 2 < middle) == on_left], placed, placed,
                                         lambda items, _: _blocks_of_lines(items)))
        if bottom:
            blocks.extend(_blocks_of_lines([bottom]))
    return blocks


def _full_width(boxes, tables):
    """두 단 사이 빈 띠가 놓일 수 있는 자리(글과 표를 합친 폭의 COLUMN_MIDDLE)를 다 덮는 표. 어느 자리에서 2단이 되든 두 단을 가로지른다."""
    if not tables:
        return []
    left = min([b.x for b in boxes] + [grid.left for grid, _ in tables])
    width = max([b.x + b.w for b in boxes] + [grid.right for grid, _ in tables]) - left
    return [pair for pair in tables
            if pair[0].left <= left + COLUMN_MIDDLE[0] * width and pair[0].right >= left + COLUMN_MIDDLE[1] * width]


def _across(grid, middle, boxes):
    """표가 두 단을 가로지르는가. 빈 띠 가운데 한 점이 아니라 반대쪽 단의 글자 자리를 실제로 차지하는지 본다.

    왼쪽에 놓인 표(가운데가 빈 띠 가운데보다 왼쪽)는 오른쪽 단 글자의 왼쪽 끝을, 오른쪽에 놓인 표는 왼쪽 단 글자의 오른쪽
    끝을 글자 높이의 TABLE_REACH배보다 더 넘어야 가로지른다. 단보다 몇 화소 넓은 표가 빈 띠 가운데를 넘었다고 쪽을 자르면 그 단이
    표 앞뒤로 끊겼다. 여유가 없으면 표 끝(300)보다 1화소 왼쪽(299)에서 시작한 오른쪽 단 줄 하나로 표가 쪽을 가로질렀다(Codex 3차 검토
    5). 반대쪽 단의 글자 자리는 단 전체에서 잰다. 표 높이 근처의 상자로만 재면 왼쪽 단 글 오른쪽에 놓여 빈 띠 가운데를 넘은 시험지의
    표준정규분포표(그 높이의 글은 표 왼쪽에서 끝난다)를 오른쪽 단의 표로 보아 문항 순서가 바뀌었다(벤치 v2 suneung2026/math_p32).
    """
    height = median(b.h for b in boxes) if boxes else 0
    if (grid.left + grid.right) / 2 < middle:
        return grid.right > min((b.x for b in boxes if b.x >= middle), default=middle) + TABLE_REACH * height
    return grid.left < max((b.x + b.w for b in boxes if b.x + b.w <= middle), default=middle) - TABLE_REACH * height


def _around_tables(boxes, tables, cuts, read):
    """cuts 표의 위 끝마다 쪽을 가로로 나눠 위의 글, 표, 그 아래 글 순서로 읽는다.

    나뉜 구간마다 그 구간의 글과 cuts가 아닌 표(세로 가운데로 구간을 정한다)를 read(글, 표)로 읽는다.
    """
    blocks, free = [], list(boxes)
    rest = [pair for pair in tables if not any(pair is cut for cut in cuts)]
    for grid, table in sorted(cuts, key=lambda pair: pair[0].top):
        blocks.extend(read([item for item in free if item.y + item.h / 2 < grid.top],
                           [pair for pair in rest if (pair[0].top + pair[0].bottom) / 2 < grid.top]))
        free = [item for item in free if item.y + item.h / 2 >= grid.top]
        rest = [pair for pair in rest if (pair[0].top + pair[0].bottom) / 2 >= grid.top]
        blocks.append(table)
    blocks.extend(read(free, rest))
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


def _glued(text):
    """공백 없이 두 수가 붙어 읽힌 글자인가('180.1161.2', '234,051215,413', '(100.0)305.5'). 어디서 갈라야 할지 모르므로 나누지 않는다."""
    return text.count(".") >= 2 or _GLUED.search(text) is not None


def _single_number(item):
    """수 하나만 든 상자인가: 공백 없는 수 토막 하나('1,234' '(5.6%)' '-' '10:30')나 단위 붙은 수 하나('795건' '23,943,000,000 원')이고 붙어 읽힌
    두 수(_glued)가 아니다. 묶인 숫자 상자를 나눌 증거(_unbundle_numbers)와 쌓인 줄의 하위 열 띠(_sub_bands)는 이런 상자로만 만든다."""
    text = item.text.strip()
    return (_NUMBER_TOKEN.fullmatch(text) is not None or _COUNT.fullmatch(text) is not None) and not _glued(text)


def _bundle_pieces(item):
    """이웃 칸의 수 여럿이 공백을 두고 한 상자로 읽혔으면 토막 [(글자, text 안의 시작 위치)], 아니면 None.

    토막이 모두 수 토막(_NUMBER_TOKEN)이고 숫자가 든 토막이 둘 이상, BUNDLE_PIECES 이하여야 한다. 날짜('2026. 11. 24.', "'25. 2.", 마지막이 아닌
    토막이 '11.' 꼴)는 한 필드라 뺀다. 연도를 줄인 "'25."를 날짜로 보지 않으면 아래 줄에서 따로 읽힌 "'25."와 '2.'를 증거로 추진 일정의 날짜가 두
    열로 갈렸다(29종 web plan-p015, 2026-11-27). 공백 없는 날짜 토막('2026-11-24')이 든 상자도 뺀다. 네 줄 중 한 줄만 날짜와 시각이 두 상자로
    읽히자 '2026-11-24 09:30' 세 줄이 갈렸다(Codex 검토). 띄어 쓴 전화·계좌번호(_id_number)도 한 필드다. 글 속의 수('3 대 1' '총 12 34')와 단위
    붙은 수('1,234 원')는 글자 토막이 있어 들지 않는다.
    """
    pieces = [(found.group(), found.start()) for found in _WORD.finditer(item.text)]
    if not 2 <= len(pieces) <= BUNDLE_PIECES or not all(_NUMBER_TOKEN.fullmatch(token) for token, _ in pieces):
        return None
    tokens = [token for token, _ in pieces]
    if sum(any(char.isdigit() for char in token) for token in tokens) < 2 or any(_DATE_PIECE.fullmatch(token) for token in tokens[:-1]):
        return None
    if any(_DATE_TOKEN.fullmatch(token) for token in tokens) or _id_number(tokens):
        return None
    return pieces


def _id_number(tokens):
    """띄어 쓴 전화·계좌번호 꼴인가: 맨 숫자(_PLAIN_DIGITS) 2~3토막이고 모두 연도는 아니며, 첫 토막이 0으로 시작하는 두 자리 이상이거나 세 토막의 끝
    토막이 4자리 이상이다('044 200 1215', '02 2100', '110 123 456789'). 다른 줄에 따로 읽힌 '044 | 200 | 1781'을 증거로 '044 200 1215'를 세 칸으로
    갈랐다(staff hold-spaced-21, 2026-11-27 검토). 한 자리 '0'(값 0)과 두 토막의 끝 4자리('362 8271', stat edge-dev-dot-041의 진짜 묶인 수)와 연도
    머리글('2016 2017 2018', 벤치 v2 통계표)은 번호가 아니다."""
    if not 2 <= len(tokens) <= 3 or not all(_PLAIN_DIGITS.fullmatch(token) for token in tokens) or all(_YEAR.fullmatch(token) for token in tokens):
        return False
    return (len(tokens[0]) >= 2 and tokens[0][0] == "0") or (len(tokens) == 3 and len(tokens[-1]) >= 4)


def _split_bundle(item, pieces, bands):
    """묶인 상자를 띠(토막 수만큼, 왼쪽부터) 자리의 토막 상자로 나눈다. 토막은 원래 상자 밖으로 나가지 않는다.

    점수는 그대로 물려준다(낮으면 토막마다 확인 필요다). 확신도가 낮은 글자(unsure_chars)와 앞글자 표시(unsure_prefix)는 그 글자가 든 토막의
    위치로 옮긴다.
    """
    right = item.x + item.w
    parts = []
    for (token, start), (left_edge, right_edge) in zip(pieces, bands):
        x = max(item.x, left_edge)
        marks = tuple(position - start for position in item.unsure_chars if start <= position < start + len(token))
        prefix = min(max(item.unsure_prefix - start, 0), len(token))
        parts.append(replace(item, x=x, w=min(right, right_edge) - x, text=token, unsure_prefix=prefix, unsure_chars=marks))
    return parts


def _evidence_index(boxes):
    """수 하나짜리 상자들을 x 구간마다 묶어 x 가운데 차례로 둔 (가운데 목록, 구간 목록, 구간마다 세로 가운데 오름차순 목록). 같은 열에 놓여 x 구간이 같은
    상자는 한 구간으로 본다(띠를 합치는 _merge_bands에는 같은 구간이 몇 번 들어도 같다)."""
    levels = {}
    for box in boxes:
        levels.setdefault((box.x, box.x + box.w), []).append(box.y + box.h / 2)
    spans = sorted(levels, key=lambda span: span[0] + span[1])
    return [(start + end) / 2 for start, end in spans], spans, [sorted(levels[span]) for span in spans]


def _has_level(levels, middle, near, far):
    """세로 가운데 오름차순 목록 levels에 middle과의 차이가 near보다 크고 far 이하인 값이 있는가."""
    return (bisect_left(levels, middle - near) > bisect_left(levels, middle - far)
            or bisect_right(levels, middle + far) > bisect_right(levels, middle + near))


def _over_line(item, pieces, made, cell_of):
    """나눈 토막 made가 원래 상자 item의 칸(cell_of)을 벗어나 표 선 너머로 가는데, 글자 차례로 어림한 그 토막 자리(상자 폭을 글자 수로 나눈 가운데)는
    너머가 아닌가. pieces는 (글자, 시작 위치) 토막이다.

    위치 찾기가 표 선을 가로질러 이웃 칸의 수를 한 상자로 묶은 통계표('2,233 106.8'이 두 칸에 걸침, ㄱ자 머리글 격자는 상자를 칸에 맞춰 자르지 않는다)는
    토막이 제 칸으로 가야 한다(벤치 v2 통계표 5쪽). 한 칸의 상자가 세로선을 조금 넘은 것('계' 칸의 '1,234 (5.6%)'가 7px 넘음)은 너머 칸의 수를
    증거로 나누면 '(5.6%)'가 옆 칸으로 가 '(5.6%) 77'이 되었다(Codex 검토, 2026-11-27). 토막의 자리는 증거 띠로 정하고 글자 폭은 이 확인에만 쓴다.
    """
    home = cell_of(item)
    for (token, start), part in zip(pieces, made):
        cell = cell_of(part)
        if cell is not home and cell_of(replace(item, x=item.x + item.w * (start + len(token) / 2) / len(item.text), w=0)) is not cell:
            return True
    return False


def _unbundle_numbers(items, reach=None, grid=None, spare=BUNDLE_EXTRA):
    """이웃 칸의 수가 공백을 두고 한 상자로 읽힌 상자('9,494 1,390')를 토막마다 상자로 나눈 목록. 나눈 상자가 없으면 items 그대로다.

    위치 찾기가 통계표의 이웃 칸 수를 한 상자로 묶으면 그 상자가 칸 안 하위 열의 띠를 하나로 합치거나(_sub_bands·_headed_cuts) 표 선 없는
    표의 열 대응을 깨(_table_runs) 열을 잃었다(벤치 v2 통계표 33쪽에 420개, 일반 표는 7쪽 33개, 2026-11-27). 다른 줄(세로 가운데 차이가 상자
    높이의 절반을 넘는다)의 수 하나짜리 상자(_single_number) 중 x 가운데가 이 상자 폭 안에 드는 것들이 만든 띠(_merge_bands)의 수가 토막
    수와 같을 때만 그 띠 자리로 나눈다. 글자 폭으로 자리를 어림하지 않는다. reach가 있으면(표 선 밖) 세로 가운데 차이가 상자 높이의
    reach배 안인 상자만 본다. 앞에서 나눈 토막이 다음 묶인 상자의 증거가 되도록 BUNDLE_PASSES번까지 본다. 나눈 토막은 같은 칸에서 공백으로 다시
    이어지므로, 하위 열이나 표의 열로 갈리지 않으면 판독이 그대로다.
    grid(격자 안)가 있으면 원래 상자의 칸을 벗어나 표 선 너머로 가는 토막은 글자 차례로 어림한 자리도 너머일 때만 나눈다(_over_line).
    계산량: 수 하나짜리 상자는 x 구간마다 묶어 가운데 x 차례로 놓고(_evidence_index) 폭 안의 구간만 이분 탐색으로 본다. 나눠서 늘어나는 상자가
    spare(build_blocks가 한 조립 전체에 BUNDLE_EXTRA를 나눠 준다)를 넘으면 하나도 나누지 않는다. 격자의 상자 1,024개를 8,704개로 나누자 조립이
    1.9초, 선 없는 쪽을 24,832개로 나누자 4초였다(2026-11-27 검토, 조립은 UI 스레드에서 돈다). 실제 쪽에서 가장 많이 는 것은 143개였다.
    """
    pending = {}   # 원래 번호 → 토막
    for index, item in enumerate(items):
        pieces = _bundle_pieces(item)
        if pieces is not None:
            pending[index] = pieces
    if not pending:
        return items
    cell_of = _cell_finder(grid) if grid is not None else None
    parts, grown = {}, 0   # 원래 번호 → 나눈 토막 상자, 나눠서 늘어난 상자 수
    for _ in range(BUNDLE_PASSES):
        centers, spans, levels = _evidence_index([box for index, item in enumerate(items) for box in parts.get(index, (item,)) if _single_number(box)])
        split = []
        for index, pieces in pending.items():
            item = items[index]
            low, high = bisect_right(centers, item.x), bisect_left(centers, item.x + item.w)
            if high - low < len(pieces):
                continue
            middle, near = item.y + item.h / 2, 0.5 * item.h
            far = float("inf") if reach is None else reach * item.h
            bands = _merge_bands([spans[k] for k in range(low, high) if _has_level(levels[k], middle, near, far)])
            if len(bands) != len(pieces):
                continue
            made = _split_bundle(item, pieces, bands)
            if cell_of is not None and _over_line(item, pieces, made, cell_of):
                continue
            grown += len(made) - 1
            if grown > spare:
                return items
            parts[index] = made
            split.append(index)
        if not split:
            break
        for index in split:
            del pending[index]
    return [box for index, item in enumerate(items) for box in parts.get(index, (item,))] if parts else items


def build_blocks(boxes, grids=None, rules=None):
    """글자 상자를 위에서 아래로 TextLine·Table 블록 목록으로 만든다. 표 선을 찾은 곳은 그 격자가 표를 정한다.

    먼저 격자 밖에서, 그리고 격자마다 따로 묶인 숫자 상자를 나눈다(_unbundle_numbers, 격자 밖은 BUNDLE_REACH 안의 증거만, 격자 안은 표 선 너머로 가는
    토막을 _over_line으로 확인). 나눠서 늘어나는 상자는 한 조립 전체에서 BUNDLE_EXTRA까지다(담당자 칸의 이름·연락처 자르기도 같은 몫에서 쓴다,
    _with_cuts). 격자 밖에서 나눈 토막이 쪽 전체의 2단 판정(_column_split)을 바꾸면 나누지 않는다. 네 줄 중 한 줄만 두 상자로 읽힌 날짜·시각을 줄마다
    나누자 두 단 사이 빈 띠가 생겨 날짜 넷을 먼저, 시각 넷을 나중에 읽었다(Codex 검토, 2026-11-27). 보호는 쪽 단위다: 표·세로선으로 나눈 구간마다 나누기
    전 상자로 다시 재던 시안은 세로선 없는 입력에서 격자에 홀로 든 상자를 본문으로 돌려놓기 전의 판정을 다시 써 2단을 4행 표로 읽었고, 되돌린 토막의
    몫을 이미 쓴 채여서 뒤 격자의 담당자 행이 병합 칸이 되었다(2026-11-28 Codex 2차 검토).
    rules(없으면 boxes.rules, 그것도 없으면 없음)는 격자 밖 긴 세로선 (x, 위, 아래)이다(아래 끝은 반열림, table_lines.free_rules). 빈 띠로 2단이 아닌
    쪽에서 단 사이 세로선이면 2단으로 읽는다(_rule_gutter).
    """
    grids = getattr(boxes, "grids", ()) if grids is None else grids
    rules = tuple(tuple(rule) for rule in (getattr(boxes, "rules", ()) if rules is None else rules))   # numpy 2행 배열도 (x, 위, 아래) 튜플로
    members = [[] for _ in grids]
    free = []
    for item in boxes:
        index = next((i for i, grid in enumerate(grids) if _inside(item, grid)), None)
        (free if index is None else members[index]).append(item)
    spare = BUNDLE_EXTRA
    split = _unbundle_numbers(free, BUNDLE_REACH, spare=spare)
    if split is not free and _column_split(split, rules) == _column_split(free, rules):
        spare -= len(split) - len(free)
        free = split
    tables = []
    for grid, items in zip(grids, members):
        split = _unbundle_numbers(items, grid=grid, spare=spare)
        spare -= len(split) - len(items)
        items = split
        if len(items) >= 2:
            budget = [spare]
            table = _grid_table(grid, items, budget)
            spare = budget[0]
            _mark_lookalikes(table)
            tables.append((grid, table))
        else:
            free.extend(items)
    return _text_blocks(free, tables, rules)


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
