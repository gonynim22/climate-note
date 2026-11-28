"""개인정보 찾기: 번호 꼴 규칙. 글자 위치(문자 번호) 구간을 돌려준다. Qt를 쓰지 않는 순수 계산이다."""
import re
from dataclasses import dataclass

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
_RULES = [
    ("RRN", r"(?<!\d)\d{6}\s?-\s?[1-8]\d{6}(?!\d)"),
    ("PHONE", r"(?<!\d)(?:01[016789]|0(?:2|[3-6][1-5]|70|50\d))\s?[-.)]\s?\d{3,4}\s?[-.]\s?\d{4}(?!\d)"),
    ("PHONE", r"(?<!\d)01[016789]\d{7,8}(?!\d)"),
    ("EMAIL", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    ("CARD", r"(?<!\d)\d{4}[- ]\d{4}[- ]\d{4}[- ]\d{4}(?!\d)"),
    # 계좌: 숫자 묶음 3~4개를 붙임표로 이은 것. 계좌 낱말이 앞에 있어야 한다(전화·카드·주민번호와 가른다)
    ("ACCOUNT", r"(?<=계좌)[^\d\n]{0,12}(\d{2,6}(?:-\d{2,7}){2,3})"),
    # 차량: 번호판에 쓰는 글자만 받는다(회계의 '제 14기 2014년'을 잡지 않게). 뒤가 '호'면 동·호수다
    ("CAR", r"(?<![\d가-힣])\d{2,3}\s?[가나다라마거너더러머버서어저고노도로모보소오조구누두루무부수우주아바사자배하허호]\s?\d{4}(?!\d|\s?호)"),
    ("BIRTH", r"(?<!\d)(?:19|20)\d{2}\s?[.-]\s?\d{1,2}\s?[.-]\s?\d{1,2}\.?(?=\s?생)"),
    ("BIRTH", r"(?<=생년월일)[\s:：]*((?:19|20)\d{2}\s?[.-]\s?\d{1,2}\s?[.-]\s?\d{1,2}\.?)"),
]
_RULES = [(kind, re.compile(pattern)) for kind, pattern in _RULES]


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
    """번호 꼴(주민등록번호·전화·전자우편·카드·계좌·차량번호·생년월일). 모두 '확실'이다."""
    squeezed, origin = _squeeze(text)
    spans = []
    for kind, pattern in _RULES:
        for match in pattern.finditer(squeezed):
            group = 1 if match.groups() else 0
            spans.append(Span(origin[match.start(group)], origin[match.end(group) - 1] + 1, kind, True))
    return spans
