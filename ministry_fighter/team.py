"""3대3 한 겨루기(설계 4절). Qt·시계·난수를 쓰지 않는다.

- 양쪽 세 명이 정한 순서대로 1대1로 겨룬다. 진 쪽은 다음 사람이 나온다.
- 무승부(둘 다 지침, 시간 끝에 체력이 같음)면 둘 다 나간다. 같은 판에서 양쪽이 마지막 사람을 잃으면 겨루기도 무승부다.
- 이긴 사람은 최대 체력의 1/RECOVER_SHARE를 되찾고(최대를 넘지 않음) 이어 싸운다. recover가 거짓인 쪽(3:1 보스,
  진화 보스 설계 7절)은 되찾지 않는다: 보스가 입은 피해는 다음 사람과 싸울 때도 남는다.
- 기력은 팀이 이어 받는다: 판이 끝날 때 각자의 기력이 그 팀 다음 판의 사람에게 간다.
- 판이 끝나고 ROUND_GAP틱(이긴 쪽이 기뻐하는 동안) 뒤에 다음 판이 시작된다. 새로 나온 사람만 등장 동작을 한다.
- 겨루기를 끝내는 판이면 그 판이 끝난 틱에 decided가 정해진다(끝난 화면으로 가는 finished·result는 ROUND_GAP 뒤).
  그 2초 사이에 창을 닫아도 결과를 저장할 수 있게 하려는 것이다.
- 팀 안의 사람은 자리 번호로 가른다(같은 캐릭터가 둘 든 팀이 있다).
- start로 양쪽 첫 자리를 정한다: 진 겨루기를 다시 할 때 상대 팀은 이미 이긴 사람 다음부터 나온다(2026-11-14 사용자 결정
  '진 겨루기 이어 하기'). 앞 자리는 처음부터 나간 사람으로 센다(팀 표가 꺼져 있다).
- rivals(맞수 쌍, 손질 다섯 설계 6절)를 주면 그 짝이 이 겨루기에서 처음 마주 선 판 앞에 맞수 연출(prelude)이 붙는다. 같은
  겨루기에서 짝은 한 번만(판을 이겨 남은 사람이 새로 나온 맞수를 만나도 처음이면 나온다). 연출뿐이라 결과가 같다.
- evolve(보스의 바탕 캐릭터, 손질 다섯 설계 7.1절)를 주면 첫 판 앞에 무대 변신(오른쪽 보스 자리)이 붙는다(맞수보다 먼저).
- talk(보스 말풍선, 보스 말풍선 설계 5절)를 주면 첫 판의 무대 변신 뒤에, 변신이 없으면 그것만으로 보스 말풍선이 붙는다.
"""
from ministry_fighter import prelude
from ministry_fighter.inputs import InputFrame
from ministry_fighter.match import Match

TEAM_SIZE = 3
ROUND_GAP = 120         # 판이 끝난 뒤 다음 판까지(틱)
RECOVER_SHARE = 8       # 이긴 사람은 최대 체력의 1/8을 되찾는다(3대3 한 겨루기가 4분을 넘지 않게)


class TeamBout:
    def __init__(self, characters: dict, teams: tuple, *, round_ticks: int | None = None, start: tuple = (0, 0),
                 recover: tuple = (True, True), rivals: tuple = (), evolve=None, talk: tuple = ()):
        """start는 양쪽이 처음 내보낼 자리 번호다. 한쪽이라도 남은 사람이 없으면 ValueError. recover는 양쪽이 판을 이겼을 때
        체력을 되찾는가(보스 쪽은 거짓). rivals는 content.Rival 쌍들(대회 겨루기만 넘긴다). evolve는 진화 장면을 거쳐 온
        보스 회전에서 보스의 바탕 Character(첫 판만 무대 변신). talk는 보스 회전 첫 판의 말풍선 ((자리, 대사), …)."""
        self.characters = characters
        self.recover = tuple(recover)
        self.teams = (tuple(teams[0]), tuple(teams[1]))
        if not all(0 <= slot < len(team) for slot, team in zip(start, self.teams)):
            raise ValueError(f"첫 자리가 맞지 않습니다: {start}")
        self.round_ticks = round_ticks
        self.round = 0
        self.slots = tuple(start)                # 양쪽 지금 사람의 자리 번호
        self.finished = False
        self.result: str | None = None           # "left"·"right"·"draw"(끝났을 때만)
        self.decided: str | None = None          # 겨루기를 끝내는 판이 끝난 틱부터의 결과(판 사이 2초 동안에도)
        self._over = 0                           # 지금 판이 끝난 뒤 지난 틱
        self._rivals = {frozenset((rival.first, rival.second)): rival for rival in rivals}
        self._met: set = set()                   # 이 겨루기에서 이미 맞수 연출을 한 짝
        self._evolve = evolve                    # 첫 판 무대 변신의 바탕 캐릭터(쓰면 None)
        self._talk = tuple(talk)                 # 첫 판 보스 말풍선(쓰면 ())
        self.match = self._new_match(intro=(True, True), health=(None, None), meter=(0, 0))

    def _new_match(self, *, intro: tuple, health: tuple, meter: tuple) -> Match:
        left, right = (self.characters[team[slot]] for team, slot in zip(self.teams, self.slots))
        return Match(left, right, round_ticks=self.round_ticks, intro=intro, health=health, meter=meter,
                     prelude=self._prelude(left.id, right.id))

    def _prelude(self, left: str, right: str):
        """이 판 앞 연출: 첫 판의 무대 변신·보스 말풍선, 아직 만나지 않은 맞수면 맞수 연출(먼저 말하는 쪽은 자료의 first, 서는 자리와
        무관), 아니면 None."""
        base, talk = self._evolve, self._talk
        self._evolve, self._talk = None, ()
        if base is not None:
            return prelude.evolve(1, base, talk)
        if talk:
            return prelude.talk(talk)
        pair = frozenset((left, right))
        rival = self._rivals.get(pair)
        if rival is None or pair in self._met:
            return None
        self._met.add(pair)
        first = 0 if left == rival.first else 1
        return prelude.rival(((first, rival.lines[rival.first]), (1 - first, rival.lines[rival.second])))

    def step(self, left_frame: InputFrame, right_frame: InputFrame) -> None:
        """지금 판을 한 틱 돌린다. 판이 끝나고 ROUND_GAP틱이 지나면 다음 판을 만들거나 겨루기를 끝낸다."""
        if self.finished:
            return
        self.match.step(left_frame, right_frame)
        if self.match.phase != "over":
            return
        if self._over == 0:
            self.decided = self._outcome()
        self._over += 1
        if self._over >= ROUND_GAP:
            self._next_round()

    def _losers(self) -> tuple:
        """(왼쪽이 이 판을 졌는가, 오른쪽이 졌는가). 무승부면 둘 다."""
        result = self.match.result
        return result in ("right", "draw"), result in ("left", "draw")

    def _outcome(self) -> str | None:
        """이 판으로 한 팀이라도 다 나가면 겨루기의 결과, 아니면 None."""
        slots = tuple(slot + 1 if lost else slot for slot, lost in zip(self.slots, self._losers()))
        left_done, right_done = (slot >= len(team) for slot, team in zip(slots, self.teams))
        if not (left_done or right_done):
            return None
        return "draw" if left_done and right_done else ("right" if left_done else "left")

    def _next_round(self) -> None:
        out = self._losers()
        slots = tuple(slot + 1 if lost else slot for slot, lost in zip(self.slots, out))
        if self.decided is not None:
            self.finished, self.result = True, self.decided
            return
        health = []
        for fighter, lost, recover in zip(self.match.fighters, out, self.recover):
            if lost:
                health.append(None)              # 새로 나온 사람은 체력 가득
            else:
                full = fighter.stats.health
                health.append(min(full, fighter.health + (full // RECOVER_SHARE if recover else 0)))
        meter = tuple(fighter.meter for fighter in self.match.fighters)
        self.slots, self.round, self._over = slots, self.round + 1, 0
        self.match = self._new_match(intro=out, health=tuple(health), meter=meter)

    def knocked_out(self, side: int) -> int:
        """그 팀에서 나간 사람 수(start로 건너뛴 앞 자리 포함). 지금 판이 끝났으면 그 판에 진 사람까지 센다."""
        lost_now = self.match.phase == "over" and self._losers()[side]
        return self.slots[side] + (1 if lost_now else 0)

    def lineup(self, side: int) -> tuple:
        """자리마다 (캐릭터, 상태): 'out' 나갔다(이 판에 지금 진 사람 포함, 판 사이 2초에도), 'now' 지금 싸운다,
        'wait' 기다린다. 상태 표시의 팀 얼굴 칸(2026-11-20 설계)이 쓴다. 자리 번호로 정해 같은 캐릭터가 둘이어도 맞다."""
        team, slot = self.teams[side], self.slots[side]
        lost_now = self.match.phase == "over" and self._losers()[side]

        def state(index: int) -> str:
            if index < slot or (index == slot and lost_now):
                return "out"
            return "now" if index == slot else "wait"

        return tuple((ident, state(index)) for index, ident in enumerate(team))

    def marks(self, side: int) -> tuple:
        """자리마다 아직 나갈 수 있는가(지금 싸우는 사람 포함). 겨루기가 끝났으면 진 쪽은 모두 거짓."""
        team, slot = self.teams[side], self.slots[side]
        lost_now = self.finished and self.result in (("right", "draw") if side == 0 else ("left", "draw"))
        return tuple(index > slot or (index == slot and not lost_now) for index in range(len(team)))
