"""게임 저장 내용(설계 9절). Qt·파일·시계를 쓰지 않는다(파일은 savefile.py).

    {"edition": 2026, "level": "normal", "home": null, "endings": [],
     "tournament": null 또는 {team, opponents, stage, beaten}}

- home(우리 기관)·endings(본 엔딩)는 5단계에서 채운다. 지금은 모양만 지킨다.
- 대전 도중의 체력·위치는 저장하지 않는다: 저장한 대회는 지금 상대 팀의 남은 사람(진 겨루기에서 이긴 사람 다음)부터
  다시 시작한다. beaten이 없는 저장은 첫 사람부터다.
- 모양이 틀리면 ProgressError(읽지 못한 저장과 같다). 대회의 캐릭터가 명단에 없거나 판 연도가 다르면 대회만 버리고
  나머지(난이도 등)는 이어 간다(연도판이 바뀐 뒤의 저장).
"""
from dataclasses import dataclass

from ministry_fighter import tournament
from ministry_fighter.cpu import LEVELS
from ministry_fighter.tournament import Tournament, TournamentError


class ProgressError(ValueError):
    """저장 내용의 모양이 맞지 않는다."""


@dataclass(frozen=True)
class Progress:
    level: str = "normal"
    home: str | None = None
    endings: tuple = ()
    tournament: Tournament | None = None


def to_dict(p: Progress, year: int) -> dict:
    return {"edition": year, "level": p.level, "home": p.home, "endings": list(p.endings),
            "tournament": None if p.tournament is None else tournament.to_dict(p.tournament)}


def from_dict(raw, roster: tuple, year: int) -> tuple:
    """(Progress, 대회를 버렸는가). 모양이 틀리면 ProgressError."""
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
    saved, dropped = None, False
    if raw.get("tournament") is not None:
        try:
            saved = tournament.from_dict(raw["tournament"])
        except TournamentError as error:
            raise ProgressError(str(error)) from error
        idents = set(saved.team) | {ident for team in saved.opponents for ident in team}
        if edition != year or not idents <= set(roster):
            saved, dropped = None, True
    return Progress(level, home, tuple(endings), saved), dropped
