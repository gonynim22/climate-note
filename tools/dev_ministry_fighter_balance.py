"""「정부대전」 난이도·균형 재기(개발 도구): 재현용 주사위, '아무 단추나 누르는 사람', 승률표.

    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_balance.py              # 표 두 개(판 20개씩)
    .\\.venv\\Scripts\\python.exe tools/dev_ministry_fighter_balance.py --matches 40 --seed 7

- 표 ①: 난이도마다 '아무 단추나 누르는 사람'(Masher)이 컴퓨터에게 이긴 판 수를 컴퓨터 캐릭터별로(합계는 캐릭터 차이를 가린다). 설계 4절 '쉬움은 처음 하는 사람이
  끝까지 갈 수 있어야 한다'를 사람 대신 이 대역으로 잰다. 캐릭터를 돌아가며 맡는다(컴퓨터 캐릭터마다 판 수 / 캐릭터 수).
  '쉬움 결승'은 결승 팀의 컴퓨터(cpu.boosted)다.
- 표 ②: 보통 컴퓨터끼리 명단 전체의 승수표(짝마다 판 수, 자리를 반씩 바꾼다)와 줄마다 다른 모두에 대한 승률. 한쪽으로 크게 기운
  캐릭터가 없는지 본다(설계 12절). `--only ID,ID`로 일부만 잰다.
- 표 ③: 보통 컴퓨터끼리 한 판의 평균 길이(초)와 시간 끝으로 끝난 판 수(3단계: 체력 300, 약 50초).
- `--tournament N`(④): 보통 컴퓨터가 내 쪽을 대신 쳐서 치른 대회 N번의 시간 어림.
- `--finals N`(⑤): 겨루기 N번씩, 보통 컴퓨터 대역과 아무 단추 대역이 보통 팀(3대3)·중간 보스·최종 보스(3:1, 결승 보정
  cpu.boosted, 보스는 판을 이겨도 체력을 되찾지 않는다)를 이긴 수. 보스가 '조금 더 세다'(설계 4절)인지 벽인지 본다.
- `--seeds 0-3`·`--seeds 4-7`: 표 ①·②를 씨앗 여럿의 합으로 잰다(시험 씨앗·확인 씨앗, 4단계 2묶음). `--jobs N`이면
  씨앗 × 판(짝·겨루기) 번호 범위로 잘라 프로세스 N개로 돈다(같은 씨앗이면 같은 수, 5단계 ①). 표 ③은 첫 씨앗만 쓴다.
- `--round-ticks N`·`--health-scale F`: 판 시간(틱)·모든 캐릭터와 보스의 최대 체력 배율을 바꿔 잰다(판 길이 후보,
  5단계 ① 과제 4). 나눠 돈 프로세스에도 같은 조건이 간다. `--level L`: `--finals`의 상대 컴퓨터 난이도(기본 보통).
- `SeededDice`는 시험과 이 도구가 컴퓨터 상대에 넣는 재현용 주사위다. 같은 씨앗이면 같은 판이 나온다.
  배포 코드(`ministry_fighter/`)에는 이런 생성기를 두지 않는다. 게임은 `cpu.SecretDice`(secrets)를 쓴다.
- 개발 도구라 `build.spec`·`build_app.py`에 넣지 않는다(tests/test_source_layout.py가 막는다).
"""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
for _path in (ROOT, ROOT / "src"):                   # `python tools/...` 직접 실행에서 게임과 app_paths를 찾게 한다
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

LEVEL_NAMES = ("easy", "normal", "hard")
_edition = None
_scaled = None                                       # (배율, 그 배율의 연도판)
_conditions = (1.0, None)                            # (체력 배율, 판 시간 틱 또는 None = 게임 값)
_game_ticks = None                                   # 게임의 판 시간(처음 조건을 놓을 때 match.ROUND_TICKS에서 읽는다)


class SeededDice:
    """씨앗으로 정해지는 주사위(선형 합동 생성기). randbelow(n)은 0 이상 n 미만."""

    def __init__(self, seed: int):
        self._state = seed & 0x7FFFFFFF

    def randbelow(self, n: int) -> int:
        self._state = (self._state * 1103515245 + 12345) & 0x7FFFFFFF
        return (self._state >> 8) % n


class Masher:
    """격투 게임을 처음 하는 사람의 대역: 대개 앞으로 걷고, 6~20틱마다 네 단추 가운데 하나를 아무렇게나 누르고,
    가끔 뛰거나 잠깐 물러난다. 커맨드는 일부러 넣지 않는다."""

    def __init__(self, dice):
        self.dice = dice
        self.direction, self.left, self.wait = 6, 0, 0

    def frame(self, match, side):
        from ministry_fighter.inputs import BUTTONS, hold, tap

        if match.cinematic:                  # 초필살기 컷인의 연출 시간: 판이 입력을 기억하지 않는다(주사위·틱을 쓰지 않는다)
            return hold(self.direction)
        if self.left <= 0:
            roll = self.dice.randbelow(100)
            self.direction = 6 if roll < 70 else 9 if roll < 80 else 4 if roll < 90 else 5
            self.left = 1 if self.direction == 9 else 4 + self.dice.randbelow(12)
        self.left -= 1
        self.wait -= 1
        if self.wait <= 0:
            self.wait = 6 + self.dice.randbelow(15)
            return tap(self.direction, BUTTONS[self.dice.randbelow(len(BUTTONS))])
        return hold(self.direction)


def _base_edition():
    global _edition
    if _edition is None:
        from ministry_fighter import content
        _edition = content.load_edition(content.data_folder())
    return _edition


def edition():
    """잴 연도판: 실제 자료, 체력 배율 조건(conditions)이 있으면 그 배율로 줄인 판."""
    global _scaled
    factor = _conditions[0]
    if factor == 1.0:
        return _base_edition()
    if _scaled is None or _scaled[0] != factor:
        _scaled = (factor, scaled_edition(factor))
    return _scaled[1]


def scaled_edition(factor: float):
    """명단과 보스 모두의 최대 체력을 round(체력 × factor)로 바꾼 연도판(나머지는 그대로)."""
    base = _base_edition()

    def shrink(group: dict) -> dict:
        return {ident: replace(character, stats=replace(character.stats, health=round(character.stats.health * factor)))
                for ident, character in group.items()}

    return replace(base, characters=shrink(base.characters), bosses=shrink(base.bosses))


def _apply(state: tuple) -> None:
    """이 프로세스에 조건을 놓는다(나눠 돈 프로세스는 일을 받을 때마다 부른다)."""
    global _conditions, _game_ticks
    from ministry_fighter import match

    if _game_ticks is None:
        _game_ticks = match.ROUND_TICKS
    _conditions = state
    match.ROUND_TICKS = _game_ticks if state[1] is None else state[1]


@contextmanager
def conditions(health_scale: float = 1.0, round_ticks: int | None = None):
    """이 안에서 재는 모든 판(나눠 돈 프로세스 포함)의 체력 배율·판 시간. 나오면 앞 조건으로 되돌린다."""
    from ministry_fighter import match

    before, ticks = _conditions, match.ROUND_TICKS
    _apply((health_scale, round_ticks))
    try:
        yield
    finally:
        _apply(before)
        match.ROUND_TICKS = ticks


def roster(only=None) -> tuple:
    """판 명단의 캐릭터 식별자(명단 순서). only를 주면 그 가운데 명단에 있는 것만(준 순서대로)."""
    names = tuple(edition().characters)
    if only is None:
        return names
    missing = [name for name in only if name not in names]
    if missing:
        raise ValueError(f"명단에 없는 캐릭터: {', '.join(missing)}")
    return tuple(only)


def _pairs(ids: tuple) -> list:
    return [(a, b) for index, a in enumerate(ids) for b in ids[index + 1:]]


def play_match(left, right, left_id: str, right_id: str, *, round_ticks: int | None = None):
    """두 조종기(frame(match, side))로 한 판을 끝까지 돌린 Match(등장 없이)."""
    from ministry_fighter.match import Match

    characters = edition().characters
    match = Match(characters[left_id], characters[right_id], round_ticks=round_ticks, intro=False)
    while match.phase != "over":
        match.step(left.frame(match, 0), right.frame(match, 1))
    return match


def play(left, right, left_id: str, right_id: str, *, round_ticks: int | None = None) -> str:
    """두 조종기로 한 판을 끝까지 돌려 결과(left·right·draw)를 돌려준다."""
    return play_match(left, right, left_id, right_id, round_ticks=round_ticks).result


def round_lengths(level: str, matches: int, seed: int = 0, ids=None) -> tuple:
    """같은 난이도 컴퓨터끼리 (한 판의 평균 길이(초), 시간 끝으로 끝난 판 수, 비긴 판 수). 짝을 돌아가며, 자리를 반씩
    바꾼다."""
    from ministry_fighter.cpu import Cpu
    from ministry_fighter.match import TICKS_PER_SECOND

    pairs = _pairs(roster(ids))
    clocks, timeouts, draws = [], 0, 0
    for index in range(matches):
        first, second = pairs[index // 2 % len(pairs)]
        left_id, right_id = (first, second) if index % 2 == 0 else (second, first)
        match = play_match(Cpu(level, SeededDice(seed * 1000 + index)), Cpu(level, SeededDice(seed * 1000 + index + 500)),
                           left_id, right_id)
        clocks.append(match.clock)
        timeouts += match.reason == "time"
        draws += match.result == "draw"
    return sum(clocks) / len(clocks) / TICKS_PER_SECOND, timeouts, draws


def bout_ticks(level: str, bouts: int, seed: int = 0, ids=None) -> list:
    """같은 난이도 컴퓨터끼리 3대3 한 겨루기의 길이(틱, 첫 등장부터 끝까지·판 사이 포함). 팀은 씨앗으로 섞는다."""
    from ministry_fighter.cpu import Cpu
    from ministry_fighter.team import TEAM_SIZE, TeamBout

    names = roster(ids)
    lengths = []
    for index in range(bouts):
        dice = SeededDice(seed * 1000 + index + 900)
        teams = tuple(tuple(names[dice.randbelow(len(names))] for _ in range(TEAM_SIZE)) for _ in range(2))
        left, right = Cpu(level, SeededDice(seed * 1000 + index)), Cpu(level, SeededDice(seed * 1000 + index + 500))
        bout, ticks = TeamBout(edition().characters, teams), 0
        while not bout.finished:
            bout.step(left.frame(bout.match, 0), right.frame(bout.match, 1))
            ticks += 1
        lengths.append(ticks)
    return lengths


def masher_wins_by_cpu(level: str, matches: int, seed: int = 0, *, final: bool = False, ids=None,
                       indices: range | None = None) -> dict:
    """Masher가 그 난이도의 컴퓨터에게 이긴 판 수를 컴퓨터 캐릭터별로(컴퓨터 캐릭터마다 판 수 / 캐릭터 수).

    컴퓨터 캐릭터마다 Masher가 다른 캐릭터를 모두 돌아가며 맡고, 짝마다 자리를 반씩 바꾼다(최종 검토 I4: 명단의 바로 앞
    캐릭터만 맡으면 그 짝에만 맞춘 균형이 된다). final이면 결승 팀의 컴퓨터(cpu.boosted)다. indices를 주면 그 판 번호만
    돈다(나눠 돌기, 주사위 씨앗은 판 번호에서 나오므로 합치면 같다).
    """
    from ministry_fighter.cpu import Cpu

    names = roster(ids)
    wins = {character: 0 for character in names}
    for index in (range(matches) if indices is None else indices):
        them = names[index % len(names)]
        others = [name for name in names if name != them] or [them]
        # 이 컴퓨터 캐릭터의 몇 번째 판. 씨앗마다 이 캐릭터가 치르는 판 수만큼 밀어, 씨앗 여럿이 다른 캐릭터 모두와 두 자리를
        # 고루 돈다(5단계 ① 과제 5: 스무 명이면 씨앗마다 명단 앞 열 명만, 늘 왼쪽 자리로 돌았다)
        turn = index // len(names) + seed * -(-matches // len(names))
        me = others[turn % len(others)]
        masher = Masher(SeededDice(seed * 1000 + index))
        computer = Cpu(level, SeededDice(seed * 1000 + index + 500), final=final)
        if turn // len(others) % 2 == 0:
            wins[them] += play(masher, computer, me, them) == "left"
        else:
            wins[them] += play(computer, masher, them, me) == "right"
    return wins


def masher_wins(level: str, matches: int, seed: int = 0, ids=None) -> int:
    """Masher가 그 난이도의 컴퓨터에게 이긴 판 수(컴퓨터 캐릭터 합)."""
    return sum(masher_wins_by_cpu(level, matches, seed, ids=ids).values())


def character_wins(level: str, matches: int, seed: int = 0, ids=None) -> dict:
    """같은 난이도 컴퓨터끼리 두 캐릭터의 승수(자리를 반씩 바꾼다). ids는 두 캐릭터(없으면 명단의 앞 둘).
    {"climate": 승, "defense": 승, "draw": 무}"""
    from ministry_fighter.cpu import Cpu

    first, second = roster(ids)[:2]
    tally = {first: 0, second: 0, "draw": 0}
    for index in range(matches):
        left_id, right_id = (first, second) if index % 2 == 0 else (second, first)
        left = Cpu(level, SeededDice(seed * 1000 + index))
        right = Cpu(level, SeededDice(seed * 1000 + index + 500))
        result = play(left, right, left_id, right_id)
        tally[{"left": left_id, "right": right_id}.get(result, "draw")] += 1
    return tally


def win_table(level: str, matches: int, seed: int = 0, ids=None, pairs: range | None = None) -> dict:
    """같은 난이도 컴퓨터끼리 짝마다 matches판(자리 반씩)의 승수표: {(가, 나): 가가 나를 이긴 판}. 무승부는 세지 않는다.
    pairs를 주면 그 짝 번호만 돈다(나눠 돌기, 주사위 씨앗은 짝 번호에서 나온다)."""
    from ministry_fighter.cpu import Cpu

    names = roster(ids)
    table = {(a, b): 0 for a in names for b in names if a != b}
    every = _pairs(names)
    for pair_index in (range(len(every)) if pairs is None else pairs):
        first, second = every[pair_index]
        for index in range(matches):
            left_id, right_id = (first, second) if index % 2 == 0 else (second, first)
            base = seed * 100000 + pair_index * 1000 + index
            result = play(Cpu(level, SeededDice(base)), Cpu(level, SeededDice(base + 500)), left_id, right_id)
            if result == "left":
                table[(left_id, right_id)] += 1
            elif result == "right":
                table[(right_id, left_id)] += 1
    return table


def parse_seeds(spec: str) -> tuple:
    """씨앗 글('0-3', '4,6', '0-1,5')을 씨앗 목록으로. 빈 글·거꾸로 된 범위·음수·숫자 아닌 글은 ValueError."""
    seeds = []
    for part in spec.split(","):
        first, dash, last = part.strip().partition("-")
        if not (first.isascii() and first.isdigit()) or (dash and not (last.isascii() and last.isdigit())):
            raise ValueError(f"씨앗 글이 맞지 않습니다: {spec}")
        low, high = int(first), int(last) if dash else int(first)
        if high < low:
            raise ValueError(f"씨앗 범위가 거꾸로입니다: {spec}")
        seeds.extend(range(low, high + 1))
    return tuple(seeds)


def _masher_job(work: tuple) -> dict:
    state, level, matches, seed, final, ids, indices = work
    _apply(state)
    return masher_wins_by_cpu(level, matches, seed, final=final, ids=ids, indices=indices)


def _win_job(work: tuple) -> dict:
    state, level, matches, seed, ids, pairs = work
    _apply(state)
    return win_table(level, matches, seed, ids, pairs)


def _boss_job(work: tuple) -> int:
    state, stand_in, bouts, seed, boss, level, indices = work
    _apply(state)
    return bout_wins(stand_in, bouts, seed, boss=boss, level=level, indices=indices)


WINDOWS_MAX_WORKERS = 61      # Windows의 ProcessPoolExecutor는 일꾼 61개를 넘으면 거부한다(5단계 ① 최종 검토 사소 ⑦)


def default_jobs() -> int:
    """이 PC의 코어 수(모르면 1), 61을 넘지 않는다."""
    import os
    return max(1, min(WINDOWS_MAX_WORKERS, os.cpu_count() or 1))


def _slices(count: int, seeds: tuple, jobs: int) -> list:
    """씨앗마다 0..count-1을 잘라 낸 (씨앗, range) 목록: 조각 수가 jobs 이상이 되게(조각마다 하나 이상). jobs가 1이면
    씨앗마다 한 조각이다(예전과 같다)."""
    pieces = max(1, min(count, -(-jobs // max(1, len(seeds)))))
    bounds = [count * part // pieces for part in range(pieces + 1)]
    return [(seed, range(bounds[part], bounds[part + 1])) for seed in seeds for part in range(pieces)
            if bounds[part] < bounds[part + 1]]


def _run(job, works: list, jobs: int) -> list:
    """일을 차례로(jobs 1) 또는 프로세스 jobs개로 나눠 돌린다. 결과 순서는 일 순서다(같은 씨앗이면 같은 수)."""
    if jobs <= 1 or len(works) <= 1:
        return [job(work) for work in works]
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(max_workers=min(jobs, len(works))) as pool:
        return list(pool.map(job, works))


def _added(tables: list) -> dict:
    total: dict = {}
    for table in tables:
        for key, value in table.items():
            total[key] = total.get(key, 0) + value
    return total


def masher_table(level: str, matches: int, seeds: tuple, *, final: bool = False, ids=None, jobs: int = 1) -> dict:
    """씨앗마다 masher_wins_by_cpu를 더한 {컴퓨터 캐릭터: Masher가 이긴 판}. jobs > 1이면 씨앗 × 판 번호 범위로 나눈다."""
    names = roster(ids)
    works = [(_conditions, level, matches, seed, final, names, part) for seed, part in _slices(matches, seeds, jobs)]
    return _added(_run(_masher_job, works, jobs))


def win_tables(level: str, matches: int, seeds: tuple, *, ids=None, jobs: int = 1) -> dict:
    """씨앗마다 win_table을 더한 승수표 {(가, 나): 가가 나를 이긴 판}. jobs > 1이면 씨앗 × 짝 번호 범위로 나눈다."""
    names = roster(ids)
    works = [(_conditions, level, matches, seed, names, part)
             for seed, part in _slices(len(_pairs(names)), seeds, jobs)]
    return _added(_run(_win_job, works, jobs))


def boss_table(stand_in: str, bouts: int, seeds: tuple, *, boss: str, level: str = "normal", jobs: int = 1) -> int:
    """씨앗마다 bout_wins(보스 3:1)를 더한 이긴 수. jobs > 1이면 씨앗 × 겨루기 번호 범위로 나눈다."""
    works = [(_conditions, stand_in, bouts, seed, boss, level, part) for seed, part in _slices(bouts, seeds, jobs)]
    return sum(_run(_boss_job, works, jobs))


MY_TEAM, RIVAL_TEAM = ("climate", "defense", "climate"), ("defense", "climate", "defense")


def bout_wins(stand_in: str, bouts: int, seed: int = 0, *, final: bool = False, boss=None, level: str = "normal",
              indices: range | None = None) -> int:
    """내 쪽 대역이 보통 컴퓨터와 치른 겨루기 bouts번 가운데 이긴 수.

    stand_in은 'masher'(아무 단추나 누르는 사람) 또는 난이도 이름(그 난이도의 컴퓨터)이다. final이면 상대만 결승 보정
    컴퓨터(cpu.boosted)다. 팀은 기후부·국방부·기후부 대 국방부·기후부·국방부(3단계 최종 검토가 잰 것과 같다). boss(보스
    식별자)를 주면 상대는 그 보스 하나(3:1)이고 결승 보정 컴퓨터이며, 판을 이겨도 체력을 되찾지 않는다(대회와 같다).
    level은 상대 컴퓨터의 난이도, indices를 주면 그 겨루기 번호만 돈다(나눠 돌기).
    """
    from ministry_fighter import cpu, team

    rivals, recover = ((boss,), (True, False)) if boss else (RIVAL_TEAM, (True, True))
    wins = 0
    for index in (range(bouts) if indices is None else indices):
        dice = SeededDice(seed * 1000 + index)
        me = Masher(dice) if stand_in == "masher" else cpu.Cpu(stand_in, dice)
        rival = cpu.Cpu(level, SeededDice(seed * 1000 + index + 500), final=final or bool(boss))
        bout = team.TeamBout(edition().fighters, (MY_TEAM, rivals), recover=recover)
        while not bout.finished:
            bout.step(me.frame(bout.match, 0), rival.frame(bout.match, 1))
        wins += bout.result == "left"
    return wins


READ_TICKS = 3 * 60                      # 대회 시간 어림: 결과 화면을 읽는 시간(3초, 초당 60틱)
TOURNAMENT_BOUT_LIMIT = 100              # 대회 시간 어림: 이만큼 겨뤄도 우승하지 못하면 멈춘다


@dataclass(frozen=True)
class TournamentRun:
    minutes: float                       # 어림 시간(분). 끝내지 못했으면 멈출 때까지의 시간
    bouts: int                           # 치른 겨루기(다시 겨루기 포함)
    finished: bool                       # 우승까지 갔는가(겨루기 상한에 닿으면 거짓)
    by_stage: tuple                      # 회전마다 치른 겨루기(1회전 … 5회전, 중간 보스, 최종 보스)
    team: tuple = ()                     # 내 팀(TOURNAMENT_TEAM, 명단이 그 셋을 갖지 않으면 명단 앞에서)


TOURNAMENT_TEAM = ("climate", "defense", "budget")   # 대회 어림의 내 팀: 명단 순서와 무관하게 이름으로(5단계 ① 과제 1)


def tournament_minutes(count: int, seed: int = 0, ids=None) -> list:
    """보통 컴퓨터가 내 쪽을 대신 쳐서 치른 대회 count번(TournamentRun). 상대도 보통이다.

    시간은 겨루기 틱(판 사이 포함) + 대진 소개(3초) + 결과 화면을 읽는 3초다. 팀은 TOURNAMENT_TEAM(명단에 그 셋이
    없으면 명단의 앞 셋, 명단이 셋보다 적으면 첫째·둘째·첫째). ids를 주면 그 캐릭터만 든 명단으로 치른다.
    """
    from dataclasses import replace

    from ministry_fighter.cpu import Cpu
    from ministry_fighter.flow import RESULT_DELAY, TICK_RATE, Game
    from ministry_fighter.progress import HOME_NONE, Progress
    from ministry_fighter.tournament import TEAM_SIZE

    names = roster(ids)
    board = replace(edition(), characters={name: edition().characters[name] for name in names})
    if set(TOURNAMENT_TEAM) <= set(names):
        team = TOURNAMENT_TEAM
    elif len(names) >= TEAM_SIZE:
        team = names[:TEAM_SIZE]
    else:
        team = (names[0], names[-1], names[0])
    runs = []
    for index in range(count):
        game = Game(board, Progress(home=HOME_NONE), dice=SeededDice(seed * 1000 + index),   # 우리 기관은 물은 뒤
                    autoplay=Cpu("normal", SeededDice(seed * 1000 + index + 500)))
        _press(game, "main_light")                 # 새 대회 → 팀 짜기
        for ident in team:                         # 팀 셋 → 확정
            while game.pick.cursor != game.pick.entries.index(ident):
                _press(game, "right")
            _press(game, "main_light")
        _press(game, "main_light")
        picked = game.progress.tournament.team     # 실제로 고른 팀(결과에 남긴다)
        seconds, by_stage, seen, bout_stage = 0.0, [0] * game.progress.tournament.stages, None, 0
        while game.mode != "champion" and sum(by_stage) < TOURNAMENT_BOUT_LIMIT:
            if game.mode == "result":
                for _ in range(RESULT_DELAY):
                    game.tick()
                seconds += READ_TICKS / TICK_RATE
                game.key_down("main_light")        # 이겼으면 다음 상대, 졌으면 첫 줄 '다시 겨루기'
                game.key_up("main_light")
                continue
            seconds += 1 / game.tick_rate                  # 실제 시간: 겨루는 화면은 초당 48틱(2026-11-18)
            game.tick()
            if game.bout is not None and game.bout is not seen:      # 새 겨루기: 그 회전을 기억한다
                seen, bout_stage = game.bout, game.progress.tournament.stage
            if game.mode in ("result", "champion"):                  # 이 틱에 겨루기 하나가 끝났다
                by_stage[bout_stage] += 1
        runs.append(TournamentRun(seconds / 60, sum(by_stage), game.mode == "champion",
                                  tuple(by_stage), picked))
    return runs


def _press(game, action: str) -> None:
    game.key_down(action)
    game.key_up(action)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--matches", type=int, default=20, help="표마다 판 수(기본 20).")
    parser.add_argument("--seed", type=int, default=0, help="주사위 씨앗(같으면 같은 결과).")
    parser.add_argument("--tournament", type=int, metavar="N", help="대회 N번을 보통 컴퓨터로 치른 시간 어림만 찍는다.")
    parser.add_argument("--finals", type=int, metavar="N",
                        help="3대3 겨루기 N번씩 보통 상대·결승 팀을 이긴 수만 찍는다(결승 보정의 세기).")
    parser.add_argument("--only", metavar="IDS", help="쉼표로 적은 캐릭터만 잰다(없으면 명단 전체).")
    parser.add_argument("--seeds", metavar="SPEC",
                        help="표 ①·②를 이 씨앗들의 합으로 잰다('0-3', '4,6', '0-1,5'). 없으면 --seed 하나.")
    parser.add_argument("--jobs", type=int, default=1, metavar="N",
                        help="표 ①·②를 씨앗 × 판(짝) 번호 범위로 잘라 프로세스 N개로 나눠 돈다.")
    parser.add_argument("--round-ticks", type=int, metavar="N", help="판 시간(틱, 초당 60)을 바꿔 잰다(판 길이 후보).")
    parser.add_argument("--health-scale", type=float, default=1.0, metavar="F",
                        help="명단과 보스 모두의 최대 체력을 F배로 바꿔 잰다(판 길이 후보).")
    parser.add_argument("--level", choices=LEVEL_NAMES, default="normal", help="--finals의 상대 컴퓨터 난이도(기본 보통).")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        ids = roster(tuple(name for name in args.only.split(",") if name) if args.only else None)
        seeds = parse_seeds(args.seeds) if args.seeds is not None else (args.seed,)
    except ValueError as error:
        print(error)
        return 2
    with conditions(args.health_scale, args.round_ticks):
        return _report(args, ids, seeds)


def _report(args, ids: tuple, seeds: tuple) -> int:
    if args.round_ticks is not None or args.health_scale != 1.0:
        print(f"조건: 판 시간 {'게임 값' if args.round_ticks is None else f'{args.round_ticks}틱'} · "
              f"체력 {args.health_scale:g}배")
    if args.finals:
        short = {key: character.short_name for key, character in edition().characters.items()}
        print(f"⑤ 겨루기 {args.finals}번에서 이긴 수(내 팀 {'·'.join(short[key] for key in MY_TEAM)} 대 보통 컴퓨터 "
              f"{'·'.join(short[key] for key in RIVAL_TEAM)} 3대3, 보스는 3:1·결승 보정)")
        from ministry_fighter import labels
        bosses = tuple(edition().bosses)
        for label, stand_in in (("보통 컴퓨터가 대신 침", "normal"), ("아무 단추나 누르는 사람", "masher")):
            parts = [f"보통 상대 {bout_wins(stand_in, args.finals, args.seed, level=args.level)}"]
            for index, boss in enumerate(bosses):
                name = labels.BOSS_STAGES[index].split(" · ")[0]
                parts.append(f"{name} {bout_wins(stand_in, args.finals, args.seed, boss=boss, level=args.level)}")
            print(f"   {label}: " + " · ".join(parts))
        return 0
    if args.tournament:
        runs = tournament_minutes(args.tournament, args.seed, ids)
        done = [run for run in runs if run.finished]
        print(f"④ 대회 {args.tournament}번(보통 컴퓨터가 대신 치름, 상대도 보통, 겨루기·대진 소개·결과 3초)")
        if done:
            minutes = [run.minutes for run in done]
            print(f"   끝낸 대회 {len(done)}번: 평균 {sum(minutes) / len(minutes):.1f}분"
                  f"(최소 {min(minutes):.1f} · 최대 {max(minutes):.1f}) · "
                  f"겨루기 평균 {sum(run.bouts for run in done) / len(done):.1f}번(다시 겨루기 포함)")
        print(f"   끝내지 못함 {len(runs) - len(done)}번(겨루기 {TOURNAMENT_BOUT_LIMIT}번에 우승하지 못함)")
        from ministry_fighter import labels, tournament
        stages = tuple(labels.stage_name(stage, tournament.TEAM_STAGES) for stage in range(len(runs[0].by_stage)))
        print("   단계별 겨루기 평균: " + " · ".join(
            f"{name} {sum(run.by_stage[index] for run in runs) / len(runs):.1f}" for index, name in enumerate(stages)))
        return 0
    short = {key: character.short_name for key, character in edition().characters.items()}
    each = -(-args.matches // len(ids))
    head = "" if args.seeds is None else f"씨앗 {args.seeds}, 씨앗마다 "    # 씨앗 하나면 머리글은 예전 그대로
    print(f"① 아무 단추나 누르는 사람 대 컴퓨터({head}{args.matches}판, 사람이 이긴 판, 컴퓨터 캐릭터별 약 {each}판)")
    for label, level, final in (("쉬움", "easy", False), ("쉬움 결승", "easy", True), ("보통", "normal", False),
                                ("어려움", "hard", False)):
        wins = masher_table(level, args.matches, seeds, final=final, ids=ids, jobs=args.jobs)
        print(f"   {label}: " + " · ".join(f"{short[key]} 컴퓨터 {wins[key]}" for key in ids))
    table = win_tables("normal", args.matches, seeds, ids=ids, jobs=args.jobs)
    print(f"② 보통 컴퓨터끼리 승수표({head}짝마다 {args.matches}판, 자리 반씩, 줄이 이긴 판 · 끝은 다른 모두에 대한 승률)")
    print("   " + " " * 8 + "".join(f"{short[key]:>7}" for key in ids))
    for a in ids:
        played = args.matches * (len(ids) - 1) * len(seeds)
        won = sum(table[(a, b)] for b in ids if b != a)
        cells = "".join(f"{'-' if a == b else table[(a, b)]:>7}" for b in ids)
        print(f"   {short[a]:<8}{cells}   {won * 100 // max(1, played)}%")
    seconds, timeouts, draws = round_lengths("normal", args.matches, seeds[0], ids)
    print(f"③ 보통 컴퓨터끼리 한 판 길이({args.matches}판): 평균 {seconds:.1f}초 · 시간 끝 {timeouts}판 · 비김 {draws}판")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
