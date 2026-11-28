"""개인정보 가림: 이름·주소 모델과 두 단계(확실 / 확인 필요). 실험 수치(2026-11-28)를 고정한다."""
import shutil

import pytest

import redaction_corpus
from redaction import detect


@pytest.fixture(scope="module")
def model():
    return detect.NameModel(detect.verify_models())


def test_sure_tier_matches_lab_numbers(model):
    total = caught = false = 0
    for doc in redaction_corpus.make():
        text, truth = redaction_corpus.flat_text(doc)
        sure = [s for s in detect.find_spans(text, model) if s.sure]
        total += len(truth)
        for a, b, _ in truth:
            need = sum(not text[i].isspace() for i in range(a, b))
            got = sum(not text[i].isspace() and any(s.start <= i < s.end for s in sure) for i in range(a, b))
            caught += got / need >= 0.8
        false += sum(sum(max(0, min(b, s.end) - max(a, s.start)) for a, b, _ in truth) / (s.end - s.start) < 0.3
                     for s in sure)
    assert total == 294 and caught >= 291 and false == 0      # 99.0%, 헛가림 0


CASES = [  # (글, 확실로 잡을 것, 확인 필요로 둘 것, 어느 단계에도 들면 안 되는 것)
    ("과  책임자  과 장 최재혁 (042-481-3675)", ["최재혁"], [], []),
    ("필요성이 제기된다(변창욱, 2005; 장철순·이윤석, 2015)", ["변창욱", "장철순", "이윤석"], [], []),
    ("조 성 익 (한국개발연구원)", ["조 성 익"], [], []),
    ("레닌-안지오텐신-알도스테론계", [], [], ["지오텐", "안지오텐"]),
    ("<민원인 제출서류> (1) 사업계획서", [], [], ["제출서류"]),
    ("공동 성명  민주 항쟁  공동 선언", [], [], ["민주"]),
    ("변경  대로2-5  대로2-11", [], [], ["대로2-5"]),
    ("주소 : 경기도 수원시 권선구 권중로 46", ["경기도 수원시 권선구 권중로 46"], [], []),
    ("연번  성명  소속\n1  김민준  기후정책과\n2  박서연  운영지원과", ["김민준", "박서연"], [], ["소속"]),
]


@pytest.mark.parametrize("text, sure, maybe, never", CASES)
def test_tiers_on_real_document_shapes(model, text, sure, maybe, never):
    spans = detect.find_spans(text, model)

    def inside(word, wanted):
        at = text.index(word)
        return any(s.start <= at and at + len(word) <= s.end and s.sure is wanted for s in spans)

    assert all(inside(word, True) for word in sure)
    assert all(inside(word, False) for word in maybe)
    assert not any(inside(word, True) or inside(word, False) for word in never)


def test_model_returns_only_names_and_addresses(model):
    kinds = {kind for _, _, kind in model.spans("담당자 김민준 주무관 010-2345-6789 kim@korea.kr 880314-1234567")}
    assert kinds <= {"NAME", "ADDRESS"}


def test_overlapping_finds_merge_and_stay_sure(model):
    text = "예금주: 공채호"
    names = [s for s in detect.find_spans(text, model) if s.kind == "NAME"]
    assert len(names) == 1 and names[0].sure and text[names[0].start:names[0].end] == "공채호"


def test_find_spans_without_model_still_uses_labels():
    assert any(s.kind == "NAME" and s.sure for s in detect.find_spans("예금주: 공채호", None))


def test_find_spans_are_sorted_and_do_not_overlap(model):
    for doc in redaction_corpus.make()[:16]:
        spans = detect.find_spans(redaction_corpus.flat_text(doc)[0], model)
        assert all(a.end <= b.start for a, b in zip(spans, spans[1:]))


def test_verify_models_returns_four_roles():
    assert set(detect.verify_models()) == {"ner", "tokenizer", "ner_config", "face"}


def test_verify_models_rejects_changed_file(tmp_path):
    copy = tmp_path / "models"
    shutil.copytree(detect.model_dir(), copy)
    data = bytearray((copy / "tokenizer.json").read_bytes())
    data[100] ^= 1
    (copy / "tokenizer.json").write_bytes(bytes(data))
    with pytest.raises(detect.ModelIntegrityError):
        detect.verify_models(copy)


def test_verify_models_rejects_missing_manifest(tmp_path):
    with pytest.raises(detect.ModelIntegrityError):
        detect.verify_models(tmp_path)


def test_sure_name_is_found_again_where_it_has_no_context():
    """이름표 옆에서 확실히 잡은 이름이 같은 쪽에 맥락 없이 또 나오면 그것도 확실이다('모두 가리기' 뒤에 같은 이름이 남지 않게)."""
    text = "예금주: 공채호\n위 금액을 공채호 본인 계좌로 지급함. 공채호의 서명"
    names = [text[s.start:s.end] for s in detect.find_spans(text, None) if s.kind == "NAME" and s.sure]
    assert names == ["공채호", "공채호", "공채호"]


def test_repeated_name_respects_word_boundaries_and_length():
    text = "성명: 한지우\n한지우개 구입, 지우 회의실"          # '한지우개'의 한지우, 두 글자 '지우'는 번지지 않는다
    names = [(s.start, text[s.start:s.end]) for s in detect.find_spans(text, None) if s.kind == "NAME"]
    assert names == [(4, "한지우")]


def test_department_column_is_not_a_name_column():
    """'담당' 열의 부서 이름(민원실·기획과)은 이름 꼴이어도 모델 없이 이름으로 잡지 않는다(최종 검토). '성명' 열은 잡는다."""
    text = "구분  담당  비고\n1  민원실  없음\n2  기획과  없음\n민원실에서 접수한다."
    assert [s for s in detect.find_spans(text, None) if s.kind == "NAME"] == []
    text = "연번  성명  비고\n1  민원실  없음"
    assert [text[s.start:s.end] for s in detect.find_spans(text, None) if s.kind == "NAME"] == ["민원실"]
