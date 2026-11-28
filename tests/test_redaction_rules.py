"""개인정보 가림: 번호 꼴 규칙(모델 없음). 합성 글의 번호를 모두 잡고 닮은 꼴은 건드리지 않는다."""
import pytest

import redaction_corpus
from redaction import detect


def test_rules_catch_every_number_kind_in_corpus():
    total = caught = 0
    for doc in redaction_corpus.make():
        text, truth = redaction_corpus.flat_text(doc)
        spans = detect.rule_spans(text)
        for a, b, kind in truth:
            if kind in ("NAME", "ADDRESS"):
                continue
            total += 1
            caught += any(s.start <= a and b <= s.end for s in spans)
        assert all(any(a < s.end and s.start < b for a, b, _ in truth) for s in spans)   # 헛가림 0
    assert (total, caught) == (135, 135)   # ACCOUNT 8·BIRTH 8·CAR 23·EMAIL 16·PHONE 72·RRN 8


def test_rule_spans_are_sure_and_typed():
    (span,) = detect.rule_spans("연락처 010-2345-6789")
    assert (span.kind, span.sure) == ("PHONE", True)
    assert "연락처 010-2345-6789"[span.start:span.end] == "010-2345-6789"


@pytest.mark.parametrize("text", ["01 0-3262-1145", "1 01 나 2412", "yoonah1 @korea.kr", "274 머 5650"])
def test_rules_ignore_spaces_ocr_inserted(text):
    assert detect.rule_spans(text)


@pytest.mark.parametrize("text", ["301동 1203호", "제 14기 2014년 1월 1일부터", "대표전화 110"])
def test_rules_leave_lookalikes(text):
    assert detect.rule_spans(text) == []


def test_corpus_is_the_same_every_call():
    assert redaction_corpus.make() == redaction_corpus.make()


def test_kind_labels_cover_every_rule_kind():
    kinds = {s.kind for doc in redaction_corpus.make() for s in detect.rule_spans(redaction_corpus.flat_text(doc)[0])}
    assert kinds <= set(detect.KIND_LABELS)
