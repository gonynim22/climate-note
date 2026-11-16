"""캐릭터 얼굴을 칸 단위로 찍는 공용 함수(몸 다양화 설계 5.3·5.4, 2026-11-14).

얼굴은 도형이 아니라 칸 수를 정해 직접 찍는다(설계 8절, 두 눈의 폭이 달라지지 않게). make()가 돌려주는 함수는
face(put, s, ox, oy, mood)이고 put(x, y, w, h, 색 이름)으로 칸을 찍는다. (ox, oy)는 머리 기준점의 칸, s는 키 100 단위의
칸 수 비율이다. 표정: open(뜬 눈)·shut(질끈 감은 눈)·happy(웃는 눈과 벌린 입)·tired(처진 눈과 땀방울).

- 기본값(make())은 기준 캐릭터 기후부의 얼굴 그대로다(모든 표정·칸 수에서 도트까지 같다. 시험이 찍기 목록으로 지킨다).
- 고를 수 있는 것: 눈(EYES)·눈썹(BROWS)·입(MOUTHS)·코 점·볼 홍조·눈가 주름·안경류(EYEWEAR).
- 안경류는 명단 전체에서 종류마다 한 명만 쓴다(사용자 결정 2026-11-14). 안대는 흉터 없이 소품만 그린다.
  선글라스 알은 팔레트 키 lens로 찍는다(선글라스를 쓰는 겉모습은 팔레트에 line과 다른 lens를 둔다).
- 돌려준 함수는 고른 값을 속성(eye·brow·mouth·eyewear)으로 들고 있다(겹침 시험이 읽는다). options는 make()에 준 값
  전부다(안대를 쓴 얼굴의 눈 자리를 시험이 안경류 없이 다시 그려 잰다, 4묶음 계획 과제 2).
"""
from tools.ministry_fighter_art.rig import js_round

EYE_Y = 26.6                             # 머리 기준점에서 눈 윗줄까지(키 100 단위)
EYES = ("tall", "big", "round", "narrow", "sharp", "sleepy")
BROWS = (None, "thin", "thick", "angry", "arched")
MOUTHS = ("flat", "small", "wide", "smile")
EYEWEAR = (None, "glasses", "sunglasses", "eyepatch")


def make(*, eye: str = "tall", brow: str | None = None, brow_color: str = "hairS", mouth: str = "flat",
         nose: bool = False, blush: bool = True, wrinkle: bool = False, eyewear: str | None = None):
    """고른 생김새의 얼굴 함수. 모르는 값은 ValueError."""
    for value, allowed, name in ((eye, EYES, "eye"), (brow, BROWS, "brow"), (mouth, MOUTHS, "mouth"),
                                 (eyewear, EYEWEAR, "eyewear")):
        if value not in allowed:
            raise ValueError(f"얼굴 {name} 값을 알 수 없습니다: {value}")

    def face(put, s: float, ox: int, oy: int, mood: str = "open") -> None:
        ew, eh = max(1, js_round(4.2 * s)), max(2, js_round(7 * s))
        ey, e1, e2 = js_round(oy + EYE_Y * s), js_round(ox + 0.4 * s), js_round(ox + 11.6 * s)
        lid = max(1, eh // 3)
        # 기본 눈(tall)은 기준 얼굴 그대로(33~35칸에서 1칸 폭). 다른 눈은 작은 칸 수에서도 2칸 폭을 지키고 큰 눈은 한 칸 더
        width = ew if eye == "tall" else max(2, ew) + (1 if eye == "big" else 0)
        lefts = []
        for left, ex in ((True, e1), (False, e2)):
            x = ex - 1 if eye == "big" and left else ex          # 큰 눈은 바깥으로 한 칸 넓다
            lefts.append(x)
            if mood == "open":
                _open_eye(put, eye, x, ey, width, eh, left)
            else:
                row = {"happy": 0, "shut": eh // 2, "tired": eh - lid}[mood]
                put(x, ey + row, width, lid, "eye")
            if brow is None and s >= 0.48:                        # 기본 얼굴은 큰 칸 수에서만 눈썹을 찍는다
                put(ex - 1, ey - max(2, js_round(3 * s)), ew + 1, max(1, js_round(1.2 * s)), "hairS")
            elif brow is not None:
                _brow(put, brow, brow_color, x, ey, width, left)
            if wrinkle and mood == "open":
                put(x - 1 if left else x + width, ey + eh - 1, 1, 1, "skinS")
        bh, by = max(1, js_round(1.7 * s)), ey + eh + max(0, js_round(0.6 * s))
        if blush and mood != "tired":
            put(e1 - max(1, js_round(1.6 * s)), by, ew, bh, "blush")
            put(e2 + max(1, js_round(1.2 * s)), by, ew, bh, "blush")
        mw, mh = max(2, js_round(3.6 * s)), max(1, js_round(1.8 * s))
        mx, my = js_round((e1 + e2 + ew) / 2 - mw / 2) + 1, by + bh + max(0, js_round(0.7 * s))
        if nose:
            put(mx, by, 1, 1, "skinS")
            my += 1
        _mouth(put, mouth, mood, mx, my, mw, mh)
        if mood == "tired":
            put(e2 + ew + max(1, js_round(4 * s)), ey - 1, 1, max(2, js_round(5 * s)), "sky")
        if eyewear is not None:
            _eyewear(put, eyewear, s, ox, lefts, ey, width, eh)

    face.eye, face.brow, face.mouth, face.eyewear = eye, brow, mouth, eyewear
    face.options = {"eye": eye, "brow": brow, "brow_color": brow_color, "mouth": mouth, "nose": nose, "blush": blush,
                    "wrinkle": wrinkle, "eyewear": eyewear}
    return face


def _open_eye(put, eye: str, x: int, ey: int, width: int, eh: int, left: bool) -> None:
    if eye in ("tall", "big"):
        put(x, ey, width, eh, "eye")
        if width >= 2:
            glint = max(1, js_round(width / 3)) if eye == "tall" else 1
            put(x if (eye == "tall" or left) else x + width - 1, ey, glint, max(1, js_round(eh / 4)), "white")
    elif eye == "round":                                          # 위아래가 짧은 동그란 눈
        put(x, ey + eh - 2, width, 2, "eye")
        if width >= 2:
            put(x, ey + eh - 2, 1, 1, "white")
    elif eye == "narrow":                                         # 가늘게 뜬 눈(가로 한 줄)
        put(x, ey + eh // 2, width, 1, "eye")
    elif eye == "sharp":                                          # 안쪽 위가 올라간 매서운 눈
        put(x, ey + 1, width, eh - 1, "eye")
        put(x + width - 1 if left else x, ey, 1, 1, "eye")
    elif eye == "sleepy":                                         # 눈꺼풀이 반쯤 내려온 차분한 눈
        put(x, ey, width, 1, "skinS")
        put(x, ey + 1, width, eh - 1, "eye")


def _brow(put, brow: str, color: str, x: int, ey: int, width: int, left: bool) -> None:
    inner, outer = (x + width - 1, x) if left else (x, x + width - 1)
    if brow == "thin":
        put(x, ey - 2, width, 1, color)
    elif brow == "thick":                                         # 바깥으로 한 칸 긴 진한 눈썹
        put(x - 1 if left else x, ey - 2, width + 1, 1, color)
    elif brow == "angry":                                         # 안쪽이 내려간 눈썹
        put(outer - 1 if left else outer + 1, ey - 2, 1, 1, color)
        put(outer, ey - 2, 1, 1, color)
        put(inner, ey - 1, 1, 1, color)
    elif brow == "arched":                                        # 바깥이 올라간 가는 눈썹
        put(inner, ey - 2, 1, 1, color)
        put(outer - 1 if left else outer + 1, ey - 3, 1, 1, color)


def _mouth(put, mouth: str, mood: str, mx: int, my: int, mw: int, mh: int) -> None:
    if mood == "happy":
        put(mx - 1, my - 1, mw + 1, mh + 1, "mouth")
    elif mouth == "flat":
        put(mx, my, mw, mh, "mouth")
    elif mouth == "small":
        put(mx, my, 1, mh, "mouth")
    elif mouth == "wide":
        put(mx - 1, my, mw + 2, mh, "mouth")
    elif mouth == "smile":                                        # 입꼬리가 올라간 입
        put(mx - 1, my - 1, 1, 1, "mouth")
        put(mx, my, mw, mh, "mouth")
        put(mx + mw, my - 1, 1, 1, "mouth")


def _eyewear(put, eyewear: str, s: float, ox: int, lefts: list, ey: int, width: int, eh: int) -> None:
    back, front = lefts                                           # 오른쪽을 볼 때 왼쪽 눈이 뒤, 오른쪽 눈이 앞
    if eyewear == "glasses":                                      # 윗테·옆테 한 칸과 다리(아래는 열려 눈이 보인다)
        for x in lefts:                                           # 키 36칸 안팎에서 온테는 가면처럼 보였다(2026-11-14)
            put(x - 1, ey - 1, width + 2, 1, "frame")
            put(x - 1, ey, 1, eh, "frame")
            put(x + width, ey, 1, eh, "frame")
        put(back + width + 1, ey - 1, max(0, front - back - width - 2), 1, "frame")
    elif eyewear == "sunglasses":                                 # 눈 자리를 덮는 알(lens), 알마다 윤기 한 칸
        for x in lefts:                                           # 알은 팔레트 키 lens(테·다리는 line, 3묶음 과제 2)
            put(x - 1, ey, width + 2, eh, "lens")
            put(x, ey, 1, 1, "white")
        put(back + width + 1, ey, max(0, front - back - width - 2), 1, "line")
        put(back - 3, ey, 2, 1, "line")                           # 귀로 가는 다리
    elif eyewear == "eyepatch":                                   # 앞쪽 눈을 덮는 검은 천과 머리를 두르는 끈(흉터 없음)
        put(front - 1, ey - 1, width + 2, eh + 1, "line")
        strap = ox - js_round(18 * s)
        put(strap, ey - 2, max(0, front - 1 - strap), 1, "line")
