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


def test_kind_off_hides_and_unmasks(marks):
    marks.mask_all_sure()
    marks.set_kind_enabled("NAME", False)
    assert [m.id for m in marks.visible(0)] == [1] and _masked(marks) == [1, 4]
    marks.set_kind_enabled("NAME", True)
    assert [m.id for m in marks.visible(0)] == [1, 2, 3] and _masked(marks) == [1, 4]   # 다시 켜도 가림은 풀린 채
    assert marks.undo() and marks.undo() and _masked(marks) == [1, 2, 4]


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
