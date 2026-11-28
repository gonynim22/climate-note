"""개인정보 찾기: 번호 꼴 규칙과 이름·주소 모델(KoELECTRA 개인정보 NER)의 두 단계 거르기.

글자 위치(문자 번호) 구간을 돌려준다. Qt를 쓰지 않는 순수 계산이다. tokenizers 라이브러리 없이
tokenizer.json을 직접 읽어 쪼갠다(WordPiece). 규칙과 판정은 실험(docs/work/2026-11-28-auto-redaction-trial.md)
에서 실제 문서 877쪽으로 고른 것이다. 고칠 때는 tests/test_redaction_detect.py의 수치를 함께 본다.
"""
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import onnxruntime as ort

from app_paths import resource_root

KIND_LABELS = {"NAME": "이름", "PHONE": "전화", "EMAIL": "전자우편", "ADDRESS": "주소", "RRN": "주민등록번호",
               "ACCOUNT": "계좌", "CARD": "카드", "CAR": "차량번호", "BIRTH": "생년월일", "FACE": "얼굴"}


@dataclass(frozen=True)
class Span:
    """글 안의 가릴 구간. sure가 참이면 '확실', 거짓이면 '확인 필요'다."""
    start: int
    end: int
    kind: str
    sure: bool


# ---------------------------------------------------------------- 규칙
_DASHES = str.maketrans({ch: "-" for ch in "–—−－‐‑‒"})      # 글자 따기·문서가 붙임표 자리에 쓰는 다른 줄표(글자 수는 그대로)
_DATE6 = r"\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])"      # 주민등록번호 앞 여섯 자리(월·일 꼴)
_CAR_LETTERS = "가나다라마거너더러머버서어저고노도로모보소오조구누두루무부수우주아바사자배하허호"
# 공백을 뺀 글에 맞추는 규칙(글자 따기가 번호 사이에 공백을 끼운다). 앞의 것이 먼저 자리를 잡는다
_SQUEEZED_RULES = [
    # 계좌: 숫자 묶음 3~4개를 붙임표로 이은 것, 또는 붙여 쓴 10~16자리. 계좌 낱말이 앞에 있어야 한다(전화·카드와 가른다)
    ("ACCOUNT", r"(?<=계좌)[^\d\n]{0,12}(\d{2,6}(?:-\d{2,7}){2,3})(?!\d)"),
    ("BIRTH", r"(?<!\d)(?:19|20)\d{2}\s?[.-]\s?\d{1,2}\s?[.-]\s?\d{1,2}\.?(?=\s?생)"),
    ("BIRTH", r"(?<=생년월일)[\s:：]*((?:19|20)\d{2}\s?[.-]\s?\d{1,2}\s?[.-]\s?\d{1,2}\.?)"),
    ("RRN", r"(?<!\d)\d{6}\s?-\s?[1-8]\d{6}(?!\d)"),
    ("PHONE", r"(?<!\d)(?:01[016789]|0(?:2|[3-6][1-5]|70|50\d))\s?[-.)]\s?\d{3,4}\s?[-.]\s?\d{4}(?!\d)"),
    ("PHONE", r"(?<!\d)01[016789]\d{7,8}(?!\d)"),
    ("EMAIL", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    ("CARD", r"(?<!\d)\d{4}-\d{4}-\d{4}-\d{4}(?!\d)"),
    # 차량: 번호판에 쓰는 글자만 받는다(회계의 '제 14기 2014년'을 잡지 않게). 뒤가 '호'면 동·호수다
    ("CAR", r"(?<![\d가-힣])\d{2,3}\s?[" + _CAR_LETTERS + r"]\s?\d{4}(?!\d|\s?호)"),
]
# 붙임표 없이 적은 번호는 공백을 빼지 않은 글에 맞춘다. 공백을 빼면 표의 이웃 숫자들(2019 2020 2021 2022)이 한 번호로 붙는다.
# 꼴이 약한 것(카드·계좌)은 앞의 낱말이 있어야 하고, 주민등록번호는 월·일 꼴, 전화는 지역번호 꼴을 본다
_PLAIN_RULES = [
    ("ACCOUNT", r"(?<=계좌)[^\d\n]{0,12}(\d{2,6}(?: \d{2,7}){2,3}|\d{10,16})(?!\d)"),
    ("CARD", r"(?<=카드)[^\d\n]{0,12}(\d{4} ?\d{4} ?\d{4} ?\d{4})(?!\d)"),
    ("RRN", r"(?<!\d)" + _DATE6 + r" ?[1-8]\d{6}(?!\d)"),
    ("PHONE", r"(?<![\d.,])0(?:2|[3-6][1-5]|70) ?\d{3,4} ?\d{4}(?![.,]?\d)"),
]
_SQUEEZED_RULES = [(kind, re.compile(pattern)) for kind, pattern in _SQUEEZED_RULES]
_PLAIN_RULES = [(kind, re.compile(pattern)) for kind, pattern in _PLAIN_RULES]


def _squeeze(text):
    """글자 따기가 번호 사이에 끼운 공백을 뺀다(01 0-3262 → 010-3262, yoonah1 @korea.kr). 원래 위치 표를 함께."""
    out, origin = [], []
    for i, ch in enumerate(text):
        if ch == " " and 0 < i < len(text) - 1:
            p, n = text[i - 1], text[i + 1]
            if (p.isdigit() and n.isdigit()) or (p == "-" and n.isdigit()) or (p.isdigit() and n == "-") or n == "@" or p == "@":
                continue
        out.append(ch)
        origin.append(i)
    origin.append(len(text))
    return "".join(out), origin


def rule_spans(text: str) -> list[Span]:
    """번호 꼴(주민등록번호·전화·전자우편·카드·계좌·차량번호·생년월일). 모두 '확실'이다. 서로 겹치지 않는다."""
    plain = text.translate(_DASHES)
    squeezed, origin = _squeeze(plain)
    found = []
    for rules, source, place in ((_SQUEEZED_RULES, squeezed, origin), (_PLAIN_RULES, plain, None)):
        for kind, pattern in rules:
            for match in pattern.finditer(source):
                group = 1 if match.groups() else 0
                start, end = match.start(group), match.end(group)
                if place is not None:
                    start, end = place[start], place[end - 1] + 1
                if not any(start < other.end and other.start < end for other in found):
                    found.append(Span(start, end, kind, True))
    return sorted(found, key=lambda span: span.start)


# ---------------------------------------------------------------- 이름 꼴
SURNAMES = set("김이박최정강조윤장임한오서신권황안송류유전홍고문양손배백허남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예봉경사부") \
    | {"남궁", "황보", "선우", "제갈", "독고", "사공", "서문"}
COMPOUND_SURNAMES = {"남궁", "황보", "선우", "제갈", "독고", "사공", "서문"}
_ADDR_SHAPE = re.compile(r"(?:로|길|동|읍|면|리|번지)\s?\d|\d+\s?(?:동|호|층)\b|(?:특별시|광역시|특별자치시|도)\s")


# ---------------------------------------------------------------- 맥락으로 두 단계 나누기
# 이름 앞에 오는 말(공백을 빼고 비교). 표 머리글로도 쓴다
NAME_BEFORE = ("성명", "이름", "성함", "환자명", "환자", "보호자", "담당자", "담당", "담당의사", "담당의", "주치의", "의사성명",
               "의뢰의", "검사자", "검사책임자", "책임자", "작성자", "작성", "확인자", "기안자", "검토자", "결재자", "승인자",
               "신청인", "신청자", "민원인", "신고인", "청구인", "대리인", "위임인", "수임인", "예금주", "수령인", "수취인",
               "받는사람", "보내는사람", "발신", "수신", "참조", "대표", "대표자", "대표이사", "이사장", "사장", "원장",
               "회장", "위원장", "부장", "국장", "실장", "과장", "팀장", "계장", "주무관", "사무관", "서기관", "조사관",
               "연구관", "연구사", "연구원", "실무관", "전문위원", "교수", "박사", "교사", "선생님", "학생", "반장", "부반장",
               "기자", "글", "그림", "강사", "발표자", "사회자", "부장검사", "참석자", "성명(대표자)", "대표자의성명")
# 이름 바로 뒤에 오는 말
NAME_AFTER = ("님", "씨", "귀하", "올림", "조교", "장군", "대통령", "드림", "보냄", "씀", "(인)", "(서명", "주무관", "사무관", "서기관",
              "조사관", "연구관", "연구사", "실무관", "전문위원", "과장", "팀장", "국장", "실장", "부장", "계장", "교수",
              "박사", "선생", "기자", "대표", "의원", "원장", "이사", "위원")
_AFFIL = re.compile(r"\s*[(（]\s*[가-힣 ]{1,20}(?:연구원|대학교|대학|부|청|처|연구소|공단|공사|병원|의원|위원회|재단)")
_CITE = re.compile(r"\s*(?:[·ㆍ]\s*[가-힣]{2,4}|,?\s*\(?\s*(?:19|20)\d{2}|\[\s*(?:19|20)\d{2})")
_PHONE_AFTER = re.compile(r"\s*[(（]\s*0\d{1,3}\s?[-–)]")
_GENERIC_ROAD = re.compile(r"\s*(?:대로|중로|소로|광로|광|소|중)\s?\d[\d\s\-]*")
_JOSA = ("은", "는", "이", "가", "을", "를", "의", "에", "에게", "와", "과", "도", "만", "아", "야", "이야", "이고", "이도",
         "이가", "이는", "이랑", "이라고", "께", "께서", "처럼", "이처럼", "한테")
_ADDR_FULL = re.compile(r"(?:특별시|광역시|특별자치시|특별자치도|[가-힣]도)\s?[가-힣]+(?:시|군|구)\s")
ADDR_BEFORE = ("주소", "소재지", "사업장주소", "거주지", "주소지", "도로명주소", "환자의주소", "본적")


def _table_name_cols(text, headers=None):
    """표 칸(공백 두 칸 이상으로 나뉨)에서 머리글이 이름 낱말인 열을 찾아, 아래 행의 그 칸 위치를 돌려준다.

    headers는 이름 열로 볼 머리글이다(기본은 NAME_BEFORE 전부). 머리글 행인지는 늘 NAME_BEFORE·FIELD_WORDS로 본다."""
    headers = NAME_BEFORE if headers is None else headers
    hits, cols = [], None
    pos = 0
    for line in text.split("\n"):
        cells = [(m.start() + pos, m.end() + pos, m.group()) for m in re.finditer(r"\S+(?: \S+)*", line)]
        names = [re.sub(r"\s", "", c[2]) for c in cells]
        # 이미 머리글을 찾았고 칸 수가 맞으면 자료 행(직급 칸 '과장' 같은 말이 있어도 머리글로 다시 보지 않는다)
        if cols and len(cells) >= 2 and abs(len(cells) - width) <= 1 and not any(
                k < len(names) and names[k] in headers for k in cols):
            hits += [(cells[k][0], cells[k][1]) for k in cols if k < len(cells)]
        elif len(cells) >= 3 and any(n in headers for n in names) and \
                sum(n in NAME_BEFORE or n in FIELD_WORDS for n in names) >= 2 and \
                not any(_name_shape(n, 3) and n not in NAME_BEFORE and n not in FIELD_WORDS for n in names):
            # 머리글 행: 칸 이름이 둘 이상이고 이름 값이 없다(성명  최도준  등록번호 … 같은 '이름표 값' 줄은 아님)
            cols = [k for k, n in enumerate(names) if n in headers]
            width = len(cells)
        elif not cells or len(cells) < 2:
            cols = None
        pos += len(line) + 1
    return hits


def _before_key(text, a, keys):
    """a 앞 같은 줄의 말(공백·쌍점·괄호 뺌)이 keys 중 하나로 끝나면 참."""
    line_start = text.rfind("\n", 0, a) + 1
    before = re.sub(r"[\s:：()（）\[\]]", "", text[max(line_start, a - 16):a])
    return any(before.endswith(k) for k in keys)


def _trim_name(a, b, text):
    """'장 최재혁'처럼 앞에 한 글자 낱말이 붙은 이름은 떼어 낸다. 글자마다 띄운 이름(조 성 익)은 그대로."""
    toks = [(m.start() + a, m.end() + a) for m in re.finditer(r"\S+", text[a:b])]
    if len(toks) >= 2 and any(e - s > 1 for s, e in toks):
        while len(toks) > 1 and toks[0][1] - toks[0][0] == 1:
            toks.pop(0)
        while len(toks) > 1 and toks[-1][1] - toks[-1][0] == 1:
            toks.pop()
    return toks[0][0], toks[-1][1]


def _name_shape(piece, min_len=2):
    """성으로 시작하는 한글 이름 꼴. 4자는 두 글자 성(남궁가가)일 때만."""
    p = re.sub(r"\s", "", piece)
    if not re.fullmatch(r"[가-힣]{%d,4}" % min_len, p):
        return False
    if len(p) == 4:
        return p[:2] in COMPOUND_SURNAMES
    return p[0] in SURNAMES or p[:2] in COMPOUND_SURNAMES


def _boundary_ok(text, a, b):
    """낱말 한가운데가 아닌지: 앞 글자가 한글이 아니고, 뒤가 한글이 아니거나 조사·호칭이다."""
    if a > 0 and "가" <= text[a - 1] <= "힣":
        return False
    rest = text[b:b + 4]
    if not rest or not ("가" <= rest[0] <= "힣"):
        return True
    word = re.match(r"[가-힣]+", rest).group()
    return word in _JOSA or any(word.startswith(k) for k in NAME_AFTER)


def tiers(spans, text):
    """모델이 고른 이름·주소를 (자동으로 가릴 것, 사람이 확인할 것)으로 나눈다. 둘 다 아닌 것은 버린다."""
    table_cells = _table_name_cols(text)
    auto, review = [], []
    for a, b, k in spans:
        if k == "NAME":
            a, b = _trim_name(a, b, text)
            # 모델이 이름 끝을 덜 잡은 것(박서【연】): 뒤에 붙은 한글이 조사·호칭이 아니고 4자 안이면 넓힌다
            tail = re.match(r"[가-힣]+", text[b:b + 4])
            if tail and b - a + len(tail.group()) <= (4 if text[a:a + 2] in COMPOUND_SURNAMES else 3) \
                    and " " not in text[a:b]:
                w = tail.group()
                if w in _JOSA or any(w.startswith(x) for x in NAME_AFTER):
                    pass
                elif len(w) > 1 and (w[1:] in _JOSA or any(w[1:].startswith(x) for x in NAME_AFTER)):
                    b += 1
                else:
                    b += len(w)
            piece = text[a:b]
            toks = piece.split()
            spaced = len(toks) >= 2 and all(len(t) == 1 for t in toks)
            if not _name_shape(piece) or (spaced and len(toks) < 3):
                continue
            if a > 0 and "가" <= text[a - 1] <= "힣":          # 낱말 한가운데(공【진성】)
                continue
            after = text[b:b + 24]
            in_cell = any(s <= a and b <= e and len(re.sub(r"\s", "", text[s:e])) <= 5 for s, e in table_cells)
            prev_word = re.search(r"([가-힣]{2,12})[\s:]*$", text[max(0, text.rfind("\n", 0, a) + 1):a])
            next_word = re.match(r"\s+([가-힣]{2,12})(?![가-힣])", after)
            strong = (_before_key(text, a, NAME_BEFORE) or in_cell
                      or (prev_word and prev_word.group(1)[-1] in "장관")          # 법무심의관 ○○○, 단장 ○○○
                      or (next_word and next_word.group(1)[-1] in "장관")          # ○○○ 추진단장
                      or _PHONE_AFTER.match(after)                                 # ○○○ (044-…)
                      or re.match(r"\s*외\s*[(,\d]", after)                        # 박진 외(2012)
                      or any(re.sub(r"\s", "", after).startswith(x) for x in NAME_AFTER)
                      or _AFFIL.match(after) or (_CITE.match(after) and not spaced)
                      or re.search(r"[·ㆍ]\s*$", text[max(0, a - 2):a]))
            if strong and _boundary_ok(text, a, b):
                auto.append((a, b, k))
            elif strong:
                review.append((a, b, k))
            elif _boundary_ok(text, a, b) and not spaced:
                review.append((a, b, k))
        elif k == "ADDRESS":
            while a > 0 and "가" <= text[a - 1] <= "힣":     # 서울【특별시 …】 → 서울특별시 …
                a -= 1
            if not (_ADDR_SHAPE.search(text[a:b]) and re.search(r"[가-힣]", text[a:b])):
                continue
            if _GENERIC_ROAD.fullmatch(text[a:b]):          # 도시계획 도로 이름(대로2-5, 중로3-191)
                continue
            if _ADDR_FULL.search(text[a:b] + " ") or _before_key(text, a, ADDR_BEFORE):
                auto.append((a, b, k))
            else:
                review.append((a, b, k))
    return auto, review


FIELD_WORDS = {"소속", "성별", "직급", "직위", "주소", "전화", "기간", "구분", "비고", "연락처", "서명", "나이", "부서", "소재지",
               "사업장", "등록번호", "생년월일", "국적", "연령", "학년", "번호", "연번", "순번", "일시", "금액", "직책", "관계",
               "차량번호", "주민등록번호", "전화번호", "휴대전화", "이메일", "기관", "기관명", "부서명", "사유", "서명란", "인적사항", "주거", "제출서류", "구비서류", "본적", "주소지", "진료과", "진료일", "병명", "등록번호", "채혈일시"}
STRONG_LABELS = ("성명", "이름", "성함", "환자명", "환자의성명", "예금주", "민원인", "신청인", "신고인", "대표자", "수령인",
                 "수취인", "보호자", "의사성명", "담당의사", "검사자", "검사책임자")


def context_names(text):
    """모델 없이: 강한 이름표(성명·예금주 …) 바로 뒤나 '성명' 열 칸에 있는 이름 꼴 낱말."""
    out = []
    for m in re.finditer(r"(?<![가-힣])[가-힣]{3,4}(?![가-힣])", text):
        a, b = m.span()
        if not _name_shape(m.group(), 3) or m.group() in NAME_BEFORE or m.group() in FIELD_WORDS:
            continue
        ls = text.rfind("\n", 0, a) + 1
        le = text.find("\n", b); le = len(text) if le < 0 else le
        cells = [re.sub(r"\s", "", c) for c in re.split(r" {2,}", text[ls:le].strip())]
        if len(cells) >= 3 and sum(c in FIELD_WORDS or c in NAME_BEFORE for c in cells) >= 2:
            continue                                   # 머리글 행(성명  소속  직급 …)
        if _before_key(text, a, STRONG_LABELS):
            out.append((a, b, "NAME"))
    # 모델의 확인 없이 잡는 것이라 사람 이름만 적는 열(성명·예금주 …)로 좁힌다. '담당' 열에는 부서 이름(민원실)이 온다
    for s, e in _table_name_cols(text, STRONG_LABELS + ("담당자",)):
        cell = text[s:e]
        if _name_shape(cell, 3) and cell not in NAME_BEFORE and cell not in FIELD_WORDS:
            out.append((s, e, "NAME"))
    return out


# ---------------------------------------------------------------- 글자 사전
def _is_punct(ch):
    cp = ord(ch)
    if 33 <= cp <= 47 or 58 <= cp <= 64 or 91 <= cp <= 96 or 123 <= cp <= 126:
        return True
    return unicodedata.category(ch).startswith("P")


def _is_cjk(cp):
    return (0x4E00 <= cp <= 0x9FFF or 0x3400 <= cp <= 0x4DBF or 0x20000 <= cp <= 0x2A6DF
            or 0xF900 <= cp <= 0xFAFF or 0x2F800 <= cp <= 0x2FA1F)


class WordPiece:
    def __init__(self, path):
        with open(path, encoding="utf-8") as stream:
            data = json.load(stream)
        self.vocab = data["model"]["vocab"]
        self.unk = self.vocab["[UNK]"]
        self.cls, self.sep = self.vocab["[CLS]"], self.vocab["[SEP]"]

    def _words(self, text):
        """(시작, 끝) 낱말 구간: 공백으로 나누고 문장부호·한자는 한 글자씩."""
        words, start = [], None
        for i, ch in enumerate(text):
            cp = ord(ch)
            if ch.isspace() or cp == 0 or cp == 0xFFFD or unicodedata.category(ch) in ("Cc", "Cf"):
                if start is not None:
                    words.append((start, i))
                start = None
            elif _is_punct(ch) or _is_cjk(cp):
                if start is not None:
                    words.append((start, i))
                words.append((i, i + 1))
                start = None
            elif start is None:
                start = i
        if start is not None:
            words.append((start, len(text)))
        return words

    def encode(self, text):
        ids, offsets = [], []
        for s, e in self._words(text):
            word = text[s:e]
            if len(word) > 100:
                ids.append(self.unk); offsets.append((s, e)); continue
            pos, pieces = 0, []
            while pos < len(word):
                end = len(word)
                found = None
                while end > pos:
                    piece = word[pos:end] if pos == 0 else "##" + word[pos:end]
                    if piece in self.vocab:
                        found = self.vocab[piece]; break
                    end -= 1
                if found is None:
                    pieces = None; break
                pieces.append((found, s + pos, s + end)); pos = end
            if pieces is None:
                ids.append(self.unk); offsets.append((s, e))
            else:
                for i, a, b in pieces:
                    ids.append(i); offsets.append((a, b))
        return ids, offsets


# ---------------------------------------------------------------- 모델
def _session(path):
    o = ort.SessionOptions()
    o.intra_op_num_threads = 4
    return ort.InferenceSession(str(path), o, providers=["CPUExecutionProvider"])


def _labels(logits, names, min_prob):
    """토큰마다 고른 이름표. 확률이 min_prob보다 낮으면 O로 본다."""
    z = logits - logits.max(-1, keepdims=True)
    p = np.exp(z); p /= p.sum(-1, keepdims=True)
    idx = p.argmax(-1)
    return [names[i] if p[t, i] >= min_prob else "O" for t, i in enumerate(idx)]


def _bio_spans(labels_per_token, offsets, mapping):
    """토큰 BIO → (시작, 끝, 공통 유형) 글자 구간. 같은 유형이 이어지면 하나로."""
    spans, cur = [], None
    for lab, (a, b) in zip(labels_per_token, offsets):
        if a == b:
            continue
        if lab == "O":
            if cur: spans.append(cur); cur = None
            continue
        tag, kind = lab.split("-", 1)
        kind = mapping.get(kind)
        if kind is None:
            if cur: spans.append(cur); cur = None
            continue
        if cur and cur[2] == kind and (tag == "I" or a <= cur[1] + 1):
            cur = (cur[0], b, kind)
        else:
            if cur: spans.append(cur)
            cur = (a, b, kind)
    if cur:
        spans.append(cur)
    return spans


def merge(*span_lists):
    """여러 결과를 합친다(겹치면 넓게). 유형은 앞의 것을 따른다."""
    allspans = sorted((s for lst in span_lists for s in lst), key=lambda s: (s[0], -s[1]))
    out = []
    for a, b, k in allspans:
        if out and a <= out[-1][1]:
            pa, pb, pk = out[-1]
            out[-1] = (pa, max(pb, b), pk)
        else:
            out.append((a, b, k))
    return out


# ---------------------------------------------------------------- 모델 파일과 이름·주소 모델
class ModelIntegrityError(RuntimeError):
    """가림 모델 파일이 없거나 MANIFEST와 다르다."""


MODEL_ROLES = frozenset({"ner", "tokenizer", "ner_config", "face"})


def model_dir() -> Path:
    return resource_root() / "redaction" / "models"


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_models(directory=None) -> dict:
    """MANIFEST의 크기·SHA-256과 일치하는 모델 경로를 역할별로 돌려준다."""
    directory = Path(directory) if directory is not None else model_dir()
    try:
        with open(directory / "MANIFEST.json", encoding="utf-8") as stream:
            manifest = json.load(stream)
        files = {}
        for entry in manifest["files"]:
            path = directory / entry["name"]
            if path.stat().st_size != entry["size"] or _sha256(path) != entry["sha256"]:
                raise ModelIntegrityError(f"모델 파일 불일치: {entry['name']}")
            files[entry["role"]] = path
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ModelIntegrityError("가림 모델을 확인하지 못했습니다") from error
    if set(files) != MODEL_ROLES:
        raise ModelIntegrityError("가림 모델 구성이 맞지 않습니다")
    return files


class NameModel:
    """KoELECTRA 개인정보 NER(int8). 이름·주소만 돌려준다(번호 꼴은 규칙이 맡는다)."""
    MAP = {"NAME": "NAME", "ADDRESS": "ADDRESS", "ZIPCODE": "ADDRESS"}
    WINDOW = 400          # 모델 한도 512 조각 안에서 끊어 넣는다

    def __init__(self, files: dict):
        self._tokenizer = WordPiece(files["tokenizer"])
        with open(files["ner_config"], encoding="utf-8") as stream:
            config = json.load(stream)
        self._labels = [config["id2label"][str(i)] for i in range(len(config["id2label"]))]
        self._session = _session(files["ner"])

    def spans(self, text: str, min_prob: float = 0.9) -> list:
        ids, offsets = self._tokenizer.encode(text)
        out = []
        for start in range(0, max(1, len(ids)), self.WINDOW):
            chunk, chunk_offsets = ids[start:start + self.WINDOW], offsets[start:start + self.WINDOW]
            x = np.array([[self._tokenizer.cls] + chunk + [self._tokenizer.sep]], dtype=np.int64)
            logits = self._session.run(None, {"input_ids": x, "attention_mask": np.ones_like(x)})[0][0, 1:-1]
            out += _bio_spans(_labels(logits, self._labels, min_prob), chunk_offsets, self.MAP)
        return out


def _repeated_names(text, sure):
    """확실히 잡은 이름(3자 이상)이 같은 글에 맥락 없이 또 나온 자리. 낱말 경계가 맞을 때만(한지우개의 '한지우'는 아니다)."""
    names = {text[a:b] for a, b, kind in sure if kind == "NAME" and " " not in text[a:b] and len(text[a:b]) >= 3}
    found = []
    for name in names:
        for match in re.finditer(re.escape(name), text):
            if _boundary_ok(text, match.start(), match.end()):
                found.append((match.start(), match.end(), "NAME"))
    return found


def find_spans(text: str, model=None) -> list:
    """가릴 구간 전부: 번호 꼴 규칙 + 이름표 뒤 이름 + (모델이 있으면) 이름·주소 두 단계.

    확실한 것끼리 겹치면 넓게 합친다. 확인 필요는 확실한 것과 겹치지 않는 것만 남긴다. 시작 위치 순서로 돌려준다."""
    sure = [(s.start, s.end, s.kind) for s in rule_spans(text)] + context_names(text)
    maybe = []
    if model is not None:
        auto, maybe = tiers(model.spans(text), text)
        sure += auto
    sure = merge(sure + _repeated_names(text, sure))
    maybe = [m for m in merge(maybe) if not any(a < m[1] and m[0] < b for a, b, _ in sure)]
    spans = [Span(a, b, k, True) for a, b, k in sure] + [Span(a, b, k, False) for a, b, k in maybe]
    return sorted(spans, key=lambda span: span.start)
