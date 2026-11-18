"""정부대전 화면별 곡 고르기(음악 설계 4절 표). 게임 상태(mode·arena·result)를 읽기만 하는 순수 함수다(Qt 없음).

- 바깥 화면은 관공서 익살 곡(제목·팀 짜기·이김·짐·우승), 대전·대진 소개·보스 진화는 열혈 곡.
- 겨루는 화면(fight·paused·movelist)은 지금 판 무대의 곡이고, 멈춤 메뉴·기술표에서는 일시정지했다가 이어 간다(ducked).
- 엔딩 크레딧 중간의 2027 예고 동안에도 엔딩 곡을 일시정지했다가 크레딧이 다시 굴러가면 이어 간다(계획 2026-11-19).
- 대진 소개·보스 진화 동안에는 곧 나올 무대 곡을 미리 굽도록 알려 준다(upcoming_for).
"""
TRACKS = ("title", "pick", "versus", "evolve", "stage_assembly", "stage_sejong", "stage_parade", "stage_river",
          "stage_gym", "stage_cyber", "win", "lose", "ending")
STAGES = ("assembly", "sejong", "parade", "river", "gym", "cyber")
_FIGHTING = ("fight", "paused", "movelist")
MODES = {
    "opening": "title", "title": "title", "confirm_new": "title", "notice": "title", "unlocked": "title",
    "endings": "title", "pick": "pick", "versus": "versus", "evolve": "evolve", "ending": "ending",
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


def ducked(game) -> bool:
    """멈춤 메뉴·기술표: 무대 곡을 일시정지했다가 돌아오면 이어 간다(소리 크기를 줄이지 않는다, 최종 검토 I1).
    엔딩의 2027 예고 구간(ending.teaser_span, 엔딩 시계)도 같다."""
    if game.mode in ("paused", "movelist"):
        return True
    story = getattr(game, "ending", None)
    span = story.teaser_span() if game.mode == "ending" and story is not None else None
    return span is not None and span[0] <= game.clock < span[1]


def upcoming_for(game) -> str | None:
    """대진 소개·보스 진화 동안 곧 나올 무대 곡(미리 굽는다)."""
    return _stage(game.arena) if game.mode in ("versus", "evolve") else None
