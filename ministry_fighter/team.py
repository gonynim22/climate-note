"""3대3 한 겨루기(설계 4절). Qt·시계·난수를 쓰지 않는다.

- 양쪽 세 명이 정한 순서대로 1대1로 겨룬다. 진 쪽은 다음 사람이 나온다.
- 무승부(둘 다 지침, 시간 끝에 체력이 같음)면 둘 다 나간다. 같은 판에서 양쪽이 마지막 사람을 잃으면 겨루기도 무승부다.
- 이긴 사람은 최대 체력의 1/RECOVER_SHARE를 되찾고(최대를 넘지 않음) 이어 싸운다.
- 기력은 팀이 이어 받는다: 판이 끝날 때 각자의 기력이 그 팀 다음 판의 사람에게 간다.
- 판이 끝나고 ROUND_GAP틱(이긴 쪽이 기뻐하는 동안) 뒤에 다음 판이 시작된다. 새로 나온 사람만 등장 동작을 한다.
- 팀 안의 사람은 자리 번호로 가른다(같은 캐릭터가 둘 든 팀이 있다).
"""
from ministry_fighter.inputs import InputFrame
from ministry_fighter.match import Match

TEAM_SIZE = 3
ROUND_GAP = 120         # 판이 끝난 뒤 다음 판까지(틱)
RECOVER_SHARE = 8       # 이긴 사람은 최대 체력의 1/8을 되찾는다(3대3 한 겨루기가 4분을 넘지 않게)


class TeamBout:
    def __init__(self, characters: dict, teams: tuple, *, round_ticks: int = 3600):
        self.characters = characters
        self.teams = (tuple(teams[0]), tuple(teams[1]))
        self.round_ticks = round_ticks
        self.round = 0
        self.slots = (0, 0)                      # 양쪽 지금 사람의 자리 번호
        self.finished = False
        self.result: str | None = None           # "left"·"right"·"draw"(끝났을 때만)
        self._over = 0                           # 지금 판이 끝난 뒤 지난 틱
        self.match = self._new_match(intro=(True, True), health=(None, None), meter=(0, 0))

    def _new_match(self, *, intro: tuple, health: tuple, meter: tuple) -> Match:
        left, right = (self.characters[team[slot]] for team, slot in zip(self.teams, self.slots))
        return Match(left, right, round_ticks=self.round_ticks, intro=intro, health=health, meter=meter)

    def step(self, left_frame: InputFrame, right_frame: InputFrame) -> None:
        """지금 판을 한 틱 돌린다. 판이 끝나고 ROUND_GAP틱이 지나면 다음 판을 만들거나 겨루기를 끝낸다."""
        if self.finished:
            return
        self.match.step(left_frame, right_frame)
        if self.match.phase != "over":
            return
        self._over += 1
        if self._over >= ROUND_GAP:
            self._next_round()

    def _next_round(self) -> None:
        result = self.match.result
        out = (result in ("right", "draw"), result in ("left", "draw"))          # 왼쪽이 졌는가, 오른쪽이 졌는가
        slots = tuple(slot + 1 if lost else slot for slot, lost in zip(self.slots, out))
        left_done, right_done = (slot >= len(team) for slot, team in zip(slots, self.teams))
        if left_done or right_done:
            self.finished = True
            self.result = "draw" if left_done and right_done else ("right" if left_done else "left")
            return
        health = []
        for fighter, lost in zip(self.match.fighters, out):
            if lost:
                health.append(None)              # 새로 나온 사람은 체력 가득
            else:
                full = fighter.stats.health
                health.append(min(full, fighter.health + full // RECOVER_SHARE))
        meter = tuple(fighter.meter for fighter in self.match.fighters)
        self.slots, self.round, self._over = slots, self.round + 1, 0
        self.match = self._new_match(intro=out, health=tuple(health), meter=meter)

    def marks(self, side: int) -> tuple:
        """자리마다 아직 나갈 수 있는가(지금 싸우는 사람 포함). 겨루기가 끝났으면 진 쪽은 모두 거짓."""
        team, slot = self.teams[side], self.slots[side]
        lost_now = self.finished and self.result in (("right", "draw") if side == 0 else ("left", "draw"))
        return tuple(index > slot or (index == slot and not lost_now) for index in range(len(team)))
