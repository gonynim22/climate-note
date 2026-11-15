"""게임 저장 내용(설계 9절). Qt·파일·시계를 쓰지 않는다(파일은 savefile.py).

    {"edition": 2026, "level": "normal", "home": null, "endings": [], "bosses_open": false,
     "tournament": null 또는 {team, opponents, stage, beaten, arenas}}

- bosses_open(진화 보스 설계 9·13절): 보스 회전이 있는 대회를 처음 우승하면 참. 연습에서 보스를 고를 수 있다. 없는
  저장은 닫힘이고, 참·거짓이 아니면 모양이 틀린 저장이다.

- home(우리 기관)·endings(본 엔딩)는 5단계에서 채운다. 지금은 모양만 지킨다.
- 대전 도중의 체력·위치는 저장하지 않는다: 저장한 대회는 지금 상대 팀의 남은 사람(진 겨루기에서 이긴 사람 다음)부터
  다시 시작한다. beaten이 없는 저장은 첫 사람부터다.
- 모양이 틀리면 ProgressError(읽지 못한 저장과 같다). 대회의 캐릭터가 명단에 없거나 판 연도가 다르거나 보스 회전이 지금
  연도판의 보스 차례와 다르면(진화 보스 전의 다섯 판 저장 포함, 진화 보스 설계 13절) 대회만 버리고 나머지(난이도 등)는
  이어 간다. 어떤 옛 저장도 시작을 막지 않는다.
"""
from dataclasses import dataclass

from ministry_fighter import tournament
from ministry_fighter.cpu import LEVELS
from ministry_fighter.tournament import TEAM_STAGES, Tournament, TournamentError


class ProgressError(ValueError):
    """저장 내용의 모양이 맞지 않는다."""


@dataclass(frozen=True)
class Progress:
    level: str = "normal"
    home: str | None = None
    endings: tuple = ()
    tournament: Tournament | None = None
    bosses_open: bool = False


def to_dict(p: Progress, year: int) -> dict:
    return {"edition": year, "level": p.level, "home": p.home, "endings": list(p.endings), "bosses_open": p.bosses_open,
            "tournament": None if p.tournament is None else tournament.to_dict(p.tournament)}


def from_dict(raw, roster: tuple, year: int, bosses: tuple = ()) -> tuple:
    """(Progress, 대회를 버렸는가). 모양이 틀리면 ProgressError. bosses는 지금 연도판의 보스 차례다."""
    if not isinstance(raw, dict):
        raise ProgressError("저장 내용 형식이 맞지 않습니다")
    edition, level, home, endings = raw.get("edition"), raw.get("level"), raw.get("home"), raw.get("endings")
    if not (isinstance(edition, int) and not isinstance(edition, bool)):
        raise ProgressError("판 연도가 맞지 않습니다")
    if level not in LEVELS:
        raise ProgressError("난이도가 맞지 않습니다")
    if home is not None and not (isinstance(home, str) and home):
        raise ProgressError("우리 기관이 맞지 않습니다")
    if not (isinstance(endings, list) and all(isinstance(item, str) and item for item in endings)):
        raise ProgressError("본 엔딩 목록이 맞지 않습니다")
    opened = raw.get("bosses_open", False)
    if not isinstance(opened, bool):
        raise ProgressError("보스 열림이 맞지 않습니다")
    saved, dropped = None, False
    if raw.get("tournament") is not None:
        try:
            saved = tournament.from_dict(raw["tournament"])
        except TournamentError as error:
            raise ProgressError(str(error)) from error
        rivals = {ident for team in saved.opponents[:TEAM_STAGES] for ident in team}
        same_bosses = saved.opponents[TEAM_STAGES:] == tuple((boss,) for boss in bosses)
        if edition != year or not same_bosses or not (set(saved.team) | rivals) <= set(roster):
            saved, dropped = None, True
    return Progress(level, home, tuple(endings), saved, opened), dropped
