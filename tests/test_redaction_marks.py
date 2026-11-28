"""개인정보 가림: 상자 기록(MarkSet). 가림·풀기·옮김·그리기·되돌리기를 순수 계산으로 본다."""
import pytest

from redaction.marks import MANUAL, MarkSet


@pytest.fixture
def marks():
    s = MarkSet()
    s.page_sizes[0] = (400, 300)
    s.page_sizes[1] = (400, 300)
    s.add_found(0, (0.1, 0.1, 0.3, 0.2), "PHONE", True, "010-2345-6789")
    s.add_found(0, (0.1, 0.4, 0.2, 0.5), "NAME", True, "김민준")
    s.add_found(0, (0.5, 0.4, 0.6, 0.5), "NAME", False, "한솔")
    s.add_found(1, (0.2, 0.2, 0.4, 0.5), "FACE", True, "")
    return s


def _masked(marks):
    return sorted(m.id for page in (0, 1) for m in marks.visible(page) if m.masked)


def test_found_marks_start_unmasked_with_ids(marks):
    assert [m.id for m in marks.visible(0)] == [1, 2, 3] and _masked(marks) == []


def test_toggle_and_undo(marks):
    marks.toggle(1)
    assert _masked(marks) == [1]
    marks.toggle(1)
    assert _masked(marks) == []
    assert marks.undo() and _masked(marks) == [1]
    assert marks.undo() and _masked(marks) == []
    assert not marks.undo()


def test_mask_all_sure_skips_maybe_and_undoes_in_one_step(marks):
    assert marks.mask_all_sure() == 3
    assert _masked(marks) == [1, 2, 4]            # 확인 필요(3)는 그대로, 다른 쪽(4)도 포함
    assert marks.mask_all_sure() == 0
    assert marks.undo() and _masked(marks) == []


def test_draw_clamps_to_page_and_rejects_tiny(marks):                 # Review Focus 5
    mark = marks.draw(0, (-0.2, 0.1, 0.3, 0.2))
    assert mark.rect == (0.0, 0.1, 0.3, 0.2) and mark.masked and mark.manual and mark.kind == MANUAL
    assert marks.draw(0, (0.5, 0.5, 0.5 + 3 / 400, 0.6)) is None      # 폭 3px
    assert marks.draw(0, (0.5, 0.5, 0.6, 0.5 + 3 / 300)) is None      # 높이 3px
    assert marks.undo() and all(not m.manual for m in marks.visible(0))


def test_draw_normalises_flipped_drag(marks):                          # Review Focus 5
    assert marks.draw(0, (0.5, 0.5, 0.2, 0.3)).rect == (0.2, 0.3, 0.5, 0.5)


def test_set_rect_moves_clamps_and_undoes(marks):
    marks.set_rect(2, (0.9, 0.9, 1.3, 1.2))
    assert marks.get(2).rect == (0.9, 0.9, 1.0, 1.0)
    assert marks.undo() and next(m for m in marks.visible(0) if m.id == 2).rect == (0.1, 0.4, 0.2, 0.5)


def test_remove_and_undo(marks):
    marks.remove(2)
    assert [m.id for m in marks.visible(0)] == [1, 3]
    assert marks.undo() and [m.id for m in marks.visible(0)] == [1, 2, 3]


def test_group_off_hides_and_unmasks_only_that_tier(marks):
    """묶음은 (종류, 확실 여부) 단위다. '확인 필요 · 이름'을 꺼도 가려 둔 확실한 이름은 그대로다(최종 검토 I4)."""
    marks.mask_all_sure()
    marks.toggle(3)                                           # 확인 필요 이름도 가려 둔다
    marks.set_group_enabled("NAME", False, False)
    assert [m.id for m in marks.visible(0)] == [1, 2] and _masked(marks) == [1, 2, 4]
    assert not marks.group_enabled("NAME", False) and marks.group_enabled("NAME", True)
    marks.set_group_enabled("NAME", False, True)
    assert [m.id for m in marks.visible(0)] == [1, 2, 3] and _masked(marks) == [1, 2, 4]   # 다시 켜도 가림은 풀린 채
    marks.set_group_enabled("NAME", True, False)
    assert [m.id for m in marks.visible(0)] == [1, 3] and _masked(marks) == [1, 4]
    assert marks.undo() and marks.undo() and marks.undo() and _masked(marks) == [1, 2, 3, 4]


def test_undo_keeps_marks_found_after_the_action(marks):
    """고친 뒤에 뒤 쪽의 자동 상자가 도착했다. 되돌려도 그 상자는 남는다(최종 검토 C2: 개인정보가 말없이 빠졌다)."""
    marks.toggle(1)
    late = marks.add_found(1, (0.5, 0.5, 0.8, 0.6), "RRN", True, "900101-1234567")
    assert marks.undo()
    assert _masked(marks) == [] and marks.get(late.id) is not None and marks.get(late.id).rect == (0.5, 0.5, 0.8, 0.6)
    marks.toggle(late.id)
    drawn = marks.draw(0, (0.6, 0.6, 0.8, 0.8))
    assert marks.undo() and marks.get(drawn.id) is None and marks.get(late.id).masked      # 직접 그린 것은 되돌리면 사라진다
    assert marks.add_found(1, (0.1, 0.8, 0.2, 0.9), "NAME", True, "김").id > drawn.id     # 번호는 다시 쓰지 않는다


def test_history_is_bounded(marks):
    for _ in range(MarkSet.HISTORY_LIMIT + 50):
        marks.toggle(1)
    undone = 0
    while marks.undo():
        undone += 1
    assert undone == MarkSet.HISTORY_LIMIT


def test_mask_many_adds_full_box_when_existing_covers_only_part(marks):
    """긴 번호 안의 작은 상자가 그 자리를 대신하면 안 된다(최종 검토: 번호 일부만 가려진 채 끝났다)."""
    small = marks.draw(0, (0.62, 0.72, 0.66, 0.78))                       # 목표의 일부만 덮는 직접 그린 상자
    changed = marks.mask_many({0: [(0.6, 0.7, 0.9, 0.8)]}, "PHONE", "010-2345-6789")
    assert changed == 1
    full = [m for m in marks.visible(0) if m.rect == (0.6, 0.7, 0.9, 0.8)]
    assert len(full) == 1 and full[0].masked and marks.get(small.id) is not None


def test_mask_many_does_not_count_on_a_switched_off_group(marks):
    marks.set_group_enabled("NAME", True, False)                          # 확실한 이름 묶음을 껐다(상자 2는 내보내지 않는다)
    changed = marks.mask_many({0: [(0.1, 0.4, 0.2, 0.5)]}, "MANUAL", "김민준")
    assert changed == 1
    assert [m.id for found in marks.masked_by_page().values() for m in found if m.rect == (0.1, 0.4, 0.2, 0.5)] != []


def test_face_defaults_to_mosaic_and_style_change_undoes(marks):
    face = marks.visible(1)[0]
    assert face.style == "mosaic" and marks.visible(0)[0].style == "black"
    marks.set_style(face.id, "black")
    assert marks.visible(1)[0].style == "black"
    assert marks.undo() and marks.visible(1)[0].style == "mosaic"


def test_mask_rects_reuses_overlapping_mark(marks):
    changed = marks.mask_rects(0, [(0.1, 0.4, 0.2, 0.5), (0.7, 0.7, 0.8, 0.8)], "NAME", "김민준")
    assert changed == 2
    page = marks.visible(0)
    assert len(page) == 4 and next(m for m in page if m.id == 2).masked          # 있던 상자는 그대로 쓰고
    new = page[-1]
    assert new.rect == (0.7, 0.7, 0.8, 0.8) and new.masked and new.sure and new.text == "김민준"   # 없던 자리는 새로
    assert marks.mask_rects(0, [(0.1, 0.4, 0.2, 0.5)], "NAME", "김민준") == 0
    assert marks.undo() and len(marks.visible(0)) == 3 and _masked(marks) == []


def test_mask_many_covers_pages_and_undoes_in_one_step(marks):
    changed = marks.mask_many({0: [(0.1, 0.4, 0.2, 0.5), (0.7, 0.7, 0.8, 0.8)], 1: [(0.6, 0.6, 0.7, 0.7)]}, "NAME", "김민준")
    assert changed == 3 and len(marks.visible(1)) == 2 and marks.get(2).masked
    assert marks.undo() and _masked(marks) == [] and len(marks.visible(1)) == 1
    assert not marks.undo()
    assert marks.mask_many({0: []}, "NAME", "김민준") == 0 and not marks.can_undo()


def test_summary_counts_masked_only(marks):
    marks.toggle(1)
    marks.toggle(4)
    marks.draw(0, (0.6, 0.6, 0.8, 0.8))
    assert marks.summary() == {"PHONE": 1, "FACE": 1, MANUAL: 1}
    assert marks.unmasked_maybe() == 1
    marks.toggle(3)
    assert marks.unmasked_maybe() == 0


def test_masked_by_page_lists_only_masked(marks):
    marks.toggle(1)
    marks.toggle(4)
    assert {page: [m.id for m in found] for page, found in marks.masked_by_page().items()} == {0: [1], 1: [4]}


def test_unknown_id_is_ignored(marks):
    marks.toggle(99)
    marks.remove(99)
    assert not marks.undo()
