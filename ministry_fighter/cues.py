"""정부대전 화면별 곡 고르기(음악 설계 4절 표). 게임 상태(mode·arena·result)를 읽기만 하는 순수 함수다(Qt 없음).

- 바깥 화면은 관공서 익살 곡(제목·팀 짜기·이김·짐·우승), 대전·대진 소개·보스 진화는 열혈 곡.
- 겨루는 화면(fight·paused·movelist)은 지금 판 무대의 곡이고, 멈춤 메뉴·기술표에서는 일시정지했다가 이어 간다(ducked).
- 엔딩 크레딧 중간의 2027 예고 동안에도 엔딩 곡을 일시정지했다가 크레딧이 다시 굴러가면 이어 간다(계획 2026-11-19).
  그동안 작은 예고 곡(TEASER_TRACK)을 덮는 곡으로 따로 튼다(cover_for, 2026-11-19 사용자 '멈춘 구간이 어색하다').
- 대진 소개·보스 진화 동안에는 곧 나올 무대 곡을 미리 굽도록 알려 준다(upcoming_for).
"""
TEASER_TRACK = "teaser"           # 덮는 곡: 엔딩 곡이 멈춘 2027 예고 동안 두 번째 재생기로 한 번 튼다
TRACKS = ("title", "pick", "versus", "evolve", "stage_assembly", "stage_sejong", "stage_parade", "stage_river",
          "stage_gym", "stage_cyber", "win", "lose", "ending", TEASER_TRACK)
STAGES = ("assembly", "sejong", "parade", "river", "gym", "cyber")
_FIGHTING = ("fight", "paused", "movelist")
MODES = {
    "opening": "title", "title": "title", "confirm_new": "title", "notice": "title", "unlocked": "title",
    "endings": "title", "pick": "pick", "prologue": "pick", "versus": "versus", "evolve": "evolve", "ending": "ending",
    "champion": "ending", "result": None, "fight": None, "paused": None, "movelist": None,
}


def _stage(arena) -> str | None:
    return f"stage_{arena}" if arena in STAGES else None


def track_for(game) -> str | None:
    """지금 화면의 곡 id. 곡이 없으면(무대를 모르는 판 등) None."""
    if game.mode in _FIGHTING:
        return _stage(game.arena)
    if game.mode == "result":
        return "win" if game.result == "win" else "lose"
    return MODES.get(game.mode)


def on_hold(game) -> bool:
    """엔딩 Esc 확인 창이 떠 있다: 엔딩 곡·예고 곡을 다 멈춘다(창이 들리지 않을 때와 같다, 손질 다섯 설계 10절)."""
    return game.mode == "ending" and bool(getattr(game, "ending_asking", False))


def ducked(game) -> bool:
    """멈춤 메뉴·기술표: 무대 곡을 일시정지했다가 돌아오면 이어 간다(소리 크기를 줄이지 않는다, 최종 검토 I1).
    엔딩의 2027 예고 구간(ending.teaser_span, 엔딩 시계)도 같다."""
    return game.mode in ("paused", "movelist") or _in_teaser(game)


def cover_for(game) -> str | None:
    """엔딩 곡이 멈춘 2027 예고 동안 따로 트는 덮는 곡(그 밖에는 None)."""
    return TEASER_TRACK if _in_teaser(game) else None


def upcoming_for(game) -> str | None:
    """대진 소개·보스 진화 동안 곧 나올 무대 곡, 예고가 있는 엔딩 동안 예고 곡(미리 굽는다)."""
    if game.mode in ("versus", "evolve"):
        return _stage(game.arena)
    story = getattr(game, "ending", None)
    return TEASER_TRACK if game.mode == "ending" and story is not None and story.teaser is not None else None


def _in_teaser(game) -> bool:
    story = getattr(game, "ending", None)
    span = story.teaser_span() if game.mode == "ending" and story is not None else None
    return span is not None and span[0] <= game.clock < span[1]
