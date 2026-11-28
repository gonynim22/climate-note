"""가림 상자 기록. 찾은 곳·직접 그린 곳과 그 상태(가림·방식)를 들고, 사용자의 바꾸는 동작을 한 번에 되돌린다.

Qt·numpy를 쓰지 않는 순수 Python이다. 자리는 쪽 그림 기준 0~1 비율 (x0, y0, x1, y1)이라 보는 배율·내보내기 해상도와 무관하다.
자동으로 찾은 상자(add_found)는 사용자의 동작이 아니라 읽기가 진행되며 들어오는 것이다. 되돌리기가 이것을 지우면
찾은 개인정보가 말없이 빠지므로, 되돌릴 때 그 동작 뒤에 들어온 자동 상자는 그대로 둔다.
"""
from dataclasses import dataclass, replace

MANUAL = "MANUAL"        # 직접 그린 상자의 종류
MINIMUM_PIXELS = 4       # 이보다 작은 상자는 만들지 않는다(잘못 누른 것)
COVERS = 0.9             # 있던 상자가 새 자리 넓이의 이만큼을 덮어야 그 자리를 이미 가린 것으로 본다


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


def _covered(target, by):
    """target 넓이 가운데 by가 덮은 몫."""
    inter = max(0.0, min(target[2], by[2]) - max(target[0], by[0])) * max(0.0, min(target[3], by[3]) - max(target[1], by[1]))
    area = (target[2] - target[0]) * (target[3] - target[1])
    return inter / area if area > 0 else 0.0


class MarkSet:
    HISTORY_LIMIT = 200      # 되돌리기 기록 상한(동작마다 모든 상자를 복사해 둔다)

    def __init__(self):
        self._marks = {}             # id → Mark
        self._off = set()            # 꺼 둔 묶음 (종류, 확실 여부)
        self._auto = set()           # 자동으로 찾은 상자의 id
        self._next = 1
        self._history = []
        self.page_sizes = {}         # 쪽 → (폭, 높이) 화소

    # ── 읽기 ──
    def _shown(self, mark) -> bool:
        return (mark.kind, mark.sure) not in self._off

    def visible(self, page: int) -> list:
        """그 쪽의 상자(꺼 둔 묶음 제외), 만든 순서."""
        return [m for m in self._marks.values() if m.page == page and self._shown(m)]

    def get(self, mark_id: int):
        return self._marks.get(mark_id)

    def all(self) -> list:
        """모든 상자(꺼 둔 묶음 포함), 만든 순서."""
        return list(self._marks.values())

    def group_enabled(self, kind: str, sure: bool) -> bool:
        return (kind, sure) not in self._off

    def summary(self) -> dict:
        """가린 것의 종류별 수."""
        counts = {}
        for mark in self._marks.values():
            if mark.masked and self._shown(mark):
                counts[mark.kind] = counts.get(mark.kind, 0) + 1
        return counts

    def unmasked_maybe(self) -> int:
        return sum(1 for m in self._marks.values() if not m.sure and not m.masked and self._shown(m))

    def masked_by_page(self) -> dict:
        pages = {}
        for mark in self._marks.values():
            if mark.masked and self._shown(mark):
                pages.setdefault(mark.page, []).append(mark)
        return pages

    def can_undo(self) -> bool:
        return bool(self._history)

    # ── 바꾸기(모두 한 번의 undo로 되돌아간다) ──
    def _remember(self):
        self._history.append(({i: replace(m) for i, m in self._marks.items()}, set(self._off), self._next))
        del self._history[:-self.HISTORY_LIMIT]

    def undo(self) -> bool:
        if not self._history:
            return False
        marks, off, issued = self._history.pop()
        # 그 동작 뒤에 읽혀 들어온 자동 상자는 지우지 않는다(번호는 다시 쓰지 않으므로 겹치지 않는다)
        marks.update({i: m for i, m in self._marks.items() if i >= issued and i in self._auto})
        self._marks, self._off = marks, off
        return True

    def _new(self, **fields) -> Mark:
        mark = Mark(id=self._next, **fields)
        self._marks[mark.id] = mark
        self._next += 1
        return mark

    def add_found(self, page: int, rect, kind: str, sure: bool, text: str = "") -> Mark:
        """자동으로 찾은 곳. 사용자의 동작이 아니라 되돌리기 기록에 넣지 않고, 되돌려도 남는다."""
        mark = self._new(page=page, rect=_clamp(rect), kind=kind, sure=sure, text=text,
                         style="mosaic" if kind == "FACE" else "black")
        self._auto.add(mark.id)
        return mark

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
        self._auto.discard(mark_id)

    def mask_all_sure(self) -> int:
        """모든 쪽의 확실한 상자를 가린다. 새로 가린 수."""
        todo = [m for m in self._marks.values() if m.sure and not m.masked and self._shown(m)]
        if todo:
            self._remember()
            for mark in todo:
                mark.masked = True
        return len(todo)

    def set_group_enabled(self, kind: str, sure: bool, enabled: bool) -> None:
        """묶음(종류, 확실 여부)을 통째로 끄고 켠다. 끄면 그 묶음의 상자가 사라지고 가림도 풀린다."""
        if enabled == ((kind, sure) not in self._off):
            return
        self._remember()
        if enabled:
            self._off.discard((kind, sure))
        else:
            self._off.add((kind, sure))
            for mark in self._marks.values():
                if (mark.kind, mark.sure) == (kind, sure):
                    mark.masked = False

    def mask_rects(self, page: int, rects, kind: str, text: str) -> int:
        """한 쪽의 그 자리들을 가린다. mask_many와 같다."""
        return self.mask_many({page: rects}, kind, text)

    def mask_many(self, rects_by_page: dict, kind: str, text: str) -> int:
        """여러 쪽의 그 자리들을 가린다(같은 글자 모두 가리기). 바뀐 수를 돌려준다. 한 번의 undo로 되돌아간다.

        이미 그 자리를 거의 다 덮은 상자가 보이는 묶음에 있으면 그것을 가리고(이미 가렸으면 그대로), 아니면 그 자리
        전체에 새 상자를 만든다. 일부만 덮는 작은 상자나 꺼 둔 묶음의 상자에 기대면 가려지지 않은 곳이 남는다."""
        plan = []
        for page, rects in rects_by_page.items():
            existing = [m for m in self._marks.values() if m.page == page and self._shown(m)]
            for rect in (_clamp(r) for r in rects):
                match = next((m for m in existing if _covered(rect, m.rect) >= COVERS), None)
                if match is None:
                    plan.append((page, None, rect))
                elif not match.masked:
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
