"""글자 따기 결과를 글 하나로 잇고, 글자 구간을 쪽 그림 위의 네모로 바꾼다. Qt·numpy를 쓰지 않는다.

엔진은 글자 상자(줄 토막)만 준다. 글자마다의 자리는 상자 폭을 글자 폭 가중치로 나눠 어림한다(한두 글자 폭만큼 어긋날 수
있어 사용자가 손잡이로 고친다). 기운 스캔본은 엔진이 바로 세운 좌표로 상자를 주므로, 상자의 네 귀를 넣은 그림의 좌표로
되돌려 들고 있다가 그 기운 네모를 감싸는 바른 네모를 낸다.
"""
import math
from dataclasses import dataclass

LINE_OVERLAP = 0.5      # 두 상자의 세로 가운데 차이가 낮은 쪽 높이의 이 비율 안이면 같은 줄
BOX_GAP = "  "          # 같은 줄의 상자 사이(표 칸 사이). detect의 표 머리글 규칙이 이 두 칸을 칸 경계로 본다
PAD = 0.10              # 네모를 위아래로 상자 높이의 이만큼 넓힌다(획이 삐져나오지 않게)
SIDE = 0.5              # 좌우로는 상자 높이의 이만큼(숫자 한 글자 폭쯤). 글자 자리 어림이 어긋나도 끝 글자가 남지 않게


def _weight(ch):
    """상자 안에서 글자가 차지하는 폭의 어림. 맑은 고딕·바탕 기준으로 한글 1, 영숫자 0.55."""
    if ch.isspace():
        return 0.3
    if "가" <= ch <= "힣" or ord(ch) > 0x2E80:
        return 1.0
    if ch.isalnum():
        return 0.55
    return 0.35


@dataclass(frozen=True)
class PageText:
    """한 쪽의 읽은 글과 글자 자리.

    where[i]는 글자 i가 든 (상자 번호, 상자 안 왼쪽 비율, 오른쪽 비율)이고 상자 사이 공백·줄바꿈은 None이다.
    quads[k]는 상자 k의 네 귀(왼쪽 위, 오른쪽 위, 오른쪽 아래, 왼쪽 아래)를 넣은 그림의 화소 좌표로 든 것이다."""
    text: str
    where: tuple
    quads: tuple
    size: tuple          # (폭, 높이) 화소

    def to_dict(self) -> dict:
        return {"text": self.text, "where": [None if w is None else list(w) for w in self.where],
                "quads": [[list(point) for point in quad] for quad in self.quads], "size": list(self.size)}

    @classmethod
    def from_dict(cls, data: dict) -> "PageText":
        return cls(data["text"], tuple(None if w is None else (int(w[0]), float(w[1]), float(w[2])) for w in data["where"]),
                   tuple(tuple((float(x), float(y)) for x, y in quad) for quad in data["quads"]),
                   (int(data["size"][0]), int(data["size"][1])))


def assemble(recognized, size: tuple) -> PageText:
    """상자를 줄로 묶어 글 하나로 만든다. 같은 줄의 상자는 왼쪽부터 공백 두 칸으로, 줄은 줄바꿈으로 잇는다."""
    to_source = getattr(recognized, "to_source", lambda x, y: (float(x), float(y)))
    lines = []
    for item in sorted(recognized, key=lambda b: (b.y + b.h / 2, b.x)):
        center = item.y + item.h / 2
        if lines and abs(center - lines[-1][0]) < LINE_OVERLAP * min(item.h, lines[-1][1]):
            lines[-1][2].append(item)
        else:
            lines.append([center, item.h, [item]])
    text, where, quads = [], [], []
    for _, _, row in lines:
        for position, item in enumerate(sorted(row, key=lambda b: b.x)):
            if position:
                text.append(BOX_GAP)
                where += [None] * len(BOX_GAP)
            weights = [_weight(ch) for ch in item.text]
            total, passed = sum(weights) or 1.0, 0.0
            for ch, weight in zip(item.text, weights):
                where.append((len(quads), passed / total, (passed + weight) / total))
                passed += weight
            text.append(item.text)
            quads.append(tuple(to_source(x, y) for x, y in ((item.x, item.y), (item.x + item.w, item.y),
                                                            (item.x + item.w, item.y + item.h), (item.x, item.y + item.h))))
        text.append("\n")
        where.append(None)
    return PageText("".join(text), tuple(where), tuple(quads), (int(size[0]), int(size[1])))


def _mix(a, b, share):
    return a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share


def span_rects(page: PageText, start: int, end: int, pad: float = PAD, side: float = SIDE) -> list:
    """글자 구간 [start, end)이 걸친 상자마다 쪽 기준 0~1 비율 네모 (x0, y0, x1, y1) 하나.

    위아래로 상자 높이의 pad만큼, 좌우로 상자 높이의 side만큼 넓힌다(쪽 밖으로는 나가지 않는다)."""
    reach = {}                                    # 상자 번호 → [왼쪽 비율, 오른쪽 비율]
    for index in range(max(0, start), min(end, len(page.where))):
        if page.where[index] is None:
            continue
        number, left, right = page.where[index]
        low, high = reach.get(number, (1.0, 0.0))
        reach[number] = (min(low, left), max(high, right))
    width, height = page.size
    rects = []
    for number, (left, right) in reach.items():
        top_left, top_right, bottom_right, bottom_left = page.quads[number]
        box_width = math.dist(top_left, top_right) or 1.0
        widen = side * math.dist(top_left, bottom_left) / box_width      # 상자 폭에 대한 비율로 바꾼 좌우 여유
        left, right = left - widen, right + widen
        # 위아래로 넓힌 네 귀(상자의 세로 방향으로 민다. 기운 상자면 그 방향도 기울어 있다)
        top_left, bottom_left = _mix(top_left, bottom_left, -pad), _mix(bottom_left, top_left, -pad)
        top_right, bottom_right = _mix(top_right, bottom_right, -pad), _mix(bottom_right, top_right, -pad)
        corners = [_mix(top_left, top_right, left), _mix(top_left, top_right, right),
                   _mix(bottom_left, bottom_right, left), _mix(bottom_left, bottom_right, right)]
        xs, ys = [p[0] for p in corners], [p[1] for p in corners]
        rect = (min(1.0, max(0.0, min(xs) / width)), min(1.0, max(0.0, min(ys) / height)),
                min(1.0, max(0.0, max(xs) / width)), min(1.0, max(0.0, max(ys) / height)))
        if rect[2] > rect[0] and rect[3] > rect[1]:
            rects.append(rect)
    return rects


def find_all(page: PageText, needle: str) -> list:
    """공백을 무시하고 같은 글자가 나오는 구간 (start, end)을 모두. 겹치지 않게 앞에서부터."""
    wanted = "".join(needle.split())
    if not wanted:
        return []
    letters = [(index, ch) for index, ch in enumerate(page.text) if not ch.isspace()]
    squeezed = "".join(ch for _, ch in letters)
    found, at = [], squeezed.find(wanted)
    while at >= 0:
        found.append((letters[at][0], letters[at + len(wanted) - 1][0] + 1))
        at = squeezed.find(wanted, at + len(wanted))
    return found
