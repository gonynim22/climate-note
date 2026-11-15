"""「정부대전」 얼굴 공용 함수(몸 다양화 설계 5.3·5.4, 2026-11-14).

얼굴은 도형이 아니라 칸 수를 정해 직접 찍는다(설계 8절). 공용 함수의 기본값은 지금 기후부 얼굴과 모든 표정·칸 수에서
도트까지 같다: 아래 REFERENCE_FACE는 고치기 전의 climate.face가 (ox, oy) = (10, 0)에서 부른 찍기 목록을 그대로 적은 것이다.
"""
import pytest

from tools.ministry_fighter_art import face, sheet

REFERENCE_FACE = {
    (0.33, 'open'): [(10, 9, 1, 2, 'eye'), (14, 9, 1, 2, 'eye'), (9, 11, 1, 1, 'blush'), (15, 11, 1, 1, 'blush'), (13, 12, 2, 1, 'mouth')],
    (0.33, 'shut'): [(10, 10, 1, 1, 'eye'), (14, 10, 1, 1, 'eye'), (9, 11, 1, 1, 'blush'), (15, 11, 1, 1, 'blush'), (13, 12, 2, 1, 'mouth')],
    (0.33, 'happy'): [(10, 9, 1, 1, 'eye'), (14, 9, 1, 1, 'eye'), (9, 11, 1, 1, 'blush'), (15, 11, 1, 1, 'blush'), (12, 11, 3, 2, 'mouth')],
    (0.33, 'tired'): [(10, 10, 1, 1, 'eye'), (14, 10, 1, 1, 'eye'), (13, 12, 2, 1, 'mouth'), (16, 8, 1, 2, 'sky')],
    (0.34, 'open'): [(10, 9, 1, 2, 'eye'), (14, 9, 1, 2, 'eye'), (9, 11, 1, 1, 'blush'), (15, 11, 1, 1, 'blush'), (13, 12, 2, 1, 'mouth')],
    (0.34, 'shut'): [(10, 10, 1, 1, 'eye'), (14, 10, 1, 1, 'eye'), (9, 11, 1, 1, 'blush'), (15, 11, 1, 1, 'blush'), (13, 12, 2, 1, 'mouth')],
    (0.34, 'happy'): [(10, 9, 1, 1, 'eye'), (14, 9, 1, 1, 'eye'), (9, 11, 1, 1, 'blush'), (15, 11, 1, 1, 'blush'), (12, 11, 3, 2, 'mouth')],
    (0.34, 'tired'): [(10, 10, 1, 1, 'eye'), (14, 10, 1, 1, 'eye'), (13, 12, 2, 1, 'mouth'), (16, 8, 1, 2, 'sky')],
    (0.35, 'open'): [(10, 9, 1, 2, 'eye'), (14, 9, 1, 2, 'eye'), (9, 11, 1, 1, 'blush'), (15, 11, 1, 1, 'blush'), (13, 12, 2, 1, 'mouth')],
    (0.35, 'shut'): [(10, 10, 1, 1, 'eye'), (14, 10, 1, 1, 'eye'), (9, 11, 1, 1, 'blush'), (15, 11, 1, 1, 'blush'), (13, 12, 2, 1, 'mouth')],
    (0.35, 'happy'): [(10, 9, 1, 1, 'eye'), (14, 9, 1, 1, 'eye'), (9, 11, 1, 1, 'blush'), (15, 11, 1, 1, 'blush'), (12, 11, 3, 2, 'mouth')],
    (0.35, 'tired'): [(10, 10, 1, 1, 'eye'), (14, 10, 1, 1, 'eye'), (13, 12, 2, 1, 'mouth'), (16, 8, 1, 2, 'sky')],
    (0.36, 'open'): [(10, 10, 2, 3, 'eye'), (10, 10, 1, 1, 'white'), (14, 10, 2, 3, 'eye'), (14, 10, 1, 1, 'white'), (9, 13, 2, 1, 'blush'), (15, 13, 2, 1, 'blush'), (13, 14, 2, 1, 'mouth')],
    (0.36, 'shut'): [(10, 11, 2, 1, 'eye'), (14, 11, 2, 1, 'eye'), (9, 13, 2, 1, 'blush'), (15, 13, 2, 1, 'blush'), (13, 14, 2, 1, 'mouth')],
    (0.36, 'happy'): [(10, 10, 2, 1, 'eye'), (14, 10, 2, 1, 'eye'), (9, 13, 2, 1, 'blush'), (15, 13, 2, 1, 'blush'), (12, 13, 3, 2, 'mouth')],
    (0.36, 'tired'): [(10, 12, 2, 1, 'eye'), (14, 12, 2, 1, 'eye'), (13, 14, 2, 1, 'mouth'), (17, 9, 1, 2, 'sky')],
    (0.37, 'open'): [(10, 10, 2, 3, 'eye'), (10, 10, 1, 1, 'white'), (14, 10, 2, 3, 'eye'), (14, 10, 1, 1, 'white'), (9, 13, 2, 1, 'blush'), (15, 13, 2, 1, 'blush'), (13, 14, 2, 1, 'mouth')],
    (0.37, 'shut'): [(10, 11, 2, 1, 'eye'), (14, 11, 2, 1, 'eye'), (9, 13, 2, 1, 'blush'), (15, 13, 2, 1, 'blush'), (13, 14, 2, 1, 'mouth')],
    (0.37, 'happy'): [(10, 10, 2, 1, 'eye'), (14, 10, 2, 1, 'eye'), (9, 13, 2, 1, 'blush'), (15, 13, 2, 1, 'blush'), (12, 13, 3, 2, 'mouth')],
    (0.37, 'tired'): [(10, 12, 2, 1, 'eye'), (14, 12, 2, 1, 'eye'), (13, 14, 2, 1, 'mouth'), (17, 9, 1, 2, 'sky')],
    (0.38, 'open'): [(10, 10, 2, 3, 'eye'), (10, 10, 1, 1, 'white'), (14, 10, 2, 3, 'eye'), (14, 10, 1, 1, 'white'), (9, 13, 2, 1, 'blush'), (15, 13, 2, 1, 'blush'), (13, 14, 2, 1, 'mouth')],
    (0.38, 'shut'): [(10, 11, 2, 1, 'eye'), (14, 11, 2, 1, 'eye'), (9, 13, 2, 1, 'blush'), (15, 13, 2, 1, 'blush'), (13, 14, 2, 1, 'mouth')],
    (0.38, 'happy'): [(10, 10, 2, 1, 'eye'), (14, 10, 2, 1, 'eye'), (9, 13, 2, 1, 'blush'), (15, 13, 2, 1, 'blush'), (12, 13, 3, 2, 'mouth')],
    (0.38, 'tired'): [(10, 12, 2, 1, 'eye'), (14, 12, 2, 1, 'eye'), (13, 14, 2, 1, 'mouth'), (18, 9, 1, 2, 'sky')],
    (0.39, 'open'): [(10, 10, 2, 3, 'eye'), (10, 10, 1, 1, 'white'), (15, 10, 2, 3, 'eye'), (15, 10, 1, 1, 'white'), (9, 13, 2, 1, 'blush'), (16, 13, 2, 1, 'blush'), (14, 14, 2, 1, 'mouth')],
    (0.39, 'shut'): [(10, 11, 2, 1, 'eye'), (15, 11, 2, 1, 'eye'), (9, 13, 2, 1, 'blush'), (16, 13, 2, 1, 'blush'), (14, 14, 2, 1, 'mouth')],
    (0.39, 'happy'): [(10, 10, 2, 1, 'eye'), (15, 10, 2, 1, 'eye'), (9, 13, 2, 1, 'blush'), (16, 13, 2, 1, 'blush'), (13, 13, 3, 2, 'mouth')],
    (0.39, 'tired'): [(10, 12, 2, 1, 'eye'), (15, 12, 2, 1, 'eye'), (14, 14, 2, 1, 'mouth'), (19, 9, 1, 2, 'sky')],
    (0.4, 'open'): [(10, 11, 2, 3, 'eye'), (10, 11, 1, 1, 'white'), (15, 11, 2, 3, 'eye'), (15, 11, 1, 1, 'white'), (9, 14, 2, 1, 'blush'), (16, 14, 2, 1, 'blush'), (14, 15, 2, 1, 'mouth')],
    (0.4, 'shut'): [(10, 12, 2, 1, 'eye'), (15, 12, 2, 1, 'eye'), (9, 14, 2, 1, 'blush'), (16, 14, 2, 1, 'blush'), (14, 15, 2, 1, 'mouth')],
    (0.4, 'happy'): [(10, 11, 2, 1, 'eye'), (15, 11, 2, 1, 'eye'), (9, 14, 2, 1, 'blush'), (16, 14, 2, 1, 'blush'), (13, 14, 3, 2, 'mouth')],
    (0.4, 'tired'): [(10, 13, 2, 1, 'eye'), (15, 13, 2, 1, 'eye'), (14, 15, 2, 1, 'mouth'), (19, 10, 1, 2, 'sky')],
}
SIZES = (0.33, 0.34, 0.35, 0.36, 0.37, 0.38, 0.39, 0.40)
MOODS = ("open", "shut", "happy", "tired")


def calls_of(function, s: float, mood: str) -> list:
    calls = []
    function(lambda *args: calls.append(args), s, 10, 0, mood)
    return calls


def grid(calls: list) -> dict:
    """찍기 목록을 칸판 {(x, y): 색}으로(뒤에 찍은 것이 앞을 덮는다)."""
    cells = {}
    for x, y, w, h, color in calls:
        for dx in range(w):
            for dy in range(h):
                cells[(x + dx, y + dy)] = color
    return cells


def eye_widths(cells: dict) -> list:
    """눈 색 칸을 가로로 이어진 덩어리로 나눈 덩어리마다의 폭(왼쪽부터)."""
    columns = sorted({x for (x, _y), color in cells.items() if color == "eye"})
    widths, run = [], 0
    for index, x in enumerate(columns):
        run = run + 1 if index and x == columns[index - 1] + 1 else 1
        if index + 1 == len(columns) or columns[index + 1] != x + 1:
            widths.append(run)
    return widths


def test_default_face_draws_exactly_what_the_reference_face_drew():
    default = face.make()
    for (s, mood), expected in REFERENCE_FACE.items():
        assert calls_of(default, s, mood) == expected, (s, mood)


def test_climate_face_is_the_default_face():
    from tools.ministry_fighter_art.looks import climate
    for (s, mood), expected in REFERENCE_FACE.items():
        assert calls_of(climate.face, s, mood) == expected, (s, mood)


@pytest.mark.parametrize("eye", face.EYES)
def test_every_face_variant_keeps_both_eyes_the_same_width(eye):
    made = face.make(eye=eye, brow="angry", mouth="smile", nose=True, wrinkle=True)
    for s in SIZES:
        for mood in MOODS:
            widths = eye_widths(grid(calls_of(made, s, mood)))
            assert len(widths) == 2 and widths[0] == widths[1], (eye, s, mood, widths)


@pytest.mark.parametrize("mood", MOODS)
def test_eyewear_draws_what_it_promises(mood):
    for s in (0.33, 0.36, 0.40):
        glasses = grid(calls_of(face.make(eyewear="glasses"), s, mood))
        frame = {cell for cell, color in glasses.items() if color == "frame"}
        eyes = {cell for cell, color in glasses.items() if color == "eye"}
        assert len(eye_widths(glasses)) == 2 and frame, (s, mood)         # 눈이 보이고 테가 있다
        assert all(any((x + dx, y + dy) in frame for dx in (-1, 0, 1) for dy in (-1, 0, 1))
                   for x, y in eyes), (s, mood)                            # 테가 눈을 두른다
        shades = grid(calls_of(face.make(eyewear="sunglasses"), s, mood))
        assert "eye" not in shades.values(), (s, mood)                     # 알이 눈을 덮는다
        bare = grid(calls_of(face.make(), s, mood))
        lenses = {cell for cell, color in shades.items() if color in ("lens", "white")}   # 알과 그 위 윤기
        assert "lens" in shades.values(), (s, mood)
        assert {cell for cell, color in bare.items() if color == "eye"} <= lenses, (s, mood)   # 두 눈 자리가 알(lens)
        patch = grid(calls_of(face.make(eyewear="eyepatch"), s, mood))
        assert len(eye_widths(patch)) == 1, (s, mood)                      # 앞쪽 눈 하나만 덮는다


def test_a_face_remembers_its_choices():
    made = face.make(eye="big", brow="thin", mouth="small", eyewear="glasses")
    assert (made.eye, made.brow, made.mouth, made.eyewear) == ("big", "thin", "small", "glasses")
    plain = face.make()
    assert (plain.eye, plain.brow, plain.mouth, plain.eyewear) == ("tall", None, "flat", None)


def test_every_look_uses_a_made_face_and_eyewear_is_worn_once_at_most():
    """몸 다양화 설계 5.4: 안경·선글라스·안대는 명단 전체에서 각각 한 명 이하(두 명이 겹치면 이상하다, 사용자 2026-11-14)."""
    worn = []
    for identity, source in sheet.CHARACTERS.items():
        assert hasattr(source.look.face, "eyewear"), identity           # face.make로 만든 얼굴이다
        if source.look.face.eyewear is not None:
            worn.append(source.look.face.eyewear)
    assert len(worn) == len(set(worn)), worn


@pytest.mark.parametrize("changes", [{"eye": "huge"}, {"brow": "wavy"}, {"mouth": "open"}, {"eyewear": "mask"}])
def test_unknown_face_values_are_refused(changes):
    with pytest.raises(ValueError):
        face.make(**changes)
