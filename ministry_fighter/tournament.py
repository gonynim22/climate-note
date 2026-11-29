"""대회 진행(설계 3절, 진화 보스 설계 5절). Qt·시계를 쓰지 않는다. 난수는 주입한 주사위(randbelow)만 쓴다.

- 내 팀 세 명(첫째가 주장). 새 대회의 1~4회전(TEAM_STAGES, 4판 대회 설계 2026-11-26)은 명단 전체(기획처·재경부의 보통
  모습 포함)에서 내 팀에 없는 캐릭터를 섞어 한 대회 안에서 겹치지 않게 뽑은 세 명 팀이다. 모자라면 명단 전체로 다시 채우고,
  그래도 모자라면 한 팀 안에서도 겹친다(캐릭터가 모자란 동안. 설계 14절 3단계).
- 그 뒤 보스마다 한 회전: 상대가 보스 혼자인 3:1(중간 보스, 최종 보스). 내 팀에 바탕 캐릭터가 있어도 나온다.
  보스 자료가 없는 연도판은 네 판이다(대회 길이 = 상대 목록 길이).
- 몇 회전이 세 명 팀인지는 상수가 아니라 대회 자신(team_stages, 앞에서부터 세 명짜리 상대의 수)에게 묻는다. 2026-11-26 전의
  저장은 세 명 팀 다섯이라 저장된 모양대로 5회전까지 일반, 그 뒤 보스로 끝까지 간다(SAVED_TEAM_STAGES).
- 이기면 다음 상대, 지면 같은 상대와 다시 겨룬다. 다시 겨루기 전에 순서를 바꿀 수 있다(자리 번호로).
- 진 겨루기 이어 하기(2026-11-14 사용자 결정): 진(비긴) 겨루기에서 쓰러뜨린 상대는 다시 나오지 않는다(beaten, 상대 팀
  앞에서부터 센 수). 다시 겨룰 때 상대 팀의 남은 사람(remaining)이 체력·기력 가득으로 나오고 내 팀은 세 명 모두 나온다.
  마지막 사람은 늘 남는다(다 쓰러뜨린 무승부여도. 보스 회전은 늘 보스부터). 끝나지 않은 겨루기는 세지 않는다.
- 회전마다 무대(무대 설계 9절): 상대 팀을 다 뽑은 뒤 연도판의 regular 무대를 섞어 세 명 팀 회전에 차례로(적으면 되풀이),
  보스 회전에 보스전 무대를 둔다. 무대가 없던 저장·모르는 무대는 막지 않고 회전 번호로 정한다(arena_of).
"""
from dataclasses import dataclass, replace

from ministry_fighter.team import TEAM_SIZE

TEAM_STAGES = 4          # 새 대회가 세 명 팀과 겨루는 회전 수(1~4회전, 4판 대회 설계 2026-11-26. 그 전은 5)
SAVED_TEAM_STAGES = (4, 5)   # 저장에서 받는 세 명 팀 회전 수(5는 2026-11-26 전의 대회, 그대로 끝까지 간다)
MAX_BOSSES = 2           # 보스 회전 수의 상한(중간 보스·최종 보스)


class TournamentError(ValueError):
    """저장한 대회의 모양이 맞지 않는다."""


@dataclass(frozen=True)
class Tournament:
    team: tuple                          # 내 팀(첫째가 주장)
    opponents: tuple                     # 세 명 팀 회전(새 대회 넷, 옛 저장 다섯), 이어서 보스마다 (보스,)
    stage: int = 0                       # 지금 겨루는 상대(0부터)
    beaten: int = 0                      # 지금 상대 팀에서 진 겨루기들로 이미 쓰러뜨린 사람 수(앞에서부터)
    arenas: tuple = ()                   # 회전마다 무대 식별자(상대 수만큼). 비면 회전 번호로 정한다

    @property
    def stages(self) -> int:
        return len(self.opponents)

    @property
    def opponent(self) -> tuple:
        return self.opponents[self.stage]

    @property
    def remaining(self) -> tuple:
        """다음 겨루기에 나올 상대 팀 사람들."""
        return self.opponent[self.beaten:]

    @property
    def team_stages(self) -> int:
        """세 명 팀 회전 수: 앞에서부터 세 명짜리 상대의 수(새 대회 넷, 2026-11-26 전 저장 다섯)."""
        count = 0
        for team in self.opponents:
            if len(team) != TEAM_SIZE:
                break
            count += 1
        return count

    @property
    def is_boss(self) -> bool:
        """보스 회전(세 명 팀 회전 뒤, 상대가 보스 혼자)인가."""
        return self.stage >= self.team_stages

    @property
    def finished(self) -> bool:
        return self.stage >= self.stages

    def won(self) -> "Tournament":
        return replace(self, stage=self.stage + 1, beaten=0)

    def lost(self, knocked_out: int) -> "Tournament":
        """진(비긴) 겨루기를 넣는다. knocked_out은 그 겨루기를 마쳤을 때 상대 팀에서 나간 사람 수(앞서 이긴 사람 포함)다."""
        return replace(self, beaten=min(len(self.opponent) - 1, max(self.beaten, knocked_out)))

    def reordered(self, order: tuple) -> "Tournament":
        """order는 자리 번호의 순열이다(같은 캐릭터가 둘이어도 자리로 가른다)."""
        if sorted(order) != list(range(len(self.team))):
            raise ValueError(f"순서가 맞지 않습니다: {order}")
        return replace(self, team=tuple(self.team[index] for index in order))


def repeats_allowed(roster: tuple) -> bool:
    """한 팀에 같은 캐릭터를 넣어도 되는가: 명단이 한 팀보다 적을 때만."""
    return len(roster) < TEAM_SIZE


def _shuffled(items, dice) -> list:
    items = list(items)
    for index in range(len(items) - 1, 0, -1):          # 피셔-예이츠
        other = dice.randbelow(index + 1)
        items[index], items[other] = items[other], items[index]
    return items


def _draw(pool: list, regular: tuple, members: list, dice) -> str:
    """pool에서 이 팀에 아직 없는 캐릭터를 꺼낸다. 모자라면 명단 전체로 다시 채운다(그래도 없으면 겹친다)."""
    for attempt in range(2):
        for index, ident in enumerate(pool):
            if ident not in members:
                return pool.pop(index)
        if attempt == 0:
            pool[:] = _shuffled([ident for ident in regular if ident not in members], dice) or _shuffled(regular, dice)
    return pool.pop(0)


def new_tournament(roster: tuple, team: tuple, dice, *, bosses: tuple = (), arenas: tuple = (),
                   boss_arena: str | None = None) -> Tournament:
    """새 대회. 팀이 세 명이 아니거나, 명단에 없는 캐릭터(보스 포함)거나, 겹치면 안 되는데 겹치면 ValueError.

    arenas(연도판 regular 무대)·boss_arena는 상대 팀을 다 뽑은 뒤에 뽑는다(같은 주사위면 상대 팀은 무대와 무관하다).
    """
    roster, team, bosses = tuple(roster), tuple(team), tuple(bosses)
    if len(team) != TEAM_SIZE:
        raise ValueError(f"팀은 {TEAM_SIZE}명이어야 합니다")
    unknown = [ident for ident in team if ident not in roster]
    if unknown:
        raise ValueError(f"명단에 없는 캐릭터: {unknown}")
    if len(set(team)) < len(team) and not repeats_allowed(roster):
        raise ValueError("한 팀에 같은 캐릭터를 넣을 수 없습니다")
    if len(bosses) > MAX_BOSSES:
        raise ValueError(f"보스는 {MAX_BOSSES}명까지입니다")
    pool = _shuffled([ident for ident in roster if ident not in team], dice)
    opponents = []
    for _ in range(TEAM_STAGES):
        members: list = []
        while len(members) < TEAM_SIZE:
            members.append(_draw(pool, roster, members, dice))
        opponents.append(tuple(members))
    opponents += [(boss,) for boss in bosses]
    return Tournament(team, tuple(opponents), arenas=_arena_rounds(tuple(arenas), boss_arena, len(bosses), dice))


def _arena_rounds(arenas: tuple, boss_arena: str | None, bosses: int, dice) -> tuple:
    """섞은 regular를 1~4회전에 차례로(적으면 되풀이), 보스 회전에 boss_arena(없으면 섞은 차례의 다음). regular가 비면 ()."""
    if not arenas:
        return ()
    order = _shuffled(arenas, dice)
    rounds = [order[index % len(order)] for index in range(TEAM_STAGES)]
    rounds += [boss_arena if boss_arena is not None else order[(TEAM_STAGES + index) % len(order)]
               for index in range(bosses)]
    return tuple(rounds)


def arena_of(t: Tournament, regular: tuple, boss_arena: str | None) -> str | None:
    """지금 회전의 무대. 저장된 무대가 regular·boss_arena에 있으면 그것, 아니면 보스 회전은 boss_arena, 그 밖은
    regular[회전 % 개수]."""
    stage = min(t.stage, t.stages - 1)
    known = set(regular) | ({boss_arena} if boss_arena is not None else set())
    if len(t.arenas) == t.stages and t.arenas[stage] in known:
        return t.arenas[stage]
    if stage >= t.team_stages and boss_arena is not None:
        return boss_arena
    return regular[stage % len(regular)] if regular else None


def to_dict(t: Tournament) -> dict:
    return {"team": list(t.team), "opponents": [list(team) for team in t.opponents], "stage": t.stage,
            "beaten": t.beaten, "arenas": list(t.arenas)}


def _names(value, size: int) -> bool:
    return (isinstance(value, list) and len(value) == size
            and all(isinstance(item, str) and item for item in value))


def _count(value, below: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < below


def from_dict(raw) -> Tournament:
    """모양만 본다(캐릭터가 명단·보스에 있는지는 progress가 본다). 맞지 않으면 TournamentError.

    상대는 세 명 팀 넷 또는 다섯(SAVED_TEAM_STAGES, 다섯은 2026-11-26 전 저장) 다음 한 명짜리 보스 회전 0~2개다. beaten이
    없으면 0이다(이어 하기 전의 저장). arenas가 없거나 상대 수만큼의 비지 않은 글이 아니면 ()(무대 전의 저장).
    """
    if not isinstance(raw, dict):
        raise TournamentError("대회 형식이 맞지 않습니다")
    team, opponents, stage, beaten = raw.get("team"), raw.get("opponents"), raw.get("stage"), raw.get("beaten", 0)
    if not _names(team, TEAM_SIZE):
        raise TournamentError("내 팀이 맞지 않습니다")
    teams = 0
    while isinstance(opponents, list) and teams < len(opponents) and _names(opponents[teams], TEAM_SIZE):
        teams += 1
    if not (teams in SAVED_TEAM_STAGES and len(opponents) - teams <= MAX_BOSSES
            and all(_names(item, 1) for item in opponents[teams:])):
        raise TournamentError("상대 팀이 맞지 않습니다")
    if not _count(stage, len(opponents)):
        raise TournamentError("몇 번째 상대인지가 맞지 않습니다")
    if not _count(beaten, len(opponents[stage])):
        raise TournamentError("이미 이긴 상대 수가 맞지 않습니다")
    arenas = raw.get("arenas")
    if not (isinstance(arenas, list) and len(arenas) == len(opponents)
            and all(isinstance(item, str) and item for item in arenas)):
        arenas = []
    return Tournament(tuple(team), tuple(tuple(item) for item in opponents), stage, beaten, tuple(arenas))
