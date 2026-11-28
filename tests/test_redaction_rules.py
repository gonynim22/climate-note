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


# 붙임표 없이 적거나 다른 줄표로 적은 번호(최종 검토 I6). 가장 민감한 주민등록번호를 꼴 하나 때문에 놓치지 않는다
@pytest.mark.parametrize("text, kind, shown", [
    ("주민등록번호 900101 1234567", "RRN", "900101 1234567"),
    ("주민번호: 9001011234567", "RRN", "9001011234567"),
    ("900101–1234567", "RRN", "900101–1234567"),               # 반각 줄표(en dash)
    ("900101－1234567", "RRN", "900101－1234567"),              # 전각 붙임표
    ("카드 1234 5678 9012 3456", "CARD", "1234 5678 9012 3456"),
    ("카드번호 1234567890123456", "CARD", "1234567890123456"),
    ("전화 02 123 4567", "PHONE", "02 123 4567"),
    ("연락처 01023456789", "PHONE", "01023456789"),
    ("(044–215–2345)", "PHONE", "044–215–2345"),               # 보도자료에서 실제로 나온 줄표
    ("계좌번호 1002 123 456789", "ACCOUNT", "1002 123 456789"),
    ("입금 계좌 3333011234567 (예금주", "ACCOUNT", "3333011234567"),
])
def test_rules_catch_numbers_without_hyphens_or_with_other_dashes(text, kind, shown):
    spans = detect.rule_spans(text)
    assert [(s.kind, text[s.start:s.end]) for s in spans] == [(kind, shown)]


@pytest.mark.parametrize("text", [
    "사업자등록번호 9913011234567",        # 13자리지만 13월: 주민등록번호 꼴이 아니다
    "문서번호 2026001234567",              # 00월
    "예산 1234567890123456789원",          # 16자리보다 긴 수의 일부를 카드로 보지 않는다
    "2026. 11. 28. 14:30",
    "총 0212건, 0312345명",                # 0으로 시작해도 자릿수가 전화가 아니다
    "면적 021234.5678㎡",
])
def test_rules_leave_other_long_numbers(text):
    assert detect.rule_spans(text) == []


def test_corpus_is_the_same_every_call():
    assert redaction_corpus.make() == redaction_corpus.make()


def test_kind_labels_cover_every_rule_kind():
    kinds = {s.kind for doc in redaction_corpus.make() for s in detect.rule_spans(redaction_corpus.flat_text(doc)[0])}
    assert kinds <= set(detect.KIND_LABELS)
