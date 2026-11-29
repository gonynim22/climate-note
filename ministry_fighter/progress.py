"""게임 저장 내용(설계 9절). Qt·파일·시계를 쓰지 않는다(파일은 savefile.py).

    {"edition": 2026, "level": "normal", "home": null, "endings": [], "bosses_open": false, "unlock_notice": false,
     "music": true, "sfx": true, "tournament": null 또는 {team, opponents, stage, beaten, arenas}}

- bosses_open(진화 보스 설계 9·13절): 보스 회전이 있는 대회를 처음 우승하면 참. 연습에서 보스를 고를 수 있다. 없는
  저장은 닫힘이고, 참·거짓이 아니면 모양이 틀린 저장이다.

- unlock_notice(엔딩 설계 7.4): 보스가 처음 열린 우승 뒤 '숨은 캐릭터가 열렸습니다' 알림을 아직 보이지 않았으면 참.
  엔딩 도중 창을 닫거나 앱을 꺼도 다음에 오프닝 뒤 한 번 보인다. 없는 저장은 거짓, 참·거짓이 아니면 모양이 틀린 저장이다.

- music(음악 설계 8절): 음악 켬. 없는 저장은 켬이다. 참·거짓이 아니면 켬으로 보고 나머지는 그대로 읽는다(다른 키와 달리
  저장 전체를 틀린 저장으로 돌리지 않는다: 소리 설정 하나 때문에 진행을 새로 시작하라고 묻지 않는다). 옛 판은 모르는 키를
  읽지 않으므로 새 저장을 읽어도 깨지지 않는다.
- sfx(효과음 설계 4.1절, 2026-11-20): 효과음 켬. music과 같은 규칙이다(없으면 켬, 참·거짓이 아니면 켬, 나머지는 그대로 읽는다).
- keys(조작키 바꾸기 설계 5절, 2026-11-27): 동작 → Windows 가상 키 코드. 없거나 하나라도 틀리면 여덟 모두 기본 배치(keymap.normalize).
- endings(엔딩 설계 7.2): 엔딩을 본 주장 식별자들(본 차례). 지금 명단·엔딩 자료에 없는 식별자도 읽는다(엔딩 모음이
  세지 않을 뿐). home(우리 기관)은 명단 식별자이거나 None(고르지 않음)이다. 게임은 2026-11-18부터 이 값을 쓰지 않지만
  (우리 기관 고르기를 없앴다) 저장에서 지우지 않는다: 명단 식별자는 읽은 대로 다시 쓴다(옛 판으로 돌아가도 그대로).
  예전의 HOME_NONE("none", '고르지 않음' 칸, 2026-11-18에 없앴다)과 이 판 명단에 없는 식별자는 None으로 읽는다(옛 저장도
  그대로 열린다).
  명단에 없는 식별자는 None으로 읽는다(시작을 막지 않는다).
- 대전 도중의 체력·위치는 저장하지 않는다: 저장한 대회는 지금 상대 팀의 남은 사람(진 겨루기에서 이긴 사람 다음)부터
  다시 시작한다. beaten이 없는 저장은 첫 사람부터다.
- 모양이 틀리면 ProgressError(읽지 못한 저장과 같다). 대회의 캐릭터가 명단에 없거나 판 연도가 다르거나 보스 회전이 지금
  연도판의 보스 차례와 다르면(진화 보스 전의 다섯 판 저장 포함, 진화 보스 설계 13절) 대회만 버리고 나머지(난이도 등)는
  이어 간다. 어떤 옛 저장도 시작을 막지 않는다.
"""
from dataclasses import dataclass, replace

from ministry_fighter import keymap, tournament
from ministry_fighter.cpu import LEVELS
from ministry_fighter.tournament import Tournament, TournamentError


HOME_NONE = "none"      # 예전 우리 기관 `고르지 않음`(2026-11-18에 없앴다). 옛 저장에 있으면 None으로 읽는다


class ProgressError(ValueError):
    """저장 내용의 모양이 맞지 않는다."""


@dataclass(frozen=True)
class Progress:
    level: str = "normal"
    home: str | None = None
    endings: tuple = ()
    tournament: Tournament | None = None
    bosses_open: bool = False
    unlock_notice: bool = False
    music: bool = True
    sfx: bool = True
    keys: tuple = keymap.DEFAULT             # 조작키(조작키 바꾸기 설계 5절, 없거나 틀리면 기본 배치)


def to_dict(p: Progress, year: int) -> dict:
    return {"edition": year, "level": p.level, "home": p.home, "endings": list(p.endings), "bosses_open": p.bosses_open,
            "unlock_notice": p.unlock_notice, "music": p.music, "sfx": p.sfx, "keys": keymap.as_dict(p.keys),
            "tournament": None if p.tournament is None else tournament.to_dict(p.tournament)}


def with_ending(p: Progress, captain: str) -> Progress:
    """본 엔딩에 captain을 더한다(이미 있으면 그대로)."""
    return p if captain in p.endings else replace(p, endings=p.endings + (captain,))


def from_dict(raw, roster: tuple, year: int, bosses: tuple = ()) -> tuple:
    """(Progress, 대회를 버렸는가). 모양이 틀리면 ProgressError. bosses는 지금 연도판의 보스 차례다."""
    if not isinstance(raw, dict):
        raise ProgressError("저장 내용 형식이 맞지 않습니다")
    edition, level, home, endings = raw.get("edition"), raw.get("level"), raw.get("home"), raw.get("endings")
    if not (isinstance(edition, int) and not isinstance(edition, bool)):
        raise ProgressError("판 연도가 맞지 않습니다")
    if not (isinstance(level, str) and level in LEVELS):
        raise ProgressError("난이도가 맞지 않습니다")
    if home is not None and not (isinstance(home, str) and home):
        raise ProgressError("우리 기관이 맞지 않습니다")
    if not (isinstance(endings, list) and all(isinstance(item, str) and item for item in endings)):
        raise ProgressError("본 엔딩 목록이 맞지 않습니다")
    opened = raw.get("bosses_open", False)
    if not isinstance(opened, bool):
        raise ProgressError("보스 열림이 맞지 않습니다")
    notice = raw.get("unlock_notice", False)
    if not isinstance(notice, bool):
        raise ProgressError("보스 열림 알림이 맞지 않습니다")
    saved, dropped = None, False
    if raw.get("tournament") is not None:
        try:
            saved = tournament.from_dict(raw["tournament"])
        except TournamentError as error:
            raise ProgressError(str(error)) from error
        rivals = {ident for team in saved.opponents[:saved.team_stages] for ident in team}
        same_bosses = saved.opponents[saved.team_stages:] == tuple((boss,) for boss in bosses)
        if edition != year or not same_bosses or not (set(saved.team) | rivals) <= set(roster):
            saved, dropped = None, True
    if home is not None and home not in roster:      # HOME_NONE(예전 고르지 않음)도 여기서 None이 된다
        home = None                          # 이 판 명단에 없는 우리 기관(연도판에서 이름이 바뀐 부처)은 고르지 않은 것으로
    endings = tuple(dict.fromkeys(endings))  # 손으로 고쳐 같은 엔딩이 두 번 든 저장도 한 번만 센다(본 차례 그대로)
    music = raw.get("music", True)
    if not isinstance(music, bool):
        music = True                         # 음악 값만 틀렸으면 켬으로 본다(진행은 그대로, 음악 설계 8절)
    sfx = raw.get("sfx", True)
    if not isinstance(sfx, bool):
        sfx = True                           # 효과음 값만 틀렸으면 켬으로 본다(진행은 그대로, 효과음 설계 4.1절)
    keys = keymap.normalize(raw.get("keys"))   # 없거나 틀리면 여덟 모두 기본 배치(진행은 그대로, 조작키 설계 5절)
    return Progress(level, home, endings, saved, opened, notice, music, sfx, keys), dropped
