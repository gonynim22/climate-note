"""가림 상자 기록. 찾은 곳·직접 그린 곳과 그 상태(가림·방식)를 들고, 모든 바꾸는 동작을 한 번에 되돌린다.

Qt·numpy를 쓰지 않는 순수 Python이다. 자리는 쪽 그림 기준 0~1 비율 (x0, y0, x1, y1)이라 보는 배율·내보내기 해상도와 무관하다.
"""
from dataclasses import dataclass, replace

MANUAL = "MANUAL"        # 직접 그린 상자의 종류
MINIMUM_PIXELS = 4       # 이보다 작은 상자는 만들지 않는다(잘못 누른 것)
SAME_PLACE = 0.5         # 작은 쪽 넓이의 이만큼 겹치면 같은 자리로 본다


@dataclass
class Mark:
    id: int
    page: int
    rect: tuple            # 쪽 기준 0~1 비율 (x0, y0, x1, y1)
    kind: str
    sure: bool
    text: str = ""
    masked: bool = False
    style: str = "black"   # "black" 또는 "mosaic"
    manual: bool = False


def _clamp(rect):
    """뒤집어 끈 네모를 바로잡고 쪽 안(0~1)으로 자른다."""
    x0, x1 = sorted((rect[0], rect[2]))
    y0, y1 = sorted((rect[1], rect[3]))
    return (min(1.0, max(0.0, x0)), min(1.0, max(0.0, y0)), min(1.0, max(0.0, x1)), min(1.0, max(0.0, y1)))


def _overlap(a, b):
    inter = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return inter / smaller if smaller > 0 else 0.0


class MarkSet:
    def __init__(self):
        self._marks = {}             # id → Mark
        self._off = set()            # 꺼 둔 종류
        self._next = 1
        self._history = []
        self.page_sizes = {}         # 쪽 → (폭, 높이) 화소

    # ── 읽기 ──
    def visible(self, page: int) -> list:
        """그 쪽의 상자(꺼 둔 종류 제외), 만든 순서."""
        return [m for m in self._marks.values() if m.page == page and m.kind not in self._off]

    def get(self, mark_id: int):
        return self._marks.get(mark_id)

    def kinds(self) -> list:
        """찾은 종류(꺼 둔 것 포함), 처음 나온 순서."""
        return list(dict.fromkeys(m.kind for m in self._marks.values()))

    def of_kind(self, kind: str) -> list:
        return [m for m in self._marks.values() if m.kind == kind]

    def kind_enabled(self, kind: str) -> bool:
        return kind not in self._off

    def summary(self) -> dict:
        """가린 것의 종류별 수."""
        counts = {}
        for mark in self._marks.values():
            if mark.masked and mark.kind not in self._off:
                counts[mark.kind] = counts.get(mark.kind, 0) + 1
        return counts

    def unmasked_maybe(self) -> int:
        return sum(1 for m in self._marks.values() if not m.sure and not m.masked and m.kind not in self._off)

    def masked_by_page(self) -> dict:
        pages = {}
        for mark in self._marks.values():
            if mark.masked and mark.kind not in self._off:
                pages.setdefault(mark.page, []).append(mark)
        return pages

    def can_undo(self) -> bool:
        return bool(self._history)

    # ── 바꾸기(모두 한 번의 undo로 되돌아간다) ──
    def _remember(self):
        self._history.append(({i: replace(m) for i, m in self._marks.items()}, set(self._off), self._next))

    def undo(self) -> bool:
        if not self._history:
            return False
        self._marks, self._off, self._next = self._history.pop()
        return True

    def _new(self, **fields) -> Mark:
        mark = Mark(id=self._next, **fields)
        self._marks[mark.id] = mark
        self._next += 1
        return mark

    def add_found(self, page: int, rect, kind: str, sure: bool, text: str = "") -> Mark:
        """자동으로 찾은 곳. 되돌리기 기록에 넣지 않는다(읽기가 끝나며 들어오는 것이라 사용자의 동작이 아니다)."""
        return self._new(page=page, rect=_clamp(rect), kind=kind, sure=sure, text=text,
                         style="mosaic" if kind == "FACE" else "black")

    def _big_enough(self, page, rect):
        width, height = self.page_sizes.get(page, (0, 0))
        return (rect[2] - rect[0]) * width >= MINIMUM_PIXELS and (rect[3] - rect[1]) * height >= MINIMUM_PIXELS

    def draw(self, page: int, rect):
        """직접 그린 상자(바로 가림). 너무 작으면 None."""
        rect = _clamp(rect)
        if not self._big_enough(page, rect):
            return None
        self._remember()
        return self._new(page=page, rect=rect, kind=MANUAL, sure=True, masked=True, manual=True)

    def toggle(self, mark_id: int) -> None:
        mark = self._marks.get(mark_id)
        if mark is None:
            return
        self._remember()
        mark.masked = not mark.masked

    def set_rect(self, mark_id: int, rect) -> None:
        mark = self._marks.get(mark_id)
        rect = _clamp(rect)
        if mark is None or rect == mark.rect or not self._big_enough(mark.page, rect):
            return
        self._remember()
        mark.rect = rect

    def set_style(self, mark_id: int, style: str) -> None:
        mark = self._marks.get(mark_id)
        if mark is None or style not in ("black", "mosaic") or mark.style == style:
            return
        self._remember()
        mark.style = style

    def remove(self, mark_id: int) -> None:
        if mark_id not in self._marks:
            return
        self._remember()
        del self._marks[mark_id]

    def mask_all_sure(self) -> int:
        """모든 쪽의 확실한 상자를 가린다. 새로 가린 수."""
        todo = [m for m in self._marks.values() if m.sure and not m.masked and m.kind not in self._off]
        if todo:
            self._remember()
            for mark in todo:
                mark.masked = True
        return len(todo)

    def set_kind_enabled(self, kind: str, enabled: bool) -> None:
        """종류를 통째로 끄고 켠다. 끄면 그 종류의 상자가 사라지고 가림도 풀린다."""
        if enabled == (kind not in self._off):
            return
        self._remember()
        if enabled:
            self._off.discard(kind)
        else:
            self._off.add(kind)
            for mark in self._marks.values():
                if mark.kind == kind:
                    mark.masked = False

    def mask_rects(self, page: int, rects, kind: str, text: str) -> int:
        """한 쪽의 그 자리들을 가린다. mask_many와 같다."""
        return self.mask_many({page: rects}, kind, text)

    def mask_many(self, rects_by_page: dict, kind: str, text: str) -> int:
        """여러 쪽의 그 자리들을 가린다(같은 글자 모두 가리기). 이미 상자가 있으면 그것을 가리고 없으면 새로 만든다.

        바뀐 수를 돌려준다. 여러 쪽이어도 한 번의 undo로 되돌아간다."""
        plan = []
        for page, rects in rects_by_page.items():
            existing = [m for m in self._marks.values() if m.page == page]
            for rect in (_clamp(r) for r in rects):
                match = next((m for m in existing if _overlap(m.rect, rect) >= SAME_PLACE), None)
                if match is None:
                    plan.append((page, None, rect))
                elif not match.masked or match.kind in self._off:
                    plan.append((page, match, rect))
        if not plan:
            return 0
        self._remember()
        for page, match, rect in plan:
            if match is None:
                self._new(page=page, rect=rect, kind=kind, sure=True, text=text, masked=True)
            else:
                match.masked = True
        return len(plan)
