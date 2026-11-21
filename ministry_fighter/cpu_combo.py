"""컴퓨터 상대가 쓰는 콤보 순서표(콤보 설계 14절, 2026-11-21). cpu.py가 읽고, 개발 도구 tools/dev_ministry_fighter_combo.py도
같은 표를 읽는다(같은 값이 두 곳에 있지 않게). Qt·시계·주사위를 쓰지 않는 자료뿐이다.

- 단계 꼴은 도구와 같다: ("normal", 동작 이름) · ("launch",) · ("command", 커맨드, 단추들).
- 보통 컴퓨터는 chain(약 → 강 → 끝 특수기)을 CHAIN_DELAYS로, 어려움 컴퓨터는 route(보기 콤보)를 ROUTE_DELAYS로 친다.
  기다림은 '앞 단계가 맞은 뒤 다음 단계 입력을 시작할 때까지의 틱'이다(첫 칸은 0, 도구 play()와 같은 뜻).
- 값은 같은 캐릭터끼리 맞닿은 판에서 잰 것이다. 띄우는 값·기본기 자료·피해 보정을 바꾸면
  `python tools/dev_ministry_fighter_combo.py --table`로 다시 찍어 고친다(tests/test_ministry_fighter_combo.py가 알린다).
"""

LIGHT = ("normal", "stand_main_light")
SUB_LIGHT = ("normal", "stand_sub_light")
HEAVY = ("normal", "stand_main_heavy")
LAUNCH_STEP = ("launch",)       # 올려치기 →↓→ + 강을 이른 꼴로 넣는다: 앞 동작이 나오자마자 → 톡, ↓ 를 쥐고, 맞은 뒤 → + 강
EARLY_TAP = 2                   # 이른 꼴: 앞 동작이 나온 뒤 → 를 톡 치는 틱(그 뒤는 ↓ 를 쥔다)

# 보기 콤보를 끝내는 특수기 커맨드(강 판). 뜬 상대에게 약 → 강 뒤에 닿는 것(둘째 묶음 2026-11-21, 기후부·국방부는 첫 묶음).
# 땅에서 약 → 강 뒤에도 22명 모두 이어진다(보통의 사슬, 셋째 묶음 실측)
ENDER = {"climate": "qcb", "defense": "qcf",
         "budget": "qcf", "finance": "qcb", "science": "qcf", "education": "qcf", "foreign": "qcb", "unification": "qcb",
         "justice": "qcf", "interior": "qcf", "veterans": "qcf", "culture": "qcf", "agriculture": "qcb",
         "industry": "qcf", "welfare": "qcf", "labor": "qcb", "family": "qcb", "land": "qcf", "ocean": "qcb",
         "sme": "qcb", "boss_finance": "qcb", "boss_budget": "qcf"}
# 뜬 상대에게 약 → 강 뒤로는 특수기가 닿지 않거나(재경·통일·보훈) 3틱뿐인(문체) 넷: 보기 콤보에서 강을 빼고 약 → 특수기로 끝낸다
SHORT = frozenset({"finance", "unification", "veterans", "culture"})

# 보통의 사슬: 약 → (맞은 뒤 2틱) 강 → (맞은 뒤 0틱) 끝 특수기. 약 → 강은 22명 모두 맞은 뒤 0~5틱, 강 → 끝 특수기는 0~1틱이
# 공통으로 이어진다(2026-11-21 실측, 과기·행안·진화 기획처가 0~1틱으로 가장 좁다)
CHAIN_DELAYS = (0, 2, 0)

# 어려움의 보기 콤보: 단계마다 누를 수 있는 구간의 가운데(도구 _search, 2026-11-21). 넷째 칸은 뜬 상대가 내려오기를 기다린다
_USUAL = (0, 6, 3, 33, 9, 4)
ROUTE_DELAYS = {
    "budget": _USUAL, "science": _USUAL, "justice": _USUAL, "interior": _USUAL, "agriculture": _USUAL,
    "industry": _USUAL, "climate": _USUAL, "land": _USUAL, "ocean": _USUAL,
    "education": (0, 6, 3, 33, 9, 5), "foreign": (0, 6, 3, 34, 12, 4), "defense": (0, 6, 3, 33, 15, 5),
    "welfare": (0, 6, 3, 35, 12, 7), "labor": (0, 6, 3, 34, 12, 7), "family": (0, 6, 3, 35, 9, 4),
    "sme": (0, 6, 3, 33, 8, 4),
    "boss_finance": (0, 6, 3, 29, 14, 4), "boss_budget": (0, 6, 3, 29, 14, 4),
    "finance": (0, 6, 3, 33, 11), "unification": (0, 6, 3, 35, 9), "veterans": (0, 6, 3, 35, 8),
    "culture": (0, 6, 3, 34, 8),
}

# 콤보를 시작하는 가장 먼 사이(도트, 두 사람 중심 사이): 맞닿은 14도트부터 이 거리까지는 표의 틱으로 끝까지 맞는다(도구
# start_limit, 2026-11-21). 더 멀면 어려움도 사슬로, 사슬 거리보다 멀면 콤보로 치지 않는다(코드 검토: 약이 닿기만 하면 시작해
# 실제 어려움 판의 60%가 둘째 단계 약에서 빗나갔다). 표의 틱이나 기본기 자료를 바꾸면 --table로 함께 다시 찍는다
ROUTE_GAP = {"budget": 18, "finance": 17, "science": 18, "education": 18, "foreign": 15, "unification": 15,
             "justice": 16, "defense": 14, "interior": 18, "veterans": 16, "culture": 16, "agriculture": 15,
             "industry": 18, "welfare": 16, "climate": 18, "labor": 17, "family": 15, "land": 20, "ocean": 18,
             "sme": 14, "boss_finance": 23, "boss_budget": 23}
CHAIN_GAP = {"budget": 29, "finance": 22, "science": 21, "education": 28, "foreign": 19, "unification": 19,
             "justice": 21, "defense": 18, "interior": 24, "veterans": 17, "culture": 20, "agriculture": 24,
             "industry": 29, "welfare": 17, "climate": 29, "labor": 21, "family": 19, "land": 32, "ocean": 29,
             "sme": 19, "boss_finance": 37, "boss_budget": 32}


def ender_step(who: str) -> tuple:
    """끝 특수기 단계(강 판)."""
    return ("command", ENDER[who], ("main_heavy",))


def route(who: str, launch: tuple = LAUNCH_STEP) -> tuple:
    """보기 콤보(설계 2절): 약 → 약 → 올려치기 → (뜸) → 약 → 강 → 특수기. SHORT의 넷은 강을 뺀다(다섯 단계).
    launch는 올려치기를 넣는 꼴이다(도구는 앞 단계가 맞은 뒤에야 모두 넣는 꼴도 잰다)."""
    middle = (LIGHT,) + (() if who in SHORT else (HEAVY,))
    return (LIGHT, SUB_LIGHT, launch, *middle, ender_step(who))


def chain(who: str) -> tuple:
    """보통의 사슬: 약 → 강 → 끝 특수기."""
    return (LIGHT, HEAVY, ender_step(who))
