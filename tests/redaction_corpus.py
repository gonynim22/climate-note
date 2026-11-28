"""개인정보 가림 시험용 합성 글: 가짜 공공기관 화면 글 64쪽. 모든 이름·번호·주소는 지어낸 것이다.

문서 = 블록 목록. 블록은 ("text", [줄]) 또는 ("table", [행]). 줄·칸 = [(글, 유형 또는 None)].
실험(docs/work/2026-11-28-auto-redaction-trial.md)의 자료와 같은 씨앗·같은 순서로 만든다.
"""
import numpy as np

SEED = 20261128
rng = np.random.default_rng(SEED)


def pick(seq):
    return seq[int(rng.integers(len(seq)))]


SUR = list("김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진나지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예봉경사부") \
    + ["남궁", "황보", "선우", "제갈"]
GIV = list("민서지현수윤준우하은예도아연진호영태성재희경주원나유채소다혜동건시훈정승혁기가빈율린온결찬별")


COMMON = ["민준", "서준", "도윤", "예준", "시우", "하준", "지호", "주원", "지후", "준우", "도현", "건우", "우진", "현우", "선우",
          "서연", "서윤", "지우", "서현", "하은", "하윤", "민서", "지유", "윤서", "채원", "지민", "수아", "지아", "다은", "예은",
          "영수", "영호", "성민", "정훈", "상현", "동현", "재훈", "승현", "태호", "경민", "미영", "은정", "수진", "지영", "혜진",
          "현정", "은영", "미경", "정희", "선영", "영미", "순자", "옥순", "철수", "광수", "병철", "종민", "명숙", "숙희", "경자",
          "산", "솔", "진", "훈", "결"]


def name():
    """흔한 이름 80%, 음절을 섞은 드문 이름 20%(모두 지어낸 조합)."""
    s = pick(SUR)
    if rng.random() < 0.8:
        return s + pick(COMMON)
    return s + "".join(pick(GIV) for _ in range(2))


POS = ["주무관", "사무관", "서기관", "연구관", "연구사", "팀장", "과장", "실무관", "전문위원"]
DEPT = ["기후정책과", "탄소중립지원과", "환경보건정책과", "물정책총괄과", "운영지원과", "감사담당관실", "기획재정담당관실", "대기환경과"]
ORG = ["기후에너지환경부", "세종특별자치시", "국립환경과학원", "한국환경공단", "대전광역시 서구청", "행정안전부"]
ROAD = [("세종특별자치시", "", "한누리대로"), ("세종특별자치시", "", "갈매로"), ("서울특별시", "종로구 ", "세종대로"),
        ("대전광역시", "서구 ", "둔산로"), ("경기도", "수원시 팔달구 ", "효원로"), ("부산광역시", "해운대구 ", "센텀중앙로"),
        ("충청북도", "청주시 상당구 ", "상당로"), ("인천광역시", "남동구 ", "정각로")]
BANK = ["농협", "국민은행", "신한은행", "우리은행", "하나은행", "기업은행", "우체국"]
ROM = ["minseo", "jhpark", "sykim", "lee.hj", "choi88", "jung.ws", "kang2", "yoonah", "hanjy", "seo.dh", "kwon.mr"]
DOM = ["korea.kr", "korea.kr", "gmail.com", "naver.com", "daum.net"]


def num(k):
    return "".join(str(int(rng.integers(10))) for _ in range(k))


def mobile():
    return f"010-{int(rng.integers(2000, 9999))}-{num(4)}"


def office():
    return pick(["044", "02", "042", "031"]) + f"-{int(rng.integers(200, 999))}-{num(4)}"


def email():
    return f"{pick(ROM)}{int(rng.integers(1, 99)) if rng.random() < 0.4 else ''}@{pick(DOM)}"


def addr():
    c, g, r = pick(ROAD)
    a = f"{c} {g}{r} {int(rng.integers(1, 3000))}"
    if rng.random() < 0.6:
        a += f", {int(rng.integers(101, 120))}동 {int(rng.integers(1, 25))}{int(rng.integers(1, 9)):02d}호"
    return a


def birth():
    return f"{int(rng.integers(1955, 2005))}. {int(rng.integers(1, 13))}. {int(rng.integers(1, 29))}."


def rrn():
    y, m, d = int(rng.integers(55, 100)), int(rng.integers(1, 13)), int(rng.integers(1, 29))
    return f"{y:02d}{m:02d}{d:02d}-{pick('1234')}{num(6)}"


def account():
    return pick([f"{num(3)}-{num(4)}-{num(4)}-{num(2)}", f"{num(3)}-{num(6)}-{num(5)}", f"{num(4)}-{num(3)}-{num(6)}"])


def car():
    return f"{int(rng.integers(10, 400))}{pick('가나다라마거너더러머버서어저고노도로모보소오조구누두루무부수우주')} {num(4)}"


def date():
    return f"2026. {int(rng.integers(1, 13))}. {int(rng.integers(1, 29))}."


def money():
    return f"{int(rng.integers(1, 999)):,},{num(3)},000원"


# ---------------------------------------------------------------- 틀
def t_signoff():
    lines = [[("담당자 ", None), (name(), "NAME"), (f" {pick(POS)} (", None), (office(), "PHONE"), (")", None)],
             [(f"{pick(POS)} ", None), (name(), "NAME"), ("   ", None), (f"{pick(POS)} ", None), (name(), "NAME"),
              ("   과장 ", None), (name(), "NAME")],
             [(f"시행 {pick(DEPT)}-{int(rng.integers(100, 9999))} ({date()})   접수 ", None)],
             [(f"우 30121 세종특별자치시 도움6로 11 / 전화 ", None), (office(), "PHONE"), (" / 전자우편 ", None), (email(), "EMAIL")]]
    return [("text", lines)]


def t_minwon():
    n = name()
    lines = [[("민원 접수 확인", None)],
             [("민원인: ", None), (n, "NAME"), (" (", None), (birth(), "BIRTH"), ("생)", None)],
             [("주소: ", None), (addr(), "ADDRESS")],
             [("연락처: ", None), (mobile(), "PHONE"), ("   이메일: ", None), (email(), "EMAIL")],
             [(f"접수번호: 2026-{int(rng.integers(1000, 9999))}-{num(5)}   접수일: {date()}", None)],
             [(f"처리 부서: {pick(DEPT)} (처리 기한 {date()})", None)]]
    return [("text", lines)]


def t_roster():
    rows = [[("연번", None)], [("성명", None)], [("소속", None)], [("직급", None)], [("연락처", None)]]
    rows = [[[("연번", None)], [("성명", None)], [("소속", None)], [("직급", None)], [("연락처", None)]]]
    for i in range(int(rng.integers(3, 7))):
        rows.append([[(str(i + 1), None)], [(name(), "NAME")], [(pick(DEPT), None)], [(pick(POS), None)],
                     [(mobile() if rng.random() < 0.5 else office(), "PHONE")]])
    return [("text", [[(f"{pick(['워크숍', '회의', '교육', '현장 점검'])} 참석자 명단", None)]]), ("table", rows)]


def t_payment():
    n = name()
    lines = [[("지급 내역", None)],
             [(f"지급액: {money()}   지급일: {date()}", None)],
             [(f"지급 계좌: {pick(BANK)} ", None), (account(), "ACCOUNT"), (" (예금주: ", None), (n, "NAME"), (")", None)],
             [("주민등록번호: ", None), (rrn(), "RRN")],
             [(f"근거: 「보조금 관리에 관한 법률」 제{int(rng.integers(10, 40))}조제{int(rng.integers(1, 5))}항", None)]]
    return [("text", lines)]


def t_parking():
    rows = [[[("차량번호", None)], [("성명", None)], [("소속", None)], [("기간", None)]]]
    for _ in range(int(rng.integers(2, 5))):
        rows.append([[(car(), "CAR")], [(name(), "NAME")], [(pick(ORG), None)], [(f"{date()}~{date()}", None)]])
    return [("text", [[("청사 출입 차량 등록 현황", None)]]), ("table", rows)]


def t_story():
    a, b = name(), name()
    lines = [[(a, "NAME"), (f" {pick(POS)}는 {date()} {pick(ORG)}에서 열린 회의에 참석하였다.", None)],
             [(f"회의에는 {pick(DEPT)} ", None), (b, "NAME"), (f" {pick(POS)} 등 {int(rng.integers(5, 30))}명이 참석하였으며, 예산 {money()}을 논의하였다.", None)],
             [("문의 사항은 ", None), (a, "NAME"), (" 주무관(", None), (office(), "PHONE"), (")에게 연락 바랍니다.", None)]]
    return [("text", lines)]


def t_reply():
    n = name()
    lines = [[(n, "NAME"), (" 님께서 ", None), (date(), None), (" 제출하신 민원에 대해 다음과 같이 회신합니다.", None)],
             [(f"1. 귀하께서 요청하신 {pick(['소음 측정', '수질 검사', '폐기물 처리', '미세먼지 측정'])} 결과는 붙임과 같습니다.", None)],
             [("2. 결과지는 ", None), (addr(), "ADDRESS"), ("(으)로 우편 발송하였습니다.", None)],
             [(f"3. 추가 문의: {pick(DEPT)} ", None), (name(), "NAME"), (" 주무관, ", None), (office(), "PHONE")]]
    return [("text", lines)]


def t_plain():
    """개인정보가 없는 화면(헛가림만 잰다)."""
    lines = [[(f"{pick(ORG)} {pick(DEPT)} 2026년 하반기 업무 계획", None)],
             [(f"□ 추진 기간: {date()} ~ {date()}", None)],
             [(f"□ 소요 예산: {money()} (국비 {int(rng.integers(30, 90))}%)", None)],
             [(f"□ 근거: 「탄소중립기본법」 제{int(rng.integers(10, 80))}조, 같은 법 시행령 제{int(rng.integers(5, 40))}조", None)],
             [(f"□ 회의 장소: 정부세종청사 {int(rng.integers(1, 16))}동 {int(rng.integers(1, 9))}{int(rng.integers(1, 30)):02d}호 대회의실", None)],
             [(f"□ 대표전화 110, 문서번호 {pick(DEPT)}-{int(rng.integers(100, 9999))}", None)]]
    return [("text", lines)]


TEMPLATES = [t_signoff, t_minwon, t_roster, t_payment, t_parking, t_story, t_reply, t_plain]


def make(count=64):
    global rng
    rng = np.random.default_rng(SEED)      # 부를 때마다 같은 64쪽
    docs = []
    for i in range(count):
        t = TEMPLATES[i % len(TEMPLATES)]
        docs.append({"id": f"d{i:03d}_{t.__name__[2:]}", "blocks": t()})
    return docs


def flat_text(doc):
    """블록을 글 하나로(표 칸은 공백 두 칸, 행·줄은 줄바꿈). 정답 구간을 함께 돌려준다."""
    text, spans = "", []
    for kind, items in doc["blocks"]:
        for item in items:
            parts = item if kind == "text" else [seg for k, cell in enumerate(item) for seg in ([("  ", None)] if k else []) + cell]
            for seg, label in parts:
                if label:
                    spans.append((len(text), len(text) + len(seg), label))
                text += seg
            text += "\n"
    return text, spans
